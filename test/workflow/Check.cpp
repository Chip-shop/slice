// Local checking, resume and source/local separation on attributed unit corpora.
#include "../../src/util/task/TaskInputAndExecution.h"
#include "../../src/util/task/RunProgressLog.h"
#include "../../src/util/process/RunExternalCommand.h"
#include <iostream>
#include <unistd.h>
using namespace veval::workflow;
namespace task = veval::util::command_runner;
namespace {
unsigned checks = 0;
void check(bool yes, const std::string &why) { require(yes, why); ++checks; }
J property(const J &report, const std::string &label) {
    for (const auto &row : items(report["properties"])) {
        const auto entry = text(row["entry"]);
        if (entry.substr(entry.rfind('.') + 1) == label) return row;
    }
    throw std::runtime_error("missing property: " + label);
}
void localOnly(const J &report) {
    check(text(report["schema"]) == "veval-check-report/2" && text(report["result_scope"]) == "module", "wrong report scope");
    check(report["qualification_ref"].is_null() && report["replay"].is_null() && report["reuse"].is_null(), "retired lifting output");
    for (const auto &row : items(report["properties"])) {
        check(text(row["status"]) != "verified" && text(row["status"]) != "refuted", "a local verdict became a source claim");
        check(row["first_decision"].is_null() && row["tier"].is_null(), "retired source decision");
        for (const auto &attempt : items(row["attempts"]))
            check(text(attempt["scope"]) == "module" && attempt["root_context"].is_null(), "attempt gained a source claim");
    }
}
size_t attempts(const fs::path &out) {
    size_t n = 0;
    for (const auto &file : filesUnder(out / "commands")) if (file.filename() == "command.json") {
        const auto receipt = jsonFile(file);
        const auto stage = text(receipt["stage"]);
        check(stage.find("qualification") == std::string::npos && stage.find("replay") == std::string::npos &&
              stage.find("reuse") == std::string::npos, "retired stage launched");
        if (stage == "attempt") ++n;
        check(receipt["cleanup_confirmed"].is_true(), "process cleanup not confirmed");
    }
    return n;
}
bool verdict(const J &row, const std::string &wanted) {
    for (const auto &a : items(row["attempts"]))
        if (text(a["outcome"]) == "completed" && text(a["verdict"]) == wanted) return true;
    return false;
}
}
int main(int argc, char **argv) {
    try {
        require(argc == 4, "expected repository, veval binary and output prefix");
        const auto root = fs::canonical(argv[1]), binary = fs::canonical(argv[2]);
        const auto out = fs::path(std::string(argv[3]) + "-" + std::to_string(::getpid()));
        fs::create_directories(out);
#ifdef __APPLE__
        std::cout << "SKIP: Linux integration suite; macOS has separate runtime checks\n";
        return 77;
#endif
        const auto path = (fs::path(std::getenv("HOME")) / ".local/oss-cad-suite/bin").string() + ":" + std::getenv("PATH");
        ::setenv("PATH", path.c_str(), 1);
        try { for (const auto &name : {"sby", "yosys", "yosys-smtbmc", "z3"}) executable(name); }
        catch (const std::exception &e) { std::cout << "SKIP: " << e.what() << '\n'; return 77; }
        auto run = [&](const fs::path &sby, const std::string &name, std::vector<std::string> extra = {}, int expected = 0) {
            std::vector<std::string> cmd{binary.string(), "check", sby.string(), "--out", (out / name).string()};
            cmd.insert(cmd.end(), extra.begin(), extra.end());
            const auto status = task::command(cmd, out / (name + ".log"), 600, false, false, root);
            check(status == expected, name + " exited " + std::to_string(status));
            return expected == 0 ? jsonFile(out / name / "check.json") : J();
        };
        const auto handshake = root / "test/workflow/handshake.sby";
        const std::vector<std::string> localArgs{"--placement", "split", "--strategy", "deepest"};
        auto local = run(handshake, "local", localArgs);
        localOnly(local);
        check(verdict(property(local, "p_holds_while_stalled"), "refuted"), "known leaf counterexample missing");
        check(!fs::exists(out / "local/qualification") && !fs::exists(out / "local/replay"), "legacy output created");
        const auto firstAttempts = attempts(out / "local");
        check(firstAttempts > 0, "no actual checks");
        auto resumeArgs = localArgs; resumeArgs.push_back("--resume");
        const auto resumed = run(handshake, "local", resumeArgs);
        localOnly(resumed);
        check(attempts(out / "local") == firstAttempts && equal(local["check_counts"], resumed["check_counts"]), "resume reran or changed a check");
        auto top = run(handshake, "top", {"--placement", "split", "--strategy", "top"});
        localOnly(top);
        check(verdict(property(top, "p_holds_while_stalled"), "proved"), "known parent proof missing");
        // Both module verdicts are kept; no source promotion or conflict fold.
        check(text(property(local, "p_holds_while_stalled")["status"]) == "checked" &&
              text(property(top, "p_holds_while_stalled")["status"]) == "checked", "progress state became a logical claim");
        const auto sby = root / "test/workflow/sby.sby";
        auto selected = run(sby, "selected", {"--strategy", "top", "--property", "p_clear_zeroes"});
        localOnly(selected);
        check(verdict(property(selected, "p_clear_zeroes"), "proved"), "selected proof missing");
        check(text(property(selected, "reset_contract_power_on")["status"]) == "assume-only", "reset contract lost");
        check(text(property(selected, "p_stream_sets")["status"]) == "not-selected", "selection widened");
        run(sby, "removed-reuse", {"--reuse", "on"}, 2);
        check(readText(out / "removed-reuse.log").find("proof reuse/lifting has been removed") != std::string::npos, "removed option accepted");
        run(sby, "missing-property", {"--property", "missing"}, 2);
        check(!fs::exists(out / "missing-property/jobs"), "unknown property ran a check");
        run(sby, "capped", {"--wall-cap", "0.05"}, 2);
        check(text(jsonFile(out / "capped/check.json")["status"]) == "capped", "deadline not reported");
        std::cout << checks << " local check assertions passed\n";
        return 0;
    } catch (const std::exception &e) { std::cerr << e.what() << '\n'; return 1; }
}
