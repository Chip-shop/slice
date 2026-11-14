// Clock-event products and checks on NVIDIA's own RTL
// (SPEC-benchmark-compatibility §4.2, A3): the sampling port follows the
// source clock through whole bindings, platform ties are written in the
// product, and a gated clock is refused. Corpus: test/tools/clock_events_unit.sv.
#include "../../src/util/task/TaskInputAndExecution.h"
#include "../../src/util/task/RunProgressLog.h"
#include "util/database/LoweringDatabase.h"
#include "../../src/util/process/RunExternalCommand.h"
#include <iostream>
#include <regex>
#include <unistd.h>

using namespace veval::workflow;
namespace task = veval::util::command_runner;
namespace {
unsigned checks = 0;
void check(bool condition, const std::string &message) { require(condition, message); ++checks; }
const std::string unit = "clock_events_unit.", root = unit + "u_dut", reg = root + ".u_single_reg",
                  gated = root + ".u_gated_reg";
J sampling(const fs::path &product) {
    std::istringstream lines(readText(product));
    for (std::string line; std::getline(lines, line);)
        if (line.rfind("// sampling: ", 0) == 0) return parse(line.substr(13));
    return J();
}
fs::path product(const fs::path &dir, const std::string &suffix) {
    for (const auto &entry : fs::directory_iterator(dir))
        if (entry.path().filename().string().find(suffix) != std::string::npos) return entry.path();
    throw std::runtime_error("missing product " + suffix + " in " + dir.string());
}
J source(const J &report, const std::string &suffix) {
    for (const auto &p : items(report["properties"])) if (text(p["entry"]) == unit + suffix) return p;
    throw std::runtime_error("missing source property: " + suffix);
}
J attempt(const J &property, const std::string &instance) {
    for (const auto &a : items(property["attempts"])) if (text(a["instance"]) == instance) return a;
    throw std::runtime_error("no attempt at " + instance + " for " + text(property["entry"]));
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
        std::cout << "SKIP: Linux clock-event integration suite; macOS has separate runtime checks\n";
        return 77;
#endif
        try { for (const auto &name : {"sby", "yosys", "yosys-smtbmc", "z3"}) executable(name); }
        catch (const std::exception &e) { std::cout << "SKIP: " << e.what() << '\n'; return 77; }

        const auto corpus = rootDir / "test/tools/clock_events_unit.sv";
        auto run = [&](std::vector<std::string> args, const std::string &name, int expected = 0) {
            const auto status = task::command(args, out / (name + ".log"), 900, false, false, rootDir / "test/workflow");
            check(status == expected, name + " exited " + std::to_string(status) + "; see " + (out / (name + ".log")).string());
        };

        // Default products are unchanged; clock-event products record their
        // sampling basis and carry the design's ties in their connections.
        for (const auto &mode : {"default", "events"}) {
            std::vector<std::string> args{binary.string(), "transport", corpus.string(), "--top", "clock_events_unit",
                "--out", (out / mode / "products").string(), "--log", (out / mode / "log").string()};
            if (std::string(mode) == "events") args.push_back("--multiclock");
            run(args, std::string("transport-") + mode);
        }
        for (const auto &entry : fs::directory_iterator(out / "default/products"))
            if (entry.is_regular_file()) check(sampling(entry.path()).is_null(), "default product gained a sampling record");
        const auto products = out / "events/products";
        const auto local = sampling(product(products, "u_single_reg"));
        check(text(local["port"]) == "nvdla_core_clk" && text(local["basis"]) == "whole-binding" &&
              text(local["source"]) == "clock_events_unit.clk", "register does not sample on the core clock it receives");
        check(readText(product(products, "u_single_reg")).find("@(posedge nvdla_core_clk)") != std::string::npos,
              "register sentences are not sampled on nvdla_core_clk");
        const auto top = product(products, "clock_events_chip_spec");
        const auto topText = readText(top);
        const auto chip = sampling(top);
        const std::string clock = text(chip["port"]), other = clock == "dla_core_clk" ? "dla_csb_clk" : "dla_core_clk";
        check(text(chip["basis"]) == "whole-binding" && (clock == "dla_core_clk" || clock == "dla_csb_clk") &&
              text(chip["tied"][other]) == clock && text(chip["tied"]["test_mode"]) == "1'b0" &&
              text(chip["tied"]["direct_reset_"]) == "1'b1", "Top platform ties not recorded");
        for (const auto &needle : {"." + std::string(other) + "(" + clock + ")", std::string(".test_mode(1'b0)"),
                                   std::string(".direct_reset_(1'b1)"), std::string("wire test_mode = 1'b0;")})
            check(topText.find(needle) != std::string::npos, "Top product lacks its connection " + needle);
        check(!std::regex_search(topText, std::regex("input logic (test_mode|direct_reset_|" + std::string(other) + ")\\b")),
              "a tied input stayed a free wrapper input");
        const auto gate = sampling(product(products, "u_gated_reg"));
        check(text(gate["basis"]) == "unconnected", "a gated clock was taken for the source clock");
        // A property filter keeps each property's source clock.
        run({binary.string(), "transport", corpus.string(), "--top", "clock_events_unit", "--multiclock",
             "--property", "p_status_readback", "--property", "reset_contract",
             "--out", (out / "filtered/products").string(), "--log", (out / "filtered/log").string()}, "transport-filtered");
        check(text(sampling(product(out / "filtered/products", "u_single_reg"))["basis"]) == "whole-binding",
              "a filtered run lost the source sampling clock");

        // Known answers with every clock event (test/tools/clock_events_unit.sv).
        run({binary.string(), "check", "clock_events.sby", "events", "--out", (out / "check-events").string()}, "check-events");
        auto report = jsonFile(out / "check-events/check.json");
        check(text(report["configuration"]["method"]) == "smtbmc-multiclock", "multiclock not in force");
        auto status = source(report, "p_status_readback");
        check(text(attempt(status, reg)["verdict"]) == "proved",
              "status readback not proved on the core-clocked register");
        auto wrong = source(report, "p_wrong_readback");
        check(text(attempt(wrong, reg)["verdict"]) == "refuted" && text(wrong["status"]) == "checked",
              "local counterexample missing or promoted to a source verdict");
        auto gatedStatus = source(report, "p_gated_status_readback");
        const auto refused = attempt(gatedStatus, gated);
        check(text(refused["outcome"]) == "unsupported" &&
              text(refused["reason"]["text"]).find("not connected to the source clock") != std::string::npos,
              "a gated-clock landing was checked with the source clock's events");
        check(text(gatedStatus["status"]) == "checked", "unsupported local check was not recorded");

        // A selection is exact (p_status_readback is a substring of the gated
        // property's label) and keeps every assumption.
        run({binary.string(), "check", "clock_events.sby", "events", "--property", "p_status_readback",
             "--out", (out / "check-selected").string()}, "check-selected");
        report = jsonFile(out / "check-selected/check.json");
        const auto selectedIndex = jsonFile(out / "check-selected/jobs/index.json");
        for (const auto &row : items(selectedIndex["jobs"]))
            check(text(row["source_entry"]) == unit + "p_status_readback", "selection checked another assertion");
        check(text(source(report, "p_status_readback")["status"]) == "checked" &&
              text(source(report, "p_gated_status_readback")["status"]) == "not-selected" &&
              text(source(report, "p_wrong_readback")["status"]) == "not-selected" &&
              text(source(report, "reset_contract_power_on")["status"]) == "assume-only", "selection lost or widened");
        run({binary.string(), "check", "clock_events.sby", "events", "--property", "p_missing",
             "--out", (out / "check-missing").string()}, "check-missing", 2);
        // Selection is now validated by the driver before consulting the
        // lowering cache, so its diagnostic is also in the source report.
        bool diagnosed = text(jsonFile(out / "check-missing/check.json")["reason"]).find("names no source assertion") != std::string::npos;
        for (const auto &file : filesUnder(out / "check-missing"))
            if (file.filename() == "stderr.log") diagnosed = diagnosed || readText(file).find("names no source assertion") != std::string::npos;
        check(diagnosed && !fs::exists(out / "check-missing/jobs"), "unknown assertion selection not diagnosed before Jobs");

        // The single-step model cannot hold NVIDIA's negative-edge gate with
        // posedge flops: the Top attempt is an error, never an answer.
        run({binary.string(), "check", "clock_events.sby", "single", "--strategy", "top", "--out", (out / "check-single").string()}, "check-single", 2);
        report = jsonFile(out / "check-single/check.json");
        const auto single = attempt(source(report, "p_wrong_readback"), root);
        check(text(single["outcome"]) == "error" && text(source(report, "p_wrong_readback")["status"]) != "refuted",
              "single-step Top produced an answer for a mixed-edge design");

        const auto original = readText(corpus);
        // An assertion refused before transport (controlled negedge negative)
        // stays in the report, with the frontend's reason.
        {
            auto body = original;
            const std::string last = "endmodule\n";
            body.insert(body.rfind(last), "  p_negative_edge: assert property (@(negedge clk) (off == 12'h000) |-> 1'b1);\n");
            writeText(out / "refused/clock_events_unit.sv", body);
            writeText(out / "refused/task.sby", "[options]\nmode prove\ndepth 5\nmulticlock on\n\n[engines]\nsmtbmc z3\n\n"
                "[script]\nread_verilog -formal -sv clock_events_unit.sv\nprep -top clock_events_unit\n\n[files]\n"
                "clock_events_unit.sv " + (out / "refused/clock_events_unit.sv").string() + "\n");
            run({binary.string(), "check", (out / "refused/task.sby").string(), "--property", "p_negative_edge",
                 "--property", "p_status_readback", "--strategy", "deepest", "--out", (out / "refused/check").string()},
                "check-refused");
            const auto refusedReport = jsonFile(out / "refused/check/check.json");
            const auto negative = source(refusedReport, "p_negative_edge");
            check(text(negative["status"]) == "not-generated" &&
                  text(negative["reason"]).find("refused before lowering: the sampling event is not") != std::string::npos,
                  "a refused assertion lost its reason in the report");
            check(text(source(refusedReport, "p_status_readback")["status"]) == "checked", "refusal disturbed another assertion");
        }
        std::cout << checks << " clock-event checks passed; evidence " << out << '\n';
        return 0;
    } catch (const std::exception &e) {
        std::cerr << "veval check clock events: " << e.what() << '\n';
        return 1;
    }
}
