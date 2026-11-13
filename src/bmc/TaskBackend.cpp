#include "util/Executable.h"
#include "TaskBackend.h"
#include "TaskIO.h"
#include "TaskProcess.h"
#include <algorithm>
#include <cctype>
#include <regex>
#include <sstream>
#include <utility>

namespace veval::bmc::task {

// Length of the counterexample SBY wrote on the cut design; the original-model
// check searches at least that deep.
unsigned traceSteps(const fs::path& engine, const fs::path& log) {
    unsigned steps = 0;
    if (!fs::is_directory(engine)) return steps;
    for (const auto& entry : fs::directory_iterator(engine))
        if (entry.is_regular_file() && std::regex_match(entry.path().filename().string(), std::regex("trace[0-9]*(_aiw)?\\.yw")))
            steps = std::max(steps, static_cast<unsigned>(number(trim(jq(".steps | length", entry.path(), log)), 0, 1000000)));
    return steps;
}

Outcome stockOutcome(const GenerationConfig& cfg, const fs::path& directory, int code) {
    Outcome result; result.code = code;
    const auto receipt = directory / "status";
    need(fs::exists(receipt), "SBY produced no status; see verification log");
    std::istringstream row(read(receipt)); int recorded = -1; row >> result.status >> recorded;
    need(recorded == code, "SBY process/status receipt mismatch");
    if (result.status == "TIMEOUT") throw TaskTimeout("SBY task timed out");
    need(result.status == "PASS" || result.status == "FAIL" || result.status == "UNKNOWN", "SBY execution failed; see verification log");
    if (result.status == "PASS" && cfg.mode == "bmc") result.verdict = "bounded-clean";
    for (size_t i = 0; i < cfg.engines.size(); ++i) {
        const auto engine = directory / ("engine_" + std::to_string(i));
        if (cfg.engines[i].rfind("abc", 0) == 0) {
            // SBY reports PASS for `abc pdr' only on a completed unbounded proof,
            // and writes its counterexample as trace.aiw plus the converted .yw.
            if (result.status == "PASS" && cfg.mode == "prove" && cfg.engines[i].rfind("abc pdr", 0) == 0) result.verdict = "proved";
            if (result.status == "FAIL" && fs::is_directory(engine))
                for (const auto& trace : fs::directory_iterator(engine))
                    if (trace.is_regular_file() && std::regex_match(trace.path().filename().string(), std::regex("trace[0-9]*(_aiw)?\\.(yw|aiw)")))
                        result.verdict = "refuted";
            continue;
        }
        if (result.status == "PASS" && cfg.mode == "prove" && fs::exists(engine / "logfile_basecase.txt") &&
                fs::exists(engine / "logfile_induction.txt")) {
            const auto base = read(engine / "logfile_basecase.txt"), induction = read(engine / "logfile_induction.txt");
            if (base.find("Status: passed") != base.npos && induction.find("Status: passed") != induction.npos &&
                    induction.find("Temporal induction successful") != induction.npos) result.verdict = "proved";
        }
        if (result.status == "FAIL") {
            const auto log = engine / (cfg.mode == "prove" ? "logfile_basecase.txt" : "logfile.txt");
            if (!fs::exists(log) || read(log).find("BMC failed") == std::string::npos) continue;
            for (const auto& trace : fs::directory_iterator(engine))
                if (trace.is_regular_file() && std::regex_match(trace.path().filename().string(), std::regex("trace[0-9]*\\.yw")))
                    result.verdict = "refuted";
        }
    }
    result.reason = "Original SBY engine configuration; see SBY logs and traces";
    if (result.status == "PASS" && cfg.mode == "prove" && result.verdict != "proved")
        result.reason = "SBY returned PASS, but both basecase and induction receipts are required for proved";
    return result;
}
int expectedExit(const GenerationConfig& cfg, const std::string& status) {
    std::string expected = cfg.options.count("expect") ? cfg.options.at("expect") : "pass";
    std::transform(expected.begin(), expected.end(), expected.begin(), [](unsigned char c) { return std::toupper(c); });
    std::istringstream input(expected); std::string item;
    while (std::getline(input, item, ',')) if (item == status) return 0;
    return status == "PASS" ? 1 : status == "FAIL" ? 2 : 4;
}

int executeSby(const TaskRun& run, const std::string& stage, const fs::path& directory,
               std::vector<std::string> options) {
    options.push_back("sby");
    return run.stage(stage, sbyArgs(std::move(options)), true, directory);
}

const char* toString(OriginalCheck result) {
    switch (result) {
    case OriginalCheck::Refuted: return "refuted";
    case OriginalCheck::BoundedClean: return "bounded-clean";
    case OriginalCheck::Unknown: return "unknown";
    case OriginalCheck::Unavailable: return "native-unavailable";
    }
    throw std::logic_error("Invalid original-model check result");
}

OriginalCheck confirmOriginal(const TaskRun& run, const std::string& stage,
    const fs::path& model, const fs::path& result, unsigned depth, bool required) {
    const auto code = run.stage(stage, {veval::util::currentExecutable().string(), model.string(),
        "--seed", ".", "--strategy", "direct", "--depth", std::to_string(depth), "--solver", "z3",
        "--output", result.string()}, true);
    if (required)
        need(code == 0, "Original-model validation failed; see original-result.json");
    else if (code != 0 || !fs::exists(result))
        return OriginalCheck::Unavailable;
    const auto verdict = trim(jq(".verdict", result, result.parent_path() / "validation-verdict.log"));
    if (verdict == "refuted") {
        (void)jq(".witness_checked == true", result, result.parent_path() / "witness-check.log");
        return OriginalCheck::Refuted;
    }
    if (verdict == "bounded-clean") return OriginalCheck::BoundedClean;
    need(verdict == "unknown", "Unexpected original-model validation result");
    return OriginalCheck::Unknown;
}

Outcome runNative(const GenerationConfig& cfg, const TaskRun& run, std::vector<std::string> args) {
    const auto& out = run.out();
    const auto resolved = out / "sby/config.sby";
    std::string verdict, status, reason;
    int exitCode = 0;
    save(resolved, preparationConfig(read(resolved)));
    // Reuse SBY's staged directory from a safe relative path. Absolute
    // workdirs containing spaces break upstream shell command assembly.
    need(run.stage("model", sbyArgs({"sby"}), true, out) == 0, "SBY model preparation failed; see model.log");
    args.insert(args.begin(), {veval::util::currentExecutable().string(), (out / "sby/model/design_smt2_nomem.smt2").string()});
    const auto code = run.stage("search", args, true);
    need(code == 0, "Native checker failed; see native-result.json and search.log");
    verdict = trim(jq(".verdict", out / "native-result.json", out / "verdict.log"));
    need(verdict == "refuted" || verdict == "bounded-clean" || verdict == "unknown", "Unexpected native verdict");
    if (verdict == "refuted") (void)jq(".witness_checked == true", out / "native-result.json", out / "witness-check.log");
    save(out / "selection.json", jq("{scope:\"sby-task\",property,property_instance,source_verdict:null}",
        out / "native-result.json", out / "selection.log"));
    status = verdict == "refuted" ? "FAIL" : verdict == "bounded-clean" ? "PASS" : "UNKNOWN";
    reason = "Native C++ bounded check of the SBY task; refutations require a fresh original-model witness check";
    exitCode = expectedExit(cfg, status);
    save(out / "native-status.txt", status + ' ' + std::to_string(exitCode) + '\n');
    return {verdict, status, reason, exitCode};
}

Outcome runStock(const GenerationConfig& cfg, const TaskRun& run) {
    return stockOutcome(cfg, run.out() / "sby",
        executeSby(run, "verify", run.out()));
}

} // namespace veval::bmc::task
