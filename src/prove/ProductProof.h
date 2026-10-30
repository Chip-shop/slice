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
//
// And two more, ruled after the first proving table was read (Leiqi, the
// refinement round):
//
// AN ASSUMED LANDING IS NOT AN OBLIGATION EITHER, AND HAS ITS OWN WORD.
// Where the property is usable as an assumption, the landing exists so the
// instance can STAND ON the property, not so it can establish it -- proving
// it there would be proving what has just been granted. Recorded
// `assume-only (not attempted: assumed here, discharged where it is
// asserted)' since 2026-08-10; before that it was `unknown', which put a
// non-obligation into the one column that means "we tried and could not".
// `assume-only' is the word the paper's specification tables already use in
// their fate cell, and it is invisible to the sby escalation for free, since
// that pass reads `unknown' and nothing else.
//
// THE WHOLE-DESIGN INSTANCE IS NOT AN OBLIGATION OF THIS TOOL. The landing on
// the specification wrapper's own child is the design entire; discharging it
// is the monolithic proof, which is the baseline this tool is measured
// AGAINST and not work it should spend an hour of wall clock failing at. It
// is written `unknown (not attempted: whole-design instance; monolithic proof
// is out of scope)' -- a stated exclusion rather than a timeout that looks
// like a tool that cannot cope. Which instance that is comes from the
// structure (see wholeDesignInstance below), never from the name `u_dut': a
// benchmark is free to call it anything.
//
// IN-PROCESS. The exclusion above is this tool's, and it stays this tool's:
// no monolithic proof is ever attempted here. What changed on 2026-08-10 is
// downstream of it -- `--escalate sby' now OFFERS these landings to the
// outside engine, because a chip-level obligation is exactly where a
// monolithic engine is the interesting comparison, and the deep landings it
// would be compared against are ours. The word this pass writes is unchanged,
// which is what keeps the two passes separable; see prove/SbyEngine.h.
//
// AN UNKNOWN IS WORTH ONE MORE QUESTION. Induction that runs out of clock or
// memory has established nothing at all, and a bounded run of the same
// obligation is cheap and often establishes something: a counterexample is a
// fact about the module whatever engine found it, and twenty clean cycles are
// twenty clean cycles. So one BMC attempt follows every unknown -- the SCOUT
// -- and its outcome replaces the unknown when it has one. When it too fails,
// the induction failure stays primary and the scout's fate is appended, so
// the line never claims the second attempt was not made.

#ifndef VEVAL_PROVE_PRODUCTPROOF_H
#define VEVAL_PROVE_PRODUCTPROOF_H

#include "Environment.h"
#include "MonitorProof.h"

#include "../frontend/ElaboratedDesign.h"
#include "../transport/EnvironmentProfile.h"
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
    // The design itself, elaborated once by the caller: each child is
    // compared against its instance before anything is decided. The harness
    // passes only integer parameters, so a `parameter type' override
    // elaborated the module's DEFAULT and the proof was about another
    // module. Null skips the comparison.
    const transition_systemt* parent = nullptr;
    // Engine and bound. `--prove' defaults the engine to k-induction, because
    // a bounded engine can never produce the line the flag exists to write.
    ProveOptions prove;
    // The valves, at the ruled budget: seconds of wall clock per attempt
    // (0 = no limit) and gigabytes of address space per attempt (0 = no cap).
    // The cap is on by default because an attempt without one answers "how
    // much memory does this need" with "as much as this host had".
    //
    // The memory valve was raised from 8 GB to 32 (Leiqi, the refinement
    // round): at 8 the cap was firing on attempts that a workstation could
    // have finished, so the budget rather than the module was deciding the
    // table. 32 is still a stated budget -- the point of the valve is that
    // the number is on the record, not that it is small.
    double timeoutSeconds = 60;
    double memoryGb = 32;
    // THE BMC SCOUT. After an attempt that ends `unknown', one bounded run of
    // the same obligation, at this bound and this clock, under the same
    // memory cap. `scoutBound = 0' turns the chain off, which is how a
    // measurement of the first attempt alone is taken.
    std::size_t scoutBound = 20;
    double scoutTimeoutSeconds = 30;
    // The instance that IS the whole design, as `top.u_dut'. A landing there
    // is not attempted WHEN the property lands somewhere else as well; when
    // it is the property's only landing the narrow exception applies and one
    // ordinary attempt is made (ruling D2). Empty means there is no such
    // instance and every landing is fair game; see wholeDesignInstance().
    std::string wholeDesignInstance;
    // The premises each instance's attempts may stand on, by instance path.
    // Computed once for the run; see prove/Environment.h.
    std::map<std::string, InstanceEnvironment> environment;
    // `full' is the normal source behavior; non-full profiles affect only
    // transported assumptions, never derived reset/clamp premises.
    transport::EnvironmentProfile environmentProfile;
    // Where the verdict record will live, for the record pointer in a
    // `refuted' line. Empty leaves the pointer out rather than inventing one.
    std::string verdictsPath;
    // Where a refutation's counterexample trace is written -- one file per
    // refuted landing, `log/<bench>/cex/<property>__<instance>.txt'. Empty
    // means no trace is written at all, which is what a run with no log
    // directory gets: derived evidence belongs beside the log it was derived
    // in, and inventing a directory for it would litter whatever the working
    // directory happened to be.
    //
    // ONLY REFUTATIONS produce a file (see prove::TraceRequest). A stale file
    // from an earlier run is removed before its landing is decided OR
    // skipped -- before every path that ends in a verdict, not only before
    // the ones that run an engine -- so a trace never outlives the refutation
    // that produced it. The one landing this cannot reach is one that has
    // stopped being a Tier-1 landing at all: the prover never visits it, and
    // its file waits for the log directory to be cleaned.
    std::string traceDir;
    // Where the generated harness files go.
    std::string workDir = "/tmp";
};

// Which instance is the design entire, read off the connection map.
//
// The specification wrapper's shape is what identifies it: a module whose
// whole body is one instantiation of the design under study, so that the
// boundary the properties are written at is that design's own boundary. So
// the whole-design instance is the SOLE instance one level below the top --
// and when the top instantiates more than one thing it is not a wrapper,
// none of its children is the design entire, and this returns nothing.
//
// Structural, and deliberately so. Every benchmark in this repository happens
// to name it `u_dut', because one generator wrote every wrapper; a tool that
// keyed on that name would silently attempt the whole design the first time
// somebody wrote a wrapper by hand.
std::string wholeDesignInstance(const std::vector<transport::InstanceEdge>&);

// Decide every Tier-1 landing in `transports'. Progress goes to `progress',
// one line per attempt, because a hundred attempts with no output is
// indistinguishable from a hang.
VerdictMap proveProducts(const std::vector<transport::Transport>& transports,
                         const ProductProofOptions& options,
                         std::ostream& progress);

bool useEnvironmentAssumption(const ProductProofOptions&,
                              const std::string& instance,
                              const std::string& property);

// The verdict record, which is what makes the product rebuildable in one
// command: a later `veval transport --out' with no `--prove' reads this back
// and prints the same `proof:' lines rather than resetting them to unknown.
void writeVerdicts(const VerdictMap&, std::ostream&);
// File-backed callers supply the source path for strict read/schema diagnostics.
VerdictMap readVerdicts(std::istream&, const std::string& sourcePath = {});

}  // namespace prove
}  // namespace veval

#endif  // VEVAL_PROVE_PRODUCTPROOF_H
