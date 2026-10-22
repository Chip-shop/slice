// Task adapter contracts use the existing accumulator SBY corpus. Backend
// receipts below are controlled fault fixtures of SBY's status/log protocol;
// no hardware or formal property is invented.
#include "fast_refute/TaskBackend.h"
#include "fast_refute/TaskIO.h"
#include "fast_refute/TaskProcess.h"
#include <iostream>
#include <unistd.h>

using namespace veval::fast_refute::task;
namespace {
unsigned checks = 0;
void check(bool value, const std::string& why) {
    need(value, why);
    ++checks;
}
template<class Action>
void refused(Action action, const std::string& reason) {
    try { action(); }
    catch (const std::runtime_error& error) {
        check(std::string(error.what()).find(reason) != std::string::npos,
              "wrong refusal: " + std::string(error.what()));
        return;
    }
    throw std::runtime_error("expected refusal: " + reason);
}
}

int main(int argc, char** argv) {
    try {
        check(argc == 3, "expected repository and experiment output prefix");
        const auto root = fs::canonical(argv[1]);
        const fs::path out = std::string(argv[2]) + '-' + std::to_string(getpid());
        check(fs::create_directories(out), "fresh output directory required");
        // Match scripts/sby_dev.sh's runtime selection. Missing executables
        // are an explicit dependency skip; a present but broken runtime must
        // proceed to the real SBY query and fail normally.
        const auto runtime = env("SBY_DEV_PYTHON", env("OSS_CAD_BIN", env("HOME") +
                                 "/.local/oss-cad-suite/bin") + "/tabbypy3");
        const auto available = command({"bash", "-c", "command -v -- \"$1\" >/dev/null 2>&1",
                                        "check-sby-runtime", runtime}, out / "runtime.log");
        check(available == 0 || available == 1, "could not inspect SBY runtime dependency");
        if (available == 1) {
            std::cout << "SKIP: SBY runtime not found: " << runtime
                      << "; set OSS_CAD_BIN or SBY_DEV_PYTHON (Python with click).\n";
            return 77;
        }
        const auto input = root / "test/fast_refute/tasks/consflow.sby";
        // SBY itself, not a second parser, resolves task/tag prefixes.
        auto expand = sbyArgs({"--dumpcfg", input.string(), "prove_sink"});
        const auto expanded = query(expand, out / "expanded.log");
        Task request;
        request.source = input;
        request.directory = root;
        request.name = "prove_sink";
        consflowOptions(expanded, request);
        check(request.consflow && request.consflowContext == "dut/u_sink",
              "SBY task-prefix expansion decides the selected context");
        const auto stripped = withoutConsflow(expanded);
        save(out / "stripped.sby", stripped);
        const auto script = expanded.substr(expanded.find("[script]"));
        check(stripped.substr(stripped.find("[script]")) == script,
              "scheme extraction must preserve user scripts and files byte for byte");
        const auto cut = contextScript(stripped, "./consflow_context.so", "dut/u_sink", "../model/report.json");
        save(out / "cut.sby", cut);
        const auto call = cut.find("consflow_context -keep dut/u_sink");
        check(call > cut.find("prep -top fast_refute_unit") && call < cut.find("[files]"),
              "cut is after the user script and before file metadata");
        check(cut.substr(cut.find("[files]")) == stripped.substr(stripped.find("[files]")),
              "cut insertion cannot rewrite staged inputs");
        const auto prep = preparationConfig(stripped);
        save(out / "prep.sby", prep);
        check(prep.find("mode prep\nmake_model smt2_nomem\nexpect pass\n") != std::string::npos &&
                  prep.find("\n[engines]\n") == std::string::npos &&
                  prep.substr(prep.find("[script]")) == script,
              "native model preparation preserves the original script and sources");
        save(out / "effective.json", request.normalized());
        const auto restored = loadTask(out / "effective.json", out / "load.log");
        check(restored.normalized() == request.normalized(), "internal request round trips without lost options");
        refused([] { Task t; consflowOptions("[options]\nconsflow on\n", t); }, "needs consflow_context");
        refused([] { Task t; consflowOptions("[options]\nconsflow_misspelled on\n", t); }, "Unknown consflow option");

        Config cfg;
        cfg.mode = "prove";
        cfg.engines = {"smtbmc z3 -- --noincr"};
        consflowConfiguration(cfg);
        contextConfiguration(cfg);
        check(true, "solver execution flags are accepted in both context methods");
        cfg.engines = {"smtbmc z3 -- --smtc injected.smtc"};
        refused([&] { consflowConfiguration(cfg); }, "constraint or trace arguments");
        cfg.engines = {"abc pdr"};
        consflowConfiguration(cfg);
        check(true, "PDR is a backend of the same method");
        cfg.engines = {"abc pdr -F 1"};
        refused([&] { consflowConfiguration(cfg); }, "extra abc arguments");
        cfg.native = true;
        refused([&] { consflowConfiguration(cfg); }, "exactly one SBY engine");
        cfg.native = false;
        cfg.engines = {"smtbmc z3"};

        const auto receipt = out / "receipt";
        fs::create_directories(receipt / "engine_0");
        auto status = [&](const std::string& value) { save(receipt / "status", value); };
        status("PASS 0\n");
        check(stockOutcome(cfg, receipt, 0).verdict == "unknown",
              "PASS alone cannot establish an induction proof");
        save(receipt / "engine_0/logfile_basecase.txt", "Status: passed\n");
        check(stockOutcome(cfg, receipt, 0).verdict == "unknown",
              "basecase-only success cannot establish an induction proof");
        save(receipt / "engine_0/logfile_induction.txt", "Temporal induction successful\nStatus: passed\n");
        check(stockOutcome(cfg, receipt, 0).verdict == "proved", "both induction receipts establish proved");
        refused([&] { stockOutcome(cfg, receipt, 1); }, "receipt mismatch");
        cfg.mode = "bmc";
        check(stockOutcome(cfg, receipt, 0).verdict == "bounded-clean", "BMC success stays bounded");
        cfg.options["expect"] = "fail";
        check(expectedExit(cfg, "PASS") == 1 && expectedExit(cfg, "FAIL") == 0,
              "expect changes exit status, never a verdict");
        status("FAIL 0\n");
        save(receipt / "engine_0/logfile.txt", "BMC failed\n");
        check(stockOutcome(cfg, receipt, 0).verdict == "unknown", "a failing log without a trace is insufficient");
        save(receipt / "engine_0/trace.yw", "{\"steps\":[{},{}]}\n");
        check(stockOutcome(cfg, receipt, 0).verdict == "refuted", "stock failure requires its trace receipt");
        check(traceSteps(receipt / "engine_0", out / "steps.log") == 2, "confirmation depth reads the trace length");
        cfg.mode = "prove";
        cfg.engines = {"abc pdr"};
        status("PASS 0\n");
        check(stockOutcome(cfg, receipt, 0).verdict == "proved", "PDR PASS is unbounded");
        status("TIMEOUT 8\n");
        refused([&] { stockOutcome(cfg, receipt, 8); }, "timed out");
        status("ERROR 16\n");
        refused([&] { stockOutcome(cfg, receipt, 16); }, "execution failed");

        TaskRun run(out, Clock::now(), 60);
        run.limitBudget(30);
        run.limitBudget(50);
        check(run.budget() == 30, "later phases cannot extend the task deadline");
        TaskRun expired(out, Clock::now() - std::chrono::seconds(2), 1);
        refused([&] { expired.limitBudget(60); }, "exhausted during setup");
        check(run.stage("process", {"/bin/true"}) == 0 && fs::exists(out / "progress.json"),
              "stage execution publishes progress through the production process boundary");
        std::cout << checks << " task contract checks passed; evidence " << out << '\n';
        return 0;
    } catch (const std::exception& error) {
        std::cerr << error.what() << '\n';
        return 1;
    }
}
