// CompletionCone: could a synthesis don't-care have decided this verdict?
//
// Reading a don't-care as zero is unsound for PROVED (see FreeDontCare.h), so
// every proved verdict has to be re-established on a model where the
// don't-cares are free. That is expensive on the big modules, and most
// verdicts cannot have been affected at all: if no don't-care lies in the
// fan-in cone of anything the property reads, the completion could not have
// contributed to the answer, whatever it was.
//
// So this is a pruner, not a proof. It answers one question --
//
//     is there a don't-care anywhere in the transitive fan-in of the signals
//     this property observes?
//
// -- and the answer is only useful in one direction. `completion_independent'
// means the verdict stands as it is. Not independent means the verdict must be
// re-established under free don't-cares before it can be believed; it does NOT
// mean the verdict is wrong, only that this check cannot vouch for it.
//
// The cone is computed over the transition system's own constraints, so it
// sees whatever the frontend saw -- no second parser, no name heuristics.

#ifndef VEVAL_PROVE_COMPLETIONCONE_H
#define VEVAL_PROVE_COMPLETIONCONE_H

#include <cstddef>
#include <set>
#include <string>
#include <vector>

#include "../automaton/BuechiMonitor.h"

class transition_systemt;

namespace veval {
namespace prove {

struct ConeResult {
    // No don't-care reaches anything the property reads: the verdict cannot
    // have depended on how they were completed.
    bool completionIndependent = true;
    // Signals in the cone that are, or are driven by, a don't-care. Named
    // rather than counted, so a re-run can be scoped and a reader can check.
    std::set<std::string> tainted;
    // How many signals the cone reached, for the report -- a cone covering
    // the whole design and a cone covering three signals are very different
    // pieces of evidence even when both come back clean.
    std::size_t coneSize = 0;
};

// `taintedSignals' are the netlist names known to carry a don't-care. With
// the free-x rewrite in hand these are the generated wires; on an
// unrewritten netlist the caller passes the signals whose defining
// expression contains an all-x literal.
// `assumptions' and `constraints' are what the attempt is fed besides the
// property: a don't-care that reaches the verdict only through an
// assumption decides it just as much, so the cone starts from them too.
ConeResult completionCone(const transition_systemt& system,
                          const automaton::Monitor& monitor,
                          const std::set<std::string>& taintedSignals,
                          const std::vector<automaton::Monitor>& assumptions = {},
                          const std::vector<exprt>& constraints = {});

}  // namespace prove
}  // namespace veval

#endif  // VEVAL_PROVE_COMPLETIONCONE_H
