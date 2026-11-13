// Spec tests for transport. The properties under test are the ones that make
// a transported property trustworthy: that a property lands on the child it
// is actually about and nowhere else, that a signal is only substituted when
// the child really sees all of it, and that the automaton comes through
// unchanged apart from its atoms.
//
// Building a monitor shells out to Spot's ltl2tgba. When it is not on PATH
// these tests skip rather than fail: Spot is GPL-3 and deliberately not part
// of this repository, so a checkout without it is a normal state.
// Row-memory checks reuse test/tools/discharge_unit.sv unchanged. Its saved
// JSON baseline was emitted by build-before with --placement split --json.

#include <algorithm>
#include <cstdlib>
#include <fstream>
#include <iostream>
#include <sstream>
#include <string>
#include <vector>

#include <util/format_expr.h>
#include <util/namespace.h>

#include <ebmc/transition_system.h>
#include <trans-word-level/next_symbol.h>

#include "../../src/sva/PropertyMonitor.h"
#include "../../src/frontend/ElaboratedDesign.h"
#include "../../src/lowering/ConnectionMap.h"
#include "../../src/lowering/HierarchyGraph.h"
#include "../../src/lowering/CorrespondenceReport.h"
#include "../../src/lowering/AssumptionDependencies.h"
#include "../../src/lowering/GeneratedSpecs.h"
#include "../../src/lowering/PropertyLowering.h"

using veval::frontend::ElaborateOptions;
using veval::frontend::ElaboratedDesign;
using veval::lowering::PropertyLanding;
using veval::lowering::LoweringCoverage;
using veval::lowering::AssumeGrade;
using veval::lowering::assumeGrade;
using veval::lowering::kNoPortBinding;
using veval::lowering::usableAsAssumption;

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

bool haveSpot() { return std::system("ltl2tgba --version >/dev/null 2>&1") == 0; }

std::string writeTemp(const std::string& name, const std::string& text) {
    auto path = std::string("/tmp/veval_transport_") + name + ".sv";
    std::ofstream out(path);
    out << text;
    return path;
}

std::vector<PropertyLanding> transportsOf(const std::string& name,
                                    const std::string& source,
                                    const std::string& top) {
    ElaborateOptions options;
    options.files.push_back(writeTemp(name, source));
    options.top = top;
    options.verbosity = 0;

    auto design = ElaboratedDesign::elaborate(options);
    auto monitors = veval::sva::monitors(design.transitionSystem(),
                                               design.messageHandler());
    auto edges = veval::lowering::connectionMap(design.transitionSystem());
    auto aliases = veval::lowering::signalAliases(design.transitionSystem());
    return veval::lowering::lowerProperties(monitors, edges, aliases);
}

const PropertyLanding* find(const std::vector<PropertyLanding>& transports,
                      const std::string& propertySuffix,
                      const std::string& instanceSuffix) {
    auto endsWith = [](const std::string& s, const std::string& suffix) {
        return s.size() >= suffix.size() &&
               s.compare(s.size() - suffix.size(), suffix.size(), suffix) == 0;
    };
    for (const auto& transport : transports)
        if (endsWith(transport.property, propertySuffix) &&
            endsWith(transport.instance, instanceSuffix))
            return &transport;
    return nullptr;
}

std::string asString(const exprt& expr) {
    std::ostringstream out;
    out << format(expr);
    return veval::frontend::displayName(out.str());
}

// Two identical children in a chain. Each parent property is about exactly
// one of them, and transport should say so without being told.
const char* chainDesign = R"(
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

void testLandsOnTheRightChild() {
    auto transports = transportsOf("chain", chainDesign, "parent");
    check(transports.size() == 4, "two properties over two edges");

    struct Case {
        const char* property;
        const char* instance;
        LoweringCoverage expected;
        const char* what;
    };
    const Case cases[] = {
        {"p_reset", "u_c1", LoweringCoverage::Full,
         "a property about `done' transports to the child that drives it"},
        {"p_reset", "u_c0", LoweringCoverage::Blocked,
         "and is blocked at the child that does not"},
        {"p_local", "u_c0", LoweringCoverage::Full,
         "a property about `mid' transports to the child that produces it"},
        // D6 (SPEC-broadcast): PART ARRIVED. `mid' is this child's `v_i' and
        // genuinely gets here; `go' does not exist below the parent. Before
        // D6 that read `blocked', which said the property has nothing to do
        // with u_c1 -- false about it, and the same word the ledger uses for
        // the 424,376 coral records that really do have nothing to do with
        // their instance.
        {"p_local", "u_c1", LoweringCoverage::Partial,
         "and PART-ARRIVES at the child that only consumes it: `mid' is its "
         "own input, `go' is not there"},
    };

    for (const auto& c : cases) {
        const auto* transport = find(transports, c.property, c.instance);
        check(transport != nullptr && transport->result == c.expected, c.what);
    }

    // The two lists the classification is a function of, and the grade that
    // keeps the widening from reaching anything that stands on a landing.
    const auto* consumer = find(transports, "p_local", "u_c1");
    check(consumer != nullptr && consumer->arrived().size() == 1 &&
              consumer->dropped().size() == 1,
          "one signal arrived and one was dropped");
    check(consumer != nullptr && consumer->dropped().size() == 1 &&
              consumer->dropped()[0].reason == kNoPortBinding,
          "and the dropped one reads `no-port-binding': sigma has no entry "
          "for `go' at u_c1 at all");
    check(consumer != nullptr &&
              assumeGrade(*consumer) == AssumeGrade::Refused,
          "so its premise grade is REFUSED -- an atom with no binding cannot "
          "be dropped to weaken the sentence, only to change its subject");
    check(consumer != nullptr && !usableAsAssumption(*consumer) &&
              !consumer->roundTrips,
          "it is not usable as an assumption, and no monitor was certified "
          "for it");

    // ... and the landing that DID arrive whole is untouched by any of it.
    const auto* producer = find(transports, "p_local", "u_c0");
    check(producer != nullptr && producer->dropped().empty() &&
              assumeGrade(*producer) == AssumeGrade::ClaimedSyntactic,
          "the whole landing keeps an empty `dropped' and grades "
          "claimed-syntactic");
}

// Already-local is the third destination: neither a port mapping nor a
// refusal. It used to be present in the typed result and disappear in JSON,
// making downstream accounting unable to keep it out of the transport
// denominator without reimplementing the analysis.
void testAlreadyLocalIsInJson() {
    auto transports = transportsOf("already_local", R"(
        module child(input clk, input logic d, output logic q);
          always_ff @(posedge clk) q <= d;
        endmodule

        module top(input clk, input logic d, output logic q);
          child u_child(.clk(clk), .d(d), .q(q));
          p_inside: assert property (@(posedge clk) !u_child.q);
        endmodule
      )",
                                    "top");

    const auto* transport = find(transports, "p_inside", "u_child");
    bool typed = false;
    if (transport != nullptr)
        for (const auto& fate : transport->fates)
            if (fate.edge.kind ==
                veval::lowering::EdgeFact::Kind::AlreadyLocal)
                typed = true;
    check(typed, "a hierarchical observation is typed already-local");

    std::ostringstream json;
    veval::lowering::writeJson(transports, json);
    check(json.str().find("\"edge\": \"already-local\"") !=
              std::string::npos,
          "and the already-local destination is exported in JSON");
}

void testBlockedSaysWhy() {
    auto transports = transportsOf("chain", chainDesign, "parent");
    const auto* blocked = find(transports, "p_reset", "u_c0");
    if (blocked == nullptr) {
        check(false, "the blocked transport is found");
        return;
    }

    auto unreachable = blocked->unreachable();
    check(unreachable.size() == 1, "exactly one signal blocked the transport");
    check(!unreachable.empty() &&
              unreachable.front().find("done") != std::string::npos,
          "and it names `done', the signal that does not reach u_c0");
}

void testAtomsAreRenamedAndNothingElseIs() {
    auto transports = transportsOf("chain", chainDesign, "parent");
    const auto* full = find(transports, "p_reset", "u_c1");
    if (full == nullptr) {
        check(false, "the full transport is found");
        return;
    }

    auto error = asString(full->monitor.errorSignal);
    check(error.find("u_c1.v_o") != std::string::npos,
          "the child's port appears in the transported monitor");
    check(error.find("parent.done") == std::string::npos,
          "and the parent's signal no longer does");
    check(error.find("buechi::state") != std::string::npos,
          "the automaton's own state is left alone");

    // Same automaton, renamed alphabet: the states must not have moved.
    ElaborateOptions options;
    options.files.push_back(writeTemp("chain", chainDesign));
    options.top = "parent";
    options.verbosity = 0;
    auto design = ElaboratedDesign::elaborate(options);
    auto monitors = veval::sva::monitors(design.transitionSystem(),
                                               design.messageHandler());
    for (const auto& original : monitors.monitors) {
        if (original.property != full->property) continue;
        check(asString(original.init) == asString(full->monitor.init),
              "the initial state is unchanged by transport");
        check(original.isSafetyOnly() == full->monitor.isSafetyOnly(),
              "the acceptance kind is unchanged by transport");
    }
}

// A port that sees only some bits of a signal must not be substituted for the
// whole of it, or the transported property would quietly say something else.
void testSliceDoesNotSubstitute() {
    auto transports = transportsOf("slice", R"(
        module child(input clk, input logic [3:0] a, output logic hit);
          always_ff @(posedge clk) hit <= |a;
        endmodule

        module parent(input clk, input logic [7:0] w, output logic hit);
          child u(.clk(clk), .a(w[3:0]), .hit(hit));
          p_wide: assert property (@(posedge clk) (w == 8'hFF) |=> hit);
        endmodule
      )",
                                    "parent");

    const auto* transport = find(transports, "p_wide", "u");
    if (transport == nullptr) {
        check(false, "the sliced transport is found");
        return;
    }

    check(transport->result != LoweringCoverage::Full,
          "a property over a signal the child sees only part of is not full");

    bool sawSliceNote = false;
    for (const auto& fate : transport->fates)
        if (!fate.reached && fate.blockedBy.find("slice") != std::string::npos)
            sawSliceNote = true;
    check(sawSliceNote, "and the slice is named as the reason");
}

// A property whose signals pass through a wrapper before reaching the module
// that actually implements them. This is the ordinary case in real RTL and it
// is the one that decides whether transport is worth anything: the module
// small enough to verify quickly is rarely a direct child of the module whose
// boundary the specification talks about.
const char* nestedDesign = R"(
    module leaf(input clk, input rst_n, input logic d, output logic q);
      always_ff @(posedge clk) q <= (!rst_n) ? 1'b0 : d;
    endmodule

    module mid(input clk, input rst_n, input logic a, output logic b);
      leaf u_leaf(.clk(clk), .rst_n(rst_n), .d(a), .q(b));
    endmodule

    module top(input clk, input rst_n, input logic go, output logic done);
      mid u_mid(.clk(clk), .rst_n(rst_n), .a(go), .b(done));
      p_reset: assert property (@(posedge clk) !rst_n |=> !done);
    endmodule
  )";

void testReachesAGrandchild() {
    auto transports = transportsOf("nested", nestedDesign, "top");

    const auto* child = find(transports, "p_reset", "u_mid");
    check(child != nullptr && child->result == LoweringCoverage::Full,
          "a property reaches the child it is about");

    const auto* grandchild = find(transports, "p_reset", "u_mid.u_leaf");
    check(grandchild != nullptr && grandchild->result == LoweringCoverage::Full,
          "and keeps going, reaching the grandchild that implements it");
    check(grandchild != nullptr && grandchild->depth == 2,
          "which is two edges down, not one");

    // The grandchild's monitor must be named in the grandchild. Getting this
    // wrong does not fail loudly -- the atoms become free inputs and every
    // property comes back refuted with no diagnostic.
    if (grandchild != nullptr) {
        bool named = false;
        for (const auto& symbol : grandchild->monitor.atomSymbols())
            if (veval::frontend::displayName(
                    id2string(symbol.get_identifier()))
                    .find("u_mid.u_leaf.") != std::string::npos)
                named = true;
        check(named, "and its atoms are named in the grandchild");
    }

    // Reporting the same edge as blocked from the top and full from its own
    // parent would make the blocked count meaningless.
    std::size_t blockedAtLeaf = 0;
    for (const auto& transport : transports)
        if (transport.result == LoweringCoverage::Blocked &&
            transport.instance.find("u_leaf") != std::string::npos)
            blockedAtLeaf++;
    check(blockedAtLeaf == 0,
          "an edge the property did reach is not also reported blocked");
}

// A bus split among children. The interesting question is not whether the
// signal reaches the child -- part of it plainly does -- but whether the
// PROPERTY does, and that depends on which bits it reads.
//
// The offset arithmetic is what this is really guarding. Getting it wrong
// does not fail loudly: the property checks a different bit of the child
// and is perfectly provable, about the wrong thing.
const char* slicedDesign = R"(
    module kid(input clk, input rst, input logic [3:0] part, output logic q);
      always_ff @(posedge clk) q <= rst ? 1'b0 : |part;
    endmodule

    module top(input clk, input rst, input logic [7:0] bus, output logic q);
      kid u_kid(.clk(clk), .rst(rst), .part(bus[7:4]), .q(q));
      p_five:    assert property (@(posedge clk) rst |-> !bus[5]);
      p_seven:   assert property (@(posedge clk) rst |-> !bus[7]);
      p_outside: assert property (@(posedge clk) rst |-> !bus[2]);
    endmodule
  )";

void testSliceRebasesExactly() {
    auto transports = transportsOf("sliced", slicedDesign, "top");

    // bus[5] is part[1] and bus[7] is part[3], because the child receives
    // bus[7:4].
    struct Case { const char* property; const char* expected; };
    for (auto one : {Case{"p_five", "top.u_kid.part, 1"},
                     Case{"p_seven", "top.u_kid.part, 3"}}) {
        const auto* transport = find(transports, one.property, "u_kid");
        check(transport != nullptr &&
                  transport->result == LoweringCoverage::Full,
              std::string("a property reading inside the slice transports (") +
                  one.property + ")");
        if (transport == nullptr) continue;

        auto shown = asString(transport->monitor.errorSignal);
        check(shown.find(one.expected) != std::string::npos,
              std::string("and its bit index is rebased onto the port (") +
                  one.expected + ")");
    }

    // bus[2] is not in bus[7:4]. The child does not have that bit, so the
    // property is not about it and must not be carried.
    const auto* outside = find(transports, "p_outside", "u_kid");
    check(outside != nullptr && outside->result != LoweringCoverage::Full,
          "a property reading outside the slice is not carried");
}

// A port assembled from two pieces of one bundle. This is the ordinary shape
// on real RTL -- every partial binding into a PLENA datapath module is a
// concatenation, not a single slice -- and handling only the single-slice
// case carried almost nothing.
//
// A concatenation lists its operands most significant first, so the LAST one
// sits at the port's bit zero. Getting that backwards maps every read to the
// wrong half and fails silently.
const char* concatDesign = R"(
    module kid(input clk, input rst, input logic [3:0] part, output logic q);
      always_ff @(posedge clk) q <= rst ? 1'b0 : |part;
    endmodule

    module top(input clk, input rst, input logic [7:0] bus, output logic q);
      kid u_kid(.clk(clk), .rst(rst), .part({bus[6:5], bus[1:0]}), .q(q));
      p_b0: assert property (@(posedge clk) rst |-> !bus[0]);
      p_b6: assert property (@(posedge clk) rst |-> !bus[6]);
      p_b4: assert property (@(posedge clk) rst |-> !bus[4]);
    endmodule
  )";

void testConcatenatedSlices() {
    auto transports = transportsOf("concat", concatDesign, "top");

    // part[3:2] is bus[6:5] and part[1:0] is bus[1:0].
    struct Case { const char* property; const char* expected; };
    for (auto one : {Case{"p_b0", "top.u_kid.part, 0"},
                     Case{"p_b6", "top.u_kid.part, 3"}}) {
        const auto* transport = find(transports, one.property, "u_kid");
        check(transport != nullptr &&
                  transport->result == LoweringCoverage::Full,
              std::string("a read inside one of the pieces transports (") +
                  one.property + ")");
        if (transport == nullptr) continue;
        check(asString(transport->monitor.errorSignal).find(one.expected) !=
                  std::string::npos,
              std::string("and lands where the piece sits (") + one.expected +
                  ")");
    }

    const auto* gone = find(transports, "p_b4", "u_kid");
    check(gone != nullptr && gone->result != LoweringCoverage::Full,
          "a read of a bit neither piece carries is not carried");
}

// Does the PRODUCT print the bits the monitor was certified over?
//
// The monitor-level rebase has been tested since testSliceRebasesExactly;
// this is the other half, and it was broken the whole time. `sourceProperty'
// is what the product prints, and the rebase was applied to the automaton and
// not to it -- so a landing through a slice printed the PARENT's signal at
// the PARENT's bit bounds, under the label `equivalent'. Uncompilable against
// the module, and wrong about which bits it meant, in the one file the tool
// exists to produce.
//
// The corpus is test/tools/partial_unit.sv, whose two binding shapes are
// copied off real RTL and whose expected bit bounds are hand-computed in its
// header. Both directions are pinned: the single run prints, the sign
// extension does not.
std::string corpusPath(const char* name) {
    // __FILE__ is absolute (cmake passes ${CMAKE_CURRENT_SOURCE_DIR}/...), so
    // the repository root is three components up and the corpus is found
    // whatever directory ctest runs in.
    std::string here = __FILE__;
    for (int up = 0; up < 3; up++) {
        auto slash = here.rfind('/');
        if (slash == std::string::npos) break;
        here.resize(slash);
    }
    return here + "/test/tools/" + name;
}

std::string slurp(const std::string& path) {
    std::ifstream in(path);
    std::ostringstream text;
    text << in.rdbuf();
    return text.str();
}

std::size_t occurrences(const std::string& text, const std::string& needle) {
    std::size_t count = 0, at = 0;
    while ((at = text.find(needle, at)) != std::string::npos) count++, at++;
    return count;
}

void testRebasePrintsTheRightBits() {
    ElaborateOptions options;
    options.files.push_back(corpusPath("partial_unit.sv"));
    options.top = "partial_unit";
    options.verbosity = 0;

    auto design = ElaboratedDesign::elaborate(options);
    auto monitors = veval::sva::monitors(design.transitionSystem(),
                                               design.messageHandler());
    auto edges = veval::lowering::connectionMap(design.transitionSystem());
    auto aliases = veval::lowering::signalAliases(design.transitionSystem());
    auto transports =
        veval::lowering::lowerProperties(monitors, edges, aliases);

    const auto* high = find(transports, "p_lane_high", "u_lane2");
    const auto* low = find(transports, "p_lane_low", "u_lane2");
    const auto* ext = find(transports, "p_exp", "u_exp");
    check(high != nullptr && low != nullptr && ext != nullptr,
          "all three landings are present");
    if (high == nullptr || low == nullptr || ext == nullptr) return;

    check(high->rebasePrintable && low->rebasePrintable,
          "a single contiguous run is printable");
    check(ext->rebasePrintable,
          "T16 prints the exact low read despite an unrelated duplicate sign bit");

    std::string outDir = "/tmp/veval_modulespec_t2";
    namespacet ns(design.transitionSystem().symbol_table);
    veval::lowering::ModuleSpecOptions product;
    product.outDir = outDir;
    product.boundary = options.top;
    product.boundarySpecPath = corpusPath("partial_unit.sv");
    auto stats =
        veval::lowering::writeModuleSpecs(transports, aliases, ns, product);
    check(stats.tier1 == 3 && stats.tier2Partial == 0,
          "all three complete expressions are printed, with no Tier-2 partial");

    auto lane = slurp(outDir + "/lane_spec.sv");
    // Hand-computed in the corpus header: the run is portLo 0, sigLo 16,
    // width 8, so bundle bit 20 is port bit 4 and bundle bit 16 is port bit 0.
    check(lane.find("elem[7:4] != 4'b1111") != std::string::npos,
          "the read at offset 4 within the run prints as elem[7:4]");
    check(lane.find("elem[3:0] != 4'b0000") != std::string::npos,
          "the read at offset 0 within the run prints as elem[3:0]");
    // NOWHERE IN A SENTENCE. The parent's name does appear in the file, in
    // the provenance comments -- `from:' has always named the boundary
    // property, and D5's `route:' now names the (parent signal -> child
    // port) pairs the landing came down, which is the whole point of
    // printing a route. What must never happen is a PROPERTY that names it:
    // that would be a sentence about a signal this module does not have.
    std::string offending;
    for (std::string line, rest = lane; !rest.empty();) {
        const auto cut = rest.find('\n');
        line = rest.substr(0, cut);
        rest = cut == std::string::npos ? std::string() : rest.substr(cut + 1);
        const auto trimmed = line.find_first_not_of(" ");
        if (trimmed != std::string::npos &&
            line.compare(trimmed, 2, "//") == 0)
            continue;
        if (line.find("in_top_element") != std::string::npos) offending = line;
    }
    check(offending.empty(),
          "and the parent's name is in no line of the file that is not a "
          "provenance comment: " + offending);

    auto exponent = slurp(outDir + "/exp_add_spec.sv");
    check(exponent.find("exp_a[3:0] != 4'b0101") != std::string::npos,
          "T16 prints the original low-bit read, not a repeated sign copy");
    check(exponent.find("input logic signed [7:0] exp_a") != std::string::npos,
          "the actual signed DUT port retains its signed declaration");
    check(ext->roundTrips && ext->claimedRebases.front().segments.size() == 2,
          "the inverse check retains both recorded source-bit runs");
}

// Constant input bindings are design-stated contracts, not transported
// intent. The corpus copies PLENA's real `.stall(1'h0)' data-register shape
// three times so the product section, per-instance counter, and an instance
// with no broadcast landing are all pinned.
void testDesignStatedContractsInProduct() {
    ElaborateOptions options;
    options.files.push_back(corpusPath("constant_contract_unit.sv"));
    options.top = "constant_contract_unit";
    options.verbosity = 0;

    auto design = ElaboratedDesign::elaborate(options);
    auto monitors = veval::sva::monitors(design.transitionSystem(),
                                               design.messageHandler());
    auto edges = veval::lowering::connectionMap(design.transitionSystem());
    auto aliases = veval::lowering::signalAliases(design.transitionSystem());
    auto transports =
        veval::lowering::lowerProperties(monitors, edges, aliases);

    std::string outDir = "/tmp/veval_modulespec_contracts";
    namespacet ns(design.transitionSystem().symbol_table);
    veval::lowering::ModuleSpecOptions product;
    product.outDir = outDir;
    product.boundary = options.top;
    auto stats =
        veval::lowering::writeModuleSpecs(transports, aliases, ns, product);
    check(stats.files == 3 && stats.tier1 == 2 &&
              stats.designStated == 3 && stats.tier2Partial == 0 &&
              stats.tier2Blocked == 0,
          "the design's own constants keep a denominator separate from "
          "Tier-1");

    const auto first = slurp(
        outDir +
        "/data_reg__constant_contract_unit_u_first_spec.sv");
    const auto second = slurp(
        outDir +
        "/data_reg__constant_contract_unit_u_second_spec.sv");
    const auto contractOnly = slurp(
        outDir +
        "/data_reg__constant_contract_unit_u_contract_only_spec.sv");
    for (const auto* product : {&first, &second, &contractOnly}) {
        const auto sigma = product->find("The design's own constants.");
        check(sigma != std::string::npos,
              "every tied instance has its own constants section");
        check(product->find(
                  "sigma_tie_0: assume property (@(posedge clk)\n"
                  "      stall == 1'b0);") != std::string::npos,
              "the real PLENA tie-off shape uses the instance clock");
        check(product->find("sigma_tie_1:") == std::string::npos,
              "sigma labels restart at zero for each instance");
        // PLAN-2d D1: the plain sentence, in these words, and no coined term
        // anywhere near it.
        check(product->find("The design itself ties this input to a constant; "
                            "stated so the") != std::string::npos &&
                  product->find("Not carried intent.") != std::string::npos,
              "the tie-off is explained in a sentence rather than labelled "
              "with a term of art");
        check(product->find("design-stated") == std::string::npos,
              "and the retired label is gone from it");
    }
    for (const auto* product : {&first, &second}) {
        const auto sigma = product->find("The design's own constants.");
        const auto broadcast = product->find("Tier-1: carried from the "
                                             "boundary.");
        check(broadcast != std::string::npos && sigma < broadcast,
              "the constants section is separated from Tier-1");
    }
    check(contractOnly.find("Tier-1: carried from the boundary.") ==
                  std::string::npos &&
              contractOnly.find("// Tier-1 --") == std::string::npos,
          "a tie-off-only instance gets a product without invented intent");
}

// Is the certificate's size bounded, and does exceeding the bound say so?
// (TODO.md 6; PLAN-2-tool T4.)
//
// The failure this pins is not a wrong answer, it is a file: the chip-level
// certificate passed 189 GB and was still growing when it was killed, because
// a bound had been put on the SEARCH and none on the EXPORT. Three things are
// checked, and the third is the one that earns the test.
//
//   the closure completes at 3 hops on a unit corpus, so cutting it from 8
//   costs nothing measurable here;
//   the evidence never exceeds the cap;
//   when the cap DOES bite, `complete' goes false and NOT ONE LANDING is
//   dropped. A dropped landing is a smaller denominator and the checker's
//   report would not say so -- "600 of 600 verified" over a set that used to
//   have 796 members reads exactly like success.
void testCertificateIsBounded() {
    ElaborateOptions options;
    options.files.push_back(corpusPath("reason_unit.sv"));
    options.top = "reason_unit";
    options.verbosity = 0;

    auto design = ElaboratedDesign::elaborate(options);
    auto monitors = veval::sva::monitors(design.transitionSystem(),
                                               design.messageHandler());
    auto edges = veval::lowering::connectionMap(design.transitionSystem());
    auto aliases = veval::lowering::signalAliases(design.transitionSystem());
    auto transports = veval::lowering::lowerProperties(monitors, edges, aliases);

    auto certificate = [&](std::size_t hops, std::size_t bytes) {
        std::ostringstream text;
        veval::lowering::writeCertificates(transports,
                                            design.transitionSystem(), text,
                                            hops, bytes);
        return text.str();
    };

    auto wide = certificate(8, veval::lowering::defaultEvidenceBytes);
    auto tight = certificate(veval::lowering::defaultEvidenceHops,
                             veval::lowering::defaultEvidenceBytes);

    // The evidence at three hops is the evidence at eight: the closure from a
    // property's own atoms terminates long before either bound on a design
    // this size. Compared as the exported conjunct list, not as whole files,
    // since the files differ in the recorded hop count.
    auto conjuncts = [](const std::string& text) {
        auto at = text.find("\"conjuncts_exported\":");
        return at == std::string::npos ? std::string{}
                                       : text.substr(at, 30);
    };
    check(conjuncts(wide) == conjuncts(tight) && !conjuncts(tight).empty(),
          "three hops export what eight did on a unit corpus");
    check(tight.find("\"complete\": true") != std::string::npos,
          "and the closure is complete at the tighter bound");

    const auto landings = occurrences(tight, "\"instance\":");
    check(landings != 0, "the certificate carries landings at all");

    // Now make the cap bite. 2 KB is well under the ~18 KB this corpus's
    // evidence needs.
    auto capped = certificate(veval::lowering::defaultEvidenceHops, 2048);
    check(capped.find("\"complete\": false") != std::string::npos,
          "a certificate cut short by the size cap says complete: false");
    check(capped.size() < tight.size(),
          "and is smaller than the uncapped one");
    check(occurrences(capped, "\"instance\":") == landings,
          "while dropping no landing -- the shortfall must show up as "
          "unverified, never as a smaller denominator");
    check(capped.find("\"format\": \"veval-transport-certificate/1\"") !=
              std::string::npos,
          "and the format the independent checker demands is unchanged");
}

// Does the blackbox criterion fire, and does it stay quiet? (TODO.md 7;
// PLAN-2-tool T5.)
//
// `looksBlackboxed' returned false unconditionally for months, and the
// attempt before it -- "bindings with no output among them" -- could not fire
// on any input, because port direction comes from the module header and a
// blackbox still has one. So the positive case alone proves nothing: the test
// that matters is the three negatives, one of which (a module whose whole
// body is a port-to-port assignment) was measured MISCLASSIFIED before the
// third clause of the criterion was written.
void testBlackboxCriterion() {
    ElaborateOptions options;
    options.files.push_back(corpusPath("blackbox_unit.sv"));
    options.top = "blackbox_unit";
    options.verbosity = 0;

    auto design = ElaboratedDesign::elaborate(options);
    auto edges = veval::lowering::connectionMap(design.transitionSystem());
    auto blackboxes =
        veval::lowering::blackboxInstances(design.transitionSystem(), edges);

    auto named = [&](const std::string& suffix) {
        for (const auto& instance : blackboxes)
            if (instance.size() >= suffix.size() &&
                instance.compare(instance.size() - suffix.size(),
                                 suffix.size(), suffix) == 0)
                return true;
        return false;
    };

    check(named("u_bb"), "the module with no body is a blackbox");
    check(!named("u_body"),
          "a module with a register of its own is not");
    check(!named("u_wrap"),
          "a wrapper whose only content is an instance is not -- the "
          "instantiation IS the body");
    check(!named("u_pass"),
          "a module whose whole body is a port-to-port assignment is not, "
          "though it leaves no symbol behind either");
    check(blackboxes.size() == 1,
          "and nothing else in the design is one");
}

// PLAN-2c MILESTONE 1 -- WHOLE-MEMBER CONCATENATION.
//
// `port = {s_k, ..., s_0}' where every member is the WHOLE of some signal.
// Each member occupies [lo_i + |s_i| - 1 : lo_i] with lo_i the sum of the
// widths to its right, and a read of s_i[a:b] becomes port[lo_i+a : lo_i+b].
//
// The corpus is test/tools/concat_cmd_unit.sv -- coral's RVVCmd command
// bundle at reduced width, offsets copied off the netlist -- and its header
// hand-computes the tiling this file asserts:
//
//   member              width   lo_i   occupies
//   force_vta_agnostic    1       0    lcmd[0]
//   force_vma_agnostic    1       1    lcmd[1]
//   evl                   8       2    lcmd[9:2]
//   uop_index_max         5      10    lcmd[14:10]
//   uop_vstart            5      15    lcmd[19:15]
//
// Three separate things are pinned, because each fails silently on its own:
// that the transport carries and round trips, that the arithmetic it CLAIMS
// (claimedRebases, one segment per member, sigLo 0 because the member is
// whole) is the arithmetic above, and that the printed product reads those
// bits. A rebase that is wrong in the same way in all three is a property
// about the wrong field that compiles and proves.
const veval::lowering::PropertyLanding::ClaimedRebase* rebaseOf(
    const PropertyLanding& transport, const std::string& signalSuffix) {
    for (const auto& claimed : transport.claimedRebases) {
        auto name = veval::frontend::displayName(
            id2string(claimed.name.get_identifier()));
        if (name.size() >= signalSuffix.size() &&
            name.compare(name.size() - signalSuffix.size(),
                         signalSuffix.size(), signalSuffix) == 0)
            return &claimed;
    }
    return nullptr;
}

// One member's claimed segment, reported with the numbers found so that a
// failure says what the arithmetic came out as, not merely that it was wrong.
void checkMemberSegment(const PropertyLanding* transport, const char* signal,
                        int portLo, int width, const std::string& what) {
    if (transport == nullptr) {
        check(false, what + " (no transport)");
        return;
    }
    const auto* claimed = rebaseOf(*transport, signal);
    if (claimed == nullptr || claimed->segments.size() != 1) {
        check(false, what + " (expected one claimed segment for " + signal +
                         ", found " +
                         std::to_string(claimed == nullptr
                                            ? 0
                                            : claimed->segments.size()) +
                         ")");
        return;
    }
    const auto& segment = claimed->segments.front();
    std::string got = "portLo " + std::to_string(segment.portLo.to_long()) +
                      ", sigLo " + std::to_string(segment.sigLo.to_long()) +
                      ", width " + std::to_string(segment.width.to_long());
    check(segment.portLo == portLo && segment.sigLo == 0 &&
              segment.width == width,
          what + " (got " + got + ")");
}

void testWholeMemberConcatCarries() {
    ElaborateOptions options;
    options.files.push_back(corpusPath("concat_cmd_unit.sv"));
    options.top = "concat_cmd_unit";
    options.verbosity = 0;

    auto design = ElaboratedDesign::elaborate(options);
    auto monitors = veval::sva::monitors(design.transitionSystem(),
                                               design.messageHandler());
    auto edges = veval::lowering::connectionMap(design.transitionSystem());
    auto aliases = veval::lowering::signalAliases(design.transitionSystem());
    auto transports =
        veval::lowering::lowerProperties(monitors, edges, aliases);

    // Every property is over ONE member, so every landing is Full: a member
    // is carried entire or the binding is refused entire, and `partial' here
    // would mean the port was admitted with bits nobody accounted for.
    struct MemberCase {
        const char* property;
        const char* signal;
        int portLo;
        int width;
    };
    const MemberCase members[] = {
        {"p_vta_low", "force_vta_agnostic", 0, 1},    // LOW end
        {"p_vma", "force_vma_agnostic", 1, 1},
        {"p_evl_mid", "evl", 2, 8},
        {"p_index_mid", "uop_index_max", 10, 5},
        {"p_vstart_top", "uop_vstart", 15, 5},        // HIGH end
        {"p_vstart_whole", "uop_vstart", 15, 5},
    };

    for (const auto& one : members) {
        const auto* landing = find(transports, one.property, "u_lcq");
        std::string label = std::string(one.property) + " @ u_lcq";
        check(landing != nullptr && landing->result == LoweringCoverage::Full,
              label + ": a read of a whole member carries");
        if (landing == nullptr) continue;
        check(landing->roundTrips,
              label + ": and substituting sigma back recovers the property");
        check(landing->rebasePrintable,
              label + ": and the rebase is expressible as a select");
        checkMemberSegment(landing, one.signal, one.portLo, one.width,
                           label + ": claims lo_i " +
                               std::to_string(one.portLo) + ", width " +
                               std::to_string(one.width));
    }

    // Two members in one property: the rebases have to compose inside one
    // automaton. uop_vstart sits at 15 and evl at 2, the two ends of the
    // bundle, so a single shared offset cannot satisfy both.
    const auto* both = find(transports, "p_two_members", "u_lcq");
    check(both != nullptr && both->result == LoweringCoverage::Full &&
              both->roundTrips,
          "a property over two members carries and round trips");
    check(both != nullptr && both->claimedRebases.size() == 2,
          "and claims one rebase per member");
    checkMemberSegment(both, "uop_vstart", 15, 5,
                       "p_two_members: the high member is at lo_i 15");
    checkMemberSegment(both, "evl", 2, 8,
                       "p_two_members: the low member is at lo_i 2");

    // COMPOSITION. The second edge is a whole wire, so it adds nothing to
    // lo_i: whatever landed on lcmd[9:6] has to arrive at cmd_i[9:6]. A
    // rebase that is applied again at the grandchild moves it.
    for (const char* property :
         {"p_vta_low", "p_evl_mid", "p_vstart_top", "p_two_members"}) {
        const auto* deep = find(transports, property, "u_lcq.u_sink");
        std::string label = std::string(property) + " @ u_lcq.u_sink";
        check(deep != nullptr && deep->result == LoweringCoverage::Full &&
                  deep->roundTrips,
              label + ": the concatenation composes with a whole binding");
        check(deep != nullptr && deep->depth == 2,
              label + ": two edges down");
    }
}

// The PROPERTY text of a spec file: comment lines dropped, and the
// `<label>: assume|assert' prefix dropped with them.
//
// What the definition bans is a parent's names inside the property -- the
// child cannot see them, so a property that mentions one is not a property of
// the child. It does NOT ban them from the file: the witness/notes channel is
// REQUIRED to carry them (`// from: <top>.<property>' is how an entry is
// traced back to what was stated at the boundary), so a whole-file substring
// ban tests the opposite of the definition and trips over the comments alone.
std::vector<std::string> propertyBodies(const std::string& spec) {
    std::vector<std::string> bodies;
    std::istringstream in(spec);
    std::string line, current;
    bool inProperty = false;
    while (std::getline(in, line)) {
        auto first = line.find_first_not_of(" \t");
        if (first == std::string::npos)
            continue;
        std::string trimmed = line.substr(first);
        if (trimmed.compare(0, 2, "//") == 0)
            continue;  // the notes channel, where parent names belong
        if (!inProperty) {
            auto colon = trimmed.find(':');
            if (colon == std::string::npos)
                continue;
            std::string rest = trimmed.substr(colon + 1);
            auto keyword = rest.find_first_not_of(" \t");
            if (keyword == std::string::npos)
                continue;
            rest = rest.substr(keyword);
            if (rest.compare(0, 7, "assume ") != 0 &&
                rest.compare(0, 7, "assert ") != 0)
                continue;
            // The label went with the colon; the keyword goes here.
            current = rest.substr(7);
            inProperty = true;
        } else {
            current += " " + trimmed;
        }
        if (current.find(");") != std::string::npos) {
            bodies.push_back(current);
            current.clear();
            inProperty = false;
        }
    }
    return bodies;
}

void testWholeMemberConcatPrints() {
    ElaborateOptions options;
    options.files.push_back(corpusPath("concat_cmd_unit.sv"));
    options.top = "concat_cmd_unit";
    options.verbosity = 0;

    auto design = ElaboratedDesign::elaborate(options);
    auto monitors = veval::sva::monitors(design.transitionSystem(),
                                               design.messageHandler());
    auto edges = veval::lowering::connectionMap(design.transitionSystem());
    auto aliases = veval::lowering::signalAliases(design.transitionSystem());
    auto transports =
        veval::lowering::lowerProperties(monitors, edges, aliases);

    std::string outDir = "/tmp/veval_modulespec_concat_m1";
    namespacet ns(design.transitionSystem().symbol_table);
    veval::lowering::ModuleSpecOptions product;
    product.outDir = outDir;
    product.boundary = options.top;
    auto stats =
        veval::lowering::writeModuleSpecs(transports, aliases, ns, product);
    // Seven properties on two modules, all of them Tier-1: nothing here is
    // held back, and a Tier-2 count above zero would mean a member was
    // carried as a monitor the product could not print.
    check(stats.files == 2 && stats.tier1 == 14 && stats.tier2Partial == 0 &&
              stats.tier2Blocked == 0 && stats.designStated == 0,
          "fourteen whole-member landings are written out, none held back");
    check(stats.notes == 0,
          "and no notes file is written for a module with nothing to note");

    // The bits, hand-computed in the corpus header. `[lo_i+a : lo_i+b]'.
    struct Printed { const char* text; std::size_t times; };
    const Printed wanted[] = {
        {"lcmd[19:18] != 2'b11", 2},     // p_vstart_top and p_two_members
        {"lcmd[19:15] != 5'b11111", 1},  // p_vstart_whole, the member entire
        {"lcmd[12:10] != 3'b111", 1},    // p_index_mid
        {"lcmd[9:6] != 4'b1111", 1},     // p_evl_mid, 2 + 4
        {"lcmd[5:2] != 4'b0000", 1},     // p_two_members, 2 + 0
        {"!lcmd[1]", 1},                 // p_vma, a one-bit member at 1
        {"!lcmd[0]", 1},                 // p_vta_low, the LOW end
    };
    auto queue = slurp(outDir + "/cmd_queue_spec.sv");
    for (const auto& one : wanted)
        check(occurrences(queue, one.text) == one.times,
              std::string("the product prints ") + one.text + " " +
                  std::to_string(one.times) + " time(s)");
    // ALL FIVE members, in the property text and only there: below the
    // concatenation the members do not exist, so a property that still names
    // one is not a property of this child. The comment channel is stripped
    // first because the definition requires the parent's names there.
    auto bodies = propertyBodies(queue);
    bool clean = bodies.size() == 7;  // and not clean by being empty
    for (const auto& body : bodies)
        for (const char* member : {"uop_vstart", "uop_index_max", "evl",
                                   "force_vma_agnostic",
                                   "force_vta_agnostic"})
            if (body.find(member) != std::string::npos)
                clean = false;
    check(clean,
          "and no member's parent name survives into the child's properties");

    // The grandchild: same bits, the second module's port name.
    auto sink = slurp(outDir + "/cmd_sink_spec.sv");
    for (const auto& one : wanted) {
        std::string deep = one.text;
        deep.replace(deep.find("lcmd"), 4, "cmd_i");
        check(occurrences(sink, deep) == one.times,
              std::string("and through the whole binding below it, ") + deep);
    }
}

// PLAN-2c MILESTONE 1, THE OTHER HALF -- what must stay refused.
//
// T16 explicitly supersedes five named milestone-1 refusals. Original
// hardware/SVA stays untouched; independent raw-bit evidence is exercised by
// fixed_layout_check.py, while these checks pin the production layout/product.
void testFixedConcatLayouts() {
    ElaborateOptions options;
    options.files.push_back(corpusPath("concat_refused_unit.sv"));
    options.top = "concat_refused_unit";
    options.verbosity = 0;
    auto design = ElaboratedDesign::elaborate(options);
    auto monitors = veval::sva::monitors(design.transitionSystem(), design.messageHandler());
    auto edges = veval::lowering::connectionMap(design.transitionSystem());
    auto aliases = veval::lowering::signalAliases(design.transitionSystem());
    auto transports = veval::lowering::lowerProperties(monitors, edges, aliases);
    struct Case { const char* property; const char* instance; const char* signal;
                  int portLow; int sourceLow; int width; };
    for (const auto& one : {Case{"p_inst_top","u_slicemem","inst",5,5,4},
                           Case{"p_evstart_mid","u_slicemem","evstart",2,0,3},
                           Case{"p_exp_low","u_signext","signed_exp_a",8,0,7},
                           Case{"p_evl_in_bundle","u_signext","evl",0,0,8},
                           Case{"p_csr","u_pad","csr_vstart",0,0,7}}) {
        const auto* row = find(transports, one.property, one.instance);
        const std::string label = std::string(one.property)+" @ "+one.instance;
        check(row && row->result == LoweringCoverage::Full && row->roundTrips &&
              row->rebasePrintable && row->isAssumptionHere,
              label+": complete printable input property; exact inverse checked");
        const auto* mapping = row ? rebaseOf(*row, one.signal) : nullptr;
        bool expected = false;
        if (mapping) for (const auto& run : mapping->segments)
            expected |= run.portLo == one.portLow && run.sigLo == one.sourceLow && run.width == one.width;
        check(expected, label+": source and target segment offsets match independent manual tiling");
    }
    namespacet ns(design.transitionSystem().symbol_table);
    veval::lowering::ModuleSpecOptions product;
    product.outDir = "/tmp/veval_modulespec_fixed_layout";
    product.boundary = options.top;
    product.boundarySpecPath = corpusPath("concat_refused_unit.sv");
    auto stats = veval::lowering::writeModuleSpecs(transports, aliases, ns, product);
    check(stats.files == 3 && stats.tier1 == 5 && stats.tier2Partial == 0 && stats.tier2Blocked == 0,
          "five newly printable assumptions in three normal products");
    check(slurp(product.outDir+"/sink9_spec.sv").find("d[4:2] != 3'b111") != std::string::npos,
          "nonzero target offset is printed, not just recorded in a monitor");
}

void testFixedLayoutCoverage() {
    ElaborateOptions options;
    options.files.push_back(corpusPath("fixed_layout_probes.sv"));
    options.top = "fixed_layout_probes";
    options.verbosity = 0;
    auto design = ElaboratedDesign::elaborate(options);
    auto monitors = veval::sva::monitors(design.transitionSystem(), design.messageHandler());
    auto edges = veval::lowering::connectionMap(design.transitionSystem());
    auto aliases = veval::lowering::signalAliases(design.transitionSystem());
    auto rows = veval::lowering::lowerProperties(monitors, edges, aliases);
    for (const auto& instance : {"u_cross", "u_cross.u_inner"})
        for (const auto& property : {"p_cross", "p_both", "p_guard"}) {
            const auto* row = find(rows, property, instance);
            check(row && row->result == LoweringCoverage::Full && row->roundTrips && row->rebasePrintable,
                  std::string(property)+" @ "+instance+": all required runs and guard preserved");
        }
    options.files = {corpusPath("fixed_layout_missing.sv")};
    options.top = "fixed_layout_missing";
    auto missing = ElaboratedDesign::elaborate(options);
    auto m = veval::sva::monitors(missing.transitionSystem(), missing.messageHandler());
    auto e = veval::lowering::connectionMap(missing.transitionSystem());
    auto a = veval::lowering::signalAliases(missing.transitionSystem());
    auto mr = veval::lowering::lowerProperties(m,e,a);
    const auto* gap = find(mr,"p_missing","u_slicemem");
    check(gap && gap->result == LoweringCoverage::Blocked,
          "actual absent inst[4:2] cannot be rebuilt or zero filled");
    const auto* duplicate = find(mr,"p_repeat","u_signext");
    check(duplicate && duplicate->result == LoweringCoverage::Full && duplicate->roundTrips && duplicate->rebasePrintable,
          "one deterministic legitimate repeated-bit copy is fully printable");
}

void testFixedLayoutCastBoundaries() {
    ElaborateOptions options;
    options.files = {corpusPath("signed_layout_unit.sv")};
    options.top = "signed_layout_unit";
    options.verbosity = 0;
    auto design = ElaboratedDesign::elaborate(options);
    auto m = veval::sva::monitors(design.transitionSystem(), design.messageHandler());
    auto e = veval::lowering::connectionMap(design.transitionSystem());
    auto a = veval::lowering::signalAliases(design.transitionSystem());
    auto rows = veval::lowering::lowerProperties(m,e,a);
    const auto* low = find(rows,"p_exp","u_exp");
    check(low && low->result == LoweringCoverage::Full && low->roundTrips && low->rebasePrintable,
          "known exact outer signed-port concat assignment cast preserves low select");
    const auto* cast = find(rows,"p_cast","u_exp");
    check(cast && cast->result == LoweringCoverage::Full && cast->roundTrips && cast->rebasePrintable && cast->monitor.sourceProperty.is_not_nil(),
          "typed source signing cast stays exact and reaches the explicit typed product printer");
    options.files = {corpusPath("cast_layout_unit.sv")}; options.top = "cast_layout_unit";
    auto rejected = ElaboratedDesign::elaborate(options);
    m = veval::sva::monitors(rejected.transitionSystem(), rejected.messageHandler());
    e = veval::lowering::connectionMap(rejected.transitionSystem());
    a = veval::lowering::signalAliases(rejected.transitionSystem());
    rows = veval::lowering::lowerProperties(m,e,a);
    const auto* nested = find(rows,"p_inst_top","u_slicemem");
    check(nested && nested->result == LoweringCoverage::Blocked && !nested->certified,
          "nested sign-changing member cast provides no supported fixed layout");
}

void testPreparedEdgesKeepMonitorAndCallContext() {
    // The existing two-child chain, with an explicit alias and two different
    // authored guards/roles. These are transport-mechanism controls, not new
    // architecture claims. Child drivers and state updates stay unchanged.
    const std::string source = R"(
      module child(input clk, input rst_n, input logic v_i, output logic v_o);
        always_ff @(posedge clk) v_o <= (!rst_n) ? 1'b0 : v_i;
      endmodule
      module parent(input clk, input rst_n, input logic go, output logic done);
        wire routed; assign routed = go;
        logic mid;
        child u_c0(.clk(clk), .rst_n(rst_n), .v_i(routed), .v_o(mid));
        child u_c1(.clk(clk), .rst_n(rst_n), .v_i(mid), .v_o(done));
        p_guard: assert property (@(posedge clk) disable iff (!rst_n) go |=> mid);
        a_guard: assume property (@(posedge clk) disable iff (!go) rst_n |=> mid);
      endmodule
    )";
    auto elaborate = [&](const std::string& name, const std::string& text) {
        ElaborateOptions options;
        options.files = {writeTemp(name, text)};
        options.top = "parent"; options.verbosity = 0;
        return ElaboratedDesign::elaborate(options);
    };
    auto comparePublic = [&](const auto& monitors, const auto& edges,
                             const auto& aliases, const auto& rows,
                             const veval::lowering::BlackboxSet& policy) {
        bool equal = rows.size() == monitors.monitors.size() * edges.size();
        for (const auto& monitor : monitors.monitors)
            for (const auto& edge : edges) {
                auto direct = veval::lowering::transportDown(
                    monitor, edge, aliases, {}, {}, nullptr, policy);
                direct.depth = std::count(edge.instance.begin(), edge.instance.end(), '.');
                const auto* row = find(rows, monitor.property, edge.instance);
                std::ostringstream a, b;
                veval::lowering::writeJson({direct}, a);
                if (row) veval::lowering::writeJson({*row}, b);
                equal &= row && a.str() == b.str() &&
                         direct.monitor.sourceProperty == row->monitor.sourceProperty;
            }
        return equal;
    };
    auto design = elaborate("prepared_alias_go", source);
    auto m = veval::sva::monitors(design.transitionSystem(), design.messageHandler());
    auto e = veval::lowering::connectionMap(design.transitionSystem());
    auto a = veval::lowering::signalAliases(design.transitionSystem());
    auto rows = veval::lowering::lowerProperties(m, e, a);
    check(comparePublic(m,e,a,rows,{}),
          "prepared multi-source routes exactly match standalone transportDown, including guards/roles");
    const auto* assertion = find(rows,"p_guard","u_c0");
    const auto* assumption = find(rows,"a_guard","u_c0");
    check(assertion && assumption && assertion->result == LoweringCoverage::Full &&
          assumption->result == LoweringCoverage::Full && !assertion->isAssumption &&
          assumption->isAssumption && assertion->monitor.sourceProperty != assumption->monitor.sourceProperty,
          "same prepared edge keeps distinct abort expressions and authored roles");
    auto changed = source;
    changed.replace(changed.find("assign routed = go;"),
                    std::string("assign routed = go;").size(), "assign routed = rst_n;");
    auto other = elaborate("prepared_alias_reset", changed);
    auto m2 = veval::sva::monitors(other.transitionSystem(), other.messageHandler());
    auto e2 = veval::lowering::connectionMap(other.transitionSystem());
    auto a2 = veval::lowering::signalAliases(other.transitionSystem());
    auto rows2 = veval::lowering::lowerProperties(m2,e2,a2);
    const auto* lost = find(rows2,"p_guard","u_c0");
    check(lost && lost->result != LoweringCoverage::Full && a != a2 &&
          comparePublic(m2,e2,a2,rows2,{}),
          "second call with identical instance names and changed actual binding/aliases uses fresh indices");
    veval::lowering::BlackboxSet policy{e.front().instance};
    auto marked = veval::lowering::lowerProperties(m,e,a,{},policy);
    bool sawMarked = false;
    for (const auto& row : marked)
        if (row.instance == e.front().instance)
            for (const auto& fate : row.fates) sawMarked |= fate.edge.blackboxTarget;
    check(sawMarked && comparePublic(m,e,a,marked,policy),
          "changed blackbox policy is local to this call and agrees with public standalone path");
}

void testSharedEdgesAndPerPropertyDedup() {
    // discharge_unit carries the existing PLENA-style driver/reader shapes
    // and several authored properties through the same nested instances.
    ElaborateOptions options;
    options.files = {corpusPath("discharge_unit.sv")};
    options.top = "discharge_unit";
    options.verbosity = 0;
    auto design = ElaboratedDesign::elaborate(options);
    const auto monitors = veval::sva::monitors(design.transitionSystem(), design.messageHandler());
    const auto edges = veval::lowering::connectionMap(design.transitionSystem());
    const auto aliases = veval::lowering::signalAliases(design.transitionSystem());
    const auto attribution = veval::lowering::attributionInputs(design.transitionSystem(), edges, aliases);
    const auto blackboxes = veval::lowering::blackboxInstances(design.transitionSystem(), edges);
    const bool placement = veval::lowering::singlePathPlacement;
    veval::lowering::singlePathPlacement = false;
    auto rows = veval::lowering::lowerProperties(monitors, edges, aliases, attribution, blackboxes);

    std::map<std::string, std::pair<std::string, const veval::lowering::InstanceEdge*>> shared;
    bool sameObjects = true, differentProperties = false;
    for (const auto& row : rows) {
        auto first = shared.emplace(row.instance, std::make_pair(row.property, row.edge.get()));
        sameObjects &= row.edge && first.first->second.second == row.edge.get() &&
                       row.edge->instance == row.instance;
        differentProperties |= row.property != first.first->second.first;
    }
    check(sameObjects && differentProperties,
          "different properties at each instance own the same immutable edge object");

    PropertyLanding manualA, manualB;
    check(manualA.edge && manualA.edge == manualB.edge && manualA.edge->bindings.empty() &&
              manualA.edge->parameters.empty() && manualA.edge->ports.empty(),
          "manual rows share a non-null empty connection table");

    const auto landed = std::find_if(rows.begin(), rows.end(), [](const PropertyLanding& row) {
        return row.result == LoweringCoverage::Full;
    });
    check(landed != rows.end(), "existing corpus supplies a full landing for the identity-copy control");
    if (landed != rows.end()) {
        auto detached = [&] {
            auto identity = *landed->edge;
            for (auto& binding : identity.bindings) {
                binding.parentExpr = binding.port;
                binding.kind = veval::lowering::BindingKind::Whole;
            }
            return veval::lowering::transportDown(landed->monitor, identity, {});
        }();
        bool intact = detached.edge && !detached.edge->bindings.empty();
        for (const auto& binding : detached.edge->bindings)
            intact &= binding.parentExpr == binding.port;
        check(intact && detached.result == LoweringCoverage::Full,
              "standalone transport owns a local identity edge after the local copy is destroyed");
    }

    std::ostringstream actual;
    veval::lowering::writeJson(rows, actual, monitors.unsupported,
        veval::lowering::authoredAssumesOverDriven(rows));
    std::ifstream baseline(corpusPath("baseline/transport-row-memory.json"));
    const std::string expected{std::istreambuf_iterator<char>(baseline), std::istreambuf_iterator<char>()};
    check(!expected.empty() && actual.str() == expected,
          "all rows after successive properties exactly match the saved pre-change output");

    bool independent = true;
    for (const auto& monitor : monitors.monitors) {
        veval::sva::MonitorSet one;
        one.monitors.push_back(monitor);
        const auto separate = veval::lowering::lowerProperties(one, edges, aliases, attribution, blackboxes);
        std::vector<PropertyLanding> together;
        for (const auto& row : rows)
            if (row.property == monitor.property) together.push_back(row);
        std::ostringstream a, b;
        veval::lowering::writeJson(separate, a);
        veval::lowering::writeJson(together, b);
        independent &= a.str() == b.str();
    }
    check(independent, "later property deduplication leaves every earlier property's rows intact");

    // Even callers supplying repeated property names retain the original
    // source order for equal final sort keys. Distinguish the two sources
    // by assertion/assumption kind, and compare with independent calls.
    veval::sva::MonitorSet repeated;
    repeated.monitors = {monitors.monitors.front(), monitors.monitors.front()};
    repeated.monitors.back().isAssumption = !repeated.monitors.front().isAssumption;
    std::vector<PropertyLanding> expectedTies;
    for (const auto& monitor : repeated.monitors) {
        veval::sva::MonitorSet one;
        one.monitors.push_back(monitor);
        auto part = veval::lowering::lowerProperties(one, edges, aliases, attribution, blackboxes);
        expectedTies.insert(expectedTies.end(), part.begin(), part.end());
    }
    std::stable_sort(expectedTies.begin(), expectedTies.end(),
                     [](const PropertyLanding& a, const PropertyLanding& b) {
        if (a.property != b.property) return a.property < b.property;
        if (a.depth != b.depth) return a.depth < b.depth;
        return a.instance < b.instance;
    });
    const auto actualTies = veval::lowering::lowerProperties(
        repeated, edges, aliases, attribution, blackboxes);
    std::ostringstream tiesA, tiesB;
    veval::lowering::writeJson(actualTies, tiesA);
    veval::lowering::writeJson(expectedTies, tiesB);
    check(tiesA.str() == tiesB.str(), "equal final keys retain source order");
    veval::lowering::singlePathPlacement = placement;
}

}  // namespace

// THE PLACEMENT RULE (Leiqi, 2026-10-21; Overview: each property is checked
// at the deepest instance that its path reaches, one path). Shape copied
// from test/tools/sby_unit_design.v, the PLENA accumulator and its reader:
// `u_pe' drives `acc_internal' and `u_sink' reads it, side by side under
// `u_dut'. A property over the shared wire can be represented in both
// children, so it stays at `u_dut'. A property over signals only `u_pe'
// receives continues into `u_pe'. A property that every child merely reads
// stays at the top. With the switch off, every landing is placed, which is
// what the rewriting tests above rely on.
void testSinglePathPlacement() {
    const std::string source = R"(
module pe(input clk, input clear, input valid, input elem, output acc_out);
  reg acc;
  always @(posedge clk) if (clear) acc <= 1'b0; else if (valid) acc <= elem;
  assign acc_out = acc;
endmodule
module sink(input clear, input acc_in, output seen);
  assign seen = acc_in & ~clear;
endmodule
module arr(input clk, input clear, input valid, input elem, output acc_out, output seen);
  wire acc_internal;
  pe u_pe(.clk(clk), .clear(clear), .valid(valid), .elem(elem), .acc_out(acc_internal));
  sink u_sink(.clear(clear), .acc_in(acc_internal), .seen(seen));
  assign acc_out = acc_internal;
endmodule
module top(input clk, input clear, input valid, input elem, output acc_out, output seen);
  arr u_dut(.clk(clk), .clear(clear), .valid(valid), .elem(elem), .acc_out(acc_out), .seen(seen));
  p_shared: assert property (@(posedge clk) clear |=> !acc_out);
  p_pe_only: assert property (@(posedge clk) valid && elem |=> acc_out);
  p_reads: assert property (@(posedge clk) !clear);
endmodule
)";
    auto placedAt = [](const std::vector<PropertyLanding>& rows, const char* property,
                       const char* instance) -> const PropertyLanding* {
        const auto* row = find(rows, property, instance);
        return row && row->result == LoweringCoverage::Full ? row : nullptr;
    };

    veval::lowering::singlePathPlacement = true;
    auto rows = transportsOf("placement", source, "top");
    const auto* sharedParent = placedAt(rows, "p_shared", "u_dut");
    const auto* sharedPe = placedAt(rows, "p_shared", "u_dut.u_pe");
    const auto* sharedSink = placedAt(rows, "p_shared", "u_dut.u_sink");
    check(sharedParent && sharedParent->placed,
          "p_shared: the property over the wire both children share is placed at their parent");
    check(sharedPe && sharedSink && !sharedPe->placed && !sharedSink->placed,
          "p_shared: both children can still represent it, and neither landing is placed");
    check(sharedPe && sharedPe->stopReason == "shared-by-siblings" &&
              sharedPe->stoppedAt == "top.u_dut" && sharedSink &&
              sharedSink->stopReason == "shared-by-siblings",
          "p_shared: each unplaced landing names the parent it stays at and says why");
    const auto* peOnlyParent = placedAt(rows, "p_pe_only", "u_dut");
    const auto* peOnlyLeaf = placedAt(rows, "p_pe_only", "u_dut.u_pe");
    check(peOnlyParent && peOnlyParent->placed && peOnlyLeaf && peOnlyLeaf->placed,
          "p_pe_only: the path continues into the only child that receives its signals");
    check(find(rows, "p_pe_only", "u_dut.u_sink") == nullptr ||
              find(rows, "p_pe_only", "u_dut.u_sink")->result != LoweringCoverage::Full,
          "p_pe_only: the sibling that lacks those signals is no landing at all");
    const auto* readsChild = placedAt(rows, "p_reads", "u_dut");
    check(readsChild && !readsChild->placed && readsChild->isAssumptionHere &&
              readsChild->stopReason == "not-established-here" && readsChild->stoppedAt.empty(),
          "p_reads: a child that only reads every signal cannot establish it; the property stays at the top");
    std::size_t unplaced = 0;
    for (const auto& row : rows) if (!row.placed) unplaced++;
    check(unplaced == 5, "exactly the five landings above are unplaced (" + std::to_string(unplaced) + ")");

    veval::lowering::singlePathPlacement = false;
    auto split = transportsOf("placement-split", source, "top");
    std::size_t splitUnplaced = 0, splitFull = 0;
    for (const auto& row : split) {
        if (!row.placed) splitUnplaced++;
        if (row.result == LoweringCoverage::Full) splitFull++;
    }
    check(splitUnplaced == 0 && splitFull == 8,
          "with the switch off every landing is placed, the reader's assumption included");
    veval::lowering::singlePathPlacement = true;
}

// Coral's saved netlist uses an escaped instance named INST_MAC[0].u_mac.
// The dot is part of one identifier, not an intermediate module. The valid
// register connection below is copied from rvv_backend_mulmac/u_valid_delay;
// the assertion is the existing dispatch/valid interface requirement.
void testEscapedInstancePlacement() {
    const std::string source = R"(
module cdffr(input clk, input rst_n, input c, input d, input e, output reg q);
  always @(posedge clk or negedge rst_n)
    if (!rst_n) q <= 1'b0;
    else q <= c ? 1'b0 : (e ? d : q);
endmodule
module mac(input clk, input rst_n, input trap_flush_rvv,
           input rs2mac_uop_valid, input mac_pipe_vld_en, output mac2rob_uop_valid);
  cdffr u_valid_delay(.clk(clk), .rst_n(rst_n), .c(trap_flush_rvv),
    .d(rs2mac_uop_valid), .e(mac_pipe_vld_en), .q(mac2rob_uop_valid));
endmodule
module mulmac(input clk, input rst_n, input flush, input valid, input enable, output result);
  mac \INST_MAC[0].u_mac (.clk(clk), .rst_n(rst_n), .trap_flush_rvv(flush),
    .rs2mac_uop_valid(valid), .mac_pipe_vld_en(enable), .mac2rob_uop_valid(result));
endmodule
module top(input clk, input rst_n, input flush, input valid, input enable, output result);
  mulmac u_dut(.clk(clk), .rst_n(rst_n), .flush(flush), .valid(valid), .enable(enable), .result(result));
  p_valid: assert property (@(posedge clk) disable iff (!rst_n || flush)
    valid |=> result);
endmodule
)";
    veval::lowering::singlePathPlacement = true;
    auto rows = transportsOf("coral-escaped-instance", source, "top");
    const auto* mac = find(rows, "p_valid", "u_dut.INST_MAC[0].u_mac");
    const auto* delay = find(rows, "p_valid", "u_dut.INST_MAC[0].u_mac.u_valid_delay");
    check(mac && mac->result == LoweringCoverage::Full && mac->placed && mac->roundTrips,
          "Coral escaped MAC instance is a placed child, not a missing intermediate scope");
    check(delay && delay->result == LoweringCoverage::Full && delay->placed && delay->roundTrips,
          "placement continues through the real MAC child into its valid register");
    check(mac && mac->depth == 2 && delay && delay->depth == 3,
          "hierarchy depth counts instantiated modules, not dots inside identifiers");
    std::vector<veval::lowering::InstanceEdge> edges;
    for (const auto& row : rows) edges.push_back(*row.edge);
    const auto graph = veval::lowering::designGraph(edges, rows, "full");
    bool exported = false;
    for (const auto& node : graph.nodes)
        if (node.instance == "top.u_dut.INST_MAC[0].u_mac")
            exported = node.depth == 2 && node.parent == "top.u_dut" && node.scope.empty();
    check(exported, "exported graph and lowering database use the same real MAC hierarchy as placement");
}

// The same MULMAC parent uses mac_pipe_data_en = mac_valid and binds the
// two lane-0 bits to different MAC inputs. The environment must retain the
// equality between those inputs when the MAC is cut out of its parent.
void testAliasInputsKeepTheirOwnBindings() {
    const std::string source = R"(
module mac(input clk, input mac_pipe_data_en, input rs2mac_uop_valid, output q);
  assign q = mac_pipe_data_en;
endmodule
module top(input clk, input [1:0] mac_valid, output q);
  wire [1:0] mac_pipe_data_en = mac_valid;
  mac u_mac(.clk(clk), .mac_pipe_data_en(mac_pipe_data_en[0]),
            .rs2mac_uop_valid(mac_valid[0]), .q(q));
  a_control: assume property (@(posedge clk) mac_pipe_data_en[0] == mac_valid[0]);
endmodule
)";
    auto rows = transportsOf("coral-distinct-inputs", source, "top");
    const auto* row = find(rows, "a_control", "u_mac");
    check(row && row->result == LoweringCoverage::Full && row->roundTrips && row->rebasePrintable,
          "two aliased parent buses retain an exact round trip through distinct child inputs");
    bool data = false, valid = false;
    if (row) for (const auto& symbol : row->monitor.atomSymbols()) {
        const auto name = id2string(symbol.get_identifier());
        data |= name.find("u_mac.mac_pipe_data_en") != std::string::npos;
        valid |= name.find("u_mac.rs2mac_uop_valid") != std::string::npos;
    }
    check(data && valid, "transported environment constrains both free inputs, not one input against itself");
}

// THE ROUND TRIP REACHES THE TOP (Leiqi, 2026-10-22). Two chains of two
// edges each. In the first the top's 8-bit wire feeds a 4-bit port: the
// first edge truncates, its one-edge round trip fails, and before this fix
// the grandchild's round trip -- compared with its parent's already-wrong
// sentence -- passed. In the second the top's signed wire feeds an unsigned
// port of the same width: the same bits under another shape, which the
// comparison now looks through at both depths.
void testRoundTripComposesToTheTop() {
    const std::string source = R"(
module leaf_n(input [3:0] q, output [3:0] o);
  assign o = q;
endmodule
module mid_n(input [3:0] p, output [3:0] o);
  leaf_n u_leaf(.q(p), .o(o));
endmodule
module leaf_s(input [7:0] v, output [7:0] o);
  assign o = v;
endmodule
module mid_s(input [7:0] u, output [7:0] o);
  leaf_s u_leaf(.v(u), .o(o));
endmodule
module top(input clk, input [7:0] w, input signed [7:0] s, output [3:0] on, output [7:0] os);
  mid_n u_narrow(.p(w), .o(on));
  mid_s u_shape(.u(s), .o(os));
  p_narrow: assert property (@(posedge clk) w != 8'd0);
  p_shape: assert property (@(posedge clk) s != 8'sd0);
endmodule
)";
    auto rows = transportsOf("roundtrip-to-top", source, "top");
    const auto* narrowMid = find(rows, "p_narrow", "u_narrow");
    const auto* narrowLeaf = find(rows, "p_narrow", "u_narrow.u_leaf");
    check(narrowMid && narrowMid->result == LoweringCoverage::Full && !narrowMid->roundTrips,
          "p_narrow: the truncating first edge lands but does not round trip");
    check(narrowLeaf && narrowLeaf->result == LoweringCoverage::Full && narrowLeaf->roundTripsOneHop,
          "p_narrow: the whole-wire second edge recovers its parent's sentence exactly");
    check(narrowLeaf && !narrowLeaf->roundTrips,
          "p_narrow: ... and still fails the round trip, because that sentence is not the author's");
    const auto* shapeMid = find(rows, "p_shape", "u_shape");
    const auto* shapeLeaf = find(rows, "p_shape", "u_shape.u_leaf");
    check(shapeMid && shapeMid->result == LoweringCoverage::Full && shapeMid->roundTrips,
          "p_shape: a signed-to-unsigned connection of the same width is the same wires and round trips");
    check(shapeLeaf && shapeLeaf->result == LoweringCoverage::Full && shapeLeaf->roundTrips &&
              shapeLeaf->roundTripsOneHop,
          "p_shape: and so does the grandchild, through both edges");
}

// THE ROUTE IS UNDONE EDGE BY EDGE (2026-10-22 review). The alias map lets
// a property jump from the top straight to a grandchild, so the earlier test
// above never undid two edges in a row. This one forces the edges: the Coral
// command-bundle corpus of test/tools/concat_cmd_unit.sv, copied verbatim,
// under a wiring-only top whose signed input feeds the unsigned `evl' member
// (the reviewer's fixture). The first edge changes shape, the second is a
// concatenation no alias can skip, the third is a whole wire. Every landing
// must round trip to the top. Then two explicit chains through transportDown:
// a route that changes shape twice still round trips, and a route that
// truncates does not, however exact its later edges are.
void testRoundTripUndoesEveryEdge() {
    const std::string composed = R"(
module cmd_sink(input clk, input [19:0] cmd_i, output logic o);
    always_ff @(posedge clk) o <= |cmd_i;
endmodule
module cmd_queue(input clk, input [19:0] lcmd, output logic o);
    cmd_sink u_sink(.clk(clk), .cmd_i(lcmd), .o(o));
endmodule
module concat_cmd_unit(input clk,
                       input [4:0] uop_vstart,
                       input [4:0] uop_index_max,
                       input [7:0] evl,
                       input force_vma_agnostic,
                       input force_vta_agnostic,
                       output logic o_q);
    cmd_queue u_lcq(.clk(clk),
                    .lcmd({uop_vstart, uop_index_max, evl,
                           force_vma_agnostic, force_vta_agnostic}),
                    .o(o_q));
endmodule
module top(input clk, input signed [7:0] s, output o);
  concat_cmd_unit u_shape(.clk(clk), .uop_vstart(5'b0), .uop_index_max(5'b0),
    .evl(s), .force_vma_agnostic(1'b0), .force_vta_agnostic(1'b0), .o_q(o));
  p_shape: assert property (@(posedge clk) s != 8'sd0);
endmodule
)";
    auto rows = transportsOf("roundtrip-every-edge", composed, "top");
    for (const char* instance : {"u_shape", "u_shape.u_lcq", "u_shape.u_lcq.u_sink"}) {
        const auto* row = find(rows, "p_shape", instance);
        check(row && row->result == LoweringCoverage::Full && row->roundTrips,
              std::string("p_shape @ ") + instance + ": lands and round trips to the top");
    }
    const auto* deepest = find(rows, "p_shape", "u_shape.u_lcq.u_sink");
    check(deepest && deepest->routeDepth == 2,
          "the deepest landing came through two earlier edges, so two edges were undone");

    const std::string chains = R"(
module leaf_n(input [3:0] q, output [3:0] o);
  assign o = q;
endmodule
module mid_n(input [3:0] p, output [3:0] o);
  leaf_n u_leaf(.q(p), .o(o));
endmodule
module leaf_t(input signed [7:0] v, output signed [7:0] o);
  assign o = v;
endmodule
module mid_t(input [7:0] u, output signed [7:0] o);
  leaf_t u_leaf(.v(u), .o(o));
endmodule
module top(input clk, input [7:0] w, input signed [7:0] s, output [3:0] on, output signed [7:0] ot);
  mid_n u_narrow(.p(w), .o(on));
  mid_t u_twice(.u(s), .o(ot));
  p_narrow: assert property (@(posedge clk) w != 8'd0);
  p_twice: assert property (@(posedge clk) s != 8'sd0);
endmodule
)";
    ElaborateOptions options;
    options.files.push_back(writeTemp("roundtrip-chains", chains));
    options.top = "top";
    options.verbosity = 0;
    auto design = ElaboratedDesign::elaborate(options);
    auto monitors = veval::sva::monitors(design.transitionSystem(), design.messageHandler());
    auto edges = veval::lowering::connectionMap(design.transitionSystem());
    auto aliases = veval::lowering::signalAliases(design.transitionSystem());
    auto monitorOf = [&](const std::string& suffix) -> const veval::sva::Monitor* {
        for (const auto& monitor : monitors.monitors)
            if (monitor.property.size() >= suffix.size() &&
                monitor.property.compare(monitor.property.size() - suffix.size(), suffix.size(), suffix) == 0)
                return &monitor;
        return nullptr;
    };
    auto edgeOf = [&](const std::string& suffix) -> const veval::lowering::InstanceEdge* {
        for (const auto& edge : edges)
            if (edge.instance.size() >= suffix.size() &&
                edge.instance.compare(edge.instance.size() - suffix.size(), suffix.size(), suffix) == 0)
                return &edge;
        return nullptr;
    };
    auto chain = [&](const char* property, const char* mid, const char* leaf, bool expected, const std::string& label) {
        const auto* original = monitorOf(property);
        const auto* first = edgeOf(mid);
        const auto* second = edgeOf(leaf);
        if (!original || !first || !second) { check(false, label + ": fixture pieces missing"); return; }
        auto hop1 = veval::lowering::transportDown(*original, *first, aliases);
        auto hop2 = veval::lowering::transportDown(hop1.monitor, *second, aliases);
        check(hop1.result == LoweringCoverage::Full && hop2.result == LoweringCoverage::Full,
              label + ": both explicit edges land");
        check(veval::lowering::roundTripsToTop(*original, {&hop2, &hop1}) == expected, label);
    };
    chain("p_twice", "u_twice", "u_twice.u_leaf", true,
          "p_twice: signed to unsigned to signed, same width twice, round trips through both edges");
    chain("p_narrow", "u_narrow", "u_narrow.u_leaf", false,
          "p_narrow: a truncating first edge fails the composed round trip whatever follows");
}

// A parent that hands its child the complement of a signal. Coral's backend
// issues to the multiply unit this way (`assign _040_ = ~fifo_almost_empty;
// .uop_valid(_040_)'), and a property about the FIFO status reached nothing.
// The signal equals the complement of the port, so the property lands, its
// bit read prints as a plain port bit, and the round trip recovers it.
const char* complementDesign = R"(
    module unit(input clk, input logic [1:0] valid, output logic [1:0] r);
      always_ff @(posedge clk) r <= valid;
    endmodule

    module backend(input clk, input logic [1:0] empty, output logic [1:0] r);
      logic [1:0] v;
      assign v = ~empty;
      unit u_unit(.clk(clk), .valid(v), .r(r));
    endmodule

    module spec(input clk, input logic [1:0] empty);
      logic [1:0] r;
      backend u_dut(.clk(clk), .empty(empty), .r(r));
      p_issue: assert property (@(posedge clk) !u_dut.empty[0] |=> u_dut.r[0]);
    endmodule
  )";

void testComplementCarries() {
    auto transports = transportsOf("complement", complementDesign, "spec");
    const auto* landing = find(transports, "p_issue", "u_dut.u_unit");
    check(landing != nullptr && landing->result == LoweringCoverage::Full,
          "a property about a signal the parent inverts into a child's port "
          "lands on the child");
    check(landing != nullptr && landing->roundTrips,
          "and its round trip recovers the original property");
    bool tagged = false;
    if (landing != nullptr)
        for (const auto& fate : landing->fates) {
            const auto path = fate.path();
            if (std::find(path.begin(), path.end(), "complement") != path.end())
                tagged = true;
        }
    check(tagged, "the carried signal's route says it went through a complement");
    const auto printed =
        landing != nullptr ? asString(landing->monitor.sourceProperty) : "";
    check(landing != nullptr && printed.find("valid") != std::string::npos &&
              printed.find('~') == std::string::npos &&
              printed.find("empty") == std::string::npos,
          "the printed property reads the port bit directly: " + printed);
}

void testMissingAbortStrengthensOnlyAssertions() {
    // Controlled binding variants of the existing passthrough corpus. The
    // child has no reset input; this checks transport, not a new ISA rule.
    const std::string source = R"(
module abort_leaf(input clk, input a, output reg y); always @(posedge clk) y<=a; endmodule
module abort_mid(input clk, input a, output y); abort_leaf u_leaf(.clk(clk),.a(a),.y(y)); endmodule
module abort_reset(input clk, input rst, input a, output reg y);
  always @(posedge clk) y<=rst ? 1'b0 : a;
endmodule
module top(input clk, input rst, input a, input extra, output y, output z);
  abort_mid u_mid(.clk(clk),.a(a),.y(y));
  abort_reset u_kept(.clk(clk),.rst(rst),.a(a),.y(z));
  p: assert property (@(posedge clk) disable iff (rst) a |=> y);
  env: assume property (@(posedge clk) disable iff (rst) a |=> y);
  reset_contract_guard: assume property (@(posedge clk) disable iff (rst) a |=> y);
  body_reset: assert property (@(posedge clk) disable iff (rst) (rst || a) |=> y);
  missing: assert property (@(posedge clk) disable iff (rst) (a && extra) |=> y);
  input_only: assert property (@(posedge clk) disable iff (rst) a);
  kept: assert property (@(posedge clk) disable iff (rst) a |=> z);
endmodule
)";
    const auto rows = transportsOf("abort_drop", source, "top");
    for (const auto* instance : {"u_mid", "u_mid.u_leaf"}) {
        const auto* p = find(rows, "p", instance);
        check(p && p->result == LoweringCoverage::Full && p->roundTrips && p->abortDropped,
              std::string("abort-free assertion body reaches ") + instance);
        if (p) {
            check(p->monitor.abortDropped && p->monitor.abortAtoms.empty() &&
                      p->monitor.sourceProperty.id() != ID_sva_disable_iff &&
                      asString(p->monitor.errorSignal).find("rst") == std::string::npos &&
                      asString(p->monitor.trans).find("rst") == std::string::npos,
                  "printed and executable monitors both omit abort");
            check(!usableAsAssumption(*p) && assumeGrade(*p) == AssumeGrade::Refused,
                  "stronger body is never a granted assumption");
            auto corrupted = *p;
            corrupted.monitor.errorSignal = not_exprt{corrupted.monitor.errorSignal};
            check(!veval::lowering::roundTripsToTop(p->source, {&corrupted}),
                  "abort removal does not bypass round-trip checks on the body");
        }
        for (const auto* name : {"env", "reset_contract_guard", "body_reset", "missing"}) {
            const auto* rejected = find(rows, name, instance);
            check(rejected && !rejected->abortDropped && rejected->result != LoweringCoverage::Full,
                  std::string("missing abort does not admit ") + name);
        }
        const auto* input = find(rows, "input_only", instance);
        check(input && input->abortDropped && !input->isAssumptionHere && !usableAsAssumption(*input),
              "input-only strengthened assertion remains an obligation");
    }
    const auto* kept = find(rows, "kept", "u_kept");
    check(kept && kept->result == LoweringCoverage::Full && !kept->abortDropped &&
              kept->monitor.sourceProperty.id() == ID_sva_disable_iff,
          "an available abort is preserved");
    std::ostringstream report;
    veval::lowering::writeJson(rows, report);
    check(report.str().find("\"abort_dropped\": true") != std::string::npos &&
              report.str().find("target-implies-source") != std::string::npos,
          "transport records the strengthening direction");
    if (const auto* owner = find(rows, "p", "u_mid")) {
        // Controlled saved outcomes: the guarded consumer may use a proof
        // of the body, but a body CE does not refute the guarded premise.
        auto consumer = *owner;
        consumer.instance = "top.consumer";
        consumer.abortDropped = false;
        consumer.isAssumptionHere = true;
        consumer.monitor = owner->source;
        symbol_tablet symbols;
        namespacet ns(symbols);
        veval::lowering::ProofLine outcome;
        outcome.content = veval::lowering::propertyFingerprint(*owner, ns);
        for (const auto* status : {"proved", "refuted"}) {
            outcome.status = status;
            const auto debt = veval::lowering::buildAssumptionDependencies(
                {*owner, consumer},
                {{veval::lowering::proofKey(owner->instance, owner->property), outcome}}, {}, ns);
            const auto* record = debt.at(consumer.instance, consumer.property);
            check(record && record->classification ==
                      (std::string(status) == "proved" ? "proved" : "undecided"),
                  std::string("abort-free owner ") + status + " has the correct implication direction");
        }
    }
}

// Controlled attribution maps exercise the lookup, not a hardware proof.
// A small target and a small reach set must choose the same earliest-stage
// witness, including the existing map-order tie break and clock domain.
void testSequentialIntersectionWitness() {
    using namespace veval::lowering;
    const symbol_exprt source{"top.seq_source", bool_typet{}};
    const symbol_exprt a{"top.seq_a", bool_typet{}};
    const symbol_exprt b{"top.seq_b", bool_typet{}};
    const auto tie = std::min(a.get_identifier(), b.get_identifier());
    auto one = [&](bool manyPorts, bool tied, bool computed) {
        veval::sva::Monitor monitor;
        monitor.property = "top.p_seq_intersection";
        monitor.init = true_exprt{};
        monitor.trans = true_exprt{};
        monitor.errorSignal = source;
        monitor.livenessSignal = false_exprt{};
        InstanceEdge edge;
        edge.instance = "top.child";
        edge.module = "leaf";
        edge.bindings.emplace_back(symbol_exprt{"top.child.a", bool_typet{}}, a,
                                   false, BindingKind::Whole);
        edge.bindings.emplace_back(symbol_exprt{"top.child.b", bool_typet{}},
                                   computed ? exprt{not_exprt{b}} : exprt{b}, false,
                                   computed ? BindingKind::Computed : BindingKind::Whole);
        SequentialReach reach;
        for (const auto& signal : {a, b}) {
            const auto key = signal.get_identifier();
            reach.byClass[key] = key;
            reach.stages[key] = key == b.get_identifier() && !tied ? 1 : 2;
            reach.route[key] = {source.get_identifier(), key};
            reach.lastRegister[key] = key == a.get_identifier()
                ? irep_idt{"top.domain_a.q"} : irep_idt{"top.domain_b.q"};
        }
        for (unsigned i = 0; i != 24; ++i) {
            const symbol_exprt noise{"top.seq_noise_" + std::to_string(i), bool_typet{}};
            if (manyPorts) {
                edge.bindings.emplace_back(
                    symbol_exprt{"top.child.noise_" + std::to_string(i), bool_typet{}},
                    noise, false, BindingKind::Whole);
            } else {
                // This faster path reaches no target port and cannot win.
                reach.byClass[noise.get_identifier()] = noise.get_identifier();
                reach.stages[noise.get_identifier()] = 1;
            }
        }
        ReachCache cache{{source.get_identifier(), reach}};
        Attribution attribution;
        attribution.clocks = {{"top.child", "clk"}, {"top.domain_a", "clk"},
                              {"top.domain_b", "other_clk"}};
        return transportDown(monitor, edge, {}, attribution, {}, &cache);
    };
    for (bool tied : {false, true}) for (bool computed : {false, true}) {
        const auto smallTarget = one(false, tied, computed);
        const auto smallReach = one(true, tied, computed);
        const auto chosen = tied ? tie : b.get_identifier();
        check(smallTarget.result == LoweringCoverage::Blocked &&
                  smallTarget.fates.size() == 1 && smallReach.fates.size() == 1,
              "sequential attribution remains a refusal, not a lowering certificate");
        if (smallTarget.fates.size() != 1 || smallReach.fates.size() != 1) continue;
        const auto& x = smallTarget.fates.front();
        const auto& y = smallReach.fates.front();
        check(x.witness == y.witness && x.reasons() == y.reasons(),
              "either intersection direction preserves the full witness and reasons");
        check(x.witness.find("via top.seq_source -> " + id2string(chosen)) != std::string::npos,
              "intersection preserves minimum stages and map-order ties");
        check(x.fall == (chosen == a.get_identifier() ? FallFact::Registered : FallFact::CrossClock),
              "intersection preserves the selected witness clock domain");
    }
}

void testEmptyMonitorIsolation() {
    PropertyLanding first, second;
    const auto before = second.monitor;
    first.monitor.stateSymbol.set_identifier("private-state");
    first.monitor.sourceProperty = true_exprt{};
    first.source.abortAtoms.emplace_back("private-reset", bool_typet{});
    first.monitor.property = "private-property";
    check(second.monitor.stateSymbol == before.stateSymbol &&
              second.monitor.sourceProperty.is_nil() &&
              second.monitor.property.empty() && second.source.abortAtoms.empty(),
          "editing an empty transport monitor cannot alter another row");
    const PropertyLanding later;
    check(later.monitor.stateSymbol == before.stateSymbol &&
              later.monitor.sourceProperty.is_nil() && later.source.abortAtoms.empty(),
          "editing a monitor cannot alter defaults of future rows");
}

void testSharedDependencyDag() {
    const symbol_exprt a{"Verilog::top.u_logic.a", bool_typet{}};
    const symbol_exprt b{"Verilog::top.u_logic.b", bool_typet{}};
    const symbol_exprt q{"Verilog::top.u_logic.q", bool_typet{}};
    const symbol_exprt r{"Verilog::top.u_logic.r", bool_typet{}};
    exprt shared = b;
    for (unsigned i = 0; i < 28; ++i)
        shared = if_exprt{a, shared, not_exprt{shared}};

    transition_systemt system;
    system.trans_expr.invar() = and_exprt{
        equal_exprt{q, shared}, equal_exprt{r, shared}};
    exprt next{ID_next_symbol, bool_typet{}};
    next.set(ID_identifier, q.get_identifier());
    system.trans_expr.trans() = equal_exprt{next, shared};
    const std::set<irep_idt> expected{a.get_identifier(), b.get_identifier()};
    const auto comb = veval::lowering::combinationalDrives(system);
    const auto delayed = veval::lowering::delayedDrives(system);
    check(comb.at(q.get_identifier()) == expected &&
              comb.at(r.get_identifier()) == expected &&
              delayed.at(q.get_identifier()) == expected,
          "shared DAG dependencies remain complete for every assignment");

    veval::lowering::InstanceEdge logic, empty;
    logic.instance = "top.u_logic";
    empty.instance = "top.u_empty";
    const auto boxes = veval::lowering::blackboxInstances(system, {logic, empty});
    check(boxes == veval::lowering::BlackboxSet{"top.u_empty"},
          "shared expressions establish the owning instance's body only");
}

void testCompactForwardDrives() {
    using namespace veval::lowering;
    const symbol_exprt a{"a", bool_typet{}}, b{"b", bool_typet{}};
    const symbol_exprt q{"q", bool_typet{}}, r{"r", bool_typet{}};
    transition_systemt system;
    const equal_exprt logic{q, and_exprt{a, b}};
    system.trans_expr.invar() = and_exprt{exprt::operandst{
        logic, logic, equal_exprt{r, a}, equal_exprt{a, b}, equal_exprt{r, r}}};
    exprt nextQ{ID_next_symbol, bool_typet{}}, nextB{ID_next_symbol, bool_typet{}};
    nextQ.set(ID_identifier, q.get_identifier());
    nextB.set(ID_identifier, b.get_identifier());
    system.trans_expr.trans() = and_exprt{
        equal_exprt{nextQ, and_exprt{q, a}}, equal_exprt{r, nextB}};
    ForwardDrives expectedComb{
        {a.get_identifier(), {q.get_identifier(), r.get_identifier(), b.get_identifier()}},
        {b.get_identifier(), {q.get_identifier(), a.get_identifier()}},
        {r.get_identifier(), {a.get_identifier()}}};
    ForwardDrives expectedDelayed{
        {q.get_identifier(), {q.get_identifier()}},
        {a.get_identifier(), {q.get_identifier()}},
        {r.get_identifier(), {b.get_identifier()}}};
    for (auto& entry : expectedComb) std::sort(entry.second.begin(), entry.second.end());
    const auto actual = attributionInputs(system, {}, {});
    check(actual.combinational == expectedComb && actual.delayed == expectedDelayed,
          "compact drives keep both named directions, remove duplicates, and retain clocked holds");
}

void testSharedInteriorDependencies() {
    using namespace veval::lowering;
    const symbol_exprt q{"q", bool_typet{}}, r{"r", bool_typet{}};
    const symbol_exprt extra{"extra", bool_typet{}};
    exprt::operandst inputs;
    std::set<irep_idt> expected{extra.get_identifier()};
    for (unsigned i = 0; i < 21; ++i) {
        const symbol_exprt input{"input" + std::to_string(i), bool_typet{}};
        inputs.push_back(input);
        expected.insert(input.get_identifier());
    }
    const and_exprt broad{inputs};
    const or_exprt nested{broad, extra};
    transition_systemt system;
    system.trans_expr.invar() = and_exprt{
        equal_exprt{q, and_exprt{broad, nested}}, equal_exprt{r, nested}};
    const auto drives = combinationalDrives(system);
    check(drives.at(q.get_identifier()) == expected &&
              drives.at(r.get_identifier()) == expected,
          "a shared interior subtree keeps dependencies already visited in a sibling");

    exprt shared = inputs.front();
    for (unsigned i = 0; i < 100; ++i)
        shared = if_exprt{extra, shared, not_exprt{shared}};
    system.trans_expr.invar() = and_exprt{
        equal_exprt{q, not_exprt{shared}}, equal_exprt{r, or_exprt{shared, extra}}};
    const auto smallDrives = combinationalDrives(system);
    const std::set<irep_idt> small{extra.get_identifier(), inputs.front().get(ID_identifier)};
    check(smallDrives.at(q.get_identifier()) == small &&
              smallDrives.at(r.get_identifier()) == small,
          "different assignment roots retain all names in their shared interior DAG");
}

void testParallelDependencies() {
    using namespace veval::lowering;
    const symbol_exprt input{"parallel.input", bool_typet{}};
    const symbol_exprt enable{"parallel.enable", bool_typet{}};
    exprt shared = input;
    for (unsigned i = 0; i < 40; ++i)
        shared = if_exprt{enable, shared, not_exprt{shared}};
    exprt::operandst combinational, delayed;
    for (unsigned i = 0; i < 640; ++i) {
        const symbol_exprt q{"parallel.q" + std::to_string(i), bool_typet{}};
        const equal_exprt comb{q, or_exprt{shared, q}};
        // Equalities shared across distinct work chunks must still produce
        // exactly the same unique edges as a single serial traversal.
        combinational.push_back(and_exprt{comb, comb});
        delayed.push_back(equal_exprt{next_symbol_exprt{q.get_identifier(), q.type()},
                                     if_exprt{enable, shared, q}});
    }
    transition_systemt system;
    system.trans_expr.invar() = and_exprt{combinational};
    system.trans_expr.trans() = and_exprt{delayed};
    const auto before = shared.read().ref_count;
    const auto serial = attributionInputs(system, {}, {}, 1);
    for (const auto workers : {2u, 4u, 8u}) {
        const auto parallel = attributionInputs(system, {}, {}, workers);
        check(parallel.combinational == serial.combinational &&
                  parallel.delayed == serial.delayed && parallel.clocks == serial.clocks,
              "parallel dependency graphs preserve every edge and witness ordering (" +
                  std::to_string(workers) + " workers)");
        check(shared.read().ref_count == before,
              "parallel extraction leaves shared IR ownership untouched");
    }
    const auto zero = attributionInputs(system, {}, {}, 0);
    check(zero.combinational == serial.combinational && zero.delayed == serial.delayed,
          "zero workers at the library boundary falls back to serial extraction");
    transition_systemt empty;
    check(attributionInputs(empty, {}, {}, 8).empty(), "parallel extraction accepts an empty design");
}

void testBlackboxCommonScopes() {
    using namespace veval::lowering;
    InstanceEdge parent, child, neighbor, pass, duplicate;
    parent.instance = "top.u_a";
    child.instance = "top.u_a.child";
    neighbor.instance = "top.u_a1";
    pass.instance = "top.u_pass";
    duplicate.instance = "top.u_duplicate";
    const symbol_exprt a{"Verilog::top.u_a.child.a", bool_typet{}};
    const symbol_exprt b{"Verilog::top.u_a.child.b", bool_typet{}};
    const symbol_exprt outside{"Verilog::top.u_a1.x", bool_typet{}};
    const symbol_exprt d{"Verilog::top.u_duplicate.x", bool_typet{}};
    const symbol_exprt p{"Verilog::top.u_pass.p", bool_typet{}};
    const symbol_exprt q{"Verilog::top.u_pass.q", bool_typet{}};
    transition_systemt system;
    system.trans_expr.invar() = and_exprt{exprt::operandst{
        equal_exprt{a, and_exprt{b, outside}},
        equal_exprt{d, d}, equal_exprt{p, q}}};
    check(blackboxInstances(system, {parent, child, neighbor, pass, duplicate}) ==
              BlackboxSet{child.instance, neighbor.instance, duplicate.instance},
          "blackbox bodies need two distinct names in the final common instance scope");
}

void testSequentialArrivalImprovements() {
    using namespace veval::lowering;
    const irep_idt source{"source"}, first{"first"}, second{"second"};
    const irep_idt registered{"registered"}, target{"target"}, end{"end"};
    Attribution graph;
    graph.combinational[source] = {first, target};
    std::sort(graph.combinational[source].begin(), graph.combinational[source].end());
    graph.combinational[first] = {second};
    graph.combinational[target] = {end};
    graph.delayed[source] = {registered};
    graph.delayed[registered] = {target};
    graph.delayed[second] = {target};
    const auto oldHops = sequentialHops;
    sequentialHops = 4;
    const auto reach = sequentialReach(source, {}, {}, graph);
    sequentialHops = oldHops;
    check(reach.stages.at(target) == 1 && reach.stages.at(end) == 1 &&
              reach.route.at(end) == std::vector<irep_idt>{source, first, second, target, end} &&
              reach.lastRegister.at(end) == target,
          "a later path with fewer clock edges improves the witness despite a same-cycle arrival");
}

int main() {
    testEmptyMonitorIsolation();
    testSharedDependencyDag();
    testCompactForwardDrives();
    testSharedInteriorDependencies();
    testParallelDependencies();
    testBlackboxCommonScopes();
    testSequentialArrivalImprovements();
    if (!haveSpot()) {
        std::cout << "SKIP -- ltl2tgba not on PATH; install Spot to run "
                     "these tests\n";
        return 0;
    }

    // The rewriting tests look at every landing a property can be represented
    // at, the reader's assumption-by-direction included; placement is a
    // separate rule with its own test below.
    veval::lowering::singlePathPlacement = false;
    testLandsOnTheRightChild();
    testAlreadyLocalIsInJson();
    testBlockedSaysWhy();
    testAtomsAreRenamedAndNothingElseIs();
    testSliceDoesNotSubstitute();
    testReachesAGrandchild();
    testSliceRebasesExactly();
    testConcatenatedSlices();
    testRebasePrintsTheRightBits();
    testDesignStatedContractsInProduct();
    testCertificateIsBounded();
    testBlackboxCriterion();
    testWholeMemberConcatCarries();
    testWholeMemberConcatPrints();
    testFixedConcatLayouts();
    testFixedLayoutCoverage();
    testFixedLayoutCastBoundaries();
    testPreparedEdgesKeepMonitorAndCallContext();
    testSharedEdgesAndPerPropertyDedup();
    testSinglePathPlacement();
    testEscapedInstancePlacement();
    testAliasInputsKeepTheirOwnBindings();
    veval::lowering::singlePathPlacement = false;
    testRoundTripComposesToTheTop();
    testRoundTripUndoesEveryEdge();
    testComplementCarries();
    testMissingAbortStrengthensOnlyAssertions();
    testSequentialIntersectionWitness();

    std::cout << (failures == 0 ? "PASS" : "FAIL") << " -- " << failures
              << " failure(s)\n";
    return failures == 0 ? 0 : 1;
}
