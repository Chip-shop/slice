// Construct the environment recorded in each generated module specification.
//
// Reset contracts constrain the initial state only. Constant input connections
// and recognized combinational clamps supply facts from the parent wiring.
// Unrecognized logic supplies no inferred assumption; uninitialized state is
// not silently zeroed. Transported assumptions are included in the environment
// fingerprint used when reading saved results. This file does not solve checks.

#ifndef VEVAL_ENVIRONMENT_ENVIRONMENT_H
#define VEVAL_ENVIRONMENT_ENVIRONMENT_H


#include "lowering/connectivity/ConnectionMap.h"
#include "lowering/propagation/PropertyLowering.h"

#include <map>
#include <optional>
#include <string>
#include <vector>

class namespacet;
class transition_systemt;

namespace veval {
namespace environment {

// One premise, in the naming of the INSTANCE it belongs to (`top.u_c0.port').
struct Premise {
    enum class When {
        Initial,  // conjoined onto init(): true at the initial instant
        Always,   // conjoined onto invar(): true in every state
    };

    // Where it came from, which decides what has to be said about it in the
    // product: a tie-off is already written out as a `sigma_tie_N' statement,
    // the other two are not statements of this module at all and are listed
    // as what the attempt stood on.
    enum class Source { ResetContract, TieOff, Clamp };

    When when = When::Always;
    Source source = Source::TieOff;
    // The constraint itself.
    exprt constraint = nil_exprt{};
    // One line for the product's environment block, in the child's words.
    std::string shown;
    // One line for the verdict record's environment fingerprint. Never read
    // by a person, so it may carry the full hierarchical naming.
    std::string digestLine;
};

// Everything one instance's attempts may stand on.
struct InstanceEnvironment {
    std::vector<Premise> premises;
    // Every premise AND every transported assumption that will be fed at this
    // instance, one sorted line each.
    //
    // This is what closes the assume-coverage gap that stood open for a
    // round: a verdict used to be stored against the property text alone, so
    // adding, removing or editing an assumption silently kept the old answer.
    // The fingerprint of this string is stored beside the verdict, and a
    // verdict whose environment has changed is retired exactly as one whose
    // property text has changed.
    std::string digest;
};

// The state predicate inside a reset-contract entry's body, or nothing.
//
// The entry is written `assume property (@(posedge clk) <predicate>)', which
// the frontend normalises to `sva_always(<predicate>)'; the `always' is an
// artefact of the only SVA spelling available and the kind carries the
// meaning, so the always is peeled off and its operand is the premise. A body
// with anything temporal left inside has no reading at one instant and gets
// nothing. Exported because the premise-validation pass needs the same
// predicate the environment feeds -- two readings of the same entry could
// justify different premises.
std::optional<exprt> resetContractStatePredicate(const exprt& body);

// The premises for every instance that has any, keyed by instance path.
//
// `transports' supplies the reset contracts (transported, so already in each
// instance's naming) and the assumptions that go into the digest; `edges'
// supplies the sigma facts; `system' is the PARENT's transition system, whose
// invariant holds the continuous assignments a clamp is recognised from.
std::map<std::string, InstanceEnvironment> environment(
    const std::vector<lowering::PropertyLanding>& transports,
    const std::vector<lowering::InstanceEdge>& edges,
    const transition_systemt& system, const namespacet& ns);

}  // namespace environment
}  // namespace veval

#endif  // VEVAL_ENVIRONMENT_ENVIRONMENT_H
