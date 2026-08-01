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
        {"p_local", "u_c1", TransportResult::Blocked,
         "and is blocked at the child that only consumes it"},
    };

    for (const auto& c : cases) {
        const auto* transport = find(transports, c.property, c.instance);
        check(transport != nullptr && transport->result == c.expected, c.what);
    }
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
    auto stats = veval::transport::writeModuleSpecs(transports, aliases, ns,
                                                    outDir, options.top);
    check(stats.tier1 == 2 && stats.partial == 1,
          "two properties are written out and one is held back as a comment");

    auto lane = slurp(outDir + "/lane_spec.sv");
    // Hand-computed in the corpus header: the run is portLo 0, sigLo 16,
    // width 8, so bundle bit 20 is port bit 4 and bundle bit 16 is port bit 0.
    check(lane.find("elem[7:4] != 4'b1111") != std::string::npos,
          "the read at offset 4 within the run prints as elem[7:4]");
    check(lane.find("elem[3:0] != 4'b0000") != std::string::npos,
          "the read at offset 0 within the run prints as elem[3:0]");
    check(lane.find("in_top_element") == std::string::npos,
          "and the parent's name is nowhere in the file");

    auto exponent = slurp(outDir + "/exp_add_spec.sv");
    check(exponent.find("claim: partial") != std::string::npos &&
              exponent.find("2 run(s)") != std::string::npos,
          "the multi-run landing is a comment that prints its runs");
    check(exponent.find("p_exp: assume") == std::string::npos &&
              exponent.find("p_exp: assert") == std::string::npos,
          "and asserts and assumes nothing");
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
    auto stats = veval::transport::writeModuleSpecs(transports, aliases, ns,
                                                    outDir, options.top);
    check(stats.files == 3 && stats.tier1 == 2 &&
              stats.designStated == 3 && stats.partial == 0 &&
              stats.notices == 0,
          "design-stated contracts have a denominator separate from Tier-1");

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
        const auto sigma = product->find("Sigma tie-off contracts");
        check(sigma != std::string::npos,
              "every tied instance has a design-stated section");
        check(product->find(
                  "sigma_tie_0: assume property (@(posedge clk)\n"
                  "      stall == 1'b0);") != std::string::npos,
              "the real PLENA tie-off shape uses the instance clock");
        check(product->find("sigma_tie_1:") == std::string::npos,
              "sigma labels restart at zero for each instance");
        check(product->find("not broadcast intent") != std::string::npos,
              "the product states that a tie-off is not broadcast intent");
    }
    for (const auto* product : {&first, &second}) {
        const auto sigma = product->find("Sigma tie-off contracts");
        const auto broadcast = product->find("Broadcast properties");
        check(broadcast != std::string::npos && sigma < broadcast,
              "the design-stated section is separated from Tier-1");
    }
    check(contractOnly.find("Broadcast properties") == std::string::npos &&
              contractOnly.find("claim: equivalent --") == std::string::npos,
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
std::size_t occurrences(const std::string& text, const std::string& needle) {
    std::size_t count = 0, at = 0;
    while ((at = text.find(needle, at)) != std::string::npos) count++, at++;
    return count;
}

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

    std::cout << (failures == 0 ? "PASS" : "FAIL") << " -- " << failures
              << " failure(s)\n";
    return failures == 0 ? 0 : 1;
}
