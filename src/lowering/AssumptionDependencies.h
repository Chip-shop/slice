// Track which asserted copies justify assumptions at each module.
//
// Pair copies by the source sentence, not just the label. Preserve whether an
// assumption is authored, internally driven, or used at its own producer.
// Saved verdicts and environment fingerprints determine the reported premise
// status; this pass does not invoke a solver or prove composition by itself.
// Output schema names (discharge.json and premise tiers) remain compatible.

#ifndef VEVAL_LOWERING_DISCHARGE_H
#define VEVAL_LOWERING_DISCHARGE_H

#include "GeneratedSpecs.h"
#include "PropertyLowering.h"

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
namespace lowering {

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
struct AssumptionDependency {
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

struct AssumptionDependencyReport {
    // By proofKey(instance, property), one per landing usable as an
    // assumption, matching the product inputs to a check.
    std::map<std::string, AssumptionDependency> records;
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
    const AssumptionDependency* at(const std::string& instance,
                              const std::string& property) const;
};

// Pair every assumed copy with its asserted copies.
//
// `verdicts' contains saved results read during regeneration. The environment
// fingerprints are the replay gate
// the product applies, passed in so that this report and the `proof:' lines
// are decided by one rule rather than by two implementations of it.
AssumptionDependencyReport buildAssumptionDependencies(
    const std::vector<PropertyLanding>& transports,
    const std::map<std::string, ProofLine>& verdicts,
    const std::map<std::string, std::string>& environmentFingerprint,
    const namespacet& ns);

// Fold the settled antecedent of every symbolic-evaluation edge into the
// existing premise tier. Verdict words stay untouched; only their derived
// tier and explanatory detail are updated.
void foldSymEvalPremiseTiers(
    AssumptionDependencyReport&, const std::vector<PropertyLanding>&,
    std::map<std::string, ProofLine>&,
    std::vector<symbolic::Record>&);

// The `proof:' line body for an assumed copy: what the product prints in
// place of a verdict it will never have. One function, so the file and the
// report can never disagree about what happened to the same assumption.
std::string describeAssumptionDependency(const AssumptionDependency&);

// log/<bench>/discharge.json -- the machine-readable pairing.
void writeJson(const AssumptionDependencyReport&, std::ostream&);
// The run's own summary, counts per classification and per tier.
//
// `recorded' is whether this run writes discharge.json. Without a `--log' it
// does not, and the summary then states its counts without pointing at a file
// that is not there.
void writeText(const AssumptionDependencyReport&, std::ostream&, bool recorded = true);

}  // namespace lowering
}  // namespace veval

#endif  // VEVAL_LOWERING_DISCHARGE_H
