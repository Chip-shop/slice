// Hardware is copied from existing sourced unit corpora. The immediate
// monitors encode their existing properties, as in fast_refute_check.py.
// No source RTL or property file is modified by these checks.
#include "fast_refute/Search.h"
#include "fast_refute/Context.h"

#include <algorithm>
#include <cstdlib>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <sstream>
#include <stdexcept>
#include <sys/wait.h>
#include <unistd.h>

using namespace veval::fast_refute;
namespace fs = std::filesystem;
namespace {
struct Case { std::string name, hardware, monitor; Path seed; std::string expected; bool assumeEarly = true; };
void need(bool value, const std::string& message) { if (!value) throw std::runtime_error(message); }
std::string read(const fs::path& path) {
    std::ifstream file(path);
    need(bool(file), "Cannot read " + path.string());
    std::string text((std::istreambuf_iterator<char>(file)), {});
    need(!file.bad(), "Read failed " + path.string()); return text;
}
void write(const fs::path& path, const std::string& text) {
    std::ofstream file(path); file << text;
    need(bool(file), "Cannot write " + path.string());
}
std::string shell(const std::string& text) {
    std::string result = "'";
    for (const auto ch : text) result += ch == '\'' ? "'\\''" : std::string(1, ch);
    return result + '\'';
}
void command(const std::vector<std::string>& args, const fs::path& directory,
             const fs::path& log, int expected = 0) {
    std::string cmd = "cd " + shell(directory.string()) + " && timeout --kill-after=2s 30s";
    for (const auto& arg : args) cmd += ' ' + shell(arg);
    cmd += " >" + shell(log.string()) + " 2>&1";
    const auto status = std::system(cmd.c_str());
    need(status >= 0 && WIFEXITED(status) && WEXITSTATUS(status) == expected,
         "Command failed; see " + log.string());
}
std::string between(const std::string& text, const std::string& left, const std::string& right) {
    const auto begin = text.find(left); need(begin != text.npos, "Missing corpus anchor: " + left);
    const auto from = begin + left.size();
    const auto end = text.find(right, from); need(end != text.npos, "Missing corpus terminator: " + right);
    return text.substr(from, end - from);
}
std::vector<Case> cases(const fs::path& root) {
    const auto derived = read(root / "test/tools/derived_premise_unit.sv");
    const auto hardware = derived.substr(0, derived.find("module derived_premise_unit"));
    const auto header = "module fr_case" + between(derived, "module derived_premise_unit", ";") + ";\n";
    const auto prefix = header + "    derived_premise_design dut" +
                        between(derived, "    derived_premise_design u_dut", ";") + ";\n";
    std::vector<Case> result;
    for (const auto& row : std::vector<std::vector<std::string>>{
            {"clamped", "u_clamped", "clamped_capacity_o", "bounded-clean"},
            {"netlist_clamped", "u_netlist", "netlist_capacity_o", "bounded-clean"},
            {"loose", "u_free", "loose_capacity_o", "refuted"}}) {
        result.push_back({row[0], hardware, prefix + "  always @(posedge clk) assert(" + row[2] +
                          " <= 4'd8);\nendmodule\n", {"dut", row[1]}, row[3]});
    }
    for (const auto& name : {std::string("tied"), std::string("untied")}) {
        const auto monitor = prefix + "  reg past_valid = 0;\n  always @(posedge clk) begin\n"
            "    past_valid <= 1;\n    if (past_valid && $past(!rst && !data_" + name +
            "_in)) assert(!" + name + "_out);\n  end\nendmodule\n";
        result.push_back({name, hardware, monitor, {"dut", "u_" + name}, name == "tied" ? "bounded-clean" : "refuted"});
    }
    const auto accumulator = read(root / "test/tools/sby_unit_design.v");
    const std::string accPrefix =
        "module fr_case(input clk, rst, clear_accumulator,\n"
        "    system_top_valid, system_left_valid, elem, output acc_out, seen);\n"
        "  sby_acc_array dut(.clk(clk), .rst(rst), .clear_accumulator(clear_accumulator),\n"
        "    .system_top_valid(system_top_valid), .system_left_valid(system_left_valid),\n"
        "    .elem(elem), .acc_out(acc_out), .seen(seen));\n"
        "  reg past_valid = 0;\n  always @(posedge clk) begin\n"
        "    past_valid <= 1;\n    assume(!rst);\n";
    for (const auto& row : std::vector<std::vector<std::string>>{
            {"clear", "clear_accumulator", "!acc_out", "bounded-clean"},
            {"stream", "system_top_valid && system_left_valid", "acc_out", "refuted"}}) {
        result.push_back({row[0], accumulator, accPrefix + "    if (past_valid && $past(" + row[1] +
                          ")) assert(" + row[2] + ");\n  end\nendmodule\n", {"dut", "u_pe"}, row[3]});
        if (row[0] == "stream") {
            auto delayed = result.back(); delayed.name = "stream_delayed"; delayed.assumeEarly = false;
            result.push_back(std::move(delayed));
            // Relocate the unchanged monitor under a pure port wrapper. This
            // exercises property-instance identity without changing RTL logic.
            auto inner = result[result.size() - 2].monitor;
            inner.replace(inner.find("module fr_case"), std::string("module fr_case").size(), "module fr_monitor");
            auto outer = accPrefix.substr(0, accPrefix.find("  reg past_valid"));
            outer.replace(outer.find("sby_acc_array dut"), std::string("sby_acc_array dut").size(), "fr_monitor monitor");
            result.push_back({"nested_stream", accumulator + inner, outer + "endmodule\n",
                              {"monitor", "dut", "u_pe"}, "refuted"});
        }
    }
    const auto pathsHardware = read(root / "test/tools/sby_paths_design.v");
    const auto wrapper = read(root / "test/tools/sby_paths_unit.sv");
    const auto pathsPrefix = "module fr_case" + between(wrapper, "module sby_paths_unit", ";") + ";\n" +
        "    sby_paths_array dut" + between(wrapper, "    sby_paths_array u_dut", ";") + ";\n"
        "  reg past_valid = 0;\n  always @(posedge clk) begin\n    past_valid <= 1;\n    assume(rst);\n";
    for (const auto& row : std::vector<std::vector<std::string>>{
            {"paths_clear", "u_pe_a", "clear_accumulator", "!acc_out_a", "bounded-clean"},
            {"paths_stream", "u_pe_b", "system_top_valid && system_left_valid", "acc_out_b", "refuted"}})
        result.push_back({row[0], pathsHardware, pathsPrefix + "    if (past_valid && $past(" + row[2] +
                          ")) assert(" + row[3] + ");\n  end\nendmodule\n", {"dut", row[1]}, row[4]});
    return result;
}
void partitionCheck(const Model& model) {
    SolverSession solver({{"z3", "-smt2", "-in"}, std::chrono::seconds(5), {}, nullptr});
    solver.write("(set-logic " + model.logic + ")");
    for (const auto& form : model.forms) solver.write(emit(form));
    for (unsigned frame = 0; frame < 2; ++frame) {
        solver.write("(declare-fun fr_s" + std::to_string(frame) + " () " + quote(model.top + "_s") + ")");
        std::vector<Expr> parts{model.at(model.mandatory, frame)};
        for (const auto& [key, group] : model.groups) parts.push_back(model.at(group.fragments, frame));
        solver.write("(push 1)");
        const auto mismatch = call("not", {call("=", {model.original(frame), conjunction(parts)})});
        solver.write("(assert " + emit(mismatch) + ")");
        need(solver.checkSat() == SatResult::unsat, "Partition differs from original model");
        solver.write("(pop 1)");
    }
    solver.finish();
}
void contextExportCheck(const std::string& source, const Model& model, const Path& scope, const fs::path& work) {
    const auto exported = checkedContext(source, scope, {{"z3", "-smt2", "-in"}, std::chrono::seconds(5), {}, nullptr});
    need(exported.relationChecks == 8 && exported.activeGroups <= exported.totalGroups, "Incomplete context evidence");
    write(work / "context.smt2", exported.smt);
    std::vector<SourceRange> ranges;
    const auto forms = parseSmt(exported.smt, {}, &ranges);
    need(forms.size() == model.forms.size(), "Context changed declaration count");
    std::set<std::string> changed;
    for (const auto ch : std::string("iuth")) changed.insert(quote(model.top + '_' + ch));
    SolverSession solver({{"z3", "-smt2", "-in"}, std::chrono::seconds(5), {}, nullptr});
    solver.write("(set-logic " + model.logic + ")");
    for (const auto& form : model.forms) solver.write(emit(form));
    for (unsigned frame = 0; frame < 2; ++frame)
        solver.write("(declare-fun fr_s" + std::to_string(frame) + " () " + quote(model.top + "_s") + ")");
    size_t oldEnd = 0, newEnd = 0;
    for (size_t index = 0; index < forms.size(); ++index) {
        const auto [oldBegin, oldNext] = model.formRanges[index];
        const auto [newBegin, newNext] = ranges[index];
        need(source.substr(oldEnd, oldBegin - oldEnd) == exported.smt.substr(newEnd, newBegin - newEnd),
             "Context changed metadata/comments between declarations");
        oldEnd = oldNext; newEnd = newNext;
        const auto& original = model.forms[index];
        auto actual = forms[index];
        if (!changed.count(original.items[1].atom)) {
            need(source.substr(oldBegin, oldNext - oldBegin) == exported.smt.substr(newBegin, newNext - newBegin),
                 "Context changed a retained definition (including properties/state accessors)");
            continue;
        }
        need(actual.items.size() == 5, "Context aggregate is malformed");
        for (size_t i = 0; i < 4; ++i) need(actual.items[i] == original.items[i], "Context changed a predicate signature");
        const auto name = "fr_context_export_" + std::to_string(index);
        actual.items[1] = Expr::symbol(name); solver.write(emit(actual));
        std::vector<Expr> args{model.state({}, 0)};
        if (original.items[2].items.size() == 2) args.push_back(model.state({}, 1));
        // Independently check the serialized function actually handed to
        // SMTBMC, without using the partition expressions for this query.
        solver.write("(push 1)");
        solver.write("(assert " + emit(conjunction({call(original.items[1].atom, args), call("not", {call(name, args)})})) + ")");
        need(solver.checkSat() == SatResult::unsat, "Serialized context is not an overapproximation");
        solver.write("(pop 1)");
    }
    need(source.substr(oldEnd) == exported.smt.substr(newEnd), "Context changed trailing metadata");
    solver.finish();
    if (model.top == "fr_case" && scope == Path{"dut", "u_clamped"}) {
        const auto malformed = source + "(define-fun |bad_cross_reference| ((state " + quote(model.top + "_s") +
            ")) Bool (" + quote(model.top + "_h") + " state))\n";
        bool rejected = false;
        try { (void)checkedContext(malformed, scope, {{"z3", "-smt2", "-in"}, std::chrono::seconds(5), {}, nullptr}); }
        catch (const std::runtime_error& error) { rejected = std::string(error.what()).find("referenced by another") != std::string::npos; }
        need(rejected, "A retained definition may change when an aggregate is replaced");
    }
}
SatResult originalQuery(const Model& model, unsigned frames, const std::vector<Expr>& extra) {
    SolverSession solver({{"z3", "-smt2", "-in"}, std::chrono::seconds(5), {}, nullptr});
    solver.write("(set-logic " + model.logic + ")");
    for (const auto& form : model.forms) solver.write(emit(form));
    for (unsigned frame = 0; frame < frames; ++frame) {
        solver.write("(declare-fun fr_s" + std::to_string(frame) + " () " + quote(model.top + "_s") + ")");
        const auto initial = call(quote(model.top + "_is"), {model.state({}, frame)});
        solver.write("(assert " + emit(frame == 0 ? initial : call("not", {initial})) + ")");
        solver.write("(assert " + emit(model.original(frame)) + ")");
    }
    for (const auto& constraint : extra) solver.write("(assert " + emit(constraint) + ")");
    const auto status = solver.checkSat(); solver.finish(); return status;
}
unsigned semanticChecks(const Model& model, const std::string& name) {
    const auto pin = [&](Path path, const std::string& net, unsigned frame, bool value) {
        return call("=", {model.net({std::move(path), net, 1}, frame), Expr::symbol(value ? "true" : "false")});
    };
    if (name == "tied") {
        // derived_premise_unit's sourced data_reg reset/hold shape and the
        // existing property's past-valid monitor. No new hardware/property.
        const Path tied{"dut", "u_tied"}, untied{"dut", "u_untied"};
        for (bool value : {false, true}) {
            need(originalQuery(model, 1, {pin({}, "past_valid", 0, value)}) ==
                 (value ? SatResult::unsat : SatResult::sat), "Initial monitor value mismatch");
            need(originalQuery(model, 1, {pin(tied, "data_out", 0, value)}) == SatResult::sat,
                 "Uninitialized register was accidentally constrained");
            need(originalQuery(model, 2, {pin(tied, "rst", 0, true), pin(tied, "data_out", 1, value)}) ==
                 (value ? SatResult::unsat : SatResult::sat), "Reset transition is misaligned");
            need(originalQuery(model, 2, {pin(untied, "rst", 0, false), pin(untied, "stall", 0, true),
                                         pin(untied, "data_out", 0, true), pin(untied, "data_out", 1, value)}) ==
                 (value ? SatResult::sat : SatResult::unsat), "Stalled register did not hold state");
        }
        need(originalQuery(model, 2, {pin({}, "past_valid", 1, false)}) == SatResult::unsat,
             "Past-valid initialization leaked into the next frame");
        return 9;
    }
    if (name == "stream" || name == "stream_delayed") {
        // SBY defaults to chformal -assume -early. With assume_early off,
        // the same source assumption retains its delayed monitor. The native
        // checker must follow the supplied model, not reconstruct either.
        const auto current = name == "stream" ? SatResult::unsat : SatResult::sat;
        need(originalQuery(model, 1, {pin({}, "rst", 0, true)}) == current,
             "Initial assumption timing differs from the SBY export");
        need(originalQuery(model, 2, {pin({}, "rst", 0, true)}) == SatResult::unsat,
             "Clocked source assumption was lost");
        need(originalQuery(model, 2, {pin({}, "rst", 1, true)}) == current,
             "Last-frame assumption timing differs from the SBY export");
        return 3;
    }
    return 0;
}
void importChecks(const std::string& source, const Model& model, const fs::path& out) {
    std::istringstream lines(source); std::string line, comments;
    while (std::getline(lines, line)) if (line.rfind(';', 0) == 0) comments += line + '\n';
    const auto& child = *model.modules.at(model.top).cells.begin();
    for (const char kind : std::string("iuth")) {
        const auto name = quote(model.top + "_" + kind);
        std::vector<Expr> args{call(quote(model.top + "_h " + child.first), {Expr::symbol("state")})};
        if (kind == 't') args.push_back(call(quote(model.top + "_h " + child.first), {Expr::symbol("next_state")}));
        const auto childCall = call(quote(child.second + "_" + kind), args);
        for (const bool negative : {false, true}) {
            auto form = model.forms.at(model.symbols.at(name));
            auto& body = form.items.at(4);
            need(body.list && body.items.front().atom == "and", "Expected sourced aggregate conjunction");
            auto found = std::find(body.items.begin() + 1, body.items.end(), childCall);
            need(found != body.items.end(), "Missing sourced child aggregate");
            if (negative) *found = call("not", {childCall}); else body.items.erase(found);
            std::string changed = comments;
            for (const auto& original : model.forms) changed += emit(original.items[1].atom == name ? form : original) + '\n';
            const auto sample = out / (std::string("unsupported-") + kind + (negative ? "-negative.smt2" : "-missing.smt2"));
            write(sample, changed);
            bool rejected = false;
            try { Model invalid(changed); }
            catch (const std::exception& error) { rejected = std::string(error.what()).find("positive conjuncts") != std::string::npos; }
            need(rejected, "Unsupported hierarchy decomposition was accepted");
        }
    }
    const std::vector<std::pair<std::string, std::string>> unsupported{
        {source + emit(model.forms.front()) + '\n', "Duplicate SMT symbol"},
        {source + "(declare-fun |unsupported_array| () (Array (_ BitVec 2) Bool))\n", "Quantifiers and arrays"},
        {source + "(define-fun |unsupported_quantifier| () Bool (exists ((x Bool)) x))\n", "Quantifiers and arrays"},
        {source + "(declare-fun fr_s0 () Bool)\n", "internal namespace"},
        {source + "; yosys-smt2-clock second_clock posedge\n", "Multiple declared top-level clocks"}};
    for (std::size_t index = 0; index < unsupported.size(); ++index) {
        const auto& [changed, reason] = unsupported[index];
        write(out / ("unsupported-format-" + std::to_string(index) + ".smt2"), changed);
        bool rejected = false;
        try { Model invalid(changed); }
        catch (const std::exception& error) { rejected = std::string(error.what()).find(reason) != std::string::npos; }
        need(rejected, "Unsupported model was not diagnosed: " + reason);
    }
    unsigned checkpoints = 0;
    bool cancelled = false;
    try {
        Model stopped(source, [&] {
            if (++checkpoints == 3) throw SolverFailure(FailureKind::cancelled, "test import cancellation");
        });
    } catch (const SolverFailure& error) { cancelled = error.kind == FailureKind::cancelled; }
    need(cancelled && checkpoints == 3, "Model import ignored cancellation");
}
void replay(const Model& model, const SearchResult& result, const fs::path& smt, const fs::path& work) {
    std::ostringstream constraints;
    for (unsigned frame = 0; frame < result.trace.size(); ++frame) {
        constraints << "state " << frame << '\n';
        for (const auto& [name, bits] : result.trace[frame]) {
            if (name.rfind(".:", 0) != 0 || name.size() <= 2 || name[2] == '$' || name == ".:past_valid") continue;
            const auto net = name.substr(2);
            const auto& accessor = model.forms.at(model.symbols.at(quote(model.top + "_n " + net)));
            const auto value = accessor.items[3] == Expr::symbol("Bool") ? (bits == "1" ? "true" : "false") : "#b" + bits;
            constraints << "assume (= [" << net << "] " << value << ")\n";
        }
    }
    const auto path = work / "replay.smtc"; write(path, constraints.str());
    command({"yosys-smtbmc", "-s", "z3", "--noprogress", "-t", std::to_string(result.trace.size()),
             "--smtc", path.string(), smt.string()}, work, work / "replay.log", 1);
    need(read(work / "replay.log").find("Status: FAILED") != std::string::npos, "Independent SMTBMC did not reproduce refutation");
}
}

int main(int argc, char** argv) {
    try {
        need(argc == 3, "Usage: test_fast_refute_corpus REPO OUTPUT_PREFIX");
        const auto root = fs::canonical(argv[1]);
        const auto out = fs::weakly_canonical(std::string(argv[2]) + "-" + std::to_string(::getpid()));
        need(out.string().rfind((root / "experiment").string() + '/', 0) == 0, "Output must be under experiment/");
        need(fs::create_directories(out), "Test output already exists");
        std::ofstream measurements(out / "measurements.tsv");
        measurements << "case\tvalidation_session\tfull_query\tactivation\tstrategy\tprojection\tencoding\tsolver\tverdict\trefinements\tms\n";
        std::ofstream models(out / "models.tsv");
        models << "case\tsmt2\tseed\tverdict\n";
        unsigned runs = 0, replays = 0, negatives = 0, semantics = 0;
        for (const auto& item : cases(root)) {
            const auto work = out / item.name; fs::create_directory(work);
            write(work / "design.sv", item.hardware);
            write(work / "property.sv", "// Existing property: derived_premise_unit / prove_verdicts_unit / sby_paths_unit.\n" + item.monitor);
            write(work / "case.sby", "[tasks]\nprep\nstock\n\n[options]\nprep: mode prep\nprep: make_model smt2\n"
                  "stock: mode bmc\nstock: depth 8\nstock: expect " + std::string(item.expected == "refuted" ? "fail" : "pass") +
                  "\ntimeout 20\nassume_early " + std::string(item.assumeEarly ? "on" : "off") +
                  "\n\n[engines]\nstock: smtbmc z3\n\n[script]\nread_verilog -sv -formal design.sv property.sv\n"
                  "prep -top fr_case\n\n[files]\ndesign.sv\nproperty.sv\n");
            for (const auto& task : {std::string("prep"), std::string("stock")})
                command({"bash", (root / "scripts/sby_dev.sh").string(), "-d", (work / task).string(), "case.sby", task},
                        work, work / (task + ".log"));
            const auto smt = work / "prep/model/design_smt2.smt2";
            models << item.name << '\t' << smt.string() << '\t' << pathName(item.seed) << '\t' << item.expected << '\n';
            const auto text = read(smt); Model model(text);
            if (item.name == "nested_stream") need(model.propertyPath == Path{"monitor"}, "Property owner was flattened or changed");
            partitionCheck(model);
            contextExportCheck(text, model, item.seed, work);
            semantics += semanticChecks(model, item.name);
            if (item.name == "clamped") importChecks(text, model, work);
            if (item.name == "clamped") for (unsigned bad = 0; bad < 3; ++bad) {
                SearchOptions options; options.seed = item.seed;
                options.fullQuery = bad == 0 ? "invalid" : "qfufbv";
                if (bad == 1) options.solver = "cvc5";
                if (bad == 2) options.activation = "assumptions";
                bool rejected = false;
                try { Search search(model, options); }
                catch (const std::runtime_error& error) {
                    const std::string message = error.what();
                    rejected = message == "Unknown full-query mode" ||
                               message == "qfufbv full queries require Z3 with scoped activation";
                }
                need(rejected, "Unsupported full-query configuration was accepted");
            }
            for (const std::string validation : {"shared", "separate"})
            for (const std::string activation : {"scoped", "assumptions"}) for (unsigned variant = 0; variant < 8; ++variant) {
                if (activation == "assumptions" && variant >= 6) continue;
                SearchOptions options; options.seed = item.seed; options.depth = 8;
                options.activation = activation;
                options.validationSession = validation;
                options.strategy = variant == 0 || variant == 7 ? "direct" : variant == 1 ? "ancestor" : "core";
                options.fullQuery = variant >= 6 ? "qfufbv" : "incremental";
                options.activeProjection = variant == 3; options.eager = variant == 4;
                options.solver = variant == 5 ? "cvc5" : "z3";
                const auto result = Search(model, options).run();
                need(result.verdict == item.expected && result.cleanupConfirmed, "Unexpected native result for " + item.name);
                need(result.validationSession == validation, "Validation session identity lost");
                need(result.fullQuery == options.fullQuery, "Full-query mode identity lost");
                const bool usedValidation = std::any_of(result.queries.begin(), result.queries.end(),
                    [](const QueryEvent& query) { return query.phase == "validate"; });
                need((result.validationLoadedDefinitions != 0) == (validation == "separate" && usedValidation),
                     "Separate validation was not lazy or its context was lost");
                if (result.verdict == "refuted") need(result.witnessChecked && !result.trace.empty(), "Unverified witness published");
                if ((item.name == "clamped" || item.name == "netlist_clamped" || item.name == "tied") && options.strategy != "direct")
                    need(result.refinements > 0, "Sourced case did not exercise spurious candidate refinement");
                std::ofstream json(work / ("native-" + validation + '-' + activation + '-' + std::to_string(variant) + ".json")); result.writeJson(json);
                measurements << item.name << '\t' << validation << '\t' << options.fullQuery << '\t' << activation << '\t' << options.strategy << '\t' << options.activeProjection << '\t' << options.eager
                             << '\t' << options.solver << '\t' << result.verdict << '\t' << result.refinements << '\t' << result.elapsedMs << '\n';
                ++runs;
                if ((variant == 2 || variant == 6) && result.verdict == "refuted") {
                    const auto replayWork = work / ("replay-" + validation + '-' + activation + '-' + options.fullQuery); fs::create_directory(replayWork);
                    replay(model, result, smt, replayWork); ++replays;
                    auto corrupted = result;
                    auto& signal = corrupted.trace.back().begin()->second;
                    signal = std::string(signal.size(), 'x');
                    bool rejected = false;
                    try { verifyWitness(model, options, corrupted); } catch (const std::runtime_error&) { rejected = true; }
                    need(rejected, "Malformed witness was accepted"); ++negatives;
                    corrupted = result;
                    const auto output = *model.modules.at(model.top).outputs.begin();
                    auto& bits = corrupted.trace.back().at(".:" + output);
                    bits[0] = bits[0] == '0' ? '1' : '0';
                    rejected = false;
                    try { verifyWitness(model, options, corrupted); }
                    catch (const std::runtime_error& error) {
                        rejected = std::string(error.what()).find("witness check rejected") != std::string::npos;
                    }
                    need(rejected, "Well-formed but infeasible witness was accepted"); ++negatives;
                }
            }
            if (item.name == "stream") {
                for (unsigned depth = 1; depth <= 3; ++depth) {
                    for (const std::string validation : {"shared", "separate"})
                    for (const std::string activation : {"scoped", "assumptions"}) {
                        SearchOptions options; options.depth = depth; options.seed = item.seed; options.activation = activation;
                        options.validationSession = validation;
                        const auto result = Search(model, options).run();
                        need(result.verdict == (depth == 3 ? "refuted" : "bounded-clean"), "Native depth boundary mismatch");
                    }
                    command({"yosys-smtbmc", "-s", "z3", "--noprogress", "-t", std::to_string(depth), smt.string()},
                            work, work / ("depth-" + std::to_string(depth) + ".log"), depth == 3 ? 1 : 0);
                }
            }
            std::cout << "PASS " << item.name << ": native variants, original partition and stock SBY\n" << std::flush;
        }
        std::cout << "PASS " << runs << " native runs over 11 sourced tasks (9 cases plus assumption timing/nested monitor); "
                  << replays << " SMTBMC replays; "
                  << negatives << " malformed/infeasible witnesses rejected; " << semantics
                  << " initialization/reset/assumption checks; 13 import rejections; 3 full-query option rejections; import cancellation; 12 native depth checks\n"
                  << "Evidence: " << out << '\n';
        return 0;
    } catch (const std::exception& error) { std::cerr << "FAIL: " << error.what() << '\n'; return 1; }
}
