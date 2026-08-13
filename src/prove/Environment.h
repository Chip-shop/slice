// Environment: the premises an isolated attempt is allowed to stand on.
//
// A submodule cut out of a chip has completely free inputs and a completely
// free power-on state (InstanceHarness.cpp: the harness connects no port).
// That is the honest starting point and it is also useless: coral's campaign
// produced sixteen refutations of which four were free-initial-state
// artefacts, counterexamples about nothing (report.md, section 11 addendum).
//
// The industrial answer is that an engineer who cannot get a proof adds
// assumptions by hand until it goes through, and a wrong one is a proof of
// nothing. Ruling D1 (Leiqi, 2026-08-02) says this project must instead
// GENERATE A STARTING POINT THAT CANNOT BE WRONG: every premise here is
// either a contract carried down from the chip's own boundary specification,
// or a fact read mechanically off the parent's real instantiation. Nobody
// writes an assumption at module level, ever.
//
// THREE SOURCES, and each one's soundness argument is different:
//
//   reset contract (W1)   Stated once, at the chip's top boundary, as a
//                         `reset-contract' section. Transported down the
//                         ordinary channel so that `rstn' arrives under each
//                         child's own name, and then fed as an INITIAL-STATE
//                         premise: reset is asserted at the initial instant.
//                         It is not fed as an always-assumption -- that would
//                         hold the design in reset forever and make every
//                         held-in-reset property vacuous, the very damage
//                         EBMC's one-shot `--reset' does, which the ruling
//                         excludes. Later re-assertion is left free, so
//                         `rvvcore_reset_no_inst_accept' is still askable.
//   sigma constants (W2a) The parent ties this input to a constant. Read off
//                         the elaborated instantiation, so it is true by
//                         construction; the product already prints it as the
//                         design's own tie-off, and this feeds the same fact
//                         to the engine.
//   structural clamps     The parent drives this input through a
//   (W2b)                 min/ternary clamp -- `x > K ? K : x' -- so the
//                         value is at most K whatever x is. ONLY shapes whose
//                         bound is a syntactic necessity of the driving
//                         expression are recognised; nothing that would need
//                         an argument about reachable states, and nothing
//                         invented. An unrecognised shape feeds nothing.
//
// WHAT THIS IS NOT. There is no global register-zero assumption anywhere in
// this file. Determinism has to arrive through the design's own reset logic
// or not at all: coral's is asynchronous and active-low, and whatever its
// reset arm fails to assign stays free (`config_state_q.lmul_orig',
// RvvFrontEnd.sv:326-347) -- which is a finding to report, not a hole to
// paper over.

#ifndef VEVAL_PROVE_ENVIRONMENT_H
#define VEVAL_PROVE_ENVIRONMENT_H

#include "MonitorProof.h"

#include "../transport/ConnectionMap.h"
#include "../transport/PropertyTransport.h"

#include <map>
#include <optional>
#include <string>
#include <vector>

class namespacet;
class transition_systemt;

namespace veval {
namespace prove {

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
    const std::vector<transport::Transport>& transports,
    const std::vector<transport::InstanceEdge>& edges,
    const transition_systemt& system, const namespacet& ns);

// The same premises, re-rooted onto a standalone elaboration of the child --
// `top.u_c0.port' becomes `<childTop>.port' -- and split by when they hold.
// The counterpart of transport::rerootToChild, for expressions rather than
// monitors.
Environment forChild(const InstanceEnvironment&, const std::string& instance,
                     const std::string& childTop);

}  // namespace prove
}  // namespace veval

#endif  // VEVAL_PROVE_ENVIRONMENT_H
