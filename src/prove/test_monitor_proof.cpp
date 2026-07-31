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

}  // namespace

int main() {
    if (!haveSpot()) {
        std::cout << "SKIP -- ltl2tgba not on PATH; install Spot to run these "
                     "tests\n";
        return 0;
    }

    testBounded();
    testUnbounded();
    testRerootingIsChecked();
    testAnAssumptionChangesTheVerdict();
    testChildKeepsTheInstancesParameters();
    testDefaultParametersAreRefused();

    std::cout << (failures == 0 ? "PASS" : "FAIL") << " -- " << failures
              << " failure(s)\n";
    return failures == 0 ? 0 : 1;
}
