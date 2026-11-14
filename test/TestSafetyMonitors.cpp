// Safety-monitor semantics on unchanged sourced property corpora. Inputs are
// constrained to explicit traces; no RTL or property statement is invented.
#include "frontend/sva/PropertyMonitor.h"
#include "frontend/sva/SafetyMonitor.h"
#include "frontend/rtl/ElaboratedDesign.h"
#include <ebmc/transition_system.h>
#include <temporal-logic/ltl_to_buechi.h>
#include <trans-word-level/next_symbol.h>
#include <util/arith_tools.h>
#include <util/run.h>
#include <util/replace_expr.h>
#include <util/namespace.h>
#include <util/mathematical_types.h>
#include <verilog/sva_expr.h>
#include <solvers/flattening/bv_pointers.h>
#include <solvers/sat/satcheck.h>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <stdexcept>
#include <unistd.h>
#include <cstdlib>

namespace fs = std::filesystem;
using veval::sva::Monitor;
using veval::frontend::ElaboratedDesign;
namespace {
unsigned checks = 0;
void check(bool condition, const std::string& message) {
    if (!condition) throw std::runtime_error(message);
    ++checks;
}
std::string read(const fs::path& path) {
    std::ifstream input(path);
    check(bool(input), "cannot read " + path.string());
    return {std::istreambuf_iterator<char>(input), std::istreambuf_iterator<char>()};
}
ElaboratedDesign design(const fs::path& path, const std::string& top) {
    veval::frontend::ElaborateOptions options;
    options.files = {path.string()};
    options.top = top;
    options.verbosity = 0;
    return ElaboratedDesign::elaborate(options);
}
Monitor monitor(ElaboratedDesign& source, const std::string& name) {
    auto set = veval::sva::monitors(source.transitionSystem(), source.messageHandler());
    for (auto& candidate : set.monitors)
        if (candidate.property == name) return candidate;
    throw std::runtime_error("missing monitor " + name + "; check Spot and the source property");
}

void metadataAndSelection() {
    // Controlled syntax trees test guard discovery, not admission or RTL behavior.
    const symbol_exprt a{"a", bool_typet{}}, b{"b", bool_typet{}}, c{"c", bool_typet{}};
    const symbol_exprt body{"body_only", bool_typet{}};
    exprt sequenceAbort{ID_sva_sequence_disable_iff, bool_typet{}};
    sequenceAbort.operands() = {and_exprt{c, a}, body};
    Monitor guarded;
    guarded.sourceProperty = and_exprt{
        sva_disable_iff_exprt{or_exprt{exprt::operandst{b, a, b}}, body}, sequenceAbort};
    guarded.refreshAbortAtoms();
    check(guarded.abortAtoms == std::vector<symbol_exprt>{b, a, c},
          "guard observations are unique in first-occurrence order and exclude body-only signals");
    guarded.sourceProperty = body;
    guarded.refreshAbortAtoms();
    check(guarded.abortAtoms.empty(), "rewriting away a guard clears its old observations");

    // Controlled inventories cover filtering without depending on conversion order.
    veval::sva::MonitorSet input;
    for (const auto* name : {"m.p0", "m.assumed", "m.reset_contract", "m.p1"}) {
        Monitor entry;
        entry.property = name;
        input.monitors.push_back(std::move(entry));
    }
    input.monitors[1].isAssumption = true;
    input.monitors[2].isResetContract = true;
    input.unsupported = {{"m.p_bad", "controlled unsupported assertion"},
                         {"m.a_bad", "controlled unsupported assumption", true}};
    input.samplingClocks = {{"m.p0", "clk0"}, {"m.p1", "clk1"}};
    const auto filtered = veval::sva::filter(input, {"p0", "p_bad"});
    check(filtered.monitors.size() == 1 && filtered.monitors[0].property == "m.p0" &&
              filtered.unsupported.size() == 1 && filtered.unsupported[0].property == "m.p_bad",
          "substring filters retain converted and unsupported entries in source order");
    const auto selected = veval::sva::selectAssertions(input, {"p1", "p_bad"});
    check(selected.monitors.size() == 3 && selected.monitors[0].isAssumption &&
              selected.monitors[1].isResetContract && selected.monitors[2].property == "m.p1" &&
              selected.unsupported.size() == 1 && selected.unsupported[0].property == "m.p_bad",
          "assertion selection preserves the converted environment and explicitly selected refusals");
    check(filtered.samplingClocks == input.samplingClocks &&
              selected.samplingClocks == input.samplingClocks,
          "selection preserves sampling metadata");
    check(veval::sva::filter(input, {}).monitors.size() == input.monitors.size() &&
              veval::sva::selectAssertions(input, {}).unsupported.size() == input.unsupported.size(),
          "empty selections keep the inventory");
    bool unmatchedFilter = false, unmatchedAssertion = false;
    try { veval::sva::filter(input, {"absent"}); }
    catch (const std::runtime_error&) { unmatchedFilter = true; }
    try { veval::sva::selectAssertions(input, {"absent"}); }
    catch (const std::runtime_error&) { unmatchedAssertion = true; }
    check(unmatchedFilter && unmatchedAssertion, "unmatched explicit selections remain errors");
}

// Query the monitor alone on explicit input traces, independent of the
// corpus's hardware. Both accepting and rejecting runs are checked; a
// nondeterministic monitor must not allow the solver to evade a violation.
bool permits(const Monitor& m, const std::vector<std::map<std::string, bool>>& trace,
             bool violation, message_handlert& handler) {
    symbol_tablet symbols;
    namespacet ns{symbols};
    satcheckt sat{handler};
    bv_pointerst solver{ns, sat, handler};
    auto frame = [&](exprt expression, std::size_t tick) {
        replace_mapt replacements;
        replacements.insert({m.stateSymbol, symbol_exprt{"state" + std::to_string(tick),
                                                        m.stateSymbol.type()}});
        replacements.insert({next_symbol_exprt{m.stateSymbol.get_identifier(), m.stateSymbol.type()},
                             symbol_exprt{"state" + std::to_string(tick + 1), m.stateSymbol.type()}});
        for (const auto& atom : m.atomSymbols()) {
            const auto name = id2string(atom.get_identifier());
            const auto leaf = name.substr(name.find_last_of('.') + 1);
            const auto value = trace.at(tick).at(leaf);
            replacements.insert({atom, from_integer(value ? 1 : 0, atom.type())});
        }
        replace_expr(replacements, expression);
        return expression;
    };
    solver.set_to_true(frame(m.init, 0));
    std::vector<exprt> errors;
    for (std::size_t tick = 0; tick < trace.size(); ++tick) {
        solver.set_to_true(frame(m.trans, tick));
        errors.push_back(frame(m.errorSignal, tick));
    }
    solver.set_to(disjunction(errors), violation);
    const auto result = solver();
    check(result != decision_proceduret::resultt::D_ERROR, "trace query must not fail");
    return result == decision_proceduret::resultt::D_SATISFIABLE;
}

void assumptionSemantics(const fs::path& corpus, const fs::path& out) {
    // Copy the unchanged two-cycle assertion onto the existing free-input
    // interface. No hardware logic or property sentence is invented.
    const auto statements = read(corpus / "sva_crosscheck/implication.sv");
    const auto interfaces = read(corpus / "sva/implication.sv");
    const auto module = interfaces.find("module implication(");
    const auto endModule = interfaces.find(';', module);
    const auto property = statements.find("  ok_impl_2:");
    const auto endProperty = statements.find(';', property);
    check(module != interfaces.npos && endModule != interfaces.npos &&
              property != statements.npos && endProperty != statements.npos, "select two-cycle sources");
    const auto selected = out / "two-cycle.sv";
    {
        std::ofstream copy(selected);
        copy << "// Interface: test/tools/sva/implication.sv; assertion: test/tools/sva_crosscheck/implication.sv.\n"
             << interfaces.substr(module, endModule - module + 1) << '\n'
             << statements.substr(property, endProperty - property + 1) << "\nendmodule\n";
        check(bool(copy), "write sourced two-cycle interface");
    }
    auto source = design(selected, "implication");
    const auto delayed = monitor(source, "implication.ok_impl_2");
    // Exhaust every four-cycle a/b trace, including simultaneous outstanding
    // obligations from a[0] and a[1]. In-flight obligations at the horizon
    // must not forbid a valid prefix.
    for (unsigned bits = 0; bits < 256; ++bits) {
        std::vector<std::map<std::string, bool>> trace;
        for (unsigned t = 0; t < 4; ++t)
            trace.push_back({{"a", bool(bits & (1u << t))}, {"b", bool(bits & (1u << (t + 4)))}});
        const bool fails = (trace[0]["a"] && !trace[2]["b"]) ||
                           (trace[1]["a"] && !trace[3]["b"]);
        check(permits(delayed, trace, false, source.messageHandler()) == !fails,
              "two-cycle assumption accepts exactly the allowed prefixes, trace " + std::to_string(bits));
        check(permits(delayed, trace, true, source.messageHandler()) == fails,
              "two-cycle assertion detects exactly the violating prefixes");
    }

    auto guardedSource = design(corpus / "sva/implication.sv", "implication");
    const auto guarded = monitor(guardedSource, "implication.i_guarded");
    for (unsigned bits = 0; bits < 512; ++bits) {
        std::vector<std::map<std::string, bool>> trace;
        for (unsigned t = 0; t < 3; ++t)
            trace.push_back({{"a", bool(bits & (1u << t))}, {"b", bool(bits & (1u << (t + 3)))},
                             {"rst_n", bool(bits & (1u << (t + 6)))}});
        bool fails = false;
        for (unsigned t = 0; t < 2; ++t)
            fails |= trace[t]["rst_n"] && trace[t + 1]["rst_n"] && trace[t]["a"] && !trace[t + 1]["b"];
        check(permits(guarded, trace, false, guardedSource.messageHandler()) == !fails,
              "abort kills in-flight obligations and allows later restarts");
        check(permits(guarded, trace, true, guardedSource.messageHandler()) == fails,
              "abort preserves the assertion's failure cycle");
    }

    std::cout << "two-cycle and abort monitors: 768 exhaustive input traces\n";
}
void subsetLimit(const fs::path& corpus, const fs::path& out) {
    auto source = design(corpus / "sva/implication.sv", "implication");
    auto delayedSource = design(out / "two-cycle.sv", "implication");
    // Widen only the state-ID range of monitors from real source sentences.
    // The added encodings are unreachable: this changes representation size,
    // not the language, and does not invent a large RTL/property fixture.
    const std::vector<Monitor> originals{monitor(source, "implication.i_overlap"),
                                        monitor(delayedSource, "implication.ok_impl_2")};
    check(originals[0].stateSymbol.type().id() == ID_range &&
              originals[1].stateSymbol.type().id() == ID_unsignedbv,
          "source monitors exercise compact deterministic and subset encodings");
    for (const auto& original : originals) {
        auto nfa = ltl_to_buechi(not_exprt{original.sourceProperty}, source.messageHandler());
        const auto old = nfa.state_symbol;
        const symbol_exprt wide{old.get_identifier(), integer_range_typet{0, 4096}};
        nfa.state_symbol = wide;
        // Equality constants have the old range type; widen them along with
        // the state symbol so the widened transition remains well typed.
        auto widen = [&](auto&& self, exprt& expression) -> void {
            if (expression.type() == old.type()) expression.type() = wide.type();
            for (auto& operand : expression.operands()) self(self, operand);
        };
        widen(widen, nfa.init); widen(widen, nfa.trans); widen(widen, nfa.error_signal);
        const auto before = nfa;
        bool refused = false;
        try { veval::sva::determinizeSafety(nfa, source.messageHandler()); }
        catch (const std::runtime_error& error) {
            refused = std::string(error.what()).find("4096-state subset encoding limit") != std::string::npos;
            if (!refused) throw;
        }
        // A single-step violation has a deterministic range encoding; the
        // two-cycle implication has concurrent candidate runs in Spot.
        if (original.property == "implication.i_overlap")
            check(!refused && nfa.state_symbol == before.state_symbol && nfa.init == before.init &&
                      nfa.trans == before.trans && nfa.error_signal == before.error_signal,
                  "a large deterministic monitor must keep its existing encoding byte for byte");
        else
            check(refused, "a large nondeterministic monitor must explicitly refuse subset encoding");
    }
}
void rangedAlways(const fs::path& corpus, const fs::path& helper, const fs::path& out) {
    const auto input = corpus / "sva/property_ops.sv";
    for (const std::string trace : {"true", "false", "alternating"}) {
        auto source = design(input, "property_ops");
        const auto target = monitor(source, "property_ops.p_always_rng");
        const auto atoms = target.atomSymbols();
        check(atoms.size() == 1, "the ranged-always source has exactly the observed input a");
        std::vector<std::map<std::string, bool>> samples;
        for (unsigned tick = 0; tick != 7; ++tick)
            samples.push_back({{"a", trace == "true" || (trace == "alternating" && tick % 2 == 0)}});
        const bool violation = trace != "true";
        check(permits(target, samples, violation, source.messageHandler()),
              "ranged always must inspect every sample: " + trace);
        check(!permits(target, samples, !violation, source.messageHandler()),
              "ranged always must reject the opposite answer: " + trace);
    }

    // The SBY helper consumes one selected assertion. Copy its declaration and
    // the existing assertion verbatim, preserving the source statement.
    const auto text = read(input);
    const auto module = text.find("module property_ops(");
    const auto declarationEnd = text.find(';', module);
    const auto property = text.find("  p_always_rng:");
    const auto propertyEnd = text.find(';', property);
    check(module != text.npos && declarationEnd != text.npos && property != text.npos &&
              propertyEnd != text.npos, "cannot select the unchanged ranged-always source");
    const auto selected = out / "ranged-always.sv";
    {
        std::ofstream copy(selected);
        copy << "// Copied verbatim from test/tools/sva/property_ops.sv.\n"
             << text.substr(module, declarationEnd - module + 1) << '\n'
             << text.substr(property, propertyEnd - property + 1) << "\nendmodule\n";
        check(bool(copy), "cannot write selected source");
    }
    const auto compiled = out / "sby-ranged-always";
    check(run(helper.string(), {helper.string(), selected.string(), "--top", "property_ops",
                               "--prefix", "range", "--out", compiled.string()}) == 0,
          "SBY monitor helper accepts the selected source");
    const auto formula = read(compiled / "formula.txt");
    check(formula.find("G[1:3]") != formula.npos && formula.find("F[1:3]") == formula.npos,
          "SBY monitor generation preserves universal range semantics");
}

void implicationAbortForms(const fs::path& helper, const fs::path& out) {
    // PLENA's fixed-delay matrix/control rules, abstracting only the data
    // comparison to a Boolean input. Native printing must preserve the abort.
    const auto path = out / "implication-abort.sv";
    std::ofstream(path) << R"(
module point(input clk, input rst, input a, input b);
  source: assert property (@(posedge clk) disable iff (rst) a |-> ##2 b);
  printed: assert property (@(posedge clk) disable iff (rst) a implies (##2 b));
  point_form: assert property (@(posedge clk) disable iff (rst) (!a) or (always [2:2] b));
endmodule
)";
    auto source = design(path, "point");
    const auto set = veval::sva::monitors(source.transitionSystem(), source.messageHandler());
    check(set.monitors.size() == 3 && set.unsupported.empty(), "three exact delay-two forms admitted");
    const auto body = veval::sva::withoutAbort(monitor(source, "point.source"));
    check(body.has_value(), "source monitor has a checked abort-free body");
    for (unsigned bits=0; bits<512; ++bits) {
        std::vector<std::map<std::string,bool>> trace(3);
        for (unsigned t=0;t<3;++t)
            for (unsigned i=0;i<3;++i)
                trace[t][std::vector<std::string>{"rst","a","b"}[i]]=(bits>>(3*t+i))&1;
        const bool failed=trace[0]["a"] && !trace[2]["b"] &&
            !trace[0]["rst"] && !trace[1]["rst"] && !trace[2]["rst"];
        for (const auto& m:set.monitors) {
            check(permits(m,trace,true,source.messageHandler())==failed,"delay-two failure matches oracle");
            check(permits(m,trace,false,source.messageHandler())==!failed,
                  "delay-two cannot evade oracle: " + m.property + " trace=" + std::to_string(bits));
        }
        const bool bodyFailed = trace[0]["a"] && !trace[2]["b"];
        check(permits(*body,trace,true,source.messageHandler())==bodyFailed,
              "abort-free monitor checks the body even during reset");
        check(!failed || bodyFailed, "body proof implies the guarded source property");
    }
    unsigned spelling=0;
    for (const auto* sentence : {"a |-> ##2 b", "a implies (##2 b)", "(!a) or (always [2:2] b)"}) {
        const auto selected=out/("delay-native-"+std::to_string(spelling++)+".sv");
        std::ofstream(selected) << "module point(input clk, input rst, input a, input b);\n"
            << "p: assert property (@(posedge clk) disable iff (rst) " << sentence << ");\nendmodule\n";
        check(run(helper.string(), {helper.string(),selected.string(),"--top","point","--clock","clk",
            "--prefix","delay","--out",(out/("delay-native-"+std::to_string(spelling))).string()})==0,
            "native compiler accepts each delay-two spelling");
    }
    const auto nested=out/"nested-boolean-abort.sv";
    std::ofstream(nested) << R"(
module nested(input clk, input rst, input c, input d);
  p: assert property (@(posedge clk) disable iff (rst) 1'b1 |=> (c |-> d));
endmodule
)";
    auto ns=design(nested,"nested"); const auto nm=monitor(ns,"nested.p");
    for (unsigned bits=0;bits<64;++bits) {
        std::vector<std::map<std::string,bool>> trace(2);
        for (unsigned t=0;t<2;++t)
            for (unsigned i=0;i<3;++i)
                trace[t][std::vector<std::string>{"rst","c","d"}[i]]=(bits>>(3*t+i))&1;
        const bool failed=!trace[0]["rst"]&&!trace[1]["rst"]&&trace[1]["c"]&&!trace[1]["d"];
        check(permits(nm,trace,true,ns.messageHandler())==failed,"nested Boolean implication matches oracle");
        check(permits(nm,trace,false,ns.messageHandler())==!failed,"nested Boolean implication cannot evade violation");
    }
    check(run(helper.string(),{helper.string(),nested.string(),"--top","nested","--clock","clk",
        "--prefix","nested","--out",(out/"nested-native").string()})==0,"native compiler uses same nested-Boolean check");
    const auto negative=out/"abort-two-requirements.sv";
    std::ofstream(negative) << R"(
// Controlled edits: two separate obligations or a temporal property antecedent.
module bad(input clk, input rst, input a, input b, input c);
  two: assert property (@(posedge clk) disable iff (rst) a |=> b ##1 c);
  temporal: assert property (@(posedge clk) disable iff (rst) (always [0:1] a) implies (##2 b));
  impossible: assert property (@(posedge clk) disable iff (rst) a |=> (1'b1 |-> 1'b0));
endmodule
)";
    auto no=design(negative,"bad");
    const auto rejected=veval::sva::monitors(no.transitionSystem(),no.messageHandler());
    check(rejected.monitors.empty()&&rejected.unsupported.size()==3,"nonexact shapes remain refused");
}

void nestedFixedDelayAbort(const fs::path& helper, const fs::path& out) {
    // Coral system rules #34--37: disable iff(rst) A |=> ##1 B.
    // Compare both public spellings against an independent finite-trace oracle,
    // including overlapping attempts and reset at every point of the window.
    for (unsigned extra : {0u, 1u, 3u}) {
        const unsigned delay = extra + 1, length = delay + 3;
        const auto path = out / ("nested-delay-" + std::to_string(extra) + ".sv");
        std::ofstream(path) << "module point(input clk,rst,a,b);\n"
            << "original: assert property (@(posedge clk) disable iff(rst) a |=> ##"
            << extra << " b);\nprinted: assert property (@(posedge clk) disable iff(rst) "
            << "(!a) or (always [1:1] ##" << extra << " b));\nendmodule\n";
        auto source = design(path,"point");
        const auto set = veval::sva::monitors(source.transitionSystem(),source.messageHandler());
        check(set.monitors.size()==2 && set.unsupported.empty(),"nested fixed delay must compile");
        // Every a/b combination with two completed overlapping attempts, with
        // reset either absent or asserted at one selected sample.
        for (unsigned mask=0; mask<64; ++mask) {
            for (unsigned reset=0; reset<=length; ++reset) {
                std::vector<std::map<std::string,bool>> trace(length);
                for (unsigned t=0; t<length; ++t)
                    trace[t]={{"rst",reset==t},{"a",t<3 && bool(mask&(1u<<t))},
                              {"b",t>=delay && bool(mask&(1u<<(3+t-delay)))}};
                bool failed=false;
                for (unsigned start=0; start+delay<length; ++start) {
                    bool aborted=false;
                    for (unsigned t=start;t<=start+delay;++t) aborted|=trace[t]["rst"];
                    failed |= trace[start]["a"] && !trace[start+delay]["b"] && !aborted;
                }
                for (const auto& m:set.monitors) {
                    check(permits(m,trace,true,source.messageHandler())==failed,
                          "nested delay must report the oracle's failing cycle");
                    check(permits(m,trace,false,source.messageHandler())==!failed,
                          "nested delay must neither invent nor evade a failure");
                }
            }
        }
        const auto native = out / ("nested-delay-native-"+std::to_string(extra)+".sv");
        std::ofstream(native) << "module point(input clk,rst,a,b);\n"
            << "p: assert property (@(posedge clk) disable iff(rst) (!a) or "
            << "(always [1:1] ##"<<extra<<" b));\nendmodule\n";
        check(run(helper.string(),{helper.string(),native.string(),"--top","point","--clock","clk",
              "--prefix","nested_delay","--out",(out/("nested-delay-native-"+std::to_string(extra))).string()})==0,
              "measurement compiler must accept the same nested delay");
    }
    const auto negative=out/"nested-delay-negative.sv";
    std::ofstream(negative) << R"(
module point(input clk,rst,a,b,c);
  two: assert property (@(posedge clk) disable iff(rst) (!a) or (always [1:1] b ##1 c));
  range: assert property (@(posedge clk) disable iff(rst) (!a) or (always [1:2] ##1 b));
  varying: assert property (@(posedge clk) disable iff(rst) (!a) or (always [1:1] ##[1:2] b));
  impossible: assert property (@(posedge clk) disable iff(rst) (!a) or (always [1:1] ##1 1'b0));
endmodule
)";
    auto source=design(negative,"point");
    const auto set=veval::sva::monitors(source.transitionSystem(),source.messageHandler());
    check(set.monitors.empty() && set.unsupported.size()==4,"inexact nested abort windows stay refused");
}

void normalizedPointAbort(const fs::path& helper, const fs::path& out) {
    // Shape of Coral's MAC result contract: dispatch |=> valid && result_ok,
    // with reset/flush abort. The result equality is a Boolean atom here;
    // arithmetic is tested separately against the original reference model.
    const auto path = out / "coral-point-abort.sv";
    std::ofstream(path) << R"(
module point(input clk, input rst, input a, input b, input c);
  original: assert property (@(posedge clk) disable iff (rst) a |=> (b && c));
  printed: assert property (@(posedge clk) disable iff (rst)
    (!a) or (always [1:1] (b && c)));
endmodule
)";
    auto source = design(path, "point");
    const auto original = monitor(source, "point.original");
    const auto printed = monitor(source, "point.printed");
    for (unsigned bits = 0; bits < 256; ++bits) {
        std::vector<std::map<std::string, bool>> trace(2);
        for (unsigned t = 0; t < 2; ++t)
            for (unsigned i = 0; i < 4; ++i)
                trace[t][std::vector<std::string>{"rst", "a", "b", "c"}[i]] = (bits >> (4*t+i)) & 1;
        const bool failed = !trace[0]["rst"] && trace[0]["a"] && !trace[1]["rst"] &&
                            !(trace[1]["b"] && trace[1]["c"]);
        for (const auto* candidate : {&original, &printed}) {
            check(permits(*candidate, trace, true, source.messageHandler()) == failed,
                  "point abort must report exactly the two-cycle oracle's violations");
            check(permits(*candidate, trace, false, source.messageHandler()) == !failed,
                  "point abort cannot invent or evade a violation");
        }
    }
    const auto selected = out / "coral-point-printed.sv";
    std::ofstream(selected) << R"(
module point(input clk, input rst, input a, input b, input c);
  p: assert property (@(posedge clk) disable iff (rst) (!a) or (always [1:1] (b && c)));
endmodule
)";
    check(run(helper.string(), {helper.string(), selected.string(), "--top", "point", "--clock", "clk",
                               "--prefix", "point", "--out", (out/"point-native").string()}) == 0,
          "native compiler accepts the generator's equivalent point-window sentence");
    const auto negative = out / "coral-point-negative.sv";
    std::ofstream(negative) << R"(
// Controlled edits of the sourced point contract, outside the admitted shape.
module point(input clk, input rst, input a, input b);
  impossible: assert property (@(posedge clk) disable iff (rst) (!a) or (always [1:1] 1'b0));
  longer: assert property (@(posedge clk) disable iff (rst) (!a) or (always [1:2] b));
endmodule
)";
    auto rejected = design(negative, "point");
    const auto rejectedSet = veval::sva::monitors(rejected.transitionSystem(), rejected.messageHandler());
    check(rejectedSet.monitors.empty() && rejectedSet.unsupported.size() == 2,
          "impossible consequents and unhandled normalized windows remain refused");
}
}
int main(int argc, char** argv) {
    try {
        check(argc == 4, "usage: test_safety_monitors CORPUS SVA_HELPER EXPERIMENT_DIR");
        metadataAndSelection();
        const auto out = fs::path(argv[3]) / ("safety-monitors-" + std::to_string(getpid()));
        check(fs::create_directory(out), "fresh output directory required");
        rangedAlways(fs::absolute(argv[1]), fs::absolute(argv[2]), out);
        normalizedPointAbort(fs::absolute(argv[2]), out);
        implicationAbortForms(fs::absolute(argv[2]), out);
        nestedFixedDelayAbort(fs::absolute(argv[2]), out);
        assumptionSemantics(fs::absolute(argv[1]), out);
        subsetLimit(fs::absolute(argv[1]), out);
        std::cout << checks << " safety monitor checks passed; evidence " << out << '\n';
        return 0;
    } catch (const std::exception& error) {
        std::cerr << "FAIL: " << error.what() << '\n';
        return 1;
    }
}
