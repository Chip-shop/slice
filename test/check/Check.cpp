// Integration checks use only the existing, attributed unit corpora. Generated
// task files vary configuration, never RTL or property statements.
#include "check/Support.h"
#include "Reuse.h"
#include "check/Check.h"
#include "check/Journal.h"
#include "check/Report.h"
#include "qualify/Database.h"
#include "fast_refute/TaskProcess.h"
#include "fast_refute/TaskIO.h"
#include <verilog/verilog_language.h>
#include <verilog/verilog_preprocessor.h>
#include <verilog/verilog_types.h>
#include <util/message.h>
#include <util/options.h>
#include <algorithm>
#include <cerrno>
#include <csignal>
#include <fcntl.h>
#include <iostream>
#include <list>
#include <regex>
#include <set>
#include <sstream>
#include <sys/wait.h>
#include <sys/resource.h>
#include <thread>
#include <unistd.h>

using namespace veval::check;
namespace task = veval::fast_refute::task;
namespace {
unsigned checks = 0;
void check(bool condition, const std::string &message) {
    require(condition, message); ++checks;
}
J property(const J &report, const std::string &suffix) {
    for (const auto &p : items(report["properties"]))
        if (text(p["entry"]).substr(text(p["entry"]).find('.') + 1) == suffix) return p;
    throw std::runtime_error("missing source property: " + suffix);
}
size_t attempts(const fs::path &directory) {
    size_t n = 0;
    for (const auto &path : filesUnder(directory / "commands"))
        if (path.filename() == "command.json" && text(jsonFile(path)["stage"]) == "attempt") ++n;
    return n;
}
void cleanupReceipts(const fs::path &directory) {
    for (const auto &path : filesUnder(directory / "commands")) if (path.filename() == "command.json") {
        auto receipt = jsonFile(path);
        check(receipt["cleanup_confirmed"].is_true(), "owned cgroup cleanup was not confirmed");
        check(receipt["memory_max_bytes"].is_null(), "check imposed an internal memory limit");
        if (receipt["timeout_s"].is_null()) check(text(receipt["timeout_scope"]) == "none", "unlimited stage has a timeout scope");
        else {
            check(text(receipt["timeout_scope"]) == "task", "stage has a private timeout");
            check(std::abs(numeric(receipt["timeout_s"]) -
                (numeric(receipt["task_deadline_monotonic"]) - numeric(receipt["started_monotonic"]))) < .01,
                "stage timeout differs from the remaining task budget");
        }
    }
}
void recoveryTiming(const fs::path &root, const fs::path &out) {
    for (const bool reboot : {false, true}) {
        Process process; process.root = root; process.out = out / (reboot ? "recovery-reboot" : "recovery-same-boot");
        fs::create_directories(process.out);
        Journal original(process, object(), false);
        auto saved = original.value;
        put(saved, "total_budget_s", num(240));
        if (reboot) put(saved, "boot_id", str("previous-boot"));
        save(process.out / "manifest.json", saved);
        const auto started = monotonic(), startedWall = wallTime();
        const auto previous = numeric(saved["active_s"]) + (reboot
            ? startedWall - numeric(saved["checkpoint_unix_s"])
            : started - numeric(saved["checkpoint_monotonic"]));
        std::this_thread::sleep_for(std::chrono::seconds(1));
        Journal resumed(process, object(), true, started, startedWall);
        const auto actual = previous + monotonic() - started;
        check(std::abs(resumed.elapsed() - actual) < .1,
              "resume charged startup twice: " + process.out.string());
        check(resumed.value["timing_incomplete"].is_true(), "unclean recovery lost its timing marker");
    }
}
void helperIdentities(const fs::path &root, const fs::path &build, const J &manifest) {
    std::set<fs::path> identities;
    for (const auto &input : items(manifest["inputs"])) identities.insert(text(input["path"]));
    check(identities.count(build / "consflow_root_readback"), "typed root readback is absent from resume identity");
    // Audit actual sibling-executable call sites rather than maintaining a
    // second helper-name list in the test.
    const std::regex sibling(R"re((?:canonical|read_symlink)\("/proc/self/exe"\)\.parent_path\(\)\s*/\s*"([^"]+)")re");
    size_t found = 0;
    for (const auto &file : filesUnder(root / "src/qualify")) if (file.extension() == ".cpp") {
        const auto source = readText(file);
        for (auto it = std::sregex_iterator(source.begin(), source.end(), sibling); it != std::sregex_iterator(); ++it) {
            ++found;
            const auto helper = build / (*it)[1].str();
            check(identities.count(helper), "untracked qualification helper: " + helper.string());
        }
    }
    check(found > 0, "sibling helper source audit found no call sites");
}
// Publish two actual qualification folds in a controlled availability order.
// Queue ties depend on output-dependent Job IDs, so a normal run does not
// always expose the root-before-local evidence transition from the review.
void firstDecisionControl(const fs::path &root, const fs::path &binary, const fs::path &out) {
    const auto original = out / "discharge";
    Process process; process.root = root; process.out = out / "first-decision";
    fs::create_directories(process.out);
    const auto database = process.out / "check.sqlite";
    { Database source(original / "check.sqlite"); source.exec("VACUUM INTO ?", {str(database.string())}); }
    Database db(database);
    Journal journal(process, object(), false);
    const auto index = jsonFile(original / "jobs/index.json");
    const auto inventory = jsonFile(original / "task/prepared/prepared.json");
    auto rootRow = db.rows("SELECT * FROM problems WHERE source_entry='discharge_unit.p_hold_needs_tick' AND instance='discharge_unit.u_dut'").front();
    if (rootRow["result_path"].is_null()) {
        fs::path rootJob;
        for (const auto &row : items(index["jobs"])) if (equal(row["job_id"], rootRow["job_id"])) rootJob = original / "jobs" / text(row["file"]);
        check(!rootJob.empty(), "first-decision control has no real root Job");
        const auto receipt = process.run("root-control", {(binary.parent_path() / "consflow_engine").string(),
            "run", "--job", rootJob.string(), "--out", (process.out / "attempts").string()});
        check(text(receipt["status"]) == "completed", "first-decision control root solver failed");
        bool found = false;
        for (const auto &path : filesUnder(process.out / "attempts")) if (path.filename() == "result.json") {
            const auto result = jsonFile(path);
            if (!equal(result["identity"]["job_id"], rootRow["job_id"])) continue;
            db.exec("UPDATE problems SET status='solved',result_path=?,attempt_id=?,command_ref=?,first_result_s=? WHERE job_id=?",
                {str(path.string()), result["identity"]["attempt_id"], str((fs::path(text(receipt["directory"])) / "command.json").string()),
                 num(journal.elapsed()), rootRow["job_id"]});
            found = true;
        }
        check(found, "root control produced no genuine Result");
    }
    const auto local = db.rows("SELECT * FROM problems WHERE source_entry='discharge_unit.p_hold_needs_tick' AND instance='discharge_unit.u_dut.u_snk'").front();
    check(truth(local["result_path"]), "local hold proof is unavailable to reporting control");
    db.exec("UPDATE problems SET status='pending',result_path=NULL,attempt_id=NULL,first_result_s=NULL WHERE job_id=?", {local["job_id"]});
    auto fold = [&](const std::string &name) {
        J paths = list();
        for (const auto &row : db.rows("SELECT result_path FROM problems WHERE result_path IS NOT NULL")) append(paths, row["result_path"]);
        const auto dir = process.out / name;
        save(dir / "inputs.json", paths);
        const auto receipt = process.run("qualification-control", {(binary.parent_path() / "consflow_qualify").string(),
            "--database", database.string(), "--inputs", (dir / "inputs.json").string(), "--out", (dir / "lift.json").string(),
            "--arm", "check", "--qualification-budget-s", "0", "--qualification-read-cap-s", "0", "--memory-gb", "0"});
        check(text(receipt["status"]) == "completed", "first-decision control qualification failed");
        put(journal.value, "qualification_ref", str((dir / "lift.json").string()));
        const auto ledger = jsonFile(dir / "lift.json");
        publishReport(process, journal, db, inventory, index, ledger, J(), "running");
        return ledger;
    };
    fold("root-available");
    const auto first = property(jsonFile(process.out / "check.json"), "p_hold_needs_tick")["first_decision"];
    check(text(first["status"]) == "verified" && text(first["instance"]) == "discharge_unit.u_dut",
          "first hold decision did not identify the actual root proof");
    db.exec("UPDATE problems SET status=?,result_path=?,attempt_id=?,first_result_s=? WHERE job_id=?",
        {local["status"], local["result_path"], local["attempt_id"], num(journal.elapsed()), local["job_id"]});
    const auto ledger = fold("local-available");
    const auto report = jsonFile(process.out / "check.json"), hold = property(report, "p_hold_needs_tick"), gnt = property(report, "p_gnt_needs_req");
    check(equal(hold["first_decision"], first) && text(hold["used_landing"]["instance"]) == "discharge_unit.u_dut.u_snk",
          "new local evidence rewrote the first root decision");
    check(equal(gnt["first_decision"]["instance"], gnt["used_landing"]["instance"]), "stable landing changed its first decision");
    bool eventFound = false;
    for (const auto &event : items(report["events"])) if (text(event["entry"]) == "discharge_unit.p_hold_needs_tick" && text(event["status"]) == "verified") {
        for (const auto &field : members(first)) check(equal(event[field.first], field.second), "first decision event differs: " + field.first);
        eventFound = true;
    }
    check(eventFound, "first decision event is missing");
    check(readText(process.out / "check.txt").find("s by discharge_unit.u_dut  tier=" + text(first["tier"]) +
          "  now by discharge_unit.u_dut.u_snk  tier=" + text(hold["tier"])) != std::string::npos,
          "text report still combines first time and current landing");
    journal.status("finished");
    Journal resumed(process, object(), true);
    publishReport(process, resumed, db, inventory, index, ledger, J(), "finished");
    check(equal(property(jsonFile(process.out / "check.json"), "p_hold_needs_tick")["first_decision"], first),
          "resume rewrote first decision evidence");
}
void inheritedMemoryControl(const fs::path &root, const fs::path &out) {
    const auto directory = out / "inherited-memory";
    const auto child = ::fork(); require(child >= 0, "cannot fork ulimit control");
    if (child == 0) {
        try {
            const rlimit limit{512 * 1024 * 1024, 512 * 1024 * 1024};
            require(::setrlimit(RLIMIT_AS, &limit) == 0, "cannot set test-owned ulimit");
            Process process; process.root = root; process.out = directory;
            const auto receipt = process.run("inherited-memory", {"/bin/cat", "/proc/self/limits"});
            require(text(receipt["status"]) == "completed", "ulimit control stage failed");
            const auto limits = spaces(readText(fs::path(text(receipt["directory"])) / "stdout.log"));
            require(limits.find("Max address space 536870912 536870912 bytes") != std::string::npos,
                    "shell address-space limit did not reach the stage");
            _exit(0);
        } catch (const std::exception &e) { std::cerr << e.what() << '\n'; _exit(1); }
    }
    int status = 0; ::waitpid(child, &status, 0);
    check(WIFEXITED(status) && WEXITSTATUS(status) == 0, "inherited memory control failed: " + directory.string());
    cleanupReceipts(directory);
}
// Preprocess one file of the current compilation unit with that file's own
// command-line defines, as the bridge does for one read_verilog command.
std::string preprocessed(const std::string &text, const std::vector<std::string> &defines) {
    verilog_languaget language; stream_message_handlert messages(std::cerr); optionst options;
    options.set_option("force-systemverilog", true);
    options.set_option("I", std::list<std::string>{});
    options.set_option("defines", std::list<std::string>(defines.begin(), defines.end()));
    language.set_language_options(options, messages);
    std::istringstream in(text); std::ostringstream out;
    require(!language.preprocess(in, "probe.sv", out, messages), "preprocessing failed");
    // Drop the `line markers and all whitespace: what remains is the text
    // the conditionals let through, with macros expanded.
    std::istringstream lines(out.str()); std::string row, squashed;
    while (std::getline(lines, row)) {
        if (row.rfind("`line", 0) == 0) continue;
        for (char c : row) if (!std::isspace(static_cast<unsigned char>(c))) squashed += c;
    }
    return squashed;
}
// Yosys keeps a file's `define/`undef for every later file and read_verilog
// command of the task; -D and the implicit FORMAL/SYNTHESIS/YOSYS belong to
// one command. The bridge must preprocess with the same rules. Text only:
// no module, no property.
void macroSemantics() {
    verilog_preprocessort::new_compilation_unit();
    check(preprocessed("`define FOO 2\n`ifdef BAR\nbar_one\n`endif\n", {"BAR=1"}).find("bar_one") != std::string::npos,
          "a -D define was invisible to its own command");
    auto later = preprocessed("`ifdef BAR\nbar_two\n`endif\n`ifdef FOO\nfoo `FOO\n`endif\n", {});
    check(later.find("bar_two") == std::string::npos, "a -D define leaked into a later read command");
    check(later.find("foo2") != std::string::npos, "a source-text define did not persist into a later read command");
    check(preprocessed("foo `FOO\n", {"FOO=9"}).find("foo2") != std::string::npos,
          "a later -D overrode a persisted source-text define");
    preprocessed("`undef FOO\n", {});
    const auto afterUndef = preprocessed("`ifdef FOO\nstill\n`else\ngone\n`endif\n", {});
    check(afterUndef.find("gone") != std::string::npos && afterUndef.find("still") == std::string::npos, "`undef did not persist");
    preprocessed("`ifndef FOO\n`define FOO 1\n`endif\n", {"FOO=5"});
    check(preprocessed("`ifdef FOO\nleaked\n`endif\n", {}).find("leaked") == std::string::npos,
          "a guarded default skipped under -D still persisted");
    preprocessed("`define FOO 3\n", {});
    check(preprocessed("`ifdef FOO\nkept\n`endif\n", {}).find("kept") != std::string::npos, "a plain define did not persist");
    verilog_preprocessort::new_compilation_unit();
    check(preprocessed("`ifdef FOO\nkept\n`endif\n", {}).find("kept") == std::string::npos, "new_compilation_unit kept a macro");
}
// The review's reproduction: a header that sets FIELD_SWAP when undefined is
// read first; the module then includes the other header, which would set the
// opposite value. Both texts are the generation-field corpus's own, with the
// include spelled in the quoted form Yosys accepts. The branch the bridge
// emits must be the one Yosys elaborates for the same read order.
void macroBridgeControl(const fs::path &root, const fs::path &binary, const fs::path &out) {
    const auto dir = out / "macro-bridge", staged = dir / "staged";
    fs::create_directories(staged / "config-b");
    const auto corpus = root / "test/corpora/generation-field";
    auto pack = readText(corpus / "include_field_case.sv");
    pack = pack.substr(0, pack.find("endmodule") + 9) + "\n";
    const std::string angle = "`include <packing.svh>";
    const auto at = pack.find(angle); check(at != std::string::npos, "corpus include form missing");
    pack.replace(at, angle.size(), "`include \"packing.svh\"");
    writeText(staged / "pack.sv", pack);
    writeText(staged / "macros.svh", readText(corpus / "include-config/a/packing.svh"));
    writeText(staged / "config-b/packing.svh", readText(corpus / "include-config/b/packing.svh"));
    writeText(staged / "handshake.sv", readText(root / "test/tools/handshake_valid_unit.sv"));
    auto unit = [&](const std::string &name, J include) {
        return object({{"path", str((staged / name).string())}, {"systemverilog", boolean(true)}, {"formal", boolean(true)},
                       {"include", include}, {"defines", list({str("FORMAL=1"), str("YOSYS=1")})}});
    };
    save(dir / "request.json", object({{"top", str("handshake_valid_unit")}, {"staged_root", str(staged.string())},
        {"units", list({unit("macros.svh", list()), unit("pack.sv", list({str((staged / "config-b").string())})), unit("handshake.sv", list())})}}));
    check(task::command({binary.string(), "__check-source", (dir / "request.json").string(), (dir / "prepared").string()},
                        dir / "bridge.log", 60, false, false, root) == 0, "source bridge rejected the macro corpus");
    auto branch = [](const std::string &text) {
        const std::string key = "generate if (";
        const auto found = text.find(key); require(found != std::string::npos, "generate branch missing");
        return text.substr(found + key.size(), 1);
    };
    std::string native;
    for (const auto &path : filesUnder(dir / "prepared")) if (path.filename().string().rfind("design-", 0) == 0) {
        const auto text = readText(path);
        if (text.find("include_field_pack") != std::string::npos) native = branch(text);
    }
    check(!native.empty(), "bridge did not emit the pack module");
    check(task::command({executable("yosys"), "-p", "read_verilog -formal -sv " + (staged / "macros.svh").string() +
                         "; read_verilog -formal -sv -ppdump -I" + (staged / "config-b").string() + " " + (staged / "pack.sv").string()},
                        dir / "yosys.log", 60, false, false, root) == 0, "yosys control failed");
    const auto yosys = branch(readText(dir / "yosys.log"));
    check(yosys == native, "bridge elaborated generate branch " + native + " where Yosys elaborates " + yosys);
    check(yosys == "1", "macro read order control lost its expected shape");
}
// The owner of a running stage is killed hard and nobody resumes. The stage
// must stop by itself, not run to its own time limit. The owner is a forked
// copy of this test, so the production Process code launches the stage.
void orphanControl(const fs::path &root, const fs::path &out, const fs::path &binary, bool nested) {
    const auto dir = out / (nested ? "orphan-nested" : "orphan"); fs::create_directories(dir);
    const pid_t owner = ::fork(); require(owner >= 0, "fork failed");
    if (owner == 0) {
        Process stage; stage.root = root; stage.out = dir;
        try {
            if (nested) stage.run("orphan-control", {binary.string(), "__check-command",
                (dir / "replay/child").string(), root.string(), "--", "/bin/sleep", "30"});
            else stage.run("orphan-control", {"/bin/sleep", "30"});
        } catch (...) {}
        _exit(0);
    }
    std::set<std::string> units; auto deadline = monotonic() + 20;
    auto state = [&](const std::string &unit) {
        return task::fields(task::query({"systemctl", "--user", "show", unit, "-p", "SubState", "-p", "LoadState"}, dir / "state.log"));
    };
    bool ready = false;
    while (monotonic() < deadline && !ready) {
        for (const auto &path : filesUnder(dir)) if (path.filename() == "command.json") {
            const auto receipt = jsonFile(path);
            if (truth(receipt["owner_birth"])) units.insert(text(receipt["unit"]));
        }
        ready = units.size() == (nested ? 2u : 1u);
        for (const auto &unit : units) ready = ready && state(unit)["SubState"] == "running";
        std::this_thread::sleep_for(std::chrono::milliseconds(50));
    }
    // Leave the owner as a zombie until the watchdog has stopped the unit.
    // /proc/<owner>/stat still exists, but the owner cannot manage any work.
    ::kill(owner, SIGKILL); int status = 0;
    bool stopped = false; deadline = monotonic() + 10;
    while (monotonic() < deadline && !stopped) {
        stopped = true;
        for (const auto &unit : units) {
            const auto s = state(unit);
            const bool gone = s.count("LoadState") && s.at("LoadState") == "not-found";
            const bool inactive = s.count("SubState") && (s.at("SubState") == "exited" || s.at("SubState") == "failed" || s.at("SubState") == "dead");
            stopped = stopped && (gone || inactive);
        }
        if (!stopped) std::this_thread::sleep_for(std::chrono::milliseconds(200));
    }
    ::waitpid(owner, &status, 0);
    check(ready, "orphan control units did not start");
    check(stopped, "orphaned stage kept running after its owner was killed; see " + (dir / "state.log").string());
    Process recover; recover.root = root; recover.out = dir; recover.reconcile();
    for (const auto &path : filesUnder(dir)) if (path.filename() == "command.json")
        check(jsonFile(path)["cleanup_confirmed"].is_true(), "orphaned stage receipt was not reconciled");
}
int faultNative(int argc, char **argv) {
    // Faults target real corpus Jobs, not invented hardware/proof answers.
    // Only non-verdicts are manufactured, to test infrastructure recovery.
    if (argc > 1 && fs::path(argv[0]).filename() == "consflow_jobs" && task::env("VEVAL_CHECK_FAULT_MODE") == "reuse-generation") {
        for (int i = 1; i + 1 < argc; ++i) if (std::string(argv[i]) == "--jobs") {
            const fs::path jobs = argv[++i];
            if (jobs.string().find("/reuse/variants/") != std::string::npos) {
                writeText(jobs.parent_path() / "generation-interrupt-ready", "test-owned pause before Job registration\n");
                for (;;) ::pause();
            }
        }
    }
    if (argc > 1 && fs::path(argv[0]).filename() == "consflow_engine" && std::string(argv[1]) == "run") {
        fs::path jobFile, output;
        for (int i = 2; i + 1 < argc; ++i) {
            if (std::string(argv[i]) == "--job") jobFile = argv[++i];
            else if (std::string(argv[i]) == "--out") output = argv[++i];
        }
        const auto job = jsonFile(jobFile);
        const auto instance = text(job["target"]["instance"]), label = text(job["target"]["label"]);
        const auto mode = task::env("VEVAL_CHECK_FAULT_MODE");
        if (mode == "timeout") {
            // Let exactly one real Job finish; only the second adapter stalls.
            const auto marker = output.parent_path() / "first-adapter-start";
            const int fd = ::open(marker.c_str(), O_CREAT | O_EXCL | O_WRONLY, 0600);
            if (fd >= 0) ::close(fd);
            else {
                require(errno == EEXIST, "cannot mark first adapter invocation");
                std::this_thread::sleep_for(std::chrono::seconds(60)); return 2;
            }
        }
        if (mode == "faults") {
            if (instance == "discharge_unit.u_dut.u_drv" && label == "p_gnt_holds") return 2;
            const bool unsupported = instance == "discharge_unit.u_dut.u_snk";
            const bool error = instance == "discharge_unit.u_dut.u_drv" && label == "p_gnt_needs_req";
            if (unsupported || error) {
                const auto attempt = "fault-" + std::to_string(::getpid());
                const auto directory = output / "attempts" / attempt;
                save(directory / "request.json", job);
                J product;
                for (const auto &input : items(job["inputs"])) if (text(input["role"]) == "product") product = input;
                put(product, "verified", boolean(false));
                save(directory / "result.json", object({{"schema", str("consflow-result/2")},
                    {"identity", object({{"job_id", job["job_id"]}, {"attempt_id", str(attempt)}})},
                    {"target", job["target"]}, {"product", product}, {"premises", list()},
                    {"outcome", str(unsupported ? "unsupported" : "error")}, {"verdict", J()},
                    {"reason", object({{"code", str("test-infrastructure-fault")}, {"text", str("injected non-verdict")}})}}));
                return error ? 2 : 0;
            }
        }
    }
    const auto variable = fs::path(argv[0]).filename() == "consflow_jobs" ? "VEVAL_CHECK_REAL_JOBS" : "VEVAL_CHECK_REAL_ENGINE";
    ::execv(task::env(variable).c_str(), argv);
    throw std::runtime_error("cannot launch real native dependency");
}
}
int main(int argc, char **argv) {
    try {
        if (fs::path(argv[0]).filename() == "consflow_jobs" || fs::path(argv[0]).filename() == "consflow_engine") return faultNative(argc, argv);
        if (argc > 1 && std::string(argv[1]) == "__check-exec") return veval::check::executeOwned(argc, argv);
        require(argc == 4 || (argc == 6 && std::string(argv[4]) == "--reuse-only"),
                "expected root, veval binary, output prefix [--reuse-only saved-baseline-directory]");
        const auto root = fs::canonical(argv[1]), binary = fs::canonical(argv[2]);
        const auto out = fs::path(std::string(argv[3]) + "-" + std::to_string(::getpid()));
        fs::create_directories(out);
        {
            // The review's recover_flag payload, including the exact spelling
            // of an AST tag used as an identifier. Neither is a statement.
            irept module(ID_verilog_module);
            for (const auto &name : {"recover_flag", "discover", "assert_n", "restricted", "verilog_assert_property"}) {
                module.set(ID_base_name, name);
                check(!containsFormalStatement(module), "identifier metadata was treated as a formal statement");
            }
            for (const auto &id : {ID_verilog_assert_property, ID_verilog_assume_property,
                 ID_verilog_immediate_assert, ID_verilog_immediate_assume, ID_verilog_cover_property,
                 ID_verilog_cover_sequence, ID_verilog_immediate_cover, ID_verilog_restrict_property,
                 ID_verilog_expect_property, ID_verilog_smv_assert, ID_verilog_smv_assume}) {
                module.get_sub().clear(); module.get_sub().push_back(irept(id));
                check(containsFormalStatement(module), "actual formal statement was missed");
            }
        }
        macroSemantics();
        auto path = (fs::path(std::getenv("HOME")) / ".local/oss-cad-suite/bin").string() + ":" + std::getenv("PATH");
        ::setenv("PATH", path.c_str(), 1);
        ::setenv("CONSFLOW_SVA_MONITOR", (binary.parent_path() / "consflow_sva_monitor").c_str(), 1);
        ::setenv("PYTHONDONTWRITEBYTECODE", "1", 1);
        if (argc == 6) {
            for (const auto &name : {"discharge", "sby", "handshake", "relabel", "bmc"}) {
                fs::create_directories(out / name);
                fs::copy_file(fs::path(argv[5]) / name / "check.json", out / name / "check.json");
            }
            std::cout << reuseChecks(root, binary, out) << " reuse checks passed; evidence " << out << '\n';
            return 0;
        }
        try { for (const auto &name : {"sby", "yosys", "yosys-smtbmc", "z3", "systemctl", "systemd-run"}) executable(name); }
        catch (const std::exception &e) { std::cout << "SKIP: " << e.what() << '\n'; return 77; }
        if (task::command({"systemctl", "--user", "show-environment"}, out / "systemd.log", 5) != 0) {
            std::cout << "SKIP: a user systemd manager is required for owned-stage cleanup\n"; return 77;
        }
        macroBridgeControl(root, binary, out);
        {
            Process supervision; supervision.root = root; supervision.out = out / "supervision";
            fs::create_directories(supervision.out);
            auto receipt = supervision.run("unlimited-control", {"/bin/sleep", "0.25"});
            check(text(receipt["status"]) == "completed" && receipt["timeout_s"].is_null() && receipt["memory_max_bytes"].is_null(),
                  "unlimited stage acquired a tool budget");
            const auto properties = task::fields(readText(fs::path(text(receipt["directory"])) / "resources.txt"));
            check(properties.at("RuntimeMaxUSec") == "infinity" && properties.at("MemoryMax") == "infinity" &&
                  properties.at("MemorySwapMax") == "infinity", "systemd stage has a private resource limit");
            const auto group = text(receipt["control_group"]);
            check(!group.empty(), "stage cgroup identity was not retained for resource auditing");
            const auto parent = trim(readText("/proc/self/cgroup"));
            const auto slice = fs::path(parent.substr(parent.find_last_of(':') + 1)).parent_path().string();
            check(group.rfind(slice + "/", 0) == 0, "stage escaped its caller's externally controlled slice");
            Journal first(supervision, object(), false);
            auto saved = first.value;
            put(saved, "boot_id", str("previous-boot")); put(saved, "total_budget_s", num(240));
            put(saved, "checkpoint_unix_s", num(numeric(saved["checkpoint_unix_s"]) - 3));
            save(supervision.out / "manifest.json", saved);
            Journal rebooted(supervision, object(), true);
            check(rebooted.elapsed() >= 3 && rebooted.elapsed() < 30 && rebooted.value["timing_incomplete"].is_true(),
                  "reboot recovery discarded the remaining budget instead of using the wall interval");
        }
        recoveryTiming(root, out);
        orphanControl(root, out, binary, false);
        orphanControl(root, out, binary, true);
        inheritedMemoryControl(root, out);
        auto command = [&](const fs::path &source, const fs::path &destination, const std::string &selected = "") {
            std::vector<std::string> args{binary.string(), "check", source.string()};
            if (!selected.empty()) args.push_back(selected);
            args.insert(args.end(), {"--out", destination.string(), "--placement", "split", "--reuse", "off"}); return args;
        };
        auto run = [&](const std::vector<std::string> &args, const std::string &name, int expected = 0) {
            const auto log = out / (name + ".log");
            auto status = task::command(args, log, 360, false, false, root);
            check(status == expected, name + " exited " + std::to_string(status) + "; see " + log.string());
        };
        std::map<std::string, J> reports;
        for (const auto &name : {"discharge", "sby", "handshake", "relabel"}) {
            const auto destination = out / name;
            run(command(root / "test/check" / (std::string(name) + ".sby"), destination,
                        std::string(name) == "discharge" ? "prove" : ""), name);
            auto report = jsonFile(destination / "check.json"); reports[name] = report;
            check(text(report["status"]) == "finished", std::string(name) + " did not finish");
            check(report["replay"]["complete"].is_true(), std::string(name) + " replay incomplete");
            check(items(report["replay"]["executed_jobs"]).empty(), "replay launched duplicate backend work");
            check(!fs::exists(destination / "transport/log/verdicts.json"), "default transport unexpectedly pre-proved");
            cleanupReceipts(destination);
        }
        auto gnt = property(reports["discharge"], "p_gnt_needs_req");
        helperIdentities(root, binary.parent_path(), jsonFile(out / "discharge/manifest.json"));
        firstDecisionControl(root, binary, out);
        check(text(gnt["status"]) == "verified" && text(gnt["tier"]) == "conditional-granted", "discharge owner known answer");
        auto done = property(reports["discharge"], "p_done_needs_gnt"); bool rejected = false;
        for (const auto &l : items(done["landings"])) if (text(l["instance"]).find("u_rcv") != std::string::npos)
            rejected = text(l["verdict"]) == "proved" && !l["d2"]["eligible"].is_true() && text(l["d2"]["tier"]) == "conditional-refuted";
        check(rejected, "ineligible local proved must not be used");
        check(text(done["status"]) == "verified" && text(done["used_landing"]["instance"]) == "discharge_unit.u_dut", "independent root proof must carry the source answer");
        check(text(property(reports["discharge"], "p_gnt_holds")["status"]) == "refuted", "root-confirmed refutation missing");
        for (const auto &p : items(reports["discharge"]["properties"])) {
            const auto first = p["first_decision"];
            const auto status = text(first["status"]);
            if (status.empty()) continue;
            check(equal(first["active_s"], p["decided_s"]), "first decision time differs from its compatibility field");
            const auto ledger = jsonFile(text(first["qualification_ref"]));
            bool attributed = false;
            for (const auto &source : items(ledger["properties"])) if (equal(source["entry"], p["entry"]))
                for (const auto &arm : items(source["arms"])) for (const auto &landing : items(arm["source"]["landings"]))
                    if (equal(landing["attempt"], first["attempt"]) && equal(landing["instance"], first["instance"]))
                        attributed = status == "verified" ? landing["d2"]["eligible"].is_true() : landing["root_context"]["confirmed"].is_true();
            check(attributed, "first decision does not point at qualifying evidence in its own ledger");
        }
        check(numeric(reports["discharge"]["counts"]["assume-only"]) == 2, "authored assumptions absent from report");
        auto handshake = property(reports["handshake"], "p_holds_while_stalled"); bool excluded = false;
        for (const auto &chain : items(reports["handshake"]["replay"]["chains"]))
            if (text(chain["entry"]).find("p_holds_while_stalled") != std::string::npos)
                excluded = excluded || text(chain["stop_reason"]) == "excluded-at";
        check(text(handshake["status"]) == "verified" && excluded, "handshake context exclusion missing");
        check(text(property(reports["sby"], "p_stream_sets")["status"]) == "refuted", "SBY stream source must be refuted");
        auto relabel = property(reports["relabel"], "p_gnt_holds");
        // Without transport pre-proof, the current qualifier cannot find an
        // assert owner under this assumption's different source name. Preserve
        // its conservative answer, and disclose that existing limitation.
        bool relabelProved = false;
        for (const auto &l : items(relabel["landings"]))
            relabelProved = relabelProved || (text(l["verdict"]) == "proved" && text(l["d2"]["tier"]) == "conditional-undecided");
        check(text(relabel["status"]) == "unknown" && relabelProved, "relabel no-preproof qualification changed");
        bool disclosed = false;
        for (const auto &a : items(relabel["attempts"])) for (const auto &p : items(a["premises"]))
            disclosed = disclosed || numeric(p["lowering_discharge"]["granted_over_driven"]) == 1;
        check(disclosed, "authored override not disclosed");
        {
            Database db(out / "discharge/check.sqlite");
            auto order = db.rows("SELECT p.instance,i.depth,p.first_result_s FROM problems p JOIN instances i ON i.instance=p.instance WHERE p.first_result_s IS NOT NULL ORDER BY first_result_s");
            int last = 100000;
            for (const auto &row : order) { check(numeric(row["depth"]) <= last, "queue is not deepest first"); last = numeric(row["depth"]); }
            check(numeric(gnt["decided_s"]) < numeric(order.back()["first_result_s"]), "early source result was withheld until queue completion");
            const auto skipped = db.rows("SELECT status,result_path,command_ref FROM problems WHERE source_entry='discharge_unit.p_gnt_needs_req' AND instance='discharge_unit.u_dut'").front();
            check(text(skipped["status"]) == "skipped-decided" && skipped["result_path"].is_null() && skipped["command_ref"].is_null(),
                  "a qualified child proof still triggered its monolithic root Job");
        }
        auto resume = command(root / "test/check/discharge.sby", out / "discharge", "prove"); resume.push_back("--resume");
        const auto count = attempts(out / "discharge");
        run(resume, "resume");
        check(attempts(out / "discharge") == count, "resume executed a duplicate backend");
        auto resumed = jsonFile(out / "discharge/check.json");
        check(numeric(resumed["problems"]["reused"]) + numeric(resumed["problems"]["skipped_decided"]) == numeric(resumed["problems"]["total"]), "resume did not preserve completed and skipped Jobs");
        check(equal(resumed["counts"], reports["discharge"]["counts"]), "resume changed source answers");
        for (const auto &source : items(reports["discharge"]["properties"]))
            for (const auto &current : items(resumed["properties"])) if (equal(source["entry"], current["entry"]))
                check(equal(source["first_decision"], current["first_decision"]), "CLI resume changed first decision evidence");
        run(command(root / "test/check/discharge.sby", out / "bmc", "bmc"), "bmc");
        auto bounded = jsonFile(out / "bmc/check.json"); bool sawBounded = false;
        for (const auto &p : items(bounded["properties"])) {
            check(text(p["status"]) != "verified", "BMC upgraded to source verified");
            for (const auto &a : items(p["attempts"])) {
                check(text(a["verdict"]) != "proved", "BMC upgraded to proved");
                if (text(a["verdict"]) == "bounded-clean") {
                    sawBounded = true; check(numeric(a["bound"]["value"]) == 5, "BMC depth was lost");
                }
            }
        }
        check(sawBounded, "BMC never produced a bounded-clean receipt");
        auto original = readText(root / "test/check/handshake.sby");
        const auto relative = original.find("../tools/");
        check(relative != original.npos, "test fixture mapping missing");
        original.replace(relative, 9, (root / "test/tools").string() + "/");
        auto changed = out / "mutable.sby"; writeText(changed, original);
        auto unlimitedTask = original;
        unlimitedTask.erase(unlimitedTask.find("timeout 240\n"), 12);
        writeText(out / "unlimited.sby", unlimitedTask);
        run(command(out / "unlimited.sby", out / "unlimited"), "unlimited");
        check(equal(jsonFile(out / "unlimited/check.json")["counts"], reports["handshake"]["counts"]),
              "removing budgets changed the handshake source answers");
        cleanupReceipts(out / "unlimited");
        const auto unboundedIndex = jsonFile(out / "unlimited/jobs/index.json");
        for (const auto &row : items(unboundedIndex["jobs"])) {
            const auto job = jsonFile(out / "unlimited/jobs" / text(row["file"]));
            check(job["engine"]["timeout_s"].is_null() && job["engine"]["memory_gb"].is_null(), "Job generator filled in a private budget");
        }
        for (const auto &file : filesUnder(out / "unlimited")) {
            if (file.filename() == "command.json") {
                const auto receipt = jsonFile(file);
                if (text(receipt["schema"]) == "veval-check-command/1")
                    check(receipt["timeout_s"].is_null() && receipt["memory_max_bytes"].is_null() && receipt["cleanup_confirmed"].is_true(),
                          "unlimited stage or replay helper is limited or unreaped");
            }
            if (file.filename() == "lift.json.qualification.json") {
                const auto audit = jsonFile(file);
                check(audit["requested_total_s"].is_null() && audit["read_cap_s"].is_null() && audit["remaining_s"].is_null(),
                      "qualification retained hidden deadlines");
                for (const auto &stage : items(audit["stages"])) for (const auto &read : items(stage["reads"]))
                    check(read["phase_cap_s"].is_null() && read["memory_gb"].is_null(), "source frontend retained a private resource budget");
            }
        }
        { Database db(out / "unlimited/check.sqlite");
          check(db.rows("SELECT job_id FROM problems WHERE budget_s IS NOT NULL OR memory_gb IS NOT NULL").empty(), "database filled in a private budget"); }
        auto inprocess = command(out / "unlimited.sby", out / "unlimited-inprocess"); inprocess.push_back("--inprocess-prove");
        run(inprocess, "unlimited-inprocess");
        check(fs::exists(out / "unlimited-inprocess/transport/log/verdicts.json"), "legacy pre-proof comparison did not run");
        for (const auto &option : {"--attempt-timeout", "--attempt-memory"}) {
            auto removed = command(out / "unlimited.sby", out / "removed-option");
            removed.insert(removed.end(), {option, "1"}); run(removed, std::string("removed") + option, 2);
        }
        run(command(changed, out / "mutable"), "mutable");
        writeText(changed, original + "\n# changed input snapshot\n");
        auto badResume = command(changed, out / "mutable"); badResume.push_back("--resume");
        run(badResume, "changed-input", 2);
        check(readText(out / "changed-input.log").find("changed; choose a new --out") != std::string::npos, "changed input refusal unclear");
        writeText(changed, original);
        badResume.push_back("--inprocess-prove"); run(badResume, "changed-configuration", 2);
        {
            Database altered(out / "mutable/check.sqlite");
            altered.exec("UPDATE instances SET module='changed-by-integrity-control' WHERE instance='handshake_valid_unit.u_dut'");
        }
        auto databaseResume = command(changed, out / "mutable"); databaseResume.push_back("--resume");
        run(databaseResume, "changed-database", 2);
        check(readText(out / "changed-database.log").find("database lowering snapshot changed") != std::string::npos, "changed lowering database was reused");
        auto unsupported = original;
        unsupported.insert(unsupported.find("prep -top"), "flatten\n");
        writeText(out / "unsupported.sby", unsupported);
        run(command(out / "unsupported.sby", out / "unsupported"), "unsupported", 2);
        check(attempts(out / "unsupported") == 0, "unsupported script started a solver");
        check(text(jsonFile(out / "unsupported/check.json")["reason"]).find("unsupported SBY script command") != std::string::npos, "unsupported transform not diagnosed");
        auto pdr = original;
        pdr.replace(pdr.find("smtbmc z3"), 9, "abc pdr");
        writeText(out / "pdr.sby", pdr);
        run(command(out / "pdr.sby", out / "pdr"), "pdr");
        const auto pdrReport = jsonFile(out / "pdr/check.json");
        for (const auto &p : items(pdrReport["properties"])) {
            check(text(p["status"]) == "verified" || text(p["status"]) == "assume-only", "PDR handshake source answer differs");
            for (const auto &a : items(p["attempts"])) check(text(a["engine"]["method"]) == "abc pdr", "requested PDR engine was replaced");
        }
        auto defaultArgs = command(changed, out / "default-placement");
        auto alias = original;
        const std::string originalRead = "read_verilog -formal -sv handshake_valid_unit.sv";
        const auto readCommand = alias.find(originalRead);
        check(readCommand != alias.npos, "source read mapping missing");
        alias.replace(readCommand, originalRead.size(), "read_verilog -formal -sv -DVEVAL_CHECK_INPUT=1 -I. boundary.sv");
        const auto mapping = alias.find("\nhandshake_valid_unit.sv ");
        check(mapping != alias.npos, "source staging mapping missing");
        alias.replace(mapping + 1, 23, "boundary.sv");
        writeText(out / "alias.sby", alias);
        defaultArgs[2] = (out / "alias.sby").string();
        const auto placementFlag = std::find(defaultArgs.begin(), defaultArgs.end(), "--placement");
        defaultArgs.erase(placementFlag, placementFlag + 2);
        run(defaultArgs, "default-placement");
        check(text(property(jsonFile(out / "default-placement/check.json"), "p_holds_while_stalled")["status"]) == "verified", "default single-path check failed");
        const auto request = jsonFile(out / "default-placement/task/source-request.json");
        check(canonical(request).find("VEVAL_CHECK_INPUT=1") != std::string::npos &&
              canonical(request).find("boundary.sv") != std::string::npos, "SBY alias or define was lost");
        // Charge the remaining budget in the test-owned clock. A capped
        // resume must retain the earlier answers without claiming validation.
        const auto savedReport = jsonFile(out / "default-placement/check.json");
        auto exhausted = jsonFile(out / "default-placement/manifest.json");
        put(exhausted, "active_s", num(1000));
        save(out / "default-placement/manifest.json", exhausted);
        const auto savedAttempts = attempts(out / "default-placement");
        defaultArgs.push_back("--resume"); run(defaultArgs, "resume-exhausted", 2);
        const auto retainedReport = jsonFile(out / "default-placement/check.json");
        check(text(retainedReport["status"]) == "capped" && retainedReport["previous_snapshot"].is_true(),
              "exhausted resume must identify the retained snapshot");
        check(equal(retainedReport["properties"], savedReport["properties"]) &&
              attempts(out / "default-placement") == savedAttempts, "exhausted resume discarded evidence or started a backend");
        auto capped = command(changed, out / "capped"); capped.insert(capped.end(), {"--wall-cap", "0.001"});
        run(capped, "capped", 2);
        check(text(jsonFile(out / "capped/check.json")["status"]) == "capped", "wall cap was not disclosed");
        check(attempts(out / "capped") == 0, "exhausted total budget started a backend");
        auto taskCapped = original;
        taskCapped.replace(taskCapped.find("timeout 240"), 11, "timeout 0.001");
        writeText(out / "task-capped.sby", taskCapped);
        run(command(out / "task-capped.sby", out / "task-capped"), "task-capped", 2);
        check(text(jsonFile(out / "task-capped/check.json")["status"]) == "capped", "SBY task timeout was not enforced");
        check(!fs::exists(out / "task-capped/task/sby"), "expired SBY budget still staged the design");

        // A C++ helper shim injects operational failures into the actual
        // sourced Job queue. Other Jobs still use the real adapter and solvers.
        const auto oldEngine = task::env("CONSFLOW_ENGINE");
        const auto faultTools = out / "fault-tools";
        fs::create_directories(faultTools);
        fs::create_symlink(fs::canonical("/proc/self/exe"), faultTools / "consflow_engine");
        ::setenv("VEVAL_CHECK_REAL_ENGINE", (binary.parent_path() / "consflow_engine").c_str(), 1);
        ::setenv("CONSFLOW_ENGINE", (faultTools / "consflow_engine").c_str(), 1);
        for (const auto &mode : {"faults", "timeout"}) {
            ::setenv("VEVAL_CHECK_FAULT_MODE", mode, 1);
            const auto destination = out / mode;
            auto args = command(root / "test/check/discharge.sby", destination, "prove");
            const bool failures = std::string(mode) == "faults";
            if (!failures) {
                auto timedTask = readText(root / "test/check/discharge.sby");
                timedTask.replace(timedTask.find("timeout 240"), 11, "timeout 30");
                timedTask.replace(timedTask.find("../tools/"), 9, (root / "test/tools").string() + "/");
                writeText(out / "timeout.sby", timedTask); args[2] = (out / "timeout.sby").string();
            }
            run(args, mode, 2);
            const auto report = jsonFile(destination / "check.json");
            check(text(report["status"]) == (failures ? "finished-with-errors" : "capped"), "failure/deadline scope changed");
            if (failures) {
                check(!report["capped"].is_true() && attempts(destination) > 3, "per-Job error stopped independent work");
                check(numeric(report["problems"]["unsupported"]) == 1 && numeric(report["problems"]["adapter_failed"]) == 2,
                      "non-verdict outcomes were not preserved distinctly");
            } else {
                check(report["capped"].is_true() && attempts(destination) == 2, "total deadline did not stop the second Job");
                Database db(destination / "check.sqlite");
                check(numeric(db.rows("SELECT count(*) AS n FROM problems WHERE result_path IS NOT NULL").front()["n"]) == 1,
                      "task deadline lost the first genuine Result");
                check(numeric(db.rows("SELECT count(*) AS n FROM problems WHERE status='pending' AND command_ref IS NOT NULL AND result_path IS NULL").front()["n"]) == 1,
                      "interrupted Job became a terminal per-attempt timeout");
            }
            const auto before = attempts(destination); args.push_back("--resume");
            run(args, std::string(mode) + "-resume", 2);
            check(attempts(destination) == before, "resume duplicated terminal work or ignored the spent task budget");
            if (!failures) {
                const auto resumed = jsonFile(destination / "check.json");
                check(resumed["previous_snapshot"].is_true() && text(resumed["status"]) == "capped" &&
                      equal(resumed["properties"], report["properties"]), "exhausted resume erased the previous source snapshot");
            }
            cleanupReceipts(destination);
        }
        ::unsetenv("VEVAL_CHECK_FAULT_MODE"); ::unsetenv("VEVAL_CHECK_REAL_ENGINE");
        if (oldEngine.empty()) ::unsetenv("CONSFLOW_ENGINE"); else ::setenv("CONSFLOW_ENGINE", oldEngine.c_str(), 1);

        // Interrupt during a later backend attempt, after an earlier Result is
        // already durable. Resume must retain that completed attempt's identity.
        for (const int interruptSignal : {SIGTERM, SIGKILL}) {
        const std::string name = interruptSignal == SIGTERM ? "interrupted" : "killed";
        const auto interrupted = out / name;
        auto args = command(root / "test/check/discharge.sby", interrupted, "prove");
        pid_t child = ::fork(); require(child >= 0, "fork failed");
        if (child == 0) {
            int fd = ::open((out / (name + ".log")).c_str(), O_CREAT | O_WRONLY, 0600);
            ::dup2(fd, STDOUT_FILENO); ::dup2(fd, STDERR_FILENO); ::close(fd);
            std::vector<char *> pointers; for (auto &a : args) pointers.push_back(a.data()); pointers.push_back(nullptr);
            ::execv(binary.c_str(), pointers.data()); _exit(127);
        }
        // This test interrupts a later attempt, not generation. Under a busy
        // experiment workload, preparation alone can consume the old 60 s
        // observation window. Allow the sourced task's 240 s budget to reach
        // the checkpoint; the required durable Result and running attempt,
        // signal checks, and resumed-result identity checks remain unchanged.
        bool hit = false; const auto deadline = monotonic() + 240;
        while (monotonic() < deadline) {
            if (fs::exists(interrupted / "check.json")) {
                auto report = jsonFile(interrupted / "check.json"); bool received = false;
                for (const auto &p : items(report["properties"])) received = received || p["first_result_s"].is_number();
                if (received) for (const auto &file : filesUnder(interrupted / "commands")) {
                    if (file.filename() != "command.json") continue;
                    auto receipt = jsonFile(file);
                    if (text(receipt["stage"]) == "attempt" && !receipt["cleanup_confirmed"].is_true()) { hit = true; break; }
                }
            }
            if (hit) break;
            int status = 0;
            if (::waitpid(child, &status, WNOHANG) == child) throw std::runtime_error("driver finished before interruption checkpoint");
            std::this_thread::sleep_for(std::chrono::milliseconds(10));
        }
        ::kill(child, interruptSignal); int status = 0; ::waitpid(child, &status, 0);
        check(hit, "interruption checkpoint was not reached");
        if (interruptSignal == SIGTERM) {
            check(WIFEXITED(status) && WEXITSTATUS(status) == 130, "interrupted driver did not report cancellation");
            check(text(jsonFile(interrupted / "check.json")["status"]) == "interrupted", "cancelled report missing");
            cleanupReceipts(interrupted);
        } else check(WIFSIGNALED(status) && WTERMSIG(status) == SIGKILL, "hard-kill control missed the driver");
        std::set<std::string> retained;
        { Database db(interrupted / "check.sqlite"); for (const auto &r : db.rows("SELECT attempt_id FROM problems WHERE first_result_s IS NOT NULL")) retained.insert(text(r["attempt_id"])); }
        check(!retained.empty(), "interrupt test had no completed evidence");
        args.push_back("--resume"); run(args, name + "-resume");
        { Database db(interrupted / "check.sqlite");
          for (const auto &id : retained) check(!db.rows("SELECT job_id FROM problems WHERE attempt_id=?", {str(id)}).empty(), "resume replaced a completed attempt"); }
        check(equal(jsonFile(interrupted / "check.json")["counts"], reports["discharge"]["counts"]), "interrupted run changed final answers");
        if (interruptSignal == SIGKILL) check(jsonFile(interrupted / "check.json")["timing_incomplete"].is_true(), "uncertain interruption clock was hidden");
        cleanupReceipts(interrupted);
        }
        checks += reuseChecks(root, binary, out);
        std::cout << checks << " checks passed; evidence " << out << '\n';
        return 0;
    } catch (const std::exception &e) { std::cerr << "veval_check: " << e.what() << '\n'; return 1; }
}
