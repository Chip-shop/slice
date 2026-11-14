// Local checking, resume and source/local separation on attributed unit corpora.
#include "../../src/util/task/TaskInputAndExecution.h"
#include "../../src/util/task/RunProgressLog.h"
#include "../../src/util/process/RunExternalCommand.h"
#include <iostream>
#include <map>
#include <tuple>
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

        // Wrap the same attributed handshake twice, so the parent proof is
        // below Top and there is another ancestor where auto must stop.
        auto nested = readText(root / "test/tools/handshake_valid_unit.sv");
        const auto dut = nested.find("handshake_ff u_dut(");
        check(dut != std::string::npos, "handshake fixture changed");
        nested.replace(dut, std::string("handshake_ff").size(), "outer_context");
        for (const auto &[module, child, instance] : std::vector<std::tuple<std::string, std::string, std::string>>{
                {"outer_context", "middle_context", "u_mid"}, {"middle_context", "handshake_ff", "u_parent"}})
            nested += "\nmodule " + module + "(input clk,rst_n,invalid,outready,c, output outvalid,inready);\n" +
                child + " " + instance + "(clk,rst_n,invalid,outready,c,outvalid,inready);\nendmodule\n";
        writeText(out / "nested.sv", nested);
        auto taskText = readText(handshake);
        const std::string fixture = "../tools/handshake_valid_unit.sv";
        taskText.replace(taskText.find(fixture), fixture.size(), (out / "nested.sv").string());
        writeText(out / "nested.sby", taskText);
        const std::vector<std::string> automatic{"--placement", "split", "--strategy", "auto",
            "--property", "p_holds_while_stalled"};
        auto climbed = run(out / "nested.sby", "ancestor", automatic);
        localOnly(climbed);
        auto moduleResults = [&](const J &report) {
            std::map<std::string, std::string> results;
            const auto checked = property(report, "p_holds_while_stalled");
            for (const auto &attempt : items(checked["attempts"])) {
                check(text(attempt["outcome"]) == "completed", "ancestor check did not complete");
                results[text(attempt["instance"])] = text(attempt["verdict"]);
            }
            return results;
        };
        const std::string middle = "handshake_valid_unit.u_dut.u_mid", parent = middle + ".u_parent", leaf = parent + ".valid_reg";
        check(moduleResults(climbed) == std::map<std::string, std::string>{{leaf, "refuted"}, {parent, "proved"}},
              "auto must independently recheck the parent and stop after its proof");
        check(attempts(out / "ancestor") == 2, "auto did not run exactly two independent solver attempts");
        auto automaticResume = automatic; automaticResume.push_back("--resume");
        auto climbedAgain = run(out / "nested.sby", "ancestor", automaticResume);
        localOnly(climbedAgain);
        check(moduleResults(climbedAgain) == moduleResults(climbed) && attempts(out / "ancestor") == 2,
              "resume repeated an ancestor check or lost its result");

        // A bounded pass is not a proof or a CE and cannot start an ascent.
        auto boundedTask = taskText;
        boundedTask.replace(boundedTask.find("mode prove"), 10, "mode bmc");
        boundedTask.replace(boundedTask.find("depth 5"), 7, "depth 1");
        writeText(out / "bounded.sby", boundedTask);
        auto bounded = run(out / "bounded.sby", "ancestor-bounded", automatic);
        localOnly(bounded);
        check(moduleResults(bounded) == std::map<std::string, std::string>{{leaf, "bounded-clean"}},
              "bounded-clean started an ancestor check");
        auto shallowTask = taskText;
        shallowTask.replace(shallowTask.find("depth 5"), 7, "depth 1");
        writeText(out / "shallow.sby", shallowTask);
        auto unknown = run(out / "shallow.sby", "ancestor-unknown", automatic);
        localOnly(unknown);
        check(moduleResults(unknown) == std::map<std::string, std::string>{{leaf, "unknown"}},
              "an unclosed induction attempt started an ancestor check");

        // Controlled negative: require the held valid bit to fall instead.
        // Every below-Top ancestor refutes; no root check is implicit.
        auto bad = nested;
        const std::string consequent = "!invalid) |=> outvalid";
        check(bad.find(consequent) != std::string::npos, "negative fixture target missing");
        bad.replace(bad.find(consequent), consequent.size(), "!invalid) |=> !outvalid");
        writeText(out / "negative.sv", bad);
        auto badTask = taskText;
        badTask.replace(badTask.find((out / "nested.sv").string()), (out / "nested.sv").string().size(),
                        (out / "negative.sv").string());
        writeText(out / "negative.sby", badTask);
        auto refuted = run(out / "negative.sby", "ancestor-refuted", automatic);
        localOnly(refuted);
        check(moduleResults(refuted) == std::map<std::string, std::string>{
                  {leaf, "refuted"}, {parent, "refuted"}, {middle, "refuted"}},
              "auto did not retain each below-Top counterexample");
        auto explicitTop = run(out / "negative.sby", "ancestor-top", {"--strategy", "top", "--property", "p_holds_while_stalled"});
        localOnly(explicitTop);
        check(moduleResults(explicitTop) == std::map<std::string, std::string>{{"handshake_valid_unit.u_dut", "refuted"}},
              "explicit Top check did not run independently");

        // One proved sibling must not suppress the other's parent recheck.
        auto branches = readText(root / "test/tools/handshake_pair_unit.sv");
        const auto pairDut = branches.find("reduction_ctrl u_dut(");
        check(pairDut != std::string::npos, "pair fixture changed");
        branches.replace(pairDut, std::string("reduction_ctrl").size(), "outer_reduction");
        const std::string oldPath = "u_dut.alu_", newPath = "u_dut.u_inner.alu_";
        size_t offset = 0;
        while ((offset = branches.find(oldPath, offset)) != std::string::npos) {
            branches.replace(offset, oldPath.size(), newPath); offset += newPath.size();
        }
        branches += "\nmodule outer_reduction(input clk,rst_n,trap_flush_rvv,alu_t0_valid,alu_t2_ready,"
            "output alu_t0_ready,alu_t2_valid); reduction_ctrl u_inner(clk,rst_n,trap_flush_rvv,"
            "alu_t0_valid,alu_t2_ready,alu_t0_ready,alu_t2_valid); endmodule\n";
        writeText(out / "branches.sv", branches);
        writeText(out / "branches.sby", "[options]\nmode prove\ndepth 5\ntimeout 120\n"
            "[engines]\nsmtbmc z3\n[script]\nread_verilog -formal -sv branches.sv\n"
            "prep -top handshake_pair_unit\n[files]\nbranches.sv " + (out / "branches.sv").string() + "\n");
        auto siblings = run(out / "branches.sby", "ancestor-branches", {"--placement", "split", "--strategy", "auto", "--property", "p_link_held"});
        localOnly(siblings);
        const auto siblingProperty = property(siblings, "p_link_held");
        std::map<std::string, std::string> siblingResults;
        for (const auto &attempt : items(siblingProperty["attempts"]))
            siblingResults[text(attempt["instance"])] = text(attempt["verdict"]);
        const std::string shared = "handshake_pair_unit.u_dut.u_inner";
        check(siblingResults == std::map<std::string, std::string>{{shared, "proved"},
                  {shared + ".rdt_alu_ctrl_t0_reg", "proved"}, {shared + ".rdt_alu_ctrl_t1_reg", "refuted"}},
              "a sibling proof suppressed or replaced the other branch's ancestor check");
        check(attempts(out / "ancestor-branches") == 3, "shared ancestor was checked twice");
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
