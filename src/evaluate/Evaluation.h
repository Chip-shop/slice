// Evaluation: what does transport actually buy?
//
// Everything else in this project produces properties. This measures them,
// and it measures the one comparison the whole approach stands or falls on:
//
//   monolithic   the property decided against the top, with every submodule
//                elaborated into it -- what any tool would do today
//   transported  the same property, carried down one edge and decided
//                against that child ALONE
//
// Both use the same target monitor, engine and bound. The top receives the
// selected source assumptions; each child receives its admitted transported
// assumptions and generated environment. Reports list these conditions so
// timing comparisons do not hide a difference in the questions being asked.
//
// Two outcomes matter and they are different claims:
//
//   efficiency   both decide, and the transported one is cheaper
//   feasibility  the monolithic one does not decide at all -- it times out,
//                or the top does not even elaborate -- and the transported
//                one does. This is the stronger result, and on real RTL it
//                is the common one.
//
// A third outcome is honest and must be reported as such: an property that
// is REFUTED on the child alone. The child may genuinely violate it, or the
// property may have needed an environment assumption the parent was
// supplying. Transport does not distinguish those, and this code does not
// pretend to.

#ifndef VEVAL_EVALUATE_EVALUATION_H
#define VEVAL_EVALUATE_EVALUATION_H

#include <cstdint>
#include <iosfwd>
#include <set>
#include <string>
#include <vector>

#include "../frontend/ElaboratedDesign.h"
#include "../prove/MonitorProof.h"
#include "../transport/PropertyTransport.h"
#include "../transport/EnvironmentProfile.h"

namespace veval {
namespace evaluate {

// One attempt at deciding one property.
struct Attempt {
    bool attempted = false;
    prove::Verdict verdict = prove::Verdict::Error;
    // The bound a bounded-clean answer reached; zero for every other word.
    std::uint64_t bound = 0;
    // Wall time for the whole attempt: elaboration plus the decision. Both
    // are the cost of the attempt, and elaborating the child instead of the
    // parent is a large part of what transport saves.
    double seconds = 0;
    double elaborationSeconds = 0;
    // Peak resident set of the attempt, in kilobytes. On a large design the
    // monolithic attempt does not merely take longer -- it takes gigabytes,
    // and time alone understates the difference.
    long peakRssKb = 0;
    std::string detail;
    // Configured query conditions, not certification that an interrupted
    // backend installed them. Dropped-premise guards remain authoritative.
    std::vector<std::string> assumptionsRequested;
    std::vector<std::string> environmentRequested;
    // Derived candidates rejected by re-rooting, before backend submission.
    std::vector<std::string> environmentRejected;
    // A complete worker receipt is required to report actual installation.
    // An interrupted/unstarted worker reports unknown (null), not empty lists.
    bool premisesReported = false;
    std::vector<std::string> assumptionsInForce;
    std::vector<std::string> assumptionsDropped;
    std::vector<std::string> environmentInForce;
    std::vector<std::string> environmentDropped;
    // Could a synthesis don't-care have decided this? See CompletionCone.h.
    //
    // Only meaningful in one direction: true means the verdict stands as it
    // is, false means it must be re-established under free don't-cares before
    // it can be believed -- not that it is wrong.
    bool completionIndependent = true;
    // The tainted signals, when it is not, so a re-run can be scoped.
    std::string completionTaint;
};

// One property at one child, next to the monolithic attempt at the same
// property.
struct TransportedProperty {
    std::string property;
    std::string instance;
    std::string module;
    transport::TransportResult result = transport::TransportResult::Blocked;
    Attempt transported;
};

struct PropertyRow {
    std::string property;
    std::string sourceExpr;
    // No monitor could be built -- the property is outside the fragment.
    bool converted = true;
    bool assumptionOnly = false;
    bool resetContract = false;
    Attempt monolithic;
    // Where this property landed, one entry per child it reached.
    std::vector<TransportedProperty> landed;
    // Edges the property could not cross, and why. Reported because a
    // decomposition that silently drops them would look excellent.
    std::size_t blockedEdges = 0;
    // Landings that arrived whole but whose round trip failed: not attempted,
    // because the transported sentence is not the author's (2026-10-22).
    std::size_t roundTripFailed = 0;
    // A partial arrival or a row with no monitor cannot prove the source.
    std::size_t incompleteLandings = 0;
    // Landings left out by --min-depth or --entailment: reached, not tried.
    std::size_t filteredLandings = 0;
    // Constraints are reported separately and never counted as held targets.
    std::size_t assumedLandings = 0;
};

struct Evaluation {
    std::string top;
    std::size_t propertiesFound = 0;
    std::size_t propertiesConverted = 0;
    double topElaborationSeconds = 0;
    // Set when the top itself does not elaborate: every monolithic attempt
    // is then impossible and the comparison is feasibility, not speed.
    std::string topElaborationError;
    // Asserts carrying the reserved `reset_contract' prefix (ruling 8). When
    // any is present nothing is decided: such an entry would be granted to
    // the monolithic attempts as an initial-state premise.
    std::vector<std::string> reservedLabelAsserts;
    std::vector<PropertyRow> properties;
};

struct EvaluateOptions {
    frontend::ElaborateOptions design;
    prove::ProveOptions prove;
    // Skip the monolithic attempts. They are the expensive half and on a
    // large design they are expected to lose; a run that only wants the
    // properties does not need to pay for them.
    bool skipMonolithic = false;
    // Kill an attempt that has run this long and record it as a timeout.
    // Zero means no limit -- which on a real design means the monolithic
    // baseline never returns, so a measurement run wants a limit.
    double timeoutSeconds = 0;
    // Netlist signals known to carry a synthesis don't-care. When non-empty,
    // every verdict is accompanied by a cone check saying whether one of them
    // could have reached what the property observes. Produced by
    // `veval freex --list'.
    std::set<std::string> taintedSignals;
    // Cap each attempt's address space, in gigabytes; zero means no cap. A
    // published number needs a stated budget: without one, "decided" and
    // "out of memory" are properties of the host rather than of the method.
    double memoryLimitGb = 0;
    // Only decide properties that landed at least this deep. Depth 1 is a
    // direct child of the top, and when the specification sits on a thin
    // wrapper that child IS the whole design -- deciding it is repeating the
    // monolithic attempt under another name, at monolithic cost.
    std::size_t minDepth = 1;
    // Property-name substrings to keep; empty keeps everything. See
    // automaton::filter -- a real design's own assertions vastly outnumber a
    // hand-written spec's.
    std::vector<std::string> propertyFilters;
    transport::EnvironmentProfile environmentProfile;
    // Ask a different question: would a specification written for the module
    // ALONE have said this?
    //
    // The ordinary run assumes whatever arrived at a module as an
    // environmental constraint and asserts the rest, which is the sound
    // decomposition. This one instead assumes exactly the properties a
    // module-only author could have written -- those mentioning only signals
    // the module drives -- and asserts each property that mentions something
    // arriving. A REFUTED verdict then says the transported property carries
    // information the module's own source does not contain, which is the
    // control arm the coverage numbers need: without it, "transport delivers
    // 788 properties" is compatible with those properties being derivable
    // from the modules themselves.
    //
    // It need not fail, and a run where it does not is a real negative worth
    // reporting: a module's outputs depend on its inputs, so a property about
    // what arrives can follow through the module's own logic.
    bool entailment = false;
    // Where the generated instantiation harnesses go. See
    // frontend::InstanceHarness -- a child cannot be elaborated directly
    // without losing the parameters the design gave it.
    std::string harnessDirectory = "/tmp";
};

Evaluation evaluate(const EvaluateOptions&);

void writeText(const Evaluation&, std::ostream&);
void writeJson(const Evaluation&, std::ostream&);

}  // namespace evaluate
}  // namespace veval

#endif  // VEVAL_EVALUATE_EVALUATION_H
