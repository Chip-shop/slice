// ProductProof: decide the properties the product prints, and fill in the
// `proof:' line of each (PLAN-2d D3).
//
// `veval transport --out DIR' writes a Tier-1 property with `proof: unknown':
// the transport says the property is ABOUT this module, and says nothing
// about whether the module satisfies it. `--prove' answers that question in
// the same run, so a reader of the product never has to guess whether anybody
// ever ran an engine over it.
//
// Three things this must do, and each one is a rule that was paid for:
//
// FEED THE INSTANCE ITS OWN ENVIRONMENT. Every landing on the same instance
// that is usable as an assumption is spliced in alongside. Without it a
// module is elaborated with all inputs free and refuted for a reason that has
// nothing to do with the design -- 109 systolic landings, 109 refutations,
// none of them about the module. Per INSTANCE and not per module: a
// constraint carried to `u_a' is guaranteed by u_a's context and says nothing
// about u_b's, even when both are the same module.
//
// NEVER HANG THE RUN. Each attempt goes into a forked child with a wall clock
// and an address-space cap, so a proof that will not finish becomes a printed
// `unknown (timeout 60s)' rather than a run nobody can wait out. One module
// in the frozen campaign peaked at 110 GB; without the cap, whether a product
// gets a verdict depends on which host it ran on.
//
// ONLY AN UNBOUNDED ENGINE MAY SAY `proved'. A clean bounded run is written
// `bounded-clean (k=N)' -- its own status, since it established something
// real and is not a proof of it (Leiqi, 2026-08-03; before that amendment it
// was folded into `unknown'). `proved-with-bound' is not a proof -- the
// oldest red line in this repository -- and the product is exactly where a
// bounded result would be mistaken for one.

#ifndef VEVAL_PROVE_PRODUCTPROOF_H
#define VEVAL_PROVE_PRODUCTPROOF_H

#include "MonitorProof.h"

#include "../frontend/ElaboratedDesign.h"
#include "../transport/ModuleSpec.h"
#include "../transport/PropertyTransport.h"

#include <iosfwd>
#include <map>
#include <string>
#include <vector>

namespace veval {
namespace prove {

// Verdicts by transport::proofKey(instance, property).
using VerdictMap = std::map<std::string, transport::ProofLine>;

struct ProductProofOptions {
    // The design the transport was computed from: the harness needs its
    // files, include paths and defines to elaborate a child on its own.
    frontend::ElaborateOptions design;
    // Engine and bound. `--prove' defaults the engine to k-induction, because
    // a bounded engine can never produce the line the flag exists to write.
    ProveOptions prove;
    // The valves, at the ruled budget: seconds of wall clock per attempt
    // (0 = no limit) and gigabytes of address space per attempt (0 = no cap).
    // The cap is on by default because an attempt without one answers "how
    // much memory does this need" with "as much as this host had".
    double timeoutSeconds = 60;
    double memoryGb = 8;
    // Where the verdict record will live, for the counterexample pointer in a
    // `refuted' line. Empty leaves the pointer out rather than inventing one.
    std::string verdictsPath;
    // Where the generated harness files go.
    std::string workDir = "/tmp";
};

// Decide every Tier-1 landing in `transports'. Progress goes to `progress',
// one line per attempt, because a hundred attempts with no output is
// indistinguishable from a hang.
VerdictMap proveProducts(const std::vector<transport::Transport>& transports,
                         const ProductProofOptions& options,
                         std::ostream& progress);

// The verdict record, which is what makes the product rebuildable in one
// command: a later `veval transport --out' with no `--prove' reads this back
// and prints the same `proof:' lines rather than resetting them to unknown.
void writeVerdicts(const VerdictMap&, std::ostream&);
VerdictMap readVerdicts(std::istream&);

}  // namespace prove
}  // namespace veval

#endif  // VEVAL_PROVE_PRODUCTPROOF_H
