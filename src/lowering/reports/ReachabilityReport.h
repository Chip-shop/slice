// WHERE DID EACH AUTHORED ENTRY GET TO, AND WHERE DID IT STOP?
//
// `transport.json' answers this one (entry x instance) pair at a time, which
// is the right shape for a machine and the wrong one for the question a
// reader actually has. A chip's ledger is a million rows; the thing worth
// knowing is per ENTRY -- this property reached four modules whole, nearly
// reached two more and lost one signal at each, and has nothing to do with
// the other three thousand.
//
// So: one row per authored entry, the landings named, the stops named, and
// an identity that has to hold on every row --
//
//     |full| + |partial| + |blocked| + untouched == design_instances
//
// checked when the file is written rather than by whoever reads it. A report
// whose buckets do not add up is a report that dropped a record somewhere,
// and the failure is silent in every other form.
//
// `design_instances' is the number of instances in the design, and is the
// same for every entry in a run (checkpoint 1, ruled 2026-09-05): transport
// evaluates every entry at every instance, so the denominator is not a
// per-entry reachability bound and is not reported as one. What the identity
// buys is a PARTITION check -- every record lands in exactly one bucket --
// which is what catches a classification that overlaps or leaks.
//
// `untouched' is the fourth bucket and the largest: a record where nothing
// the property names has any binding at this instance at all. It is not a
// refusal of anything; the property simply has nothing to say here, and
// reporting it as `blocked' alongside a landing that missed by one signal is
// what SPEC-broadcast D6 exists to stop.

#ifndef VEVAL_LOWERING_REACHREPORT_H
#define VEVAL_LOWERING_REACHREPORT_H

#include <iosfwd>
#include <string>
#include <vector>

#include "lowering/propagation/PropertyLowering.h"

namespace veval {
namespace lowering {

struct ReachRow {
    // The authored entry, as the boundary specification names it.
    std::string entry;
    // `assume' or `property' -- the author's keyword, not the direction the
    // transport found. Direction is per-landing and lives in the ledger's
    // `assume_here'; this is what the specification says the entry IS.
    std::string kind;
    std::size_t designInstances = 0;

    struct Landing {
        std::string instance;
        std::size_t depth = 0;
        // `binding' or `symeval': did ordinary port binding carry it, or did
        // a checked symbolic-evaluation edge have to re-express it first?
        std::string via;
    };

    struct Partial {
        std::string instance;
        std::size_t depth = 0;
        std::vector<std::string> arrived;
        std::vector<PropertyLanding::Dropped> dropped;
        // Only on an assume: sound-as-constraint / claimed-syntactic /
        // refused. Empty on a property -- an assertion is Tier-1 or it is a
        // note, and a grade printed beside one invites a reader to treat
        // `sound-as-constraint' as a claim about the assertion.
        std::string grade;
    };

    struct Blocked {
        std::string instance;
        std::size_t depth = 0;
        std::string reason;
        std::vector<std::string> reasons;
    };

    std::vector<Landing> full;
    std::vector<Partial> partial;
    std::vector<Blocked> blocked;
    std::size_t untouched = 0;
};

// One row per authored entry, entries in name order and landings in instance
// order, so two runs of the same design produce the same file byte for byte.
std::vector<ReachRow> reachReport(const std::vector<PropertyLanding>&);

// Throws std::runtime_error naming the entry and the two sides when a row's
// identity does not hold. Writing a report that does not add up is worse
// than writing none: the number gets quoted.
void writeJson(const std::vector<ReachRow>&, std::ostream&);

}  // namespace lowering
}  // namespace veval

#endif  // VEVAL_LOWERING_REACHREPORT_H
