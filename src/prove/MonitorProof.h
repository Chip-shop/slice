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

struct ProveOptions {
    // Bound for bounded model checking. Ignored by the unbounded engines.
    std::size_t bound = 10;

    // "" for bounded model checking, or one of "k-induction", "bdd", "ic3".
    // An unbounded engine is what makes a result a proof rather than a
    // statement about the first few cycles, which is why it is worth the
    // trouble of building the monitor at all.
    std::string engine;

    unsigned verbosity = 1;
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
