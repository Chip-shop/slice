// Spec tests for transport. The properties under test are the ones that make
// a transported property trustworthy: that a property lands on the child it
// is actually about and nowhere else, that a signal is only substituted when
// the child really sees all of it, and that the automaton comes through
// unchanged apart from its atoms.
//
// Building a monitor shells out to Spot's ltl2tgba. When it is not on PATH
// these tests skip rather than fail: Spot is GPL-3 and deliberately not part
// of this repository, so a checkout without it is a normal state.

#include <cstdlib>
#include <fstream>
#include <iostream>
#include <sstream>
#include <string>
#include <vector>

#include <util/format_expr.h>
#include <util/namespace.h>

#include <ebmc/transition_system.h>

#include "../automaton/BuechiMonitor.h"
#include "../frontend/ElaboratedDesign.h"
#include "ConnectionMap.h"
#include "Certificate.h"
#include "ModuleSpec.h"
#include "PropertyTransport.h"

using veval::frontend::ElaborateOptions;
using veval::frontend::ElaboratedDesign;
using veval::transport::Transport;
using veval::transport::TransportResult;
using veval::transport::AssumeGrade;
using veval::transport::assumeGrade;
using veval::transport::kNoPortBinding;
using veval::transport::usableAsAssumption;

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

std::vector<Transport> transportsOf(const std::string& name,
                                    const std::string& source,
                                    const std::string& top) {
    ElaborateOptions options;
    options.files.push_back(writeTemp(name, source));
    options.top = top;
    options.verbosity = 0;

    auto design = ElaboratedDesign::elaborate(options);
    auto monitors = veval::automaton::monitors(design.transitionSystem(),
                                               design.messageHandler());
    auto edges = veval::transport::connectionMap(design.transitionSystem());
    auto aliases = veval::transport::signalAliases(design.transitionSystem());
    return veval::transport::transportAll(monitors, edges, aliases);
}

const Transport* find(const std::vector<Transport>& transports,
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
        TransportResult expected;
        const char* what;
    };
    const Case cases[] = {
        {"p_reset", "u_c1", TransportResult::Full,
         "a property about `done' transports to the child that drives it"},
        {"p_reset", "u_c0", TransportResult::Blocked,
         "and is blocked at the child that does not"},
        {"p_local", "u_c0", TransportResult::Full,
         "a property about `mid' transports to the child that produces it"},
        // D6 (SPEC-broadcast): PART ARRIVED. `mid' is this child's `v_i' and
        // genuinely gets here; `go' does not exist below the parent. Before
        // D6 that read `blocked', which said the property has nothing to do
        // with u_c1 -- false about it, and the same word the ledger uses for
        // the 424,376 coral records that really do have nothing to do with
        // their instance.
        {"p_local", "u_c1", TransportResult::Partial,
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
                veval::transport::EdgeFact::Kind::AlreadyLocal)
                typed = true;
    check(typed, "a hierarchical observation is typed already-local");

    std::ostringstream json;
    veval::transport::writeJson(transports, json);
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
    auto monitors = veval::automaton::monitors(design.transitionSystem(),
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

    check(transport->result != TransportResult::Full,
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
    check(child != nullptr && child->result == TransportResult::Full,
          "a property reaches the child it is about");

    const auto* grandchild = find(transports, "p_reset", "u_mid.u_leaf");
    check(grandchild != nullptr && grandchild->result == TransportResult::Full,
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
        if (transport.result == TransportResult::Blocked &&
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
                  transport->result == TransportResult::Full,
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
    check(outside != nullptr && outside->result != TransportResult::Full,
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
                  transport->result == TransportResult::Full,
              std::string("a read inside one of the pieces transports (") +
                  one.property + ")");
        if (transport == nullptr) continue;
        check(asString(transport->monitor.errorSignal).find(one.expected) !=
                  std::string::npos,
              std::string("and lands where the piece sits (") + one.expected +
                  ")");
    }

    const auto* gone = find(transports, "p_b4", "u_kid");
    check(gone != nullptr && gone->result != TransportResult::Full,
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
    auto monitors = veval::automaton::monitors(design.transitionSystem(),
                                               design.messageHandler());
    auto edges = veval::transport::connectionMap(design.transitionSystem());
    auto aliases = veval::transport::signalAliases(design.transitionSystem());
    auto transports =
        veval::transport::transportAll(monitors, edges, aliases);

    const auto* high = find(transports, "p_lane_high", "u_lane2");
    const auto* low = find(transports, "p_lane_low", "u_lane2");
    const auto* ext = find(transports, "p_exp", "u_exp");
    check(high != nullptr && low != nullptr && ext != nullptr,
          "all three landings are present");
    if (high == nullptr || low == nullptr || ext == nullptr) return;

    check(high->rebasePrintable && low->rebasePrintable,
          "a single contiguous run is printable");
    check(!ext->rebasePrintable,
          "a sign extension -- two runs, one bit arriving twice -- is not");

    std::string outDir = "/tmp/veval_modulespec_t2";
    namespacet ns(design.transitionSystem().symbol_table);
    veval::transport::ModuleSpecOptions product;
    product.outDir = outDir;
    product.boundary = options.top;
    product.boundarySpecPath = corpusPath("partial_unit.sv");
    auto stats =
        veval::transport::writeModuleSpecs(transports, aliases, ns, product);
    check(stats.tier1 == 2 && stats.tier2Partial == 1,
          "two properties are written out and one becomes a Tier-2 pointer");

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

    // THE SPLIT (PLAN-2d D2). The multi-run landing is Tier-2: it moves to
    // the notes file whole, and the module -- which has nothing else -- gets
    // no .sv at all rather than a wrapper stating nothing. The notes file is
    // one level down, in `Tier2/', where every notes file goes.
    auto exponent = slurp(outDir + "/Tier2/exp_add_notes.md");
    check(exponent.find("Should read spec from") != std::string::npos &&
              exponent.find("partial_unit.sv (p_exp)") != std::string::npos,
          "the Tier-2 entry points at the boundary specification and the "
          "property in it");
    check(exponent.find("2 run(s)") != std::string::npos,
          "and still prints the runs that stopped it");
    check(exponent.find("NOTHING IN THIS FILE IS ASSERTED OR ASSUMED") !=
              std::string::npos,
          "the notes file says outright that it states nothing");
    check(slurp(outDir + "/exp_add_spec.sv").empty(),
          "a module with only Tier-2 entries gets no .sv: an empty wrapper "
          "would be a specification stating nothing");
    // `assume-only', not `unknown' (Leiqi, 2026-08-10). The landing was never
    // a proof obligation, so it must not read as one nobody got to: the same
    // word prove::proveProducts writes into verdicts.json for it, so a reader
    // of the product and a reader of the record count the same rows.
    check(occurrences(lane, "// proof: ") == 2 &&
              lane.find("proof: assume-only (not attempted: assumed here, "
                        "discharged where it is asserted)") !=
                  std::string::npos,
          "every Tier-1 entry carries a proof line, and an entry assumed "
          "here says `assume-only' and why no engine was asked");
    check(lane.find("proof: unknown (not attempted: assumed here") ==
              std::string::npos,
          "and never `unknown', which would put a non-obligation in the "
          "undecided column");
    check(lane.find("claim:") == std::string::npos &&
              lane.find("equivalent") == std::string::npos &&
              lane.find("notice") == std::string::npos,
          "and the retired vocabulary is gone from the product");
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
    auto monitors = veval::automaton::monitors(design.transitionSystem(),
                                               design.messageHandler());
    auto edges = veval::transport::connectionMap(design.transitionSystem());
    auto aliases = veval::transport::signalAliases(design.transitionSystem());
    auto transports =
        veval::transport::transportAll(monitors, edges, aliases);

    std::string outDir = "/tmp/veval_modulespec_contracts";
    namespacet ns(design.transitionSystem().symbol_table);
    veval::transport::ModuleSpecOptions product;
    product.outDir = outDir;
    product.boundary = options.top;
    auto stats =
        veval::transport::writeModuleSpecs(transports, aliases, ns, product);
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
    auto monitors = veval::automaton::monitors(design.transitionSystem(),
                                               design.messageHandler());
    auto edges = veval::transport::connectionMap(design.transitionSystem());
    auto aliases = veval::transport::signalAliases(design.transitionSystem());
    auto transports = veval::transport::transportAll(monitors, edges, aliases);

    auto certificate = [&](std::size_t hops, std::size_t bytes) {
        std::ostringstream text;
        veval::transport::writeCertificates(transports,
                                            design.transitionSystem(), text,
                                            hops, bytes);
        return text.str();
    };

    auto wide = certificate(8, veval::transport::defaultEvidenceBytes);
    auto tight = certificate(veval::transport::defaultEvidenceHops,
                             veval::transport::defaultEvidenceBytes);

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
    auto capped = certificate(veval::transport::defaultEvidenceHops, 2048);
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
    auto edges = veval::transport::connectionMap(design.transitionSystem());
    auto blackboxes =
        veval::transport::blackboxInstances(design.transitionSystem(), edges);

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
const veval::transport::Transport::ClaimedRebase* rebaseOf(
    const Transport& transport, const std::string& signalSuffix) {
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
void checkMemberSegment(const Transport* transport, const char* signal,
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
    auto monitors = veval::automaton::monitors(design.transitionSystem(),
                                               design.messageHandler());
    auto edges = veval::transport::connectionMap(design.transitionSystem());
    auto aliases = veval::transport::signalAliases(design.transitionSystem());
    auto transports =
        veval::transport::transportAll(monitors, edges, aliases);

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
        check(landing != nullptr && landing->result == TransportResult::Full,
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
    check(both != nullptr && both->result == TransportResult::Full &&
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
        check(deep != nullptr && deep->result == TransportResult::Full &&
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
    auto monitors = veval::automaton::monitors(design.transitionSystem(),
                                               design.messageHandler());
    auto edges = veval::transport::connectionMap(design.transitionSystem());
    auto aliases = veval::transport::signalAliases(design.transitionSystem());
    auto transports =
        veval::transport::transportAll(monitors, edges, aliases);

    std::string outDir = "/tmp/veval_modulespec_concat_m1";
    namespacet ns(design.transitionSystem().symbol_table);
    veval::transport::ModuleSpecOptions product;
    product.outDir = outDir;
    product.boundary = options.top;
    auto stats =
        veval::transport::writeModuleSpecs(transports, aliases, ns, product);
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
// Milestone 1 admits whole members and nothing else. test/tools/
// concat_refused_unit.sv holds the three shapes it does not admit, each
// copied off a netlist: members that are slices (coral design.v:339733), a
// repeated bit (PLENA_full design.v:660085, in a bundle), and constant
// padding (coral design.v:339726 / 314632).
//
// The refusal is of the WHOLE BINDING. `p_evl_in_bundle' is the case that
// earns this test: `evl' IS a whole member of u_signext's port, and it still
// must not carry, because it shares that port with a bit that has two homes.
// Admitting the good members of a bad bundle is milestone 2 done without its
// per-bit certificates, and it would be invisible in any count.
void testRefusedConcatShapesStayRefused() {
    ElaborateOptions options;
    options.files.push_back(corpusPath("concat_refused_unit.sv"));
    options.top = "concat_refused_unit";
    options.verbosity = 0;

    auto design = ElaboratedDesign::elaborate(options);
    auto monitors = veval::automaton::monitors(design.transitionSystem(),
                                               design.messageHandler());
    auto edges = veval::transport::connectionMap(design.transitionSystem());
    auto aliases = veval::transport::signalAliases(design.transitionSystem());
    auto transports =
        veval::transport::transportAll(monitors, edges, aliases);

    struct Refused {
        const char* property;
        const char* instance;
        const char* signal;
    };
    const Refused cases[] = {
        {"p_inst_top", "u_slicemem", "inst"},
        {"p_evstart_mid", "u_slicemem", "evstart"},
        {"p_exp_low", "u_signext", "signed_exp_a"},
        {"p_evl_in_bundle", "u_signext", "evl"},
        {"p_csr", "u_pad", "csr_vstart"},
    };

    for (const auto& one : cases) {
        const auto* transport = find(transports, one.property, one.instance);
        std::string label =
            std::string(one.property) + " @ " + one.instance;
        check(transport != nullptr &&
                  transport->result != TransportResult::Full,
              label + ": the shape is not admitted");
        if (transport == nullptr) continue;
        check(transport->claimedRebases.empty(),
              label + ": and nothing is claimed about its bits");

        bool aggregate = false, witnessed = false;
        for (const auto& fate : transport->fates) {
            if (fate.parentSignal.find(one.signal) == std::string::npos)
                continue;
            for (auto reason : fate.reasons())
                if (reason == veval::transport::ReasonCode::
                                  MultiSignalAggregate)
                    aggregate = true;
            witnessed = !fate.witness.empty();
        }
        check(aggregate, label + ": refused as MULTI-SIGNAL-AGGREGATE");
        check(witnessed, label + ": with a witness saying where it stuck");
    }

    // The sharp one: the blocking member is not the observed signal, so a
    // witness that merely echoes what was asked about does not pass.
    const auto* good = find(transports, "p_evl_in_bundle", "u_signext");
    bool namesTheBlocker = false;
    if (good != nullptr)
        for (const auto& fate : good->fates)
            if (fate.witness.find("signed_exp_a") != std::string::npos)
                namesTheBlocker = true;
    check(namesTheBlocker,
          "a whole member of a bad bundle is refused, and the witness names "
          "the member that blocked it rather than the one asked about");

    std::string outDir = "/tmp/veval_modulespec_concat_refused";
    namespacet ns(design.transitionSystem().symbol_table);
    veval::transport::ModuleSpecOptions product;
    product.outDir = outDir;
    product.boundary = options.top;
    product.boundarySpecPath = corpusPath("concat_refused_unit.sv");
    auto stats =
        veval::transport::writeModuleSpecs(transports, aliases, ns, product);
    check(stats.files == 0 && stats.notes == 3 && stats.tier1 == 0 &&
              stats.tier2Partial == 0 && stats.designStated == 0 &&
              stats.tier2Blocked == 5,
          "three notes files, five Tier-2 entries, and not one .sv written");
    auto signext = slurp(outDir + "/Tier2/sink16_notes.md");
    check(signext.find("MULTI-SIGNAL-AGGREGATE") != std::string::npos,
          "the Tier-2 entry states the code");
    check(signext.find("Should read spec from") != std::string::npos &&
              signext.find("concat_refused_unit.sv (p_evl_in_bundle)") !=
                  std::string::npos,
          "and sends the reader to the boundary specification by path and "
          "property");
    check(slurp(outDir + "/sink16_spec.sv").empty(),
          "nothing is asserted or assumed: there is no .sv to assert it in");

    // The same sign extension ALONE is a different route and must not have
    // moved: test/tools/partial_unit.sv's `.exp_a({signed_exp_a[6],
    // signed_exp_a})' mentions one signal, so it still carries as a monitor
    // over two runs with the printed form withheld (PLAN-2c definition 4). If
    // milestone 1 swept single-signal concatenations into the new path, this
    // is where it shows.
    ElaborateOptions single;
    single.files.push_back(corpusPath("partial_unit.sv"));
    single.top = "partial_unit";
    single.verbosity = 0;
    auto old = ElaboratedDesign::elaborate(single);
    auto oldMonitors = veval::automaton::monitors(old.transitionSystem(),
                                                  old.messageHandler());
    auto oldEdges = veval::transport::connectionMap(old.transitionSystem());
    auto oldAliases = veval::transport::signalAliases(old.transitionSystem());
    auto oldTransports =
        veval::transport::transportAll(oldMonitors, oldEdges, oldAliases);
    const auto* ext = find(oldTransports, "p_exp", "u_exp");
    check(ext != nullptr && ext->result == TransportResult::Full &&
              !ext->rebasePrintable,
          "the single-signal sign extension still carries with its printed "
          "form withheld");
    const auto* runs = ext == nullptr ? nullptr : rebaseOf(*ext, "signed_exp_a");
    check(runs != nullptr && runs->segments.size() == 2,
          "and is still two runs of one signal, not a member of a bundle");
}

}  // namespace

int main() {
    if (!haveSpot()) {
        std::cout << "SKIP -- ltl2tgba not on PATH; install Spot to run "
                     "these tests\n";
        return 0;
    }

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
    testRefusedConcatShapesStayRefused();

    std::cout << (failures == 0 ? "PASS" : "FAIL") << " -- " << failures
              << " failure(s)\n";
    return failures == 0 ? 0 : 1;
}
