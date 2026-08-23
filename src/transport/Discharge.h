// Discharge: WHO OWES THE ASSUMPTIONS, and what became of the debt.
//
// A property stated once at a chip boundary lands many times, and it does not
// land in one role. Where the instance DRIVES a signal the property names, the
// landing is an obligation and an engine is asked to discharge it. Where every
// signal ARRIVES through an input -- or where the boundary author wrote
// `assume' -- the landing is a constraint the module may stand on, and no
// engine is asked, because a module cannot be asked to establish something
// about signals it only receives.
//
// That is assume-guarantee, and it is sound only when the assumed copy is
// discharged as the asserted copy SOMEWHERE ELSE IN THE SAME RUN. Until this
// file existed the tool performed that pairing and never wrote it down: a
// product said `assumed here, discharged where it is asserted' and left the
// reader to find out where, and whether it was. A proof standing on an
// assumption that was refuted three modules away is not a proof, and nothing
// in the record said so.
//
// THE PAIRING IS BY THE PROPERTY'S SENTENCE, NOT BY ITS LABEL (fix A,
// 2026-08-10). Every copy of one boundary property carries the same `property'
// field down every edge it travels, so the label was the obvious key and was
// the only key here until today. It is not enough. A SECOND entry whose body
// is a character-for-character copy of a transported guarantee, written under
// a different label and with the keyword `assume', was not recognised as the
// same obligation at all: it paired with nothing, was classified
// `host-promise' -- "no module inside owes it" -- and every proof standing on
// it was reported `unconditional'. Measured on coral: injecting a guarantee
// that is REFUTED at its driver, relabelled, turned
// `rvvcore_decode_map_vcpop_mvv' from `refuted at cycle 0' into a proof at all
// three decode landings, and the record disclosed it nowhere except by a
// non-empty `internally_driven' list.
//
// So the key is boundaryPropertyText() -- the author's own sentence, in the
// top's naming, identical for every copy of one entry and identical for two
// entries that say the same thing under two names. FAIL-CLOSED WHERE THERE IS
// NO SENTENCE: a landing whose boundary text cannot be printed keys by its
// label, which merges it with nothing and is exactly the behaviour that
// shipped. Fix A never merges on a guess.
//
// AND IT IS NOT SUFFICIENT ON ITS OWN, which is worth writing down where the
// next reader will look. Within one run a relabelled copy lands wherever the
// original lands -- same signals, same edges -- INCLUDING at the instance that
// drives them, where it is granted as a premise. The asserted copy there is
// then proved against a premise that is its own text, so content-keying finds
// a site that says `proved' and the refutation is still gone. Fix A restores
// the pairing and the honest sentence; what stops the proof being called
// unconditional is the guard below.
//
// FOUR ANSWERS, and the fourth is not a failure:
//
//   proved        at least one asserted copy was proved, and none was refuted.
//                 The assumption is earned.
//   refuted       some asserted copy was refuted. It wins over any proof of
//                 the same property elsewhere: one instance establishing it
//                 does not make it true at the instance that broke it, and a
//                 reader standing on this assumption is standing on a
//                 counterexample.
//   undecided     asserted copies exist and none was decided -- nobody ran an
//                 engine, a valve fired, or the only copy sits on the whole
//                 design, which this tool does not attempt.
//   host-promise  there is no asserted copy ANYWHERE, so no module inside
//                 owes it. It is trust, and the record says so out loud
//                 rather than counting it as an unfinished proof.
//
//                 TWO REASONS ARRIVE AT THIS ONE WORD, and the product
//                 prints them apart (ruling, Leiqi, 2026-08-06). Either
//                 nothing inside the design drives what the property names
//                 and the owner is genuinely outside the chip -- eighteen of
//                 PLENA's boundary assumptions, every one over chip inputs
//                 alone -- or something inside DOES drive it and was never
//                 asked, because the author wrote `assume'. The tool takes
//                 the specification as written in both cases; what it must
//                 not do is print `no internal owner' over the second, which
//                 is a claim about the design and would be false. See
//                 DischargeRecord::internallyDriven and dischargeSentence().
//
// A PREMISE OVER A NET THE CHECKED INSTANCE ITSELF DRIVES IS NEVER SILENT
// (fix B, 2026-08-10). An assumption is sound because somebody else
// establishes it. When the instance being checked is itself the driver of a
// signal the assumption names, nobody else does: the sentence would have been
// an obligation of that very instance had its author written `assert', and
// written `assume' it is handed to the engine as a free gift. The engine can
// then prove anything the gift excludes -- including the assumption's own
// asserted copy, which is how a refutation disappears.
//
// RULED TRUST STAYS TRUST (Leiqi, 2026-08-06): the tool takes the boundary
// specification as written, so the premise is still granted and no verdict
// changes. What changes is that a verdict standing on such a premise can no
// longer be reported `unconditional'. It gets a tier of its own,
// `conditional-granted', which says exactly what happened: the proof stood on
// something the module itself drives and nobody discharged. The warning
// `AUTHORED ASSUME OVER A NET THIS DESIGN DRIVES' has fired on this situation
// since 2026-08-06 and changed nothing; a warning that changes nothing is not
// a disclosure, because the tier column is what a table prints.
//
// `bounded-clean' NEVER PROMOTES. Twenty clean cycles are twenty clean cycles
// and not a proof -- the oldest red line in this repository -- so a property
// whose only decided copy is bounded-clean is `undecided' here.
//
// AND WHAT EACH PROOF STOOD ON. The same pairing answers the other half of the
// question: an attempt at an instance is fed every landing there that is
// usable as an assumption (prove/ProductProof.cpp), so the tier of a decided
// verdict is the worst classification among those premises --
// `conditional-refuted', `conditional-undecided', `conditional-granted', or
// `unconditional' when every one of them is proved or is a disclosed host
// promise nothing inside drives. A table that prints proofs without this
// column is printing conditional results as unconditional ones.
//
// THE ORDER IS refuted > undecided > granted > unconditional, and the last
// step is the fix-B one: `conditional-granted' displaces `unconditional' and
// nothing else. It is placed lowest deliberately -- a refuted or undecided
// premise is a stronger statement about the same verdict, and a tier that
// moved sideways would make every already-conditional row in the shipped
// ledgers read differently for no gain. Nothing may ever move UP out of a
// conditional tier, and nothing that stands on a granted premise may ever be
// unconditional; those two are the whole rule.

#ifndef VEVAL_TRANSPORT_DISCHARGE_H
#define VEVAL_TRANSPORT_DISCHARGE_H

#include "ModuleSpec.h"
#include "PropertyTransport.h"

#include <cstddef>
#include <iosfwd>
#include <map>
#include <string>
#include <vector>

class namespacet;

namespace veval {
namespace symbolic {
struct Record;
}
namespace transport {

// One asserted copy of the property, and what an engine said about it.
struct DischargeSite {
    // The instance that DRIVES what the property names, so the obligation is
    // its own.
    std::string instance;
    // The verdict as the product speaks it: `proved', `refuted',
    // `bounded-clean' or `unknown'. A verdict retired by the replay gate --
    // the property text or the environment changed since it was decided --
    // reads `unknown' here exactly as it does in the product, so the two can
    // never tell a reader different things about the same landing.
    std::string status;
    std::string detail;
    // The asserted landing's own label. It can differ from the assumed
    // copy's label when discharge paired equal boundary sentences.
    std::string property;
};

// One assumed copy, and the debt behind it.
struct DischargeRecord {
    std::string property;
    // The CONSUMER: the instance that is allowed to stand on the property.
    std::string instance;
    // Every asserted copy, by driver instance, sorted so two runs of the same
    // input write the same file.
    std::vector<DischargeSite> discharge;
    // `proved', `refuted', `undecided' or `host-promise'.
    std::string classification;
    // Instances that drive a signal this property names and were nonetheless
    // never asked to assert it -- the boundary author wrote `assume', or the
    // landing there could not be written out as a property of that module.
    //
    // Additive and advisory: it changes no classification. It decides one
    // thing only -- which of the two trusted sentences the product prints
    // (ruling, Leiqi, 2026-08-06), because `no internal owner' is false when
    // this list is not empty. See authoredAssumesOverDriven() in
    // PropertyTransport.h, which is the same fact from the authoring side.
    std::vector<std::string> internallyDriven;
    // THIS LANDING'S OWN INSTANCE DRIVES A SIGNAL THIS PROPERTY NAMES, and the
    // landing is nonetheless granted here as a premise (fix B).
    //
    // NOT the same question as `internallyDriven is non-empty', and the
    // difference is the whole point. That list is about the PROPERTY -- some
    // instance somewhere drives what it names -- and it is non-empty at the
    // consumer of a perfectly ordinary producer/consumer split, where the
    // signal arrives through an input and the assumption carries real
    // information. This flag is about THIS landing: the module the engine is
    // about is the module that drives it, so the premise grants what that very
    // module would otherwise owe.
    //
    // Decided by the direction machinery and nothing else -- an assumed
    // landing whose `isAssumptionHere' is false -- so it is the same fact as
    // authoredAssumesOverDriven(), read per landing instead of per warning.
    bool grantedOverDriven = false;
};

struct DischargeReport {
    // By proofKey(instance, property), one per landing usable as an
    // assumption -- which is exactly the set prove/ProductProof.cpp feeds an
    // attempt, so a premise can never be missing a record.
    std::map<std::string, DischargeRecord> records;
    // By proofKey(instance, property), for every DECIDED assert landing:
    // `unconditional', `conditional-refuted', `conditional-undecided' or
    // `conditional-granted'.
    std::map<std::string, std::string> premiseTier;

    std::size_t proved = 0;
    std::size_t refuted = 0;
    std::size_t undecided = 0;
    std::size_t hostPromise = 0;
    // How many records carry a non-empty `internallyDriven'.
    std::size_t drivenElsewhere = 0;
    // How many records carry `grantedOverDriven' -- premises granted to the
    // very instance that drives what they name.
    std::size_t grantedHere = 0;

    std::size_t unconditional = 0;
    std::size_t conditionalRefuted = 0;
    std::size_t conditionalUndecided = 0;
    std::size_t conditionalGranted = 0;

    // The record for one landing, or nullptr.
    const DischargeRecord* at(const std::string& instance,
                              const std::string& property) const;
};

// Pair every assumed copy with its asserted copies.
//
// `verdicts' is the run's record -- this run's --prove, or the verdicts.json a
// regeneration read back -- and the two fingerprint maps are the replay gate
// the product applies, passed in so that this report and the `proof:' lines
// are decided by one rule rather than by two implementations of it.
DischargeReport dischargeReport(
    const std::vector<Transport>& transports,
    const std::map<std::string, ProofLine>& verdicts,
    const std::map<std::string, std::string>& environmentFingerprint,
    const namespacet& ns);

// Fold the settled antecedent of every symbolic-evaluation edge into the
// existing premise tier. Verdict words stay untouched; only their derived
// tier and explanatory detail are updated.
void foldSymEvalPremiseTiers(
    DischargeReport&, const std::vector<Transport>&,
    std::map<std::string, ProofLine>&,
    std::vector<symbolic::Record>&);

// The `proof:' line body for an assumed copy: what the product prints in
// place of a verdict it will never have. One function, so the file and the
// report can never disagree about what happened to the same assumption.
std::string dischargeSentence(const DischargeRecord&);

// log/<bench>/discharge.json -- the machine-readable pairing.
void writeJson(const DischargeReport&, std::ostream&);
// The run's own summary, counts per classification and per tier.
//
// `recorded' is whether this run writes discharge.json. Without a `--log' it
// does not, and the summary then states its counts without pointing at a file
// that is not there.
void writeText(const DischargeReport&, std::ostream&, bool recorded = true);

}  // namespace transport
}  // namespace veval

#endif  // VEVAL_TRANSPORT_DISCHARGE_H
