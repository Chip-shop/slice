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
#include <string>
#include <vector>

#include "../automaton/BuechiMonitor.h"
#include "../frontend/ElaboratedDesign.h"
#include "../transport/ConnectionMap.h"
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
        if (transport.result == veval::transport::TransportResult::Blocked)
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

    check(!transport->edge.parameters.empty(),
          "and the edge carries the parameters the instance was given");

    bool sawN = false;
    for (const auto& parameter : transport->edge.parameters)
        if (parameter.first == "N" && parameter.second == "5") sawN = true;
    check(sawN, "with the parent's value, not the module's default");

    auto built = veval::frontend::harness(options, transport->module,
                                          transport->edge.parameters, "/tmp");
    auto child = ElaboratedDesign::elaborate(built.options);
    auto childScope = child.top() + '.' + built.instancePath;

    // The check that would have caught the wrong module. It has to pass now:
    // if it does not, the harness did not carry the parameters across.
    auto mismatch = veval::transport::elaborationMismatch(
        parent.transitionSystem(), transport->edge, child.transitionSystem(),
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
    auto transports = veval::transport::transportAll(monitors, edges, aliases);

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
    testChildKeepsTheInstancesParameters();
    testDefaultParametersAreRefused();

    std::cout << (failures == 0 ? "PASS" : "FAIL") << " -- " << failures
              << " failure(s)\n";
    return failures == 0 ? 0 : 1;
}
