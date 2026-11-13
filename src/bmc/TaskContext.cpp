#include "util/Executable.h"
#include "TaskContext.h"
#include "ModuleContext.h"
#include "TaskIO.h"
#include "TaskProcess.h"
#include <algorithm>
#include <fstream>
#include <iostream>
#include <sstream>

namespace veval::bmc::task {

std::string shellQuote(const std::string& value) {
    std::string result = "'";
    for (const auto ch : value) result += ch == '\'' ? "'\\''" : std::string(1, ch);
    return result + '\'';
}

Outcome runConsflowContext(const Task& task, const GenerationConfig& cfg, const TaskRun& run) {
    const auto& out = run.out();
    const auto engineName = cfg.engines.front().substr(0, cfg.engines.front().find(' '));
    std::string verdict, reason, status;
    int exitCode = 0;
    // The ConsFlow scheme at the RTLIL level. The consflow_context pass
    // cuts the design around the chosen module, the user's engine checks
    // the unchanged property on the cut design, and the driver reads the
    // outcome. The cut only frees inputs and drops assumptions, so a
    // proof or a bounded-clean result stands for the original by
    // construction; a counterexample is confirmed on the untouched
    // original model with a fresh witness check before it is reported.
    auto scope = contextPath(task.consflowContext);
    const fs::path plugin = !task.consflowPlugin.empty() ? task.consflowPlugin
        : env("CONSFLOW_CONTEXT_PLUGIN", (repositoryRoot() / "build/consflow_context.so").string());
    need(fs::is_regular_file(plugin), "consflow_context plugin is missing: " + plugin.string() + " (CMake target consflow_context)");
    std::string roundRecords = "[";
    bool confirmed = false, transferred = false, originalPrepared = false;
    unsigned round = 0;
    for (;;) {
        const auto name = "context-" + std::to_string(round);
        const auto directory = round == 0 ? out : out / name;
        if (round != 0) {
            fs::create_directories(directory / "sby");
            fs::copy(out / "sby/src", directory / "sby/src", fs::copy_options::recursive);
            std::vector<std::string> roundHashes{"sha256sum"};
            for (const auto& entry : fs::recursive_directory_iterator(directory / "sby/src"))
                if (entry.is_regular_file() && entry.path().filename() != "consflow_context.so")
                    roundHashes.push_back(entry.path().string());
            if (roundHashes.size() > 1) {
                need(run.stage(name + "-staged-hash", roundHashes) == 0, "Cannot fingerprint context sources");
                std::ofstream manifest(out / "inputs.sha256", std::ios::app);
                manifest << read(out / (name + "-staged-hash.log")); need(bool(manifest), "Cannot save context-source hashes");
            }
        }
        const auto keep = scope.empty() ? std::string(".") : pathName(scope);
        // SBY runs Yosys from <workdir>/src, so the plugin is placed there
        // and the report lands in <workdir>/model; no path needs quoting.
        fs::copy_file(plugin, directory / "sby/src/consflow_context.so", fs::copy_options::overwrite_existing);
        save(directory / "sby/config.sby", scope.empty() ? read(out / "resolved.sby")
            : contextScript(read(out / "resolved.sby"), "./consflow_context.so", keep, "../model/consflow-context.json"));
        std::cout << "TASK consflow context=" << keep << " round=" << round << " mode=" << cfg.mode
                  << " engine=" << engineName << '\n' << std::flush;
        const auto code = executeSby(run, name, directory);
        {
            // A refusal by the pass ends the task with its own reason,
            // not with SBY's generic model-preparation failure.
            std::istringstream log(read(out / (name + ".log"))); std::string line;
            while (std::getline(log, line))
                if (line.find("ERROR: consflow_context:") != std::string::npos)
                    throw std::runtime_error("consflow_context refused the cut: " + trim(line.substr(line.find("consflow_context:") + 17)));
        }
        auto outcome = stockOutcome(cfg, directory / "sby", code);
        const auto report = directory / "sby/model/consflow-context.json";
        std::string cutRecord = "null";
        if (!scope.empty()) {
            need(fs::exists(report), "consflow_context wrote no report; see the SBY log");
            // The report must describe this round's cut: the kept path
            // is the one requested, and the property sits either in a
            // module above it or inside it, by instance path.
            (void)jq(".changed == true and .target != null and .keep == $keep and "
                     "(.target.instance as $ti | .keep as $k | "
                     "(.target.location == \"above\" and ($ti == \".\" or ($k | startswith($ti + \"/\")))) or "
                     "(.target.location == \"inside-kept\" and ($ti == $k or ($ti | startswith($k + \"/\")))))",
                     report, directory / "context-check.log", {"--arg", "keep", keep});
            cutRecord = json(report.string());
            // The property is named by its instance path, never by the
            // module type: one module may be used at several paths.
            save(out / "selection.json", jq("{scope:\"sby-task\",property:.target.cell,property_instance:.target.instance,"
                "property_module:.target.module,source_verdict:null}", report, directory / "selection.log"));
        }
        std::string validation = "not-needed";
        if (outcome.verdict == "proved" || outcome.verdict == "bounded-clean") {
            transferred = true;
            outcome.reason = scope.empty() ? "Whole design checked by the selected SBY engine"
                : std::string("The cut only frees inputs and drops assumptions, so the ") +
                  (outcome.verdict == "proved" ? "unbounded proof on the cut design stands for the original SBY property"
                                               : "bounded check on the cut design covers the original SBY property to the requested depth");
        } else if (outcome.verdict == "refuted") {
            // Every counterexample, including one found at `.' by the
            // stock engine, goes through the independent original-model
            // check with a fresh witness check. At `.' the engine's own
            // trace already describes the original design, so when the
            // native check cannot run the refutation stands on the
            // engine's evidence alone and is reported as such.
            if (!originalPrepared) {
                // The untouched original model, prepared once from the same staged sources.
                fs::create_directories(out / "original/sby");
                fs::copy(out / "sby/src", out / "original/sby/src", fs::copy_options::recursive);
                save(out / "original/sby/config.sby", preparationConfig(read(out / "resolved.sby")));
                need(run.stage("original-model", sbyArgs({"sby"}), true, out / "original") == 0,
                     "Original model preparation failed; see original-model.log");
                originalPrepared = true;
            }
            const auto result = directory / "original-result.json";
            const auto depth = std::max(cfg.depth, traceSteps(directory / "sby/engine_0", directory / "trace-steps.log"));
            const auto check = confirmOriginal(run, name + "-validate",
                out / "original/sby/model/design_smt2_nomem.smt2", result, depth, false);
            const bool ran = check != OriginalCheck::Unavailable;
            validation = toString(check);
            if (ran && scope.empty())
                save(out / "selection.json", jq("{scope:\"sby-task\",property,property_instance,source_verdict:null}",
                    result, directory / "selection.log"));
            if (check == OriginalCheck::Refuted) {
                confirmed = true;
                outcome.reason = "Original SBY property refuted with a fresh original-model witness check";
            } else if (scope.empty()) {
                outcome.reason = "Original SBY property refuted on the whole design by the selected engine; "
                    "the independent witness check " + std::string(ran ? "did not confirm it (" + validation + ")" :
                    "could not run (see " + name + "-validate.log)");
            } else {
                outcome.verdict = "unknown";
                outcome.reason = ran ? "Counterexample on the cut design did not establish an original-model refutation"
                                     : "Counterexample on the cut design could not be checked on the original model (see " + name + "-validate.log)";
            }
        } else outcome.reason = "Checking was inconclusive on this context";
        if (round) roundRecords += ',';
        roundRecords += "{\"scope\":" + json(keep) + ",\"directory\":" + json(directory.string()) +
            ",\"cut_report\":" + cutRecord + ",\"sby_status\":" + json(outcome.status) + ",\"verdict\":" + json(outcome.verdict) +
            ",\"original_validation\":" + json(validation) + '}';
        save(out / "method.json", "{\"method\":\"module-context-rtlil\",\"initial_context\":" + json(task.consflowContext) +
            ",\"final_context\":" + json(keep) + ",\"abstraction\":\"cut-by-construction\",\"backend\":" + json(cfg.engines.front()) +
            ",\"proof_transfer_checked\":" + (transferred && outcome.verdict == "proved" ? "true" : "false") +
            ",\"original_witness_checked\":" + (confirmed ? "true" : "false") +
            ",\"refutation_evidence\":" + (outcome.verdict != "refuted" ? std::string("null") :
                json(confirmed ? "original-model-native-witness" : "stock-engine-trace")) +
            ",\"rounds\":" + roundRecords + "]}\n");
        verdict = outcome.verdict; reason = outcome.reason;
        if (verdict != "unknown" || scope.empty()) break;
        scope.pop_back(); ++round;
    }
    status = verdict == "refuted" ? "FAIL" : verdict == "unknown" ? "UNKNOWN" : "PASS";
    exitCode = expectedExit(cfg, status);
    return {verdict, status, reason, exitCode};
}

Outcome runSmtContext(const Task& task, const GenerationConfig& cfg, const TaskRun& run) {
    const auto& out = run.out();
    std::string verdict, reason, status;
    int exitCode = 0;
    auto scope = contextPath(task.context);
    const auto self = veval::util::currentExecutable().string();
    // SBY executes its executable override as shell text. Quote only
    // this required boundary; every outer subprocess still uses argv.
    const auto realSmtbmc = env("SMTBMC", "yosys-smtbmc");
    std::string roundRecords = "[";
    bool confirmed = false, transferred = false;
    unsigned round = 0;
    for (;;) {
        const auto name = "context-" + std::to_string(round);
        const auto directory = round == 0 ? out : out / name;
        if (round != 0) {
            fs::create_directories(directory / "sby");
            fs::copy(out / "sby/src", directory / "sby/src", fs::copy_options::recursive);
            fs::copy_file(out / "resolved.sby", directory / "sby/config.sby");
            std::vector<std::string> roundHashes{"sha256sum"};
            for (const auto& entry : fs::recursive_directory_iterator(directory / "sby/src"))
                if (entry.is_regular_file()) roundHashes.push_back(entry.path().string());
            if (roundHashes.size() > 1) {
                need(run.stage(name + "-staged-hash", roundHashes) == 0, "Cannot fingerprint context sources");
                std::ofstream manifest(out / "inputs.sha256", std::ios::app);
                manifest << read(out / (name + "-staged-hash.log")); need(bool(manifest), "Cannot save context-source hashes");
            }
        }
        const auto context = directory / "context";
        const auto shim = shellQuote(self) + " __smtbmc-context " + shellQuote(pathName(scope)) + ' ' +
            shellQuote(context.string()) + ' ' + shellQuote(realSmtbmc);
        std::cout << "TASK context=" << pathName(scope) << " round=" << round << " mode=" << cfg.mode << '\n' << std::flush;
        const auto code = executeSby(run, name, directory, {"--smtbmc", shim});
        auto outcome = stockOutcome(cfg, directory / "sby", code);
        const auto relation = context / "basecase/relation.json";
        const auto availableRelation = fs::exists(relation) ? relation : context / "induction/relation.json";
        need(fs::exists(availableRelation), "No checked context relation receipt");
        (void)jq(".checked and .unsat_checks == 8", availableRelation, directory / "relation-check.log");
        const auto original = trim(jq(".original_model", availableRelation, directory / "original-model.log"));
        std::string validation = "not-needed";
        if (outcome.verdict == "proved" || outcome.verdict == "bounded-clean") {
            (void)jq(".checked and .unsat_checks == 8", relation, directory / "basecase-check.log");
            if (outcome.verdict == "proved")
                (void)jq(".checked and .unsat_checks == 8", context / "induction/relation.json", directory / "induction-check.log");
            transferred = true;
            outcome.reason = "Checked original-to-context inclusion; SMTBMC " + std::string(outcome.verdict == "proved" ?
                "basecase and unbounded induction prove the original SBY property" : "bounded check covers the original SBY property to the requested depth");
        } else if (outcome.verdict == "refuted") {
            // Solve the original obligation independently. A fresh
            // witness check is mandatory; this need not reproduce the
            // same abstract trace and is not an exact-trace replay.
            const auto result = directory / "original-result.json";
            const auto check = confirmOriginal(run, name + "-validate", original, result, cfg.depth, true);
            validation = toString(check);
            if (check == OriginalCheck::Refuted) {
                confirmed = true;
                outcome.reason = "Original SBY property refuted with a fresh original-model witness check";
            } else {
                outcome.verdict = "unknown";
                outcome.reason = "Abstract counterexample did not establish an original-model refutation";
            }
        } else outcome.reason = "Context checking was inconclusive; an induction-step failure is not a reachable counterexample";
        if (round) roundRecords += ',';
        roundRecords += "{\"scope\":" + json(pathName(scope)) + ",\"directory\":" + json(directory.string()) +
            ",\"sby_status\":" + json(outcome.status) + ",\"verdict\":" + json(outcome.verdict) +
            ",\"original_validation\":" + json(validation) + '}';
        const auto record = "{\"method\":\"module-context\",\"initial_context\":" + json(task.context) +
            ",\"final_context\":" + json(pathName(scope)) + ",\"proof_transfer_checked\":" +
            (transferred && outcome.verdict == "proved" ? "true" : "false") + ",\"original_witness_checked\":" +
            (confirmed ? "true" : "false") + ",\"rounds\":" + roundRecords + "]}\n";
        save(out / "method.json", record);
        save(out / "selection.json", jq("{scope:\"sby-task\",property,property_instance,source_verdict:null}",
            availableRelation, directory / "selection.log"));
        verdict = outcome.verdict; reason = outcome.reason;
        if (verdict != "unknown" || scope.empty()) break;
        scope.pop_back(); ++round;
    }
    status = verdict == "refuted" ? "FAIL" : verdict == "unknown" ? "UNKNOWN" : "PASS";
    exitCode = expectedExit(cfg, status);
    return {verdict, status, reason, exitCode};
}


} // namespace veval::bmc::task
