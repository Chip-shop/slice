// Spec tests for the whole chain: state a property at a parent's boundary,
// transport it down an edge, and decide it against the child ALONE.
//
// The child is elaborated on its own, from its own source, with free inputs.
// That is the claim being tested -- not that the property holds somewhere,
// but that it can be discharged without the parent in the elaboration.
//
// Needs Spot's ltl2tgba to build a monitor at all; these skip without it.

#include <cstdio>
#include <cstdlib>
#include <fstream>
#include <iostream>
#include <sstream>
#include <string>
#include <vector>

#include "../automaton/BuechiMonitor.h"
#include "../frontend/ElaboratedDesign.h"
#include "../transport/ConnectionMap.h"
#include "../transport/EnvironmentProfile.h"
#include "../frontend/InstanceHarness.h"
#include "../transport/PropertyTransport.h"
#include "MonitorProof.h"
#include "ProductProof.h"

using veval::frontend::ElaborateOptions;
using veval::frontend::ElaboratedDesign;
using veval::prove::Verdict;

namespace {

int failures = 0;

void check(bool condition, const std::string& what) {
    if (condition) {
        std::cout << "ok  " << what << "\n";
    } else {
        std::cout << "FAIL " << what << "\n";
        ++failures;
    }
}

bool haveSpot() {
    return std::system("ltl2tgba --version >/dev/null 2>&1") == 0;
}

void testEnvironmentProfiles() {
    using veval::transport::EnvironmentProfile;
    using veval::transport::EnvironmentProfileMode;

    EnvironmentProfile full;
    check(full.isFull() &&
              full.usesAssumption("top.u_left", "spec.same_name") &&
              full.usesAssumption("top.u_right", "spec.same_name"),
          "the default runtime environment keeps every transported assumption");

    EnvironmentProfile isolation;
    isolation.mode = EnvironmentProfileMode::Isolation;
    check(!isolation.usesAssumption("top.u_left", "spec.same_name"),
          "the isolation runtime environment removes transported assumptions");

    EnvironmentProfile allowlist;
    allowlist.mode = EnvironmentProfileMode::Allowlist;
    allowlist.assumptions.push_back({"top.u_left", "spec.same_name"});
    check(allowlist.usesAssumption("top.u_left", "spec.same_name") &&
              !allowlist.usesAssumption("top.u_right", "spec.same_name"),
          "an allowlist distinguishes same-named assumptions by instance");
}

std::string writeTemp(const std::string& name, const std::string& text) {
    auto path = std::string("/tmp/veval_prove_") + name + ".sv";
    std::ofstream out(path);
    out << text;
    return path;
}

// One child, one property about it, stated at the parent.
//
// `child' zeroes its output under reset, so `!rst_n |=> !v_o' holds of it and
// `v_i |=> v_o' does not -- the second needs reset to be inactive, which the
// child cannot know on its own. Both are useful: one shows an property
// surviving the trip, the other shows transport surfacing a missing
// environment assumption rather than hiding it.
const char* design = R"(
    module child(input clk, input rst_n, input logic v_i, output logic v_o);
      always_ff @(posedge clk) v_o <= (!rst_n) ? 1'b0 : v_i;
    endmodule

    module parent(input clk, input rst_n, input logic go, output logic done);
      logic mid;
      child u_c0(.clk(clk), .rst_n(rst_n), .v_i(go),  .v_o(mid));
      child u_c1(.clk(clk), .rst_n(rst_n), .v_i(mid), .v_o(done));
      p_reset: assert property (@(posedge clk) !rst_n |=> !done);
      p_local: assert property (@(posedge clk) go |=> mid);
    endmodule
  )";

struct Decided {
    std::string property;
    std::string instance;
    Verdict verdict;
};

std::vector<Decided> proveAll(const std::string& engine) {
    ElaborateOptions options;
    options.files.push_back(writeTemp("chain", design));
    options.top = "parent";
    options.verbosity = 0;

    auto parent = ElaboratedDesign::elaborate(options);
    auto monitors = veval::automaton::monitors(parent.transitionSystem(),
                                               parent.messageHandler());
    auto edges = veval::transport::connectionMap(parent.transitionSystem());
    auto aliases = veval::transport::signalAliases(parent.transitionSystem());
    auto transports = veval::transport::transportAll(monitors, edges, aliases);

    std::vector<Decided> decided;

    for (const auto& transport : transports) {
        // Only a landing that arrived WHOLE is an obligation -- the same gate
        // `runProve' applies. A part-arrived landing (D6) names a signal the
        // child does not have, and asking an engine about it measures the
        // question rather than the module.
        if (transport.result != veval::transport::TransportResult::Full)
            continue;

        auto childOptions = options;
        childOptions.top = transport.module;

        auto child = ElaboratedDesign::elaborate(childOptions);
        auto rerooted =
            veval::transport::rerootToChild(transport, child.topInstance());

        veval::prove::ProveOptions proveOptions;
        proveOptions.bound = 10;
        proveOptions.engine = engine;
        proveOptions.verbosity = 0;

        auto result = veval::prove::prove(child, rerooted, proveOptions);
        decided.push_back(
            {transport.property, transport.instance, result.verdict});
    }

    return decided;
}

const Decided* find(const std::vector<Decided>& decided,
                    const std::string& propertySuffix,
                    const std::string& instanceSuffix) {
    auto endsWith = [](const std::string& s, const std::string& suffix) {
        return s.size() >= suffix.size() &&
               s.compare(s.size() - suffix.size(), suffix.size(), suffix) == 0;
    };
    for (const auto& d : decided)
        if (endsWith(d.property, propertySuffix) &&
            endsWith(d.instance, instanceSuffix))
            return &d;
    return nullptr;
}

void testBounded() {
    auto decided = proveAll("");
    check(decided.size() == 2, "two properties reached a child");

    const auto* held = find(decided, "p_reset", "u_c1");
    check(held != nullptr && held->verdict == Verdict::ProvedWithBound,
          "an property about the child's output is discharged on the child "
          "alone");

    // Not a disappointment: the child zeroes its output under reset, so this
    // property needs an environment assumption the parent was providing.
    const auto* refuted = find(decided, "p_local", "u_c0");
    check(refuted != nullptr && refuted->verdict == Verdict::Refuted,
          "an property that needs the parent's context is refuted, not "
          "quietly passed");
}

void testUnbounded() {
    auto decided = proveAll("k-induction");

    const auto* held = find(decided, "p_reset", "u_c1");
    check(held != nullptr && held->verdict == Verdict::Proved,
          "the same property is proved without a bound by k-induction");
}

// A monitor whose atoms were not re-rooted refers to signals the child does
// not have. Those come out as free inputs and the property fails -- silently,
// with no diagnostic. This is worth a test because it cost a real debugging
// session: the design root is `$root', and the top module's signals live one
// level below it.
void testRerootingIsChecked() {
    ElaborateOptions options;
    options.files.push_back(writeTemp("chain", design));
    options.top = "child";
    options.verbosity = 0;

    auto child = ElaboratedDesign::elaborate(options);

    check(child.topInstance() != child.top(),
          "the top instance is not the design root");
    check(child.topInstance().find("child") != std::string::npos,
          "the top instance names the top module");
}

// Does an assumption actually bite?
//
// Everything modular in this project rests on it. `p_local' -- `go |=> mid' --
// is refuted at u_c0 above, and refuted for a reason: the child zeroes its
// output under reset and the parent was the one keeping reset inactive. Hand
// the child that missing piece and the same property must be discharged.
//
// The test is worth its length because the failure mode is invisible. An
// assumption that is spliced in but constrains nothing changes no verdict
// that a missing assumption would not also explain, so a broken
// implementation looks exactly like an honest refutation -- and every
// entailment and closure number in the evaluation would be quietly wrong.
const char* environmentDesign = R"(
    module child(input clk, input rst_n, input logic v_i, output logic v_o);
      always_ff @(posedge clk) v_o <= (!rst_n) ? 1'b0 : v_i;
    endmodule

    module parent(input clk, input rst_n, input logic go, output logic done);
      logic mid;
      child u_c0(.clk(clk), .rst_n(rst_n), .v_i(go),  .v_o(mid));
      p_local: assert property (@(posedge clk) go |=> mid);
      p_env:   assert property (@(posedge clk) rst_n);
    endmodule
  )";

void testAnAssumptionChangesTheVerdict() {
    ElaborateOptions options;
    options.files.push_back(writeTemp("environment", environmentDesign));
    options.top = "parent";
    options.verbosity = 0;

    auto parent = ElaboratedDesign::elaborate(options);
    auto monitors = veval::automaton::monitors(parent.transitionSystem(),
                                               parent.messageHandler());
    auto edges = veval::transport::connectionMap(parent.transitionSystem());
    auto aliases = veval::transport::signalAliases(parent.transitionSystem());
    auto transports = veval::transport::transportAll(monitors, edges, aliases);

    const veval::transport::Transport* target = nullptr;
    const veval::transport::Transport* environment = nullptr;
    for (const auto& candidate : transports) {
        if (candidate.result == veval::transport::TransportResult::Blocked)
            continue;
        if (candidate.property.find("p_local") != std::string::npos)
            target = &candidate;
        if (candidate.property.find("p_env") != std::string::npos)
            environment = &candidate;
    }

    check(target != nullptr && environment != nullptr,
          "both the property and the environment constraint reach the child");
    if (target == nullptr || environment == nullptr) return;

    auto childOptions = options;
    childOptions.top = target->module;
    auto child = ElaboratedDesign::elaborate(childOptions);
    auto scope = child.topInstance();

    veval::prove::ProveOptions proveOptions;
    proveOptions.bound = 10;
    proveOptions.verbosity = 0;

    auto rerooted = veval::transport::rerootToChild(*target, scope);

    auto without = veval::prove::prove(child, rerooted, proveOptions);
    check(without.verdict == Verdict::Refuted,
          "without the environment constraint the property is refuted");

    std::vector<veval::automaton::Monitor> given{
        veval::transport::rerootToChild(*environment, scope)};
    auto with = veval::prove::prove(child, rerooted, proveOptions, given);
    check(with.verdict == Verdict::ProvedWithBound,
          "with it the SAME property is discharged -- so an assumption "
          "constrains the search rather than being spliced in and ignored");
}

// A child whose parameters the parent overrides. Elaborated on its own the
// module has three stages; as instantiated it has five, and a property about
// the output is a different property against each. Nothing about the ports
// or the property says so -- `q' is one bit wide either way -- so this is the
// case where a wrong answer would look exactly like a right one.
const char* parameterisedDesign = R"(
    module shifter #(parameter int N = 3)
                   (input clk, input rst_n, input logic d, output logic q);
      logic [N-1:0] stages;
      always_ff @(posedge clk)
        stages <= (!rst_n) ? '0 : {stages[N-2:0], d};
      assign q = stages[N-1];
    endmodule

    module top(input clk, input rst_n, input logic go, output logic done);
      shifter #(.N(5)) u_shift(.clk(clk), .rst_n(rst_n), .d(go), .q(done));
      p_reset: assert property (@(posedge clk) !rst_n |=> !done);
    endmodule
  )";

void testChildKeepsTheInstancesParameters() {
    ElaborateOptions options;
    options.files.push_back(writeTemp("parameterised", parameterisedDesign));
    options.top = "top";
    options.verbosity = 0;

    auto parent = ElaboratedDesign::elaborate(options);
    auto monitors = veval::automaton::monitors(parent.transitionSystem(),
                                               parent.messageHandler());
    auto edges = veval::transport::connectionMap(parent.transitionSystem());
    auto aliases = veval::transport::signalAliases(parent.transitionSystem());
    auto transports = veval::transport::transportAll(monitors, edges, aliases);

    const veval::transport::Transport* transport = nullptr;
    for (const auto& candidate : transports)
        if (candidate.result != veval::transport::TransportResult::Blocked)
            transport = &candidate;

    check(transport != nullptr, "the property reaches the parameterised child");
    if (transport == nullptr) return;

    check(!transport->edge->parameters.empty(),
          "and the edge carries the parameters the instance was given");

    bool sawN = false;
    for (const auto& parameter : transport->edge->parameters)
        if (parameter.first == "N" && parameter.second == "5") sawN = true;
    check(sawN, "with the parent's value, not the module's default");

    auto built = veval::frontend::harness(options, transport->module,
                                          transport->edge->parameters, "/tmp");
    auto child = ElaboratedDesign::elaborate(built.options);
    auto childScope = child.top() + '.' + built.instancePath;

    // The check that would have caught the wrong module. It has to pass now:
    // if it does not, the harness did not carry the parameters across.
    auto mismatch = veval::transport::elaborationMismatch(
        parent.transitionSystem(), *transport->edge, child.transitionSystem(),
        childScope);
    check(mismatch.empty(),
          "the harness elaboration is the same module as the instance");

    veval::prove::ProveOptions proveOptions;
    proveOptions.bound = 10;
    proveOptions.verbosity = 0;

    auto rerooted = veval::transport::rerootToChild(*transport, childScope);
    auto result = veval::prove::prove(child, rerooted, proveOptions);
    check(result.verdict == Verdict::ProvedWithBound,
          "and the property is discharged against it");

    std::remove(built.file.c_str());
}

// The same design, elaborated the naive way. This is not a test of a feature
// -- it is a test that the guard fires, because for two months the tool would
// have answered this confidently and wrongly.
void testDefaultParametersAreRefused() {
    ElaborateOptions options;
    options.files.push_back(writeTemp("parameterised", parameterisedDesign));
    options.top = "top";
    options.verbosity = 0;

    auto parent = ElaboratedDesign::elaborate(options);
    auto edges = veval::transport::connectionMap(parent.transitionSystem());

    const veval::transport::InstanceEdge* edge = nullptr;
    for (const auto& candidate : edges)
        if (candidate.module.find("shifter") != std::string::npos)
            edge = &candidate;
    check(edge != nullptr, "the shifter instance is in the connection map");
    if (edge == nullptr) return;

    auto naive = options;
    naive.top = "shifter";
    auto child = ElaboratedDesign::elaborate(naive);

    auto mismatch = veval::transport::elaborationMismatch(
        parent.transitionSystem(), *edge, child.transitionSystem(),
        child.topInstance());
    check(!mismatch.empty(),
          "elaborating the child without its parameters is caught, not "
          "silently accepted");
}

// Does `prove' feed an instance its OWN environment constraints, from BOTH
// sources? (TODO.md 5; PLAN-2-tool T1.)
//
// The corpus is test/tools/assume_unit.sv rather than a string in this file,
// and deliberately: its control shape is copied from the systolic PE's
// accumulator, and the whole lesson of register_shapes.sv is that an invented
// shape certifies a detector that finds nothing on real RTL. The file's
// header says where each line came from.
//
// Four directions, because two is not enough. "Refuted without, proved with"
// would pass on an implementation that fed only the author's `assume' and
// ignored the direction-derived one, or the reverse -- and either half alone
// is what the systolic boundary would have needed and not got. So each source
// is withheld in turn and must, on its own, be insufficient.
//
// The criterion under test is the shipped one: usableAsAssumption() is what
// runProve calls, so this cannot drift from the product.
const char* assumeCorpus() {
    // __FILE__ is absolute -- cmake hands the compiler
    // ${CMAKE_CURRENT_SOURCE_DIR}/src/prove/test_monitor_proof.cpp -- so the
    // repository root is three components up, and the corpus is found whatever
    // directory ctest happens to run in.
    static std::string path = [] {
        std::string here = __FILE__;
        for (int up = 0; up < 3; up++) {
            auto slash = here.rfind('/');
            if (slash == std::string::npos) break;
            here.resize(slash);
        }
        return here + "/test/tools/assume_unit.sv";
    }();
    return path.c_str();
}

void testProveFeedsBothAssumeSources() {
    ElaborateOptions options;
    options.files.push_back(assumeCorpus());
    options.top = "assume_unit";
    options.verbosity = 0;

    auto parent = ElaboratedDesign::elaborate(options);
    auto monitors = veval::automaton::monitors(parent.transitionSystem(),
                                               parent.messageHandler());
    auto edges = veval::transport::connectionMap(parent.transitionSystem());
    auto aliases = veval::transport::signalAliases(parent.transitionSystem());
    // This test exercises the split-placement method: the reader receives a
    // direction-derived premise. Single-path placement leaves that property
    // at its parent, and an unplaced copy must not be consumed as a premise.
    const bool savedPlacement = veval::transport::singlePathPlacement;
    veval::transport::singlePathPlacement = false;
    auto transports = veval::transport::transportAll(monitors, edges, aliases);
    veval::transport::singlePathPlacement = savedPlacement;

    const veval::transport::Transport* obligation = nullptr;
    const veval::transport::Transport* authored = nullptr;   // source A
    const veval::transport::Transport* directional = nullptr;  // source B
    for (const auto& candidate : transports) {
        if (candidate.instance.find("u_pe") == std::string::npos) continue;
        if (candidate.property.find("p_accumulate") != std::string::npos)
            obligation = &candidate;
        if (candidate.property.find("a_no_reset") != std::string::npos)
            authored = &candidate;
        if (candidate.property.find("p_clear_not_streaming") !=
            std::string::npos)
            directional = &candidate;
    }

    check(obligation != nullptr && authored != nullptr &&
              directional != nullptr,
          "all three boundary properties land on the accumulator");
    if (obligation == nullptr || authored == nullptr || directional == nullptr)
        return;

    // The classification itself, before any proving: the two sources are
    // distinct, and the obligation is neither.
    check(authored->isAssumption && veval::transport::usableAsAssumption(*authored),
          "the author's `assume' is usable as an assumption (source A)");
    check(!directional->isAssumption && directional->isAssumptionHere &&
              veval::transport::usableAsAssumption(*directional),
          "a boundary `assert' over signals the child only receives is too "
          "(source B), and it is NOT source A");
    check(!veval::transport::usableAsAssumption(*obligation),
          "the property over the child's output is an obligation, not an "
          "assumption");

    veval::prove::ProveOptions proveOptions;
    proveOptions.bound = 10;
    proveOptions.verbosity = 0;

    // A fresh elaboration per attempt: prove() splices into the transition
    // system, so a design carries one question and no more.
    auto attempt = [&](bool withA, bool withB) {
        auto childOptions = options;
        childOptions.top = obligation->module;
        auto child = ElaboratedDesign::elaborate(childOptions);
        auto scope = child.topInstance();

        std::vector<veval::automaton::Monitor> given;
        if (withA)
            given.push_back(veval::transport::rerootToChild(*authored, scope));
        if (withB)
            given.push_back(
                veval::transport::rerootToChild(*directional, scope));

        auto rerooted = veval::transport::rerootToChild(*obligation, scope);
        return veval::prove::prove(child, rerooted, proveOptions, given)
            .verdict;
    };

    check(attempt(false, false) == Verdict::Refuted,
          "with no environment at all the accumulator property is refuted -- "
          "this is the systolic 109/109");
    check(attempt(true, false) == Verdict::Refuted,
          "the author's `assume' alone does not suffice: clear_accumulator is "
          "still free");
    check(attempt(false, true) == Verdict::Refuted,
          "the direction-derived constraint alone does not suffice: rst is "
          "still free");
    check(attempt(true, true) == Verdict::ProvedWithBound,
          "fed BOTH sources the same property is discharged on the module "
          "alone");
}

// --- THE DROPPED-PREMISE GUARD ----------------------------------------------
//
// The engine can lose a premise. A proof that lost one stands; a REFUTATION
// that lost one is a trace the premise forbids, presented in the same words
// as a real counterexample -- which invalidated the 2026-08-04 decoder
// counterfactual round and had it redone. src/prove/MonitorProof.cpp refuses
// to record such an answer; this is what says the refusal happens, and, just
// as importantly, that it does NOT happen to anything else.
//
// The corpus is test/tools/dropped_assumption_unit.sv, which carries the
// shape that bit us (`a |=> b') and, as a control, the same guarantee in a
// shape the engine keeps. Its header states each known answer and where it
// came from.

const char* corpusPath(const char* name) {
    // __FILE__ is absolute -- cmake hands the compiler
    // ${CMAKE_CURRENT_SOURCE_DIR}/src/prove/test_monitor_proof.cpp -- so the
    // repository root is three components up, and the corpus is found
    // whatever directory ctest happens to run in.
    static std::string root = [] {
        std::string here = __FILE__;
        for (int up = 0; up < 3; up++) {
            auto slash = here.rfind('/');
            if (slash == std::string::npos) break;
            here.resize(slash);
        }
        return here;
    }();
    static std::string path;
    path = root + "/test/tools/" + name;
    return path.c_str();
}

// One landing of the dropped-assumption corpus, decided on the child alone.
//
// `withAssumption' is what makes the difference measurable: the same
// obligation, the same child, the same engine, and only the premise withheld.
// `inject' asks prove() to splice the assumption and then leave out the
// invariant conjunct that forbids its error line -- a premise LOST rather
// than withheld, which is the condition the witness audit exists for and
// which no engine this project links produces on its own.
veval::prove::ProofResult decideDroppedCorpus(const char* top,
                                              const char* obligationName,
                                              const std::string& engine,
                                              bool withAssumption,
                                              bool inject) {
    ElaborateOptions options;
    options.files.push_back(corpusPath("dropped_assumption_unit.sv"));
    options.top = top;
    options.verbosity = 0;

    auto parent = ElaboratedDesign::elaborate(options);
    auto monitors =
        veval::automaton::monitors(parent.transitionSystem(),
                                   parent.messageHandler());
    auto edges = veval::transport::connectionMap(parent.transitionSystem());
    auto aliases = veval::transport::signalAliases(parent.transitionSystem());
    auto transports = veval::transport::transportAll(monitors, edges, aliases);

    const veval::transport::Transport* obligation = nullptr;
    for (const auto& candidate : transports)
        if (candidate.property.find(obligationName) != std::string::npos)
            obligation = &candidate;
    if (obligation == nullptr) return {};

    auto childOptions = options;
    childOptions.top = obligation->module;
    auto child = ElaboratedDesign::elaborate(childOptions);
    auto scope = child.topInstance();

    std::vector<veval::automaton::Monitor> given;
    if (withAssumption)
        for (const auto& other : transports) {
            if (other.instance != obligation->instance) continue;
            if (!veval::transport::usableAsAssumption(other)) continue;
            given.push_back(veval::transport::rerootToChild(other, scope));
        }

    veval::prove::ProveOptions proveOptions;
    proveOptions.bound = 6;
    proveOptions.engine = engine;
    proveOptions.verbosity = 0;

    auto rerooted = veval::transport::rerootToChild(*obligation, scope);
    if (inject) setenv("VEVAL_INJECT_DROPPED_PREMISE", "1", 1);
    auto result = veval::prove::prove(child, rerooted, proveOptions, given);
    if (inject) unsetenv("VEVAL_INJECT_DROPPED_PREMISE");
    return result;
}

bool saysDroppedPremise(const veval::prove::ProofResult& result) {
    return result.detail.find("DROPPED PREMISE") != std::string::npos;
}

void testDroppedPremiseGuard() {
    // --- 1. the shape test, against the engine's own answer -----------------
    //
    // Checked here rather than only in the corpus header, because it is the
    // premise of everything below: the warning the product route prints is
    // only worth printing if this predicate agrees with what the engine
    // actually does with the two sentences. The engine's answers are in the
    // corpus header, produced by the vendored ebmc on this very file.
    ElaborateOptions options;
    options.files.push_back(corpusPath("dropped_assumption_unit.sv"));
    options.verbosity = 0;

    auto shapeOf = [&](const char* top, const char* label) {
        auto local = options;
        local.top = top;
        auto design = ElaboratedDesign::elaborate(local);
        auto set = veval::automaton::monitors(design.transitionSystem(),
                                              design.messageHandler());
        for (const auto& monitor : set.monitors)
            if (monitor.property.find(label) != std::string::npos)
                return veval::automaton::engineDropsAsAssumption(
                    monitor.sourceProperty);
        check(false, std::string("the corpus states `") + label + "'");
        return false;
    };

    check(shapeOf("dropped_assumption_unit", "asm_next"),
          "`a |=> b' is recognised as a shape the vendored engine drops -- "
          "which is what it does with it: UNSUPPORTED under k-induction");
    check(!shapeOf("supported_assumption_unit", "asm_now"),
          "`a |-> b' is not, and is not warned about -- the engine says "
          "ASSUMED and uses it");

    // --- 2. the adversarial half: supported paths are untouched -------------
    //
    // FIRST, and deliberately so. A guard that fires on everything is not a
    // guard, and the whole value of splicing assumptions as automata is that
    // these three engines keep a premise the SVA route would throw away.
    // Every one of these verdicts must survive the guard unchanged.
    for (const char* engine : {"k-induction", "bdd", "new-ic3"}) {
        auto kept = decideDroppedCorpus("dropped_assumption_unit",
                                        "p_lockstep", engine, true, false);
        check((kept.verdict == Verdict::Proved ||
               kept.verdict == Verdict::ProvedWithBound) &&
                  !saysDroppedPremise(kept),
              std::string("the dropped SHAPE is still proved through veval's "
                          "own path under ") +
                  engine + ", and the guard says nothing");
        check(kept.assumptionsInForce.size() == 1 &&
                  kept.assumptionsDropped.empty(),
              std::string("the kept attempt records its one assumption in "
                          "force under ") +
                  engine);

        auto control = decideDroppedCorpus("supported_assumption_unit",
                                           "p_passthrough", engine, true,
                                           false);
        check((control.verdict == Verdict::Proved ||
               control.verdict == Verdict::ProvedWithBound) &&
                  !saysDroppedPremise(control),
              std::string("the control shape is proved under ") + engine +
                  " and the guard says nothing about it either");
    }

    // A REFUTATION THAT IS REAL stays a refutation. Nothing was granted, so
    // nothing could have been dropped, and a guard that quietly turned this
    // into `unknown' would erase the tool's own findings.
    auto bare = decideDroppedCorpus("dropped_assumption_unit", "p_lockstep",
                                    "k-induction", false, false);
    check(bare.verdict == Verdict::Refuted && !saysDroppedPremise(bare),
          "with no premise granted the same obligation is refuted, and the "
          "guard leaves a genuine counterexample alone");

    // --- 3. the guard fires when a premise is actually lost -----------------
    //
    // THE WITNESS AUDIT. The premise is granted and counted, and only the
    // invariant conjunct is withheld, so the engine produces a real
    // counterexample that the premise forbids -- exactly what a dropped
    // assumption produces. It must not be recorded as a refutation, and the
    // reason must NAME the assumption: `unknown' with no name is what sent
    // the decoder round back to be redone.
    auto lost = decideDroppedCorpus("dropped_assumption_unit", "p_lockstep",
                                    "k-induction", true, true);
    check(lost.verdict != Verdict::Refuted,
          "a counterexample that violates a granted premise is NOT recorded "
          "as a refutation");
    check(lost.verdict == Verdict::Inconclusive && saysDroppedPremise(lost),
          "it is recorded `unknown', under a reason that says DROPPED "
          "PREMISE");
    check(lost.detail.find("asm_next") != std::string::npos,
          "and the reason names the assumption that was lost, not merely "
          "that one was");
    check(lost.counterexampleAt < 0,
          "and the withdrawn counterexample is not left behind as evidence");
    check(lost.assumptionsInForce.empty() &&
              lost.assumptionsDropped.size() == 1 &&
              lost.assumptionsDropped.front().find("asm_next") !=
                  std::string::npos,
          "the witness audit moves the named lost assumption from in-force "
          "to dropped");

    // THE WITNESS-FREE REFUTATION. `--ic3' refutes this same question -- the
    // one the other three engines prove -- and hands back no trace, so the
    // audit above has nothing to check it against. An answer that cannot be
    // checked is not recorded either.
    auto blind = decideDroppedCorpus("dropped_assumption_unit", "p_lockstep",
                                     "ic3", true, false);
    check(blind.verdict != Verdict::Refuted,
          "a refutation with no counterexample trace, on an attempt holding "
          "premises, is not recorded as a refutation");
    check(blind.verdict == Verdict::Inconclusive && saysDroppedPremise(blind),
          "it is recorded `unknown' under the same DROPPED PREMISE reason");
    check(blind.assumptionsInForce.empty() &&
              blind.assumptionsDropped.size() == 1,
          "a witness-free refutation leaves no assumption certified in force");
}

void testAssumptionAuditLedgerRoundTrip() {
    veval::transport::ProofLine line;
    line.status = "proved";
    line.detail = "k-induction";
    line.seconds = 1.25;
    line.peakRssKb = 4096;
    line.assumptionsInForce = {"spec.assume_a", "spec.assume_b"};
    line.assumptionsDropped = {"spec.assume_c"};
    veval::prove::VerdictMap written;
    written[veval::transport::proofKey("top.u_leaf", "spec.p")] = line;

    std::ostringstream text;
    veval::prove::writeVerdicts(written, text);
    check(text.str().find("\"peak_rss_kb\"") <
              text.str().find("\"assumptions_in_force\""),
          "assumption audit keys are appended after the existing verdict keys");
    std::istringstream input(text.str());
    const auto read = veval::prove::readVerdicts(input);
    const auto got = read.find(
        veval::transport::proofKey("top.u_leaf", "spec.p"));
    check(got != read.end() &&
              got->second.assumptionsInForce == line.assumptionsInForce &&
              got->second.assumptionsDropped == line.assumptionsDropped,
          "verdict JSON preserves in-force and dropped assumption names");
}

// WHICH INSTANCE IS THE DESIGN ENTIRE (Leiqi, the refinement round).
//
// A landing on it is not attempted -- that is the monolithic proof, the
// baseline this tool is measured against -- so getting the answer wrong in
// either direction is expensive: name the wrong instance and a real module's
// obligations are silently skipped; name none and the run spends its clock
// failing at the whole design.
//
// Two shapes, and the point of the second is that the rule is STRUCTURAL. The
// wrapper's child is called `u_dut' in both, because every specification
// wrapper in this repository calls it that; in the second design the top is
// not a wrapper -- it has a second child and logic of its own -- and no
// instance in it is the design entire, whatever it is called.
const char* wrapperDesign = R"(
    module leaf(input clk, input logic d, output logic q);
      always_ff @(posedge clk) q <= d;
    endmodule

    module dut(input clk, input logic d, output logic q);
      leaf u_leaf(.clk(clk), .d(d), .q(q));
    endmodule

    module wrapper_spec(input clk, input logic d, output logic q);
      dut u_dut(.clk(clk), .d(d), .q(q));
    endmodule
  )";

const char* twoChildDesign = R"(
    module leaf(input clk, input logic d, output logic q);
      always_ff @(posedge clk) q <= d;
    endmodule

    module dut(input clk, input logic d, output logic q);
      leaf u_leaf(.clk(clk), .d(d), .q(q));
    endmodule

    module wrapper_spec(input clk, input logic d, output logic q);
      logic mid;
      dut u_dut(.clk(clk), .d(d), .q(mid));
      leaf u_dut_too(.clk(clk), .d(mid), .q(q));
    endmodule
  )";

std::vector<veval::transport::InstanceEdge> edgesOf(const char* text,
                                                    const char* name) {
    ElaborateOptions options;
    options.files.push_back(writeTemp(name, text));
    options.top = "wrapper_spec";
    options.verbosity = 0;
    auto design = ElaboratedDesign::elaborate(options);
    return veval::transport::connectionMap(design.transitionSystem());
}

void testWholeDesignInstanceIsStructural() {
    auto wrapped = edgesOf(wrapperDesign, "wrapper");
    check(veval::prove::wholeDesignInstance(wrapped) == "wrapper_spec.u_dut",
          "the sole instance one level below the top is the design entire");

    // The instance one level further down is a module INSIDE the design, and
    // it is exactly the kind of obligation the tool exists to take on.
    bool sawLeaf = false;
    for (const auto& edge : wrapped)
        if (edge.instance == "wrapper_spec.u_dut.u_leaf") sawLeaf = true;
    check(sawLeaf && veval::prove::wholeDesignInstance(wrapped) !=
                         "wrapper_spec.u_dut.u_leaf",
          "and a module inside it is not, however few instances there are");

    auto twoChildren = edgesOf(twoChildDesign, "two_child");
    check(veval::prove::wholeDesignInstance(twoChildren).empty(),
          "a top with two children is not a specification wrapper, so none "
          "of its children is the design entire -- not even the one called "
          "`u_dut'");
}

}  // namespace

int main() {
    // Reads the connection map and nothing else, so it needs no monitor and
    // therefore no Spot.
    testWholeDesignInstanceIsStructural();
    testEnvironmentProfiles();
    testAssumptionAuditLedgerRoundTrip();

    if (!haveSpot()) {
        std::cout << "SKIP -- ltl2tgba not on PATH; install Spot to run the "
                     "rest of these tests\n";
        return failures == 0 ? 0 : 1;
    }

    testBounded();
    testUnbounded();
    testRerootingIsChecked();
    testAnAssumptionChangesTheVerdict();
    testProveFeedsBothAssumeSources();
    testDroppedPremiseGuard();
    testChildKeepsTheInstancesParameters();
    testDefaultParametersAreRefused();

    std::cout << (failures == 0 ? "PASS" : "FAIL") << " -- " << failures
              << " failure(s)\n";
    return failures == 0 ? 0 : 1;
}
