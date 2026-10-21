// SBY-interface acceptance on the existing sourced accumulator corpus.
// No new hardware or property is invented here. Fault tools exercise resource
// ownership; actual proof/refutation cases use the unchanged design and spec.
#include <chrono>
#include <csignal>
#include <cstdlib>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <sstream>
#include <stdexcept>
#include <string>
#include <sys/stat.h>
#include <sys/wait.h>
#include <thread>
#include <unistd.h>
#include <vector>

namespace fs = std::filesystem;
using Clock = std::chrono::steady_clock;
namespace {
unsigned checks = 0;
void need(bool okay, const std::string& message) { if (!okay) throw std::runtime_error(message); }
std::string read(const fs::path& path) {
    std::ifstream input(path); need(bool(input), "Cannot read " + path.string());
    return {(std::istreambuf_iterator<char>(input)), {}};
}
void write(const fs::path& path, const std::string& text) {
    std::ofstream out(path); out << text; need(bool(out), "Cannot write " + path.string());
}
pid_t spawn(const std::vector<std::string>& args, const fs::path& cwd, const fs::path& log) {
    std::vector<char*> argv;
    for (const auto& arg : args) argv.push_back(const_cast<char*>(arg.c_str()));
    argv.push_back(nullptr);
    const auto pid = ::fork(); need(pid >= 0, "Cannot fork test child");
    if (pid == 0) {
        if (::chdir(cwd.c_str()) || !std::freopen(log.c_str(), "w", stdout) || ::dup2(1, 2) < 0) ::_exit(127);
        ::execvp(argv[0], argv.data()); ::_exit(127);
    }
    return pid;
}
int finish(pid_t pid) {
    int status = 0; pid_t result;
    do { result = ::waitpid(pid, &status, 0); } while (result < 0 && errno == EINTR);
    need(result == pid, "Cannot wait for test child");
    return WIFEXITED(status) ? WEXITSTATUS(status) : 128 + WTERMSIG(status);
}
int run(const std::vector<std::string>& args, const fs::path& cwd, const fs::path& log) {
    return finish(spawn(args, cwd, log));
}
void okay(const std::string& name) { ++checks; std::cout << "ok " << name << '\n' << std::flush; }
}

int main(int argc, char** argv) {
    try {
        need(argc == 4, "test_fast_refute_task REPO NATIVE OUTPUT_PREFIX");
        const auto root = fs::canonical(argv[1]), native = fs::canonical(argv[2]);
        const auto out = fs::weakly_canonical(std::string(argv[3]) + '-' + std::to_string(::getpid()));
        need(out.string().rfind((root / "experiment").string() + '/', 0) == 0, "Test output must be under experiment/");
        need(fs::create_directories(out), "Test output already exists");
        auto verify = [&](const fs::path& file, const std::string& expression) {
            const auto status = run({"jq", "-e", expression, file.string()}, out, out / "assert.log");
            need(status == 0, "JSON assertion failed: " + file.string() + ": " + expression + "; " + read(out / "assert.log"));
        };
        auto invoke = [&](const std::string& name, const fs::path& config, const std::string& task, int code,
                          const std::string& expression, const std::string& verb = "run", const fs::path& cwd = fs::path{}, unsigned seconds = 30,
                          const std::string& context = "") {
            const auto directory = out / name;
            std::vector<std::string> args{native.string(), verb, config.string()};
            if (!task.empty()) args.push_back(task);
            if (!context.empty()) args.insert(args.end(), {"--context", context});
            args.insert(args.end(), {"-d", directory.string(), "--time-limit", std::to_string(seconds), "--memory-limit", "1000000000"});
            const auto status = run(args, cwd.empty() ? root : cwd, out / (name + ".log"));
            need(status == code, "Unexpected task exit: " + name + "; " + read(out / (name + ".log")));
            verify(directory / "result.json", expression +
                " and .resources.cleanup_confirmed and .resources.memory_max_bytes == 1000000000 and .resources.swap_max_bytes == 0"
                " and .resources.peak_bytes <= .resources.memory_max_bytes");
            const auto unit = read(directory / "resource-unit.txt");
            need(run({"systemctl", "--user", "is-active", "--quiet", unit.substr(0, unit.find('\n'))}, out, out / "inactive.log") != 0,
                 "Resource unit is still active");
            okay(name); return directory;
        };
        const auto example = root / "test/fast_refute/tasks/accumulator.sby";
        const auto refuted = invoke("refuted", example, "refute", 0,
            ".verdict == \"refuted\" and .backend == \"native-fast-refute\" and .sby_status == \"FAIL\" and .task.name == \"refute\"");
        verify(refuted / "native-result.json", ".witness_checked == true");
        invoke("bounded", example, "bounded", 0, ".verdict == \"bounded-clean\" and .sby_status == \"PASS\"");
        const auto proof = invoke("proved", example, "prove", 0, ".verdict == \"proved\" and .backend == \"sby-smtbmc\"");
        need(read(proof / "resolved.sby") == read(proof / "sby/config.sby"), "Stock SBY configuration changed");
        invoke("stock-refuted", example, "stock_refute", 0, ".verdict == \"refuted\" and .backend == \"sby-smtbmc\"");
        invoke("default-task", example, "", 0, ".task.name == \"refute\" and .verdict == \"refuted\"");
        const auto checked = invoke("checked", example, "bounded", 0, ".status == \"checked\" and .verdict == null", "check");
        need(!fs::exists(checked / "sby/model"), "check launched Yosys");
        const auto listed = invoke("listed", example, "", 0, ".status == \"listed\" and .verdict == null", "tasks");
        need(read(listed / "tasks.log") == "refute\nbounded\nprove\nstock_refute\n", "SBY task list changed");
        invoke("wrong-task", example, "missing", 1, ".status == \"error\" and .verdict == null and .exit_code == 1");
        invoke("ambiguous-default", root / "test/tools/fast_refute_unit.sby", "", 1, ".status == \"error\" and .verdict == null");
        invoke("existing-sby", root / "test/tools/fast_refute_unit.sby", "stream", 0, ".verdict == \"refuted\" and .backend == \"native-fast-refute\"");
        need(run({native.string(), "run", example.string(), "refute", "-d", refuted.string()}, root, out / "collision.log") == 1,
             "Existing output directory overwritten");
        okay("collision");
        need(run({native.string(), "show", refuted.string()}, out, out / "show.log") == 0 &&
             read(out / "show.log").find("Result:") != std::string::npos && read(out / "show.log").find("refuted") != std::string::npos &&
             fs::exists(refuted / "report.txt"), "Saved result could not be displayed");
        okay("show");

        const auto spaces = out / "source files"; fs::create_directory(spaces);
        fs::copy_file(root / "test/tools/sby_unit_design.v", spaces / "design.v");
        ::setenv("FR_TEST_SOURCES", spaces.c_str(), 1);
        const auto input = out / "input.sby";
        // Use SBY's environment substitution, destination renaming and inline
        // files with the unchanged sourced harness, including negative tags.
        const std::string base = "[tasks]\nclear\nstream\n\n[options]\nmode bmc\ndepth 8\ntimeout 30\nstream: expect fail\n\n"
            "[engines\tbmc] # mode-specific engine\nfast_refute --seed=dut/u_pe cvc5\n\n[script]\nread_verilog -formal renamed.v\n"
            "~stream: read_verilog -formal -sv harness.sv\nstream:\nread_verilog -formal -sv -D STREAM harness.sv\n--\n"
            "prep -top fast_refute_unit\n\n[files]\nrenamed.v $FR_TEST_SOURCES/design.v\n\n[file harness.sv]\n" + read(root / "test/tools/fast_refute_unit.sv");
        write(input, base);
        const auto renamed = invoke("spaces in output", input, "stream", 0, ".verdict == \"refuted\"", "run", out);
        need(read(renamed / "sby/src/renamed.v") == read(root / "test/tools/sby_unit_design.v") &&
             read(renamed / "sby/src/harness.sv") == read(root / "test/tools/fast_refute_unit.sv"), "SBY source staging changed inputs");
        invoke("negative-tags", input, "clear", 0, ".verdict == \"bounded-clean\"", "run", out);
        auto mutated = [&](const std::string& name, const std::string& from, const std::string& to) {
            auto text = base; const auto pos = text.find(from); need(pos != text.npos, "Missing test mutation target");
            text.replace(pos, from.size(), to); const auto path = out / (name + ".sby"); write(path, text); return path;
        };
        invoke("unexpected-fail", mutated("expected-pass", "stream: expect fail", "stream: expect pass"), "stream", 2,
               ".status == \"completed\" and .verdict == \"refuted\" and .exit_code == 2");
        invoke("unsupported-option", mutated("skip", "depth 8", "depth 8\nskip 2"), "stream", 1,
               ".status == \"error\" and .verdict == null");
        invoke("unknown-option", mutated("typo", "depth 8", "depth 8\ntypo on"), "stream", 1,
               ".status == \"error\" and .verdict == null");
        invoke("unknown-engine-flag", mutated("flag", "--seed=dut/u_pe", "--typo whatever"), "stream", 1,
               ".status == \"error\" and .verdict == null");
        invoke("missing-file", mutated("missing", "$FR_TEST_SOURCES/design.v", "missing.v"), "stream", 1,
               ".status == \"error\" and .verdict == null");
        auto proofBase = read(example); const auto mode = proofBase.find("prove: mode prove");
        need(mode != proofBase.npos, "Missing proof mode");
        proofBase.replace(proofBase.find("stock: smtbmc z3"), std::string("stock: smtbmc z3").size(), "stock: smtbmc --basecase z3");
        const auto partial = out / "basecase.sby"; write(partial, proofBase);
        invoke("basecase-only", partial, "prove", 4, ".sby_status == \"UNKNOWN\" and .verdict == \"unknown\"");
        auto noincr = read(example);
        noincr.replace(noincr.find("stock: smtbmc z3"), std::string("stock: smtbmc z3").size(), "stock: smtbmc z3 -- --noincr");
        const auto forwarded = out / "noincr.sby"; write(forwarded, noincr);
        invoke("stock-solver-options", forwarded, "prove", 0, ".verdict == \"proved\"");
        auto keepGoing = read(example);
        keepGoing.replace(keepGoing.find("stock: smtbmc z3"), std::string("stock: smtbmc z3").size(), "stock: smtbmc --keep-going z3");
        const auto kept = out / "keep-going.sby"; write(kept, keepGoing);
        invoke("stock-multiple-traces", kept, "stock_refute", 0, ".verdict == \"refuted\"");
        invoke("unnamed-task", refuted / "resolved.sby", "", 0, ".task.name == \"\" and .verdict == \"refuted\"");
        const auto refined = invoke("context-proof", example, "prove", 0,
            ".verdict == \"proved\" and .method == \"module-context\"", "run", root, 30, "dut/u_pe");
        verify(refined / "method.json", ".proof_transfer_checked and (.rounds|length) == 3 and .final_context == \".\""
            " and .rounds[0].original_validation == \"bounded-clean\" and .rounds[1].original_validation == \"bounded-clean\"");
        const auto contextRefuted = invoke("context-refuted", example, "stock_refute", 0,
            ".verdict == \"refuted\" and .method == \"module-context\"", "run", root, 30, "dut/u_pe");
        verify(contextRefuted / "method.json", ".original_witness_checked and (.rounds|length) == 1");
        verify(contextRefuted / "original-result.json", ".witness_checked and .verdict == \"refuted\"");
        auto proveFailure = read(example);
        proveFailure.replace(proveFailure.find("prove: mode prove"), std::string("prove: mode prove").size(),
                             "prove: mode prove\nstock_refute: mode prove");
        const auto failedProof = out / "prove-failure.sby"; write(failedProof, proveFailure);
        invoke("context-proof-refuted", failedProof, "stock_refute", 0, ".verdict == \"refuted\"", "run", root, 30, "dut/u_pe");
        const auto contextPartial = invoke("context-basecase-only", partial, "prove", 4,
            ".verdict == \"unknown\" and .sby_status == \"UNKNOWN\"", "run", root, 30, "dut/u_pe");
        verify(contextPartial / "method.json", ".proof_transfer_checked == false and .final_context == \".\"");
        const auto absent = invoke("context-missing", example, "prove", 1, ".status == \"error\" and .verdict == null",
            "run", root, 30, "missing");
        need(read(absent / "context-0.log").find("absent from the elaborated model") != std::string::npos, "Missing context reason lost");
        invoke("context-native-rejected", example, "refute", 1, ".status == \"error\" and .verdict == null",
            "check", root, 30, "dut");

        // The ConsFlow scheme at the RTLIL level, on the same corpus: the
        // .sby carries `consflow on' and the kept module, the engine line is
        // the user's, and the consflow_context pass cuts the design.
        const auto consflow = root / "test/fast_refute/tasks/consflow.sby";
        const auto cfProof = invoke("consflow-proved", consflow, "prove_pe", 0,
            ".verdict == \"proved\" and .method == \"module-context-rtlil\" and .backend == \"sby-smtbmc\""
            " and .method_evidence.proof_transfer_checked and .method_evidence.final_context == \"dut/u_pe\""
            " and .method_evidence.abstraction == \"cut-by-construction\" and (.method_evidence.rounds | length) == 1"
            " and .selection.property_instance == \".\" and .selection.property_module == \"fast_refute_unit\"");
        verify(cfProof / "sby/model/consflow-context.json",
               ".changed and .kept_module == \"sby_acc_pe\" and .removed_modules == [\"sby_acc_sink\"]"
               " and ([.modules[] | .cut_cells[].cell] == [\"u_sink\"]) and ([.modules[] | .dropped_assumes | length] | add) == 0");
        {
            // Comments may mention the keys; no option line may carry them.
            std::istringstream stripped(read(cfProof / "input-for-sby.sby")); std::string line;
            while (std::getline(stripped, line)) {
                const auto first = line.find_first_not_of(" \t");
                if (first == std::string::npos || line[first] == '#') continue;
                need(line.compare(first, 8, "consflow") != 0 && line.find(": consflow") == std::string::npos, "consflow keys reached SBY: " + line);
            }
        }
        need(read(cfProof / "sby/config.sby").find("consflow_context -keep dut/u_pe") != std::string::npos, "Cut missing from the SBY script");
        const auto cfPdr = invoke("consflow-pdr", consflow, "prove_pe_pdr", 0,
            ".verdict == \"proved\" and .backend == \"sby-abc\" and .method_evidence.backend == \"abc pdr\""
            " and .method_evidence.proof_transfer_checked");
        need(fs::exists(cfPdr / "sby/model/design_aiger.aig"), "abc pdr did not consume the cut design as AIGER");
        invoke("consflow-bounded", consflow, "bmc_pe", 0,
            ".verdict == \"bounded-clean\" and .sby_status == \"PASS\" and .method_evidence.proof_transfer_checked == false");
        const auto cfRefuted = invoke("consflow-refuted", consflow, "refute_pe", 0,
            ".verdict == \"refuted\" and .method_evidence.original_witness_checked"
            " and .method_evidence.rounds[0].original_validation == \"refuted\"");
        verify(cfRefuted / "original-result.json", ".witness_checked == true and .verdict == \"refuted\"");
        need(fs::exists(cfRefuted / "original/sby/model/design_smt2_nomem.smt2"), "Original model was not prepared");
        invoke("consflow-refuted-pdr", consflow, "refute_pe_pdr", 0,
            ".verdict == \"refuted\" and .backend == \"sby-abc\" and .method_evidence.original_witness_checked");
        invoke("consflow-grown", consflow, "prove_sink", 0,
            ".verdict == \"proved\" and .method_evidence.final_context == \"dut\" and (.method_evidence.rounds | length) == 2"
            " and .method_evidence.rounds[0].scope == \"dut/u_sink\" and .method_evidence.rounds[0].sby_status == \"FAIL\""
            " and .method_evidence.rounds[0].verdict == \"unknown\" and .method_evidence.rounds[0].original_validation == \"bounded-clean\"");
        const auto cfRoot = invoke("consflow-root", consflow, "prove_root", 0,
            ".verdict == \"proved\" and .method_evidence.final_context == \".\" and .method_evidence.rounds[0].cut_report == null");
        need(read(cfRoot / "resolved.sby") == read(cfRoot / "sby/config.sby"), "Whole-design round changed the SBY script");
        const auto consflowText = read(consflow);
        auto consflowVariant = [&](const std::string& name, const std::string& from, const std::string& to) {
            auto text = consflowText; const auto pos = text.find(from); need(pos != text.npos, "Missing consflow variant target");
            text.replace(pos, from.size(), to); const auto path = out / (name + ".sby"); write(path, text); return path;
        };
        invoke("consflow-no-context", consflowVariant("no-context", "consflow_context dut/u_pe\n", ""), "prove_pe", 1,
            ".status == \"error\" and .verdict == null");
        invoke("consflow-tag-prefix", consflowVariant("tag-prefix", "consflow_context dut/u_pe", "prove: consflow_context dut/u_pe"),
            "prove_pe", 0, ".verdict == \"proved\" and .method == \"module-context-rtlil\" and .method_evidence.final_context == \"dut/u_pe\"");
        invoke("consflow-missing-instance", consflowVariant("missing-instance", "consflow_context dut/u_pe", "consflow_context dut/nope"),
            "prove_pe", 1, ".status == \"error\" and .verdict == null");
        invoke("consflow-native-rejected", consflowVariant("native-consflow", "smt: smtbmc z3", "smt: fast_refute z3"), "bmc_pe", 1,
            ".status == \"error\" and .verdict == null", "check");
        invoke("consflow-with-context-flag", consflow, "prove_pe", 1, ".status == \"error\" and .verdict == null", "run", root, 30, "dut");
        invoke("consflow-off", consflowVariant("consflow-off", "\nconsflow on\n", "\nconsflow off\n"), "prove_pe", 0,
            ".verdict == \"proved\" and .method == \"direct\"");

        // The 2026-10-21 review cases: an unpacked memory whose write ports
        // must stay with the read port, a second assertion in an instance the
        // cut would remove, engine-level constraints the confirmation cannot
        // see, a tag-prefixed `consflow on', and a root refutation that must
        // carry its own independent witness check.
        const auto review = root / "test/fast_refute/tasks/consflow_review.sby";
        const auto memoryCut = invoke("review-memory-cut", review, "memory_cut", 0,
            ".verdict == \"refuted\" and .method == \"module-context-rtlil\" and .method_evidence.original_witness_checked"
            " and .method_evidence.refutation_evidence == \"original-model-native-witness\"");
        verify(memoryCut / "sby/model/consflow-context.json",
               "([.modules[] | .cut_cells[] | select(.type | test(\"memwr|meminit\"))] | length) == 0"
               " and ([.modules[] | .kept_cells[] | select(.type == \"$memwr_v2\")] | length) >= 1");
        invoke("review-memory-direct", review, "memory_direct", 0, ".verdict == \"refuted\" and .method == \"direct\"");
        const auto twoAsserts = invoke("review-two-assertions", review, "two_asserts", 1, ".status == \"error\" and .verdict == null");
        need(read(twoAsserts / "worker-result.json").find("exactly one assertion") != std::string::npos, "Second assertion was not the stated reason");
        invoke("review-engine-constraints", review, "smtc", 1, ".status == \"error\" and .verdict == null", "check");
        invoke("review-tag-prefix", review, "tagged", 0,
            ".verdict == \"refuted\" and .method == \"module-context-rtlil\" and .method_evidence.initial_context == \"dut/u_pe\"");
        const auto rootRefuted = invoke("review-root-refuted", review, "root_refute", 0,
            ".verdict == \"refuted\" and .method_evidence.final_context == \".\" and .method_evidence.original_witness_checked"
            " and .method_evidence.rounds[0].original_validation == \"refuted\""
            " and .method_evidence.refutation_evidence == \"original-model-native-witness\"");
        verify(rootRefuted / "original-result.json", ".witness_checked == true and .verdict == \"refuted\"");
        // Second review: the same monitor module at two instance paths is two
        // assertions, so keeping one of them is refused instead of proved.
        const auto shared = invoke("review-shared-monitor", review, "shared", 1, ".status == \"error\" and .verdict == null");
        need(read(shared / "worker-result.json").find("found 2") != std::string::npos, "Duplicate instance was not the stated reason");
        // Latest review: the assertion in an ancestor that is not the top
        // (stream_watch above stream_watch/dut) must pass the report check.
        invoke("review-ancestor-above", review, "ancestor", 0,
            ".verdict == \"refuted\" and .method_evidence.final_context == \"stream_watch/dut\""
            " and .selection.property_instance == \"stream_watch\" and .selection.property_module == \"stream_monitor\"");

        // Reuse the exact clamped-capacity immediate monitor from TestCorpus.
        // Its hardware/property provenance is derived_premise_unit.sv (coral
        // capacity clamp); this adds no new RTL or property shape.
        const auto derived = read(root / "test/tools/derived_premise_unit.sv");
        auto between = [&](const std::string& left, const std::string& right) {
            const auto begin = derived.find(left); need(begin != derived.npos, "Missing corpus anchor");
            const auto from = begin + left.size(), end = derived.find(right, from);
            need(end != derived.npos, "Missing corpus terminator"); return derived.substr(from, end - from);
        };
        const auto hardware = derived.substr(0, derived.find("module derived_premise_unit"));
        const auto monitor = "module fr_case" + between("module derived_premise_unit", ";") + ";\n" +
            "    derived_premise_design dut" + between("    derived_premise_design u_dut", ";") + ";\n" +
            "  always @(posedge clk) assert(clamped_capacity_o <= 4'd8);\nendmodule\n";
        const auto clamped = out / "clamped.sby";
        const std::string clampedConfig = "[options]\nmode prove\ndepth 8\ntimeout 30\n\n[engines]\nsmtbmc z3\n\n"
            "[script]\nread_verilog -formal -sv hardware.sv monitor.sv\nprep -top fr_case\n\n"
            "[file hardware.sv]\n" + hardware + "\n[file monitor.sv]\n" + monitor;
        write(clamped, clampedConfig);
        const auto early = invoke("context early proof", clamped, "", 0, ".verdict == \"proved\" and .task.mode == \"prove\"",
            "run", root, 30, "dut");
        verify(early / "method.json", ".proof_transfer_checked and (.rounds|length) == 1 and .final_context == \"dut\"");
        for (const auto* part : {"basecase", "induction"})
            verify(early / "context" / part / "relation.json", ".checked and .unsat_checks == 8 and .active_groups < .total_groups");
        invoke("clamped-direct-baseline", clamped, "", 0, ".verdict == \"proved\"", "run", root, 30);
        auto clampedVariant = [&](const std::string& name, const std::string& from, const std::string& to) {
            auto text = clampedConfig; const auto pos = text.find(from); need(pos != text.npos, "Missing clamped variant target");
            text.replace(pos, from.size(), to); const auto path = out / (name + ".sby"); write(path, text); return path;
        };
        invoke("context-cvc5", clampedVariant("cvc5", "smtbmc z3", "smtbmc cvc5"), "", 0,
            ".verdict == \"proved\"", "run", root, 30, "dut");
        invoke("context-noincr", clampedVariant("noincr-context", "smtbmc z3", "smtbmc z3 -- --noincr"), "", 0,
            ".verdict == \"proved\"", "run", root, 30, "dut");
        const auto boundedContext = invoke("context-bounded", clampedVariant("clamped-bmc", "mode prove", "mode bmc"), "", 0,
            ".verdict == \"bounded-clean\" and .task.mode == \"bmc\"", "run", root, 30, "dut");
        verify(boundedContext / "method.json", ".proof_transfer_checked == false and (.rounds|length) == 1");
        invoke("context-induction-only", clampedVariant("induction-only", "smtbmc z3", "smtbmc --induction z3"), "", 4,
            ".verdict == \"unknown\"", "run", root, 30, "dut");
        invoke("context-unsupported-semantics", clampedVariant("skip-context", "depth 8", "depth 8\nskip 1"), "", 1,
            ".status == \"error\" and .verdict == null", "check", root, 30, "dut");
        invoke("context-unsupported-extra", clampedVariant("extra-context", "smtbmc z3", "smtbmc z3 -- --assume-skipped 1"), "", 1,
            ".status == \"error\" and .verdict == null", "check", root, 30, "dut");
        invoke("context-simulation-rejected", clampedVariant("sim-context", "depth 8", "depth 8\nvcd_sim on"), "", 1,
            ".status == \"error\" and .verdict == null", "check", root, 30, "dut");
        const auto fakeBackend = out / "fault-smtbmc";
        write(fakeBackend, "#!/bin/sh\ntrap '' TERM\nsetsid sh -c 'trap \"\" TERM; sleep 30' &\nwait\n");
        need(::chmod(fakeBackend.c_str(), 0700) == 0, "Cannot make fault backend executable");
        const auto* priorBackend = std::getenv("SMTBMC"); const std::string previousBackend = priorBackend ? priorBackend : "";
        ::setenv("SMTBMC", fakeBackend.c_str(), 1);
        invoke("context-timeout", clamped, "", 124, ".status == \"timeout\" and .verdict == null", "run", root, 2, "dut");
        const auto contextCancelled = out / "context-cancelled";
        const auto contextChild = spawn({native.string(), "run", clamped.string(), "--context", "dut", "-d", contextCancelled.string(),
            "--time-limit", "30", "--memory-limit", "1000000000"}, root, out / "context-cancel.log");
        const auto contextUntil = Clock::now() + std::chrono::seconds(10);
        while (!fs::exists(contextCancelled / "context/basecase/relation.json") && Clock::now() < contextUntil)
            std::this_thread::sleep_for(std::chrono::milliseconds(25));
        const bool reachedAdapter = fs::exists(contextCancelled / "context/basecase/relation.json");
        need(::kill(contextChild, SIGINT) == 0, "Cannot cancel context task");
        need(finish(contextChild) == 130 && reachedAdapter, "Context cancellation did not reach the adapter");
        verify(contextCancelled / "result.json", ".status == \"cancelled\" and .verdict == null and .resources.cleanup_confirmed");
        okay("context-cancelled-cleanup");
        if (previousBackend.empty()) ::unsetenv("SMTBMC"); else ::setenv("SMTBMC", previousBackend.c_str(), 1);
        for (const auto& option : std::vector<std::pair<std::string, std::string>>{{"--time-limit", "1200"}, {"--memory-limit", "64000000001"}}) {
            need(run({native.string(), "run", example.string(), "refute", option.first, option.second}, root, out / "limits.log") == 1,
                 "Oversized resource budget accepted");
            okay("reject " + option.first);
        }
        const auto fake = out / "fault-interpreter";
        write(fake, "#!/bin/sh\ntrap '' TERM\nsetsid sh -c 'trap \"\" TERM; sleep 30' &\nwait\n");
        need(::chmod(fake.c_str(), 0700) == 0, "Cannot make fault tool executable");
        const auto* previous = std::getenv("SBY_DEV_PYTHON"); const std::string previousPython = previous ? previous : "";
        ::setenv("SBY_DEV_PYTHON", fake.c_str(), 1);
        invoke("timeout", example, "refute", 124, ".status == \"timeout\" and .verdict == null and .exit_code == 124", "run", root, 1);
        const auto suite = std::getenv("OSS_CAD_BIN");
        const std::string realPython = previousPython.empty() ?
            (fs::path(suite ? suite : (std::string(std::getenv("HOME")) + "/.local/oss-cad-suite/bin")) / "tabbypy3").string() : previousPython;
        ::setenv("FR_TEST_REAL_PYTHON", realPython.c_str(), 1);
        write(fake, "#!/bin/sh\nfor arg do\n if [ \"$arg\" = sby ]; then sleep 30; fi\ndone\nexec \"$FR_TEST_REAL_PYTHON\" \"$@\"\n");
        invoke("sby-timeout", mutated("short-sby", "timeout 30", "timeout 1"), "stream", 124,
               ".status == \"timeout\" and .verdict == null and .task.effective_time_limit_s == 1");
        ::unsetenv("FR_TEST_REAL_PYTHON");
        write(fake, "#!/bin/sh\ntrap '' TERM\nsetsid sh -c 'trap \"\" TERM; sleep 30' &\nwait\n");
        const auto cancelled = out / "cancelled";
        const auto child = spawn({native.string(), "run", example.string(), "refute", "-d", cancelled.string(),
            "--time-limit", "30", "--memory-limit", "1000000000"}, root, out / "cancel.log");
        const auto until = Clock::now() + std::chrono::seconds(10);
        while (!fs::exists(cancelled / "setup.log") && Clock::now() < until) std::this_thread::sleep_for(std::chrono::milliseconds(25));
        need(::kill(child, SIGINT) == 0, "Cannot cancel task");
        need(finish(child) == 130, "Cancelled task did not return signal exit status");
        verify(cancelled / "result.json", ".status == \"cancelled\" and .verdict == null and .exit_code == 130 and .resources.cleanup_confirmed");
        need(read(cancelled / "report.txt").find("exit code 130") != std::string::npos, "Report does not show the cancellation exit code");
        okay("cancelled-cleanup");
        write(fake, "#!/bin/sh\nexit 42\n");
        invoke("tool-error", example, "refute", 1, ".status == \"error\" and .verdict == null");
        if (previousPython.empty()) ::unsetenv("SBY_DEV_PYTHON"); else ::setenv("SBY_DEV_PYTHON", previousPython.c_str(), 1);
        ::unsetenv("FR_TEST_SOURCES");
        write(out / "summary.json", "{\"checks_passed\":" + std::to_string(checks) + ",\"status\":\"passed\"}\n");
        std::cout << checks << " SBY-interface checks passed; evidence " << out << '\n';
        return 0;
    } catch (const std::exception& error) { std::cerr << "FAIL: " << error.what() << '\n'; return 1; }
}
