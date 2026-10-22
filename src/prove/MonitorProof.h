// MonitorProof: discharge a transported property against the child alone.
//
// This is the step the whole thing exists for. Everything before it produces
// an property; this decides whether the module satisfies it, WITHOUT the
// parent in the elaboration. If a module has to be composed with its context
// to be checked, nothing has been gained over just verifying the parent.
//
// The monitor is spliced into the child's transition system the way the
// engine does it for its own properties: its state becomes a state variable,
// its init and trans are conjoined onto the system's, and the property
// becomes `AG(!error)'. Recall that the automaton was built for the NEGATION
// of the property, so reaching its error signal is the property failing.
//
// Splicing mutates the design, so a design can carry one monitor and no more;
// prove() takes it by non-const reference to say so. Elaborate again for the
// next one — elaboration of a single module is cheap, which is rather the
// point.

#ifndef VEVAL_PROVE_MONITORPROOF_H
#define VEVAL_PROVE_MONITORPROOF_H

#include "../automaton/BuechiMonitor.h"

#include <string>
#include <vector>

namespace veval {
namespace frontend {
class ElaboratedDesign;
}

namespace prove {

enum class Verdict {
    Proved,           // holds, without a bound
    ProvedWithBound,  // holds as far as the bound reaches
    Refuted,          // a counterexample exists
    Inconclusive,     // the engine could not decide
    Unsupported,      // the engine cannot take this property
    Timeout,          // the attempt was still running when time ran out
    Error,            // the run itself failed
};

std::string toString(Verdict);

// THE LIVENESS REFUSAL SENTENCE, spelled once for every site that refuses to
// decide a property whose monitor is not safety-only (prove() itself, and
// ProductProof's pre-attempt check that writes it into verdicts.json). One
// spelling, so the record, the product's `proof:' line and the run summary
// can never drift apart. See the fail-closed block at the top of prove().
std::string livenessRefusalDetail();

// WHERE A COUNTEREXAMPLE IS WRITTEN, and what the file has to say about
// itself.
//
// A refutation used to be one sentence -- `counterexample at cycle N' -- and
// that sentence is the same for a real defect and for an artefact of a free
// power-on state. It cost the project a whole triage round (report.md section
// 11 addendum): coral's sixteen refutations had to be re-derived by driving
// the vendored engine by hand, because the tool kept nothing of what the
// engine had found, and the eleven genuine ones still cannot be written up as
// design findings for want of a trace. So the engine's own witness is written
// out, once, at the moment it exists.
//
// ONLY FOR A REFUTATION. A proved or unknown attempt has no witness, and a
// file per attempt would put a directory of empty evidence beside every run.
struct TraceRequest {
    // The file to write. Empty means write nothing, which is the default and
    // is what every caller that has no log directory gets.
    std::string path;
    // What the header names, so the file can be read on its own: the label
    // the boundary wrote, the instance the property landed on, and that
    // instance's module.
    std::string property;
    std::string instance;
    std::string module;
    // The scope the ISOLATED elaboration gives this module -- the harness's
    // `veval_dut.u_dut'. Signals are written under the instance's own
    // hierarchical name instead, by swapping this prefix for `instance': a
    // trace is read next to the RTL, and `top.u_frontend.rstn' is a name that
    // file has while the harness's is a name nothing outside this tool has
    // ever seen. Empty leaves the child's own names alone.
    std::string childScope;
    // The labels of the properties carried here as assumptions. The premises
    // come from the Environment below, which is what was actually fed.
    std::vector<std::string> assumptions;

    // THE SIZE CAP. A timeframe of a chip submodule carries every state
    // variable and every wire the engine kept -- thousands on coral's
    // frontend -- and a dozen refutations at a dozen timeframes each would
    // put tens of megabytes of derived evidence into log/. The signals the
    // property and its premises name are written first, so the cap falls on
    // the tail rather than on the part a reader came for, and what it cut is
    // stated in the file rather than left as a silent short trace.
    std::size_t signalsPerTimeframe = 200;
    // Timeframes are bounded by the failure anyway (nothing after the failing
    // one is written), so this only guards a refutation found at a very deep
    // bound.
    std::size_t timeframes = 64;
};

struct ProveOptions {
    // Bound for bounded model checking. Ignored by the unbounded engines.
    std::size_t bound = 10;

    // "" for bounded model checking, or one of "k-induction", "bdd", "ic3".
    // An unbounded engine is what makes a result a proof rather than a
    // statement about the first few cycles, which is why it is worth the
    // trouble of building the monitor at all.
    std::string engine;

    unsigned verbosity = 1;

    // Write the counterexample out, when there is one. See TraceRequest.
    TraceRequest trace;
};

struct ProofResult {
    Verdict verdict = Verdict::Error;
    // What the engine said, when it said anything useful.
    std::string detail;
    // Bound actually reached, for a bounded result.
    std::size_t bound = 0;
    // The earliest timeframe at which the counterexample fails, or -1 when
    // there is no counterexample.
    //
    // Not the trace's length, which is the unrolling depth and says nothing:
    // the solver returns a full-depth trace whether the property broke at the
    // first step or the last.
    //
    // Needed because a refutation is not always what it looks like. An
    // assumption whose consequence appears a cycle later cannot constrain the
    // LAST step of a bounded trace -- there is no next step in which its
    // violation could show up -- so the engine is free to set an input to
    // whatever breaks the property at the horizon. That is an artefact of the
    // window rather than a fact about the module, and only the position of
    // the failure tells the two apart.
    long counterexampleAt = -1;
    double seconds = 0;
    // Names of transported environment assumptions that this in-process
    // attempt actually installed, and names later found to have been lost.
    // Derived reset/clamp premises are deliberately not named here: N7 only
    // minimises authored/transported environment assumptions.
    std::vector<std::string> assumptionsInForce;
    std::vector<std::string> assumptionsDropped;
    // Derived conditions stay separate from the named assumptions used by N7.
    std::vector<std::string> environmentInForce;
    std::vector<std::string> environmentDropped;
};

// The premises an attempt stands on, as expressions over THIS design's own
// signals (see prove::forChild). Two lists because they enter the transition
// system in two different places, and the difference is the whole of ruling
// D1's reset semantics:
//
//   initial   conjoined onto init(). True at the initial instant and said
//             about no other instant -- the shape a reset contract takes.
//             `!rstn' here means the design powers on in reset; it does NOT
//             forbid reset being asserted again later, so a property about
//             what the design does while held in reset is still askable.
//   always    conjoined onto invar(). True in every state: what the parent
//             ties to a constant, or clamps to a range, is that constant or
//             in that range whenever this module runs.
//
// Both narrow the search, so both are only as sound as their derivation.
// Nothing is put in either list by hand -- see prove/Environment.h.
struct Environment {
    std::vector<exprt> initial;
    std::vector<exprt> always;
    // One line per premise actually fed, as the product spells it. Filled by
    // forChild, so it lists what SURVIVED the re-rooting rather than what the
    // instance had -- a premise dropped for naming something outside the
    // child is not something the attempt stood on, and a counterexample
    // header that said it did would be a header nobody could trust.
    //
    // Display only: the order is the order the premises were derived, which
    // is not index-aligned with either list above.
    std::vector<std::string> shown;
    // Names aligned with the two expression lists, for installation/audit
    // receipts. Hand-built environments may omit names; prove prints those
    // expressions instead. Re-rooting refusals never enter the backend.
    std::vector<std::string> initialNames;
    std::vector<std::string> alwaysNames;
    std::vector<std::string> rejected;

    bool empty() const { return initial.empty() && always.empty(); }
    std::size_t size() const { return initial.size() + always.size(); }
};

// Splice `monitor' into `design' and decide it. The monitor's atoms must
// already name signals of THIS design -- see transport::rerootToChild.
//
// `assumptions' are the properties that arrived at this module as
// assumptions: things it may rely on because some other module in the same
// specification is asked to establish them. They are spliced in the same
// way as the monitor, and their error signals are asserted NOT to occur, so
// the engine may use them freely.
//
// This is assume-guarantee, and it is what makes a decomposition a proof
// rather than a collection of separate checks. It is only sound because
// every assumption used here is discharged as an assertion somewhere else,
// which is a property of the whole run rather than of this call -- see
// scripts/closure.py's counterpart for the transported set.
ProofResult prove(frontend::ElaboratedDesign& design,
                  const automaton::Monitor& monitor, const ProveOptions&,
                  const std::vector<automaton::Monitor>& assumptions = {},
                  const Environment& environment = {});

}  // namespace prove
}  // namespace veval

#endif  // VEVAL_PROVE_MONITORPROOF_H
