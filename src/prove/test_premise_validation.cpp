// Spec tests for the premise-validation pass, and above all for the one case
// the CLI corpus cannot produce: a transported copy whose claim does NOT
// follow in its justifying context.
//
// The transport machinery cannot be made to create such a copy from source --
// a binding that inverts or otherwise computes is Blocked, so the wrong copy
// never exists to be validated. The ruling therefore asks for the fixture at
// the VALIDATION LAYER'S INPUT FORMAT: the transports vector itself. This
// test takes a healthy run's landings, hand-mutates one assumed copy's
// monitor (the claim `i <= 12' becomes `i + 1 <= 12', which its ancestor's
// `m_in <= 12' does not deliver at m_in = 12), and expects the pass to refute
// it LOUDLY -- verdict `refuted', the banner on the progress stream, the
// counterexample trace on disk. The same landings unmutated must all prove,
// so the refutation is attributable to the mutation and nothing else.
//
// Needs Spot's ltl2tgba to build monitors at all; skips without it.

#include <cstdlib>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <sstream>
#include <string>
#include <vector>

#include <ebmc/transition_system.h>
#include <util/arith_tools.h>
#include <util/namespace.h>

#include "../automaton/BuechiMonitor.h"
#include "../frontend/ElaboratedDesign.h"
#include "../transport/ConnectionMap.h"
#include "../transport/PropertyTransport.h"
#include "Environment.h"
#include "PremiseValidation.h"
#include "ProductProof.h"

using veval::frontend::ElaborateOptions;
using veval::frontend::ElaboratedDesign;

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

// The same three-level chain the CLI corpus uses: an authored assume over a
// chip input, wired whole down to a grandchild.
const char* design = R"(
    module pv_inner(input logic clk, input logic [3:0] i,
                    output logic [3:0] q);
      always_ff @(posedge clk) q <= i;
    endmodule

    module pv_mid(input logic clk, input logic [3:0] m_in,
                  output logic [3:0] m_out);
      logic [3:0] inner_q;
      pv_inner u_inner(.clk(clk), .i(m_in), .q(inner_q));
      always_ff @(posedge clk) m_out <= inner_q;
    endmodule

    module pv_chip(input logic clk, input logic [3:0] in_v,
                   output logic [3:0] out_v);
      pv_mid u_mid(.clk(clk), .m_in(in_v), .m_out(out_v));
    endmodule

    module pv_top(input logic clk, input logic [3:0] in_v,
                  output logic [3:0] out_v);
      pv_chip u_dut(.clk(clk), .in_v(in_v), .out_v(out_v));
      pv_in_small: assume property (@(posedge clk) in_v <= 4'd12);
    endmodule
  )";

std::string writeTemp(const std::string& name, const std::string& text) {
    auto path = std::string("/tmp/veval_premise_") + name + ".sv";
    std::ofstream out(path);
    out << text;
    return path;
}

struct Run {
    veval::prove::PremiseValidationReport report;
    std::string progress;
};

Run runValidation(bool breakInnerCopy, const std::string& traceDir) {
    ElaborateOptions options;
    options.files.push_back(writeTemp("chain", design));
    options.top = "pv_top";
    options.verbosity = 0;

    auto top = ElaboratedDesign::elaborate(options);
    auto monitors = veval::automaton::monitors(top.transitionSystem(),
                                               top.messageHandler());
    auto edges = veval::transport::connectionMap(top.transitionSystem());
    auto aliases = veval::transport::signalAliases(top.transitionSystem());
    auto transports = veval::transport::transportAll(monitors, edges, aliases);

    if (breakInnerCopy) {
        // The mutation: on the grandchild's assumed copy, replace the atom
        // `u_inner.i' with `u_inner.i + 1'. The mutated copy claims
        // `i + 1 <= 12', which `m_in <= 12' does not justify -- m_in = 12 is
        // admitted and breaks it -- so a correct validation pass must refute
        // the obligation. Everything else about the landing (label, flags,
        // round-trip verdict from the ORIGINAL transport) is left alone:
        // this is exactly a transport that silently rewrote the sentence.
        // EVERY row of the pair is mutated, not just the first: transportAll
        // may keep one row per route to the same landing, and the pass
        // deduplicates by (instance, property), so a fixture that mutated
        // only some rows would be at the mercy of which one it kept.
        std::size_t mutated = 0;
        for (auto& row : transports) {
            if (row.instance != "pv_top.u_dut.u_mid.u_inner") continue;
            if (row.property.find("pv_in_small") == std::string::npos)
                continue;
            for (const auto& atom : row.monitor.atomSymbols()) {
                std::map<irep_idt, exprt> substitution;
                substitution.emplace(
                    atom.get_identifier(),
                    plus_exprt{atom, from_integer(1, atom.type())});
                row.monitor = veval::automaton::substituteAtoms(row.monitor,
                                                                substitution);
                mutated++;
            }
        }
        check(mutated != 0, "the fixture found the grandchild copy to mutate");
    }

    namespacet ns(top.transitionSystem().symbol_table);
    auto environment = veval::prove::environment(
        transports, edges, top.transitionSystem(), ns);

    veval::prove::PremiseValidationOptions validation;
    validation.design = options;
    validation.prove.engine = "k-induction";
    validation.prove.verbosity = 0;
    validation.timeoutSeconds = 60;
#ifdef __APPLE__
    validation.memoryGb = 0;
#else
    validation.memoryGb = 8;
#endif
    validation.traceDir = traceDir;
    validation.wholeDesignInstance =
        veval::prove::wholeDesignInstance(edges);

    std::ostringstream progress;
    Run run;
    run.report = veval::prove::validatePremises(
        top, transports, monitors, edges, environment, validation, progress);
    run.progress = progress.str();
    return run;
}

const veval::prove::PremiseObligation* find(
    const veval::prove::PremiseValidationReport& report,
    const std::string& consumer) {
    for (const auto& obligation : report.obligations)
        if (obligation.consumer == consumer &&
            obligation.kind == "assume-copy")
            return &obligation;
    return nullptr;
}

}  // namespace

int main() {
    if (!haveSpot()) {
        std::cout << "ok  skipped: ltl2tgba not found\n";
        return 0;
    }

    const std::string traceDir = "/tmp/veval_premise_traces";
    std::filesystem::create_directories(traceDir);

    // --- healthy: every copy's obligation proves ----------------------------
    {
        auto run = runValidation(false, traceDir);
        check(run.report.obligations.size() == 3,
              "three assume-copy obligations enumerated (u_dut, u_mid, "
              "u_inner)");
        check(run.report.proved == 3 && run.report.refuted == 0,
              "healthy chain: all three proved, none refuted");
        check(run.report.trust.size() == 1 &&
                  run.report.trust.front().kind == "host-promise",
              "the authored assume is recorded as a host promise");
        check(run.progress.find("PREMISE VALIDATION REFUTED") ==
                  std::string::npos,
              "no refutation banner on a healthy run");

        const auto* inner = find(run.report, "pv_top.u_dut.u_mid.u_inner");
        check(inner != nullptr && inner->verdict == "proved" &&
                  inner->contextModel == "standalone-harness" &&
                  inner->context == "pv_top.u_dut.u_mid",
              "the grandchild copy is justified in pv_mid's standalone "
              "model and proves");
    }

    // --- broken: the mutated copy's obligation refutes, loudly --------------
    {
        auto run = runValidation(true, traceDir);
        const auto* inner = find(run.report, "pv_top.u_dut.u_mid.u_inner");
        check(inner != nullptr && inner->verdict == "refuted",
              "the mutated grandchild copy is REFUTED");
        check(inner != nullptr && !inner->trace.empty() &&
                  std::filesystem::exists(inner->trace),
              "the refutation wrote its counterexample trace");
        check(run.progress.find("PREMISE VALIDATION REFUTED") !=
                  std::string::npos,
              "the refutation is printed loudly on the progress stream");
        check(run.report.refuted == 1 && run.report.proved == 2,
              "only the mutated copy refutes; the untouched copies still "
              "prove");
    }

    std::cout << (failures == 0 ? "all ok\n" : "FAILURES\n");
    return failures == 0 ? 0 : 1;
}
