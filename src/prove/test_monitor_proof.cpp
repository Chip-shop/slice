// Spec tests for the whole chain: state a property at a parent's boundary,
// transport it down an edge, and decide it against the child ALONE.
//
// The child is elaborated on its own, from its own source, with free inputs.
// That is the claim being tested -- not that the obligation holds somewhere,
// but that it can be discharged without the parent in the elaboration.
//
// Needs Spot's ltl2tgba to build a monitor at all; these skip without it.

#include <cstdlib>
#include <fstream>
#include <iostream>
#include <string>
#include <vector>

#include "../automaton/BuechiMonitor.h"
#include "../frontend/ElaboratedDesign.h"
#include "../transport/ConnectionMap.h"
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
// child cannot know on its own. Both are useful: one shows an obligation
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
    auto transports = veval::transport::transportAll(monitors, edges);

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
    check(decided.size() == 2, "two obligations reached a child");

    const auto* held = find(decided, "p_reset", "u_c1");
    check(held != nullptr && held->verdict == Verdict::ProvedWithBound,
          "an obligation about the child's output is discharged on the child "
          "alone");

    // Not a disappointment: the child zeroes its output under reset, so this
    // obligation needs an environment assumption the parent was providing.
    const auto* refuted = find(decided, "p_local", "u_c0");
    check(refuted != nullptr && refuted->verdict == Verdict::Refuted,
          "an obligation that needs the parent's context is refuted, not "
          "quietly passed");
}

void testUnbounded() {
    auto decided = proveAll("k-induction");

    const auto* held = find(decided, "p_reset", "u_c1");
    check(held != nullptr && held->verdict == Verdict::Proved,
          "the same obligation is proved without a bound by k-induction");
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

    std::cout << (failures == 0 ? "PASS" : "FAIL") << " -- " << failures
              << " failure(s)\n";
    return failures == 0 ? 0 : 1;
}
