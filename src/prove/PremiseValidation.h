// PremiseValidation: a FORMAL proof obligation for every assumption this tool
// plants, decided in the context that justifies it (ruling, Leiqi, 2026-08-12).
//
// The transport machinery grants three kinds of premise, and until this pass
// existed each was justified BY CONSTRUCTION and by nothing else:
//
//   assume->assume copies   a boundary assumption transported from an
//                           ancestor instance A to a descendant C, renamed
//                           along sigma's port-binding equalities and gated
//                           by the round trip. The renaming was the whole
//                           argument.
//   derived premises        tie-off and clamp facts read SYNTACTICALLY off
//                           the parent's own driving expressions
//                           (prove/Environment.h, W2a/W2b). The recognizer
//                           was once wrong on the real netlist -- the W2b
//                           clamp misread -- and nothing downstream would
//                           have caught it.
//   reset-contract copies   the initial-instant premise, transported down
//                           the ordinary channel and fed at each landing.
//
// Only formal-method proofs count as correctness evidence, so each planted
// premise now gets an obligation ASSERTED in the context that justifies it,
// under that context's own FULL premise set (M-09: never drop premises):
//
//   assume->assume copy at C   the C-form sentence, asserted in A's model,
//                              where A is the nearest ancestor instance with
//                              a landing of the same property (the top
//                              boundary when there is none). A's premise set
//                              includes A's own copy of the property -- that
//                              is what makes the obligation provable and
//                              non-circular: the copy at A constrains A's
//                              boundary, and the obligation checks that the
//                              claim about C's nets FOLLOWS in A's context.
//                              Where the property is an ASSERT landing at A
//                              (a producer/consumer direction flip), the A
//                              copy is granted for this obligation alone and
//                              the record says so: the obligation then
//                              validates the renaming step A->C, and the
//                              truth of the A form itself stays with the
//                              discharge machinery, where it already has a
//                              formal verdict.
//   derived premise at C       `always <fact>' asserted in the model of the
//                              instance whose driving expression it was read
//                              from -- C's parent -- under that model's own
//                              premises.
//   reset-contract copy at C   `always (ancestor predicate -> C predicate)'
//                              asserted in the ancestor's model. The premise
//                              fed at C is the C predicate AT THE INITIAL
//                              INSTANT, SVA has no spelling for "at time
//                              zero", and the implication at every instant
//                              is strictly stronger: with it, the initial
//                              premise at C follows from the ancestor's own
//                              initial premise.
//
// Expected outcome when transport is correct: proved, trivially -- the
// netlist's own equalities make the assert follow from the assume. ANY
// refutation is a transport defect or an over-claim, and is surfaced loudly:
// one block per refutation on the progress stream, the counterexample trace
// written beside the record.
//
// THE CONTEXT MODELS. A context that is the top boundary, or the whole-design
// instance of a specification wrapper (prove::wholeDesignInstance -- the top
// instantiates exactly one thing and adds no logic of its own), is decided in
// the run's OWN elaboration, which the forked attempt shares copy-on-write;
// the two models differ only by the wrapper's port wires, which constrain
// nothing (the wrapper drives nothing). Every deeper context is elaborated
// STANDALONE through the same harness the --prove pass uses, with the
// instance's own parameters -- that standalone model IS "A's product model",
// the model whose product file states these premises.
//
// ONE MODEL PER CONTEXT (ruling, Leiqi, 2026-08-12): the obligations are
// decided grouped by justifying context, never priced one elaboration each.
// A standalone context is elaborated ONCE by a forked group process; each of
// its obligations is then decided in a fork of THAT process, sharing the
// elaboration copy-on-write under the ordinary per-obligation budgets, and
// the results stream back one line per obligation so a group death costs the
// remainder an honest `unknown', never the ledger. A shared context's
// obligations fork the run's own elaboration as before, but under a
// chip-sized memory cap (min(190 G, MemAvailable - 30 G) -- at the
// deep-context budget the chip model does not build at all), and once a
// group's first attempt exhausts even that cap the rest of its group is
// recorded unknown at the stated cap rather than burned through.
//
// FAIL-CLOSED. A pair whose obligation cannot be constructed -- the copy is
// liveness-shaped and outside the engine's safety fragment, it names signals
// outside the justifying context, the context's harness cannot be written --
// is recorded `unconstructible' with its reason. Nothing is silently skipped.
//
// WHAT GETS NO OBLIGATION, on the record rather than by omission: the
// authored assumptions at the top boundary themselves (host promises) and the
// authored reset contract. They are DISCLOSED TRUST -- the environment is not
// ours to prove -- and premise_validation.json lists each one under `trust'.
//
// ADDITIVE. This pass writes premise_validation.json (and refutation traces
// under premise_cex/) into the run's log directory and touches nothing else:
// verdicts.json, discharge.json and the product files are exactly what they
// were, so the frozen campaign ledgers stay valid and this record supplies
// the missing proofs on top.

#ifndef VEVAL_PROVE_PREMISEVALIDATION_H
#define VEVAL_PROVE_PREMISEVALIDATION_H

#include "Environment.h"
#include "MonitorProof.h"

#include "../automaton/BuechiMonitor.h"
#include "../frontend/ElaboratedDesign.h"
#include "../transport/ConnectionMap.h"
#include "../transport/EnvironmentProfile.h"
#include "../transport/PropertyTransport.h"

#include <iosfwd>
#include <map>
#include <string>
#include <vector>

namespace veval {
namespace prove {

struct PremiseValidationOptions {
    // The run's own inputs: what a standalone context is elaborated from.
    frontend::ElaborateOptions design;
    // Engine and bound for each obligation. The caller defaults the engine to
    // k-induction exactly as --prove does: only an unbounded engine can write
    // `proved', and a bounded one would make every obligation `unknown'.
    ProveOptions prove;
    // The run's environment profile: only the assumptions the proving pass
    // actually granted are validated as premises, as in ProductProof.
    transport::EnvironmentProfile environmentProfile;
    // The same ruled budgets as the proving pass: seconds of wall clock and
    // gigabytes of address space per obligation (0 = no limit / no cap).
    double timeoutSeconds = 60;
    double memoryGb = 32;
    // The cap for obligations decided at a SHARED context (the top boundary
    // and the whole-design instance), whose model is the chip's own and does
    // not build inside the deep-context budget. 0 = the ruled formula
    // min(190 G, MemAvailable - 30 G), never below `memoryGb'; a positive
    // value overrides it (the spec tests do).
    double sharedMemoryGb = 0;
    // Where a refuted obligation's counterexample goes, one file per
    // refutation ("<log>/premise_cex"). Empty writes no trace.
    std::string traceDir;
    // Where generated harness wrappers go.
    std::string workDir = "/tmp";
    // The whole-design instance, from prove::wholeDesignInstance(edges).
    // Empty when the top is not a specification wrapper.
    std::string wholeDesignInstance;
};

// One (planted premise, justifying context) pair and what became of it.
struct PremiseObligation {
    // `assume-copy', `derived-clamp', `derived-tie-off' or
    // `reset-contract-copy'.
    std::string kind;
    // The boundary label (assume/reset-contract copies) or the premise as the
    // product shows it (derived premises).
    std::string property;
    // The instance the premise is granted at.
    std::string consumer;
    // The instance whose model justifies it, and that model's module.
    std::string context;
    std::string contextModule;
    // `run-elaboration' (top / whole-design instance, decided in the run's
    // own elaboration) or `standalone-harness'.
    std::string contextModel;
    // How the ancestor's own copy of the property entered the premise set:
    // `in the context's premise set', `granted for this obligation
    // (asserted-at-context)', or empty where no ancestor copy is involved
    // (derived premises).
    std::string ancestorCopy;
    // The obligation's sentence, in the run's own (top) naming.
    std::string obligation;
    // `proved', `refuted', `unknown' or `unconstructible'.
    std::string verdict;
    std::string detail;
    double seconds = 0;
    // The counterexample trace, written only for a refuted obligation.
    std::string trace;
    // This planted premise belongs to a landing reached through a checked
    // symbolic-evaluation edge.
    bool belowSymEval = false;
};

struct PremiseValidationReport {
    std::vector<PremiseObligation> obligations;

    // The authored entries at the top boundary that get NO obligation: host
    // promises and the reset contract. Disclosed trust, on the record.
    struct Trust {
        std::string kind;  // `host-promise' or `reset-contract-top'
        std::string property;
        std::string note;
    };
    std::vector<Trust> trust;

    std::size_t proved = 0;
    std::size_t refuted = 0;
    std::size_t unknown = 0;
    std::size_t unconstructible = 0;
    std::size_t belowSymEval = 0;
};

// Enumerate every (planted premise, justifying context) pair from
// `transports' and `environment', decide each obligation under the budgets,
// and return the record. `design' is the run's own elaboration; forked
// attempts against the shared contexts use it copy-on-write and the parent's
// copy is never mutated. Progress goes to `progress', one line per
// obligation, and every refutation is printed loudly there.
PremiseValidationReport validatePremises(
    frontend::ElaboratedDesign& design,
    const std::vector<transport::Transport>& transports,
    const automaton::MonitorSet& set,
    const std::vector<transport::InstanceEdge>& edges,
    const std::map<std::string, InstanceEnvironment>& environment,
    const PremiseValidationOptions& options, std::ostream& progress);

// premise_validation.json -- the machine-readable record.
void writeJson(const PremiseValidationReport&, std::ostream&);

// The console summary: the obligation count and its split, the trust count,
// and the loud repeat of any refutation. `jsonPath' is where the record went
// (empty: not recorded, and the summary says so).
void writeSummary(const PremiseValidationReport&, std::ostream&,
                  const std::string& jsonPath);

}  // namespace prove
}  // namespace veval

#endif  // VEVAL_PROVE_PREMISEVALIDATION_H
