// Experiment strategies and task configuration of `veval check'
// (SPEC-benchmark-compatibility A1/A2). Uses only attributed unit corpora;
// the generated task files vary configuration, never RTL or properties.
#include "../../src/util/task/TaskInputAndExecution.h"
#include "util/database/LoweringDatabase.h"
#include "../../src/util/process/RunExternalCommand.h"
#include <iostream>
#include <map>
#include <set>
#include <sstream>
#include <tuple>
#include <unistd.h>

using namespace veval::workflow;
namespace task = veval::util::command_runner;
namespace {
unsigned checks = 0;
void check(bool condition, const std::string &message) { require(condition, message); ++checks; }
const std::string pair = "handshake_pair_unit.";
const std::string root = pair + "u_dut", t0 = root + ".rdt_alu_ctrl_t0_reg",
                  t1 = root + ".rdt_alu_ctrl_t1_reg", reg = t0 + ".valid_reg";
using Landings = std::map<std::string, std::map<std::string, J>>;
// source suffix -> instance -> problem row
Landings problems(const fs::path &out) {
    Landings result; Database db(out / "check.sqlite");
    for (const auto &row : db.rows("SELECT * FROM problems"))
        result[text(row["source_entry"]).substr(pair.size())][text(row["instance"])] = row;
    return result;
}
std::set<std::string> selected(const Landings &landings, const std::string &source) {
    std::set<std::string> out;
    for (const auto &[instance, row] : landings.at(source))
        if (text(row["status"]) != "not-selected") out.insert(instance);
    return out;
}
J source(const J &report, const std::string &suffix) {
    for (const auto &p : items(report["properties"])) if (text(p["entry"]) == pair + suffix) return p;
    throw std::runtime_error("missing source property: " + suffix);
}
bool contains(const fs::path &path, const std::string &needle) {
    return readText(path).find(needle) != std::string::npos;
}
// Any non-comment text naming a veval_ option.
bool vevalOption(const fs::path &path) {
    std::istringstream lines(readText(path));
    for (std::string line; std::getline(lines, line);)
        if (line.substr(0, line.find('#')).find("veval_") != std::string::npos) return true;
    return false;
}
}

int main(int argc, char **argv) {
    try {
        require(argc == 4, "expected root, veval binary, output prefix");
        const auto rootDir = fs::canonical(argv[1]), binary = fs::canonical(argv[2]);
        const auto out = fs::path(std::string(argv[3]) + "-" + std::to_string(::getpid()));
        fs::create_directories(out);
        auto path = (fs::path(std::getenv("HOME")) / ".local/oss-cad-suite/bin").string() + ":" + std::getenv("PATH");
        ::setenv("PATH", path.c_str(), 1);
        ::setenv("PYTHONDONTWRITEBYTECODE", "1", 1);
#ifdef __APPLE__
        std::cout << "SKIP: Linux strategy integration suite; macOS has separate runtime checks\n";
        return 77;
#endif
        try { for (const auto &name : {"sby", "yosys", "yosys-smtbmc", "z3"}) executable(name); }
        catch (const std::exception &e) { std::cout << "SKIP: " << e.what() << '\n'; return 77; }

        const auto corpus = rootDir / "test/workflow/handshake_pair.sby";
        auto run = [&](const fs::path &sby, const std::string &name, const std::string &taskName,
                       std::vector<std::string> extra = {}, int expected = 0) {
            std::vector<std::string> args{binary.string(), "check", sby.string()};
            if (!taskName.empty()) args.push_back(taskName);
            args.insert(args.end(), {"--out", (out / name).string()});
            args.insert(args.end(), extra.begin(), extra.end());
            const auto status = task::command(args, out / (name + ".log"), 600, false, false, rootDir);
            check(status == expected, name + " exited " + std::to_string(status) + "; see " + (out / (name + ".log")).string());
            return expected == 0 ? jsonFile(out / name / "check.json") : J();
        };

        // auto checks every deepest branch without inferring a source result.
        auto report = run(corpus, "auto", "auto");
        check(text(report["configuration"]["strategy"]) == "auto" && report["configuration"]["reuse"].is_null() &&
              text(report["configuration"]["sources"]["placement"]) == "sby", "auto defaults or origins changed");
        auto landings = problems(out / "auto");
        check(text(source(report, "p_stage0_reset")["status"]) == "checked", "stage0 local result missing");
        check(selected(landings, "p_stage0_reset") == std::set<std::string>{reg}, "auto did not select deepest");
        check(selected(landings, "p_link_held") == std::set<std::string>{t0, t1}, "auto missed a sibling branch");

        // Deepest checks each branch, never the root. A proof in t0 must
        // not hide the local counterexample in the sibling t1.
        report = run(corpus, "deepest", "deepest");
        check(report["configuration"]["reuse"].is_null() && text(report["configuration"]["sources"]["strategy"]) == "sby",
              "deepest must run without proof reuse");
        landings = problems(out / "deepest");
        check(selected(landings, "p_link_held") == std::set<std::string>{t0, t1}, "deepest missed a sibling branch");
        check(selected(landings, "p_stage0_reset") == std::set<std::string>{reg}, "deepest did not take the deepest landing");
        check(report["reuse"].is_null(), "an experiment strategy built guarded Jobs");
        const auto deepestLink = source(report, "p_link_held");
        std::map<std::string, std::string> branchVerdicts;
        for (const auto &attempt : items(deepestLink["attempts"]))
            branchVerdicts[text(attempt["instance"])] = text(attempt["verdict"]);
        check(branchVerdicts == std::map<std::string, std::string>{{t0, "proved"}, {t1, "refuted"}},
              "a proved branch suppressed or replaced the other branch result");
        check(deepestLink["source_status"].is_null() && text(deepestLink["status"]) == "checked",
              "branch results became a source-level verdict");
        const auto deepestSet = std::make_pair(selected(landings, "p_link_held"), selected(landings, "p_stage0_reset"));

        // The batch entry point must prepare the same branch coverage.
        check(task::command({(binary.parent_path() / "consflow_batch").string(), "prepare",
              "--out", (out / "batch").string(), "--jobs", (out / "deepest/jobs").string(),
              "--database", (out / "deepest/check.sqlite").string(), "--select", "deepest"},
              out / "batch.log", 30, false, false, rootDir) == 0, "batch preparation failed");
        Database batch(out / "batch/results.sqlite", false, true);
        std::set<std::string> batchBranches;
        for (const auto &row : batch.rows("SELECT instance FROM runtime_queue WHERE entry=?", {str(pair + "p_link_held")}))
            batchBranches.insert(text(row["instance"]));
        check(batchBranches == std::set<std::string>{t0, t1}, "batch dropped a sibling branch");

        // All depth: every below-top landing, both same-depth stages, no Top;
        // a decided source does not skip the remaining landings.
        report = run(corpus, "alldepth", "alldepth");
        landings = problems(out / "alldepth");
        check(selected(landings, "p_link_held") == std::set<std::string>{t0, t1}, "all-depth dropped a same-depth landing");
        check(selected(landings, "p_stage0_reset") == std::set<std::string>{reg, t0}, "all-depth landing set wrong");
        for (const auto &instance : deepestSet.first) check(selected(landings, "p_link_held").count(instance), "all-depth misses Deepest");
        for (const auto &instance : deepestSet.second) check(selected(landings, "p_stage0_reset").count(instance), "all-depth misses Deepest");
        for (const auto &[name, rows] : landings) for (const auto &[instance, row] : rows) {
            if (instance == root) check(text(row["status"]) == "not-selected", "all-depth checked the Top");
            else check(truth(row["result_path"]), "all-depth left a selected landing without a Result: " + instance);
        }
        const auto stage0 = source(report, "p_stage0_reset");
        check(text(stage0["status"]) == "checked" &&
              !landings["p_stage0_reset"][t0]["result_path"].is_null(), "all-depth skipped a selected landing");
        const auto link = source(report, "p_link_held");
        bool localRefuted = false;
        for (const auto &l : items(link["landings"]))
            localRefuted = localRefuted || (text(l["instance"]) == t1 && text(l["verdict"]) == "refuted");
        check(localRefuted && text(link["status"]) == "checked" && link["source_status"].is_null(), "a local counterexample became a source answer");
        check(numeric(source(report, "p_link_held")["candidates"]["below_top"]) == 2, "candidate count lost");

        // Top: the design-under-study root only, each source on its own Job.
        report = run(corpus, "top", "top");
        landings = problems(out / "top");
        for (const auto &name : {"p_link_held", "p_stage0_reset"})
            check(selected(landings, name) == std::set<std::string>{root}, std::string("top checked below the root: ") + name);

        // Single-path keeps the shared property at its parent: Deepest has no
        // local landing for it and says so instead of falling back to Top.
        report = run(corpus, "single", "single");
        check(text(report["configuration"]["placement"]) == "single-path" &&
              text(report["configuration"]["sources"]["placement"]) == "default", "single-path default changed");
        check(text(source(report, "p_link_held")["status"]) == "not-selected",
              "a Top-only source was not reported as unselected");
        landings = problems(out / "single");
        check(selected(landings, "p_link_held").empty(), "deepest fell back to the Top");

        // CLI over task over default, recorded in the run row.
        report = run(corpus, "override", "deepest", {"--strategy", "all-depth"});
        check(text(report["configuration"]["strategy"]) == "all-depth" &&
              text(report["configuration"]["sources"]["strategy"]) == "cli", "command line did not override the task");
        {
            Database db(out / "override/check.sqlite");
            const auto saved = db.rows("SELECT effective_config FROM check_runs").front();
            check(equal(parse(text(saved["effective_config"])), report["configuration"]), "run row lacks the effective configuration");
        }
        check(contains(corpus, "\ndeepest: veval_strategy deepest") && !vevalOption(out / "override/task/sby-input.sby") &&
              !vevalOption(out / "override/task/sby/config.sby"), "SBY received veval options");
        auto resume = std::vector<std::string>{"--strategy", "top", "--resume"};
        run(corpus, "override", "deepest", resume, 2);
        check(contains(out / "override.log", "changed; choose a new --out"), "a changed strategy reused a run directory");
        run(corpus, "conflict", "deepest", {"--reuse", "on"}, 2);
        check(contains(out / "conflict.log", "proof reuse/lifting has been removed") && !fs::exists(out / "conflict/transport"),
              "reuse conflict not refused before generation");

        // Task-file variants, with absolute staging paths.
        auto text0 = readText(corpus);
        text0.replace(text0.find("../tools/"), 9, (rootDir / "test/tools").string() + "/");
        auto variant = [&](const std::string &name, const std::string &extra, const std::string &from = "", const std::string &to = "") {
            auto body = text0;
            body.insert(body.find("depth 5\n"), extra);
            if (!from.empty()) body.replace(body.find(from), from.size(), to);
            const auto file = out / (name + ".sby"); writeText(file, body); return file;
        };
        for (const auto &[name, line, message] : std::vector<std::tuple<std::string, std::string, std::string>>{
                 {"old-name", "consflow_strategy top\n", "is spelled veval_strategy"},
                 {"fast-refute", "consflow on\n", "fast_refute task driver"},
                 {"unknown", "veval_strategies top\n", "unknown veval option"},
                 {"invalid", "veval_reuse maybe\n", "unknown veval option"},
                 {"order", "veval_ladder 5 2\n", "must increase"},
                 {"mismatch", "veval_ladder 2 4\n", "differs from the last veval_ladder depth"}}) {
            run(variant(name, line), name, "deepest", {}, 2);
            check(contains(out / (name + ".log"), message) && !fs::exists(out / name / "transport"), name + " not refused early");
        }
        run(variant("pdr-multiclock", "multiclock on\n", "smtbmc z3", "abc pdr"), "pdr-multiclock", "deepest", {}, 2);
        check(contains(out / "pdr-multiclock.log", "smtbmc engines only"), "multiclock with PDR not refused");

        // An explicit ladder reaches the Jobs unchanged.
        report = run(variant("ladder", "veval_ladder 2 5\n"), "ladder", "deepest");
        const J ladder = list({list({str("prove_d2"), str("prove"), num(2), J()}), list({str("prove_d5"), str("prove"), num(5), J()})});
        check(equal(report["configuration"]["ladder"], ladder), "ladder not in the effective configuration");
        const auto ladderIndex = jsonFile(out / "ladder/jobs/index.json");
        for (const auto &row : items(ladderIndex["jobs"]))
            check(equal(jsonFile(out / "ladder/jobs" / text(row["file"]))["engine"]["ladder"], ladder), "Job ladder differs");

        // A netlist writes module names as escaped identifiers; `\\handshake_ff '
        // names the same module, and the answers are those of `deepest'.
        {
            auto escaped = readText(rootDir / "test/tools/handshake_pair_unit.sv");
            const std::string head = "module handshake_ff(";
            escaped.replace(escaped.find(head), head.size(), "module \\handshake_ff (");
            writeText(out / "escaped-source/handshake_pair_unit.sv", escaped);
            auto body = text0;
            body.replace(body.find((rootDir / "test/tools").string() + "/handshake_pair_unit.sv"),
                         (rootDir / "test/tools").string().size() + 23, (out / "escaped-source/handshake_pair_unit.sv").string());
            writeText(out / "escaped.sby", body);
            report = run(out / "escaped.sby", "escaped", "deepest");
            const auto deepestReport = jsonFile(out / "deepest/check.json");
            for (const auto &name : {"p_link_held", "p_stage0_reset"})
                check(equal(source(report, name)["status"], source(deepestReport, name)["status"]),
                      std::string("escaped module name changed an answer: ") + name);
        }

        // multiclock on selects the clock-event encoding for every Job.
        report = run(variant("multiclock", "multiclock on\n"), "multiclock", "deepest");
        check(report["configuration"]["multiclock"].is_true() && text(report["configuration"]["method"]) == "smtbmc-multiclock",
              "multiclock not in the effective configuration");
        const auto clockIndex = jsonFile(out / "multiclock/jobs/index.json");
        for (const auto &row : items(clockIndex["jobs"]))
            check(text(jsonFile(out / "multiclock/jobs" / text(row["file"]))["engine"]["method"]) == "smtbmc-multiclock",
                  "a multiclock task produced a single-clock Job");
        // Depth counts global steps under multiclock, so k-induction at 5 may
        // stay open; a property that holds must never come back refuted.
        for (const auto &name : {"p_stage0_reset", "p_link_held"}) {
            const auto multiclockSource = source(report, name);
            for (const auto &a : items(multiclockSource["attempts"]))
                check(text(a["outcome"]) == "completed" && text(a["verdict"]) != "refuted",
                      std::string("multiclock produced a non-answer or a false counterexample: ") + name);
        }
        std::cout << checks << " strategy checks passed; evidence " << out << '\n';
        return 0;
    } catch (const std::exception &e) {
        std::cerr << "veval check strategy: " << e.what() << '\n';
        return 1;
    }
}
