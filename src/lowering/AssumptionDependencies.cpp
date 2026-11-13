#include "../util/JsonEscape.h"
#include "AssumptionDependencies.h"

#include "../symbolic/SymbolicEvaluator.h"

#include <util/namespace.h>

#include <algorithm>
#include <ostream>
#include <set>
#include <sstream>

namespace veval {
namespace lowering {

namespace {

// Use the shared JSON string-content encoder at the writer boundary.
std::string escape(const std::string& text) {
    return veval::util::jsonEscape(text);
}

// The four classifications and the three tiers, spelt once. Every reader of
// this report -- the product's `proof:' line, discharge.json, the run's own
// summary and test/tools/product_check.py -- reads these exact words.
const char* const kProved = "proved";
const char* const kRefuted = "refuted";
const char* const kUndecided = "undecided";
const char* const kHostPromise = "host-promise";

const char* const kUnconditional = "unconditional";
const char* const kConditionalRefuted = "conditional-refuted";
const char* const kConditionalUndecided = "conditional-undecided";
// FIX B, 2026-08-10. The verdict stood on a premise the checked instance
// itself drives: nobody outside owes it, and the engine was handed it anyway.
// Its own word rather than one of the two above, because a reader chasing a
// refuted premise and a reader chasing an ungiven obligation are looking for
// different things -- and because a table that merges them cannot be read.
const char* const kConditionalGranted = "conditional-granted";

int tierStrength(const std::string& tier) {
    if (tier == kUnconditional) return 0;
    if (tier == kConditionalGranted) return 1;
    if (tier == kConditionalUndecided) return 2;
    if (tier == kConditionalRefuted) return 3;
    return 2;
}

std::string weakerTier(const std::string& left, const std::string& right) {
    return tierStrength(right) > tierStrength(left) ? right : left;
}

void recountTiers(AssumptionDependencyReport& report) {
    report.unconditional = 0;
    report.conditionalRefuted = 0;
    report.conditionalUndecided = 0;
    report.conditionalGranted = 0;
    for (const auto& [key, tier] : report.premiseTier) {
        if (tier == kUnconditional) report.unconditional++;
        else if (tier == kConditionalRefuted) report.conditionalRefuted++;
        else if (tier == kConditionalUndecided) report.conditionalUndecided++;
        else if (tier == kConditionalGranted) report.conditionalGranted++;
    }
}

// Does this landing carry an obligation an engine can be asked about?
//
// Match the product obligation filter:
// a site listed here that the prover never visits would be a debt nobody owes,
// and a landing the prover decides that is missing here would be a discharge
// nobody is told about.
bool assertCopy(const PropertyLanding& transport) {
    return !transport.isResetContract && isTier1(transport) &&
           !usableAsAssumption(transport);
}

// Does this landing name a signal the instance DRIVES?
//
// The direction machinery and nothing else: `isAssumptionHere' is false
// exactly when some observation the property makes did not arrive through an
// input of this instance, which is to say the instance drives it.
bool namesDriven(const PropertyLanding& transport) {
    return transport.placed && transport.result != LoweringCoverage::Blocked &&
           !transport.isResetContract && transport.roundTrips &&
           !transport.isAssumptionHere;
}

// Plural that reads: `+1 more site', `+2 more sites'.
std::string moreSites(std::size_t others) {
    if (others == 0) return {};
    return " (+" + std::to_string(others) +
           (others == 1 ? " more site)" : " more sites)");
}

std::string plural(std::size_t count, const std::string& one,
                   const std::string& many) {
    return std::to_string(count) + " " + (count == 1 ? one : many);
}

// FIX A -- THE KEY THE PAIRING IS MADE ON: one per property LABEL, and two
// labels whose boundary sentences are the same string get the same key.
//
// Built once for the run rather than per landing, because the sentence is a
// property of the boundary entry and reading it costs a print of the author's
// expression; and built from the routeDepth-0 landings only, which are the
// ones carrying the author's own monitor (see boundaryPropertyText).
//
// FAIL-CLOSED IN BOTH DIRECTIONS. A label whose sentence cannot be printed
// keys by ITSELF -- it merges with nothing, which is the behaviour that
// shipped, rather than merging with every other unprintable one. And the key
// is prefixed so that it can never collide with a property name: a `content:'
// key and a label are different namespaces on purpose.
std::map<std::string, std::string> obligationKeys(
    const std::vector<PropertyLanding>& transports, const namespacet& ns) {
    std::map<std::string, std::string> sentence;
    for (const auto& transport : transports) {
        if (transport.isResetContract) continue;
        if (sentence.count(transport.property) != 0) continue;
        auto text = boundaryPropertyText(transport, ns);
        if (text.empty()) continue;
        sentence.emplace(transport.property, std::move(text));
    }

    std::map<std::string, std::string> keys;
    for (const auto& transport : transports) {
        if (keys.count(transport.property) != 0) continue;
        auto found = sentence.find(transport.property);
        keys.emplace(transport.property,
                     found == sentence.end()
                         ? transport.property
                         : "content:" + fingerprintOf(found->second));
    }
    return keys;
}

}  // namespace

const AssumptionDependency* AssumptionDependencyReport::at(const std::string& instance,
                                           const std::string& property) const {
    auto found = records.find(proofKey(instance, property));
    return found == records.end() ? nullptr : &found->second;
}

AssumptionDependencyReport buildAssumptionDependencies(
    const std::vector<PropertyLanding>& transports,
    const std::map<std::string, ProofLine>& verdicts,
    const std::map<std::string, std::string>& environmentFingerprint,
    const namespacet& ns) {
    AssumptionDependencyReport report;

    // THE REPLAY GATE, and it is the product's gate rather than a second one.
    // A stored verdict speaks for a landing only when the sentence it was
    // decided against and the environment it was decided in are still the
    // ones this run computes; otherwise the landing is undecided, which is
    // what the `proof:' line says too. Two implementations of this rule would
    // eventually put `proved' in one file and `retired' in the other about
    // the same landing.
    auto settle = [&](const PropertyLanding& transport) {
        DischargeSite site{transport.instance, "unknown",
                           "not attempted: no engine has been asked; run "
                           "with --prove"};
        auto found =
            verdicts.find(proofKey(transport.instance, transport.property));
        if (found == verdicts.end()) return site;
        if (found->second.content != propertyFingerprint(transport, ns)) {
            site.detail =
                "not attempted: property text changed since last verdict";
            return site;
        }
        auto environment = environmentFingerprint.find(transport.instance);
        const auto& here = environment == environmentFingerprint.end()
                               ? std::string()
                               : environment->second;
        if (found->second.environment != here) {
            site.detail =
                "not attempted: the environment it was proved in changed "
                "since last verdict";
            return site;
        }
        site.status = found->second.status;
        site.detail = found->second.detail;
        if (transport.abortDropped && site.status == "refuted") {
            site.status = "unknown";
            site.detail = "abort-free body refuted; the guarded source premise remains unresolved";
        }
        return site;
    };

    // THE OBLIGATION KEYS (fix A). Everything below that used to say
    // `transport.property' as a key now says keyOf(transport), so a relabelled
    // copy of a sentence is the same obligation as the sentence. The RECORD
    // keys are untouched -- a record is still one landing, still
    // proofKey(instance, property) -- because a reader looks a landing up by
    // the label their spec file shows them.
    const auto keys = obligationKeys(transports, ns);
    auto keyOf = [&keys](const PropertyLanding& transport) {
        auto found = keys.find(transport.property);
        return found == keys.end() ? transport.property : found->second;
    };

    // PASS 1 -- every asserted copy, by obligation; every instance that drives
    // what an obligation names and was never asked to assert it there; and
    // every assumed landing GRANTED AT ITS OWN DRIVER (fix B).
    std::map<std::string, std::map<std::string, DischargeSite>> byProperty;
    std::map<std::string, std::set<std::string>> drivenNoAssert;
    std::map<std::string, DischargeSite> settled;
    std::set<std::string> grantedOverDriven;
    for (const auto& transport : transports) {
        // FIX B's fact, read per landing rather than per property: this
        // landing is usable as a premise HERE, and this instance drives a
        // signal it names. `usableAsAssumption' is asked first because it is
        // the set an attempt is actually fed -- a landing no engine stands on
        // cannot make a verdict conditional on anything.
        if (!transport.isResetContract && usableAsAssumption(transport) &&
            namesDriven(transport))
            grantedOverDriven.insert(
                proofKey(transport.instance, transport.property));

        if (assertCopy(transport)) {
            auto site = settle(transport);
            site.property = transport.property;
            settled.emplace(proofKey(transport.instance, transport.property),
                            site);
            // Keyed by instance, so a property that reaches one instance by
            // two routes is one site rather than two: the verdict record is
            // keyed the same way, and one landing cannot owe its own debt
            // twice.
            byProperty[keyOf(transport)].emplace(transport.instance,
                                                 std::move(site));
        } else if (namesDriven(transport)) {
            // An owner exists here and was not asked: the boundary author
            // wrote `assume', or the landing has no spelling as a property of
            // this module. Advisory -- see AssumptionDependency::internallyDriven.
            drivenNoAssert[keyOf(transport)].insert(transport.instance);
        }
    }

    // PASS 2 -- one record per assumed copy. The set is usableAsAssumption(),
    // which is the set an attempt is actually fed, so every premise the
    // prover grants has a record here and none is invented.
    for (const auto& transport : transports) {
        if (transport.isResetContract) continue;
        if (!usableAsAssumption(transport)) continue;

        AssumptionDependency record;
        record.property = transport.property;
        record.instance = transport.instance;

        record.grantedOverDriven =
            grantedOverDriven.count(
                proofKey(transport.instance, transport.property)) != 0;

        auto found = byProperty.find(keyOf(transport));
        if (found != byProperty.end())
            for (const auto& [instance, site] : found->second)
                record.discharge.push_back(site);

        bool anyRefuted = false, anyProved = false;
        for (const auto& site : record.discharge) {
            if (site.status == kRefuted) anyRefuted = true;
            // `bounded-clean' is not a proof and never becomes one here. A
            // property whose only decided copy is bounded-clean is undecided,
            // which is what a reader standing on it needs to be told.
            if (site.status == kProved) anyProved = true;
        }
        record.classification = record.discharge.empty() ? kHostPromise
                                : anyRefuted             ? kRefuted
                                : anyProved              ? kProved
                                                         : kUndecided;

        auto driven = drivenNoAssert.find(keyOf(transport));
        if (driven != drivenNoAssert.end())
            record.internallyDriven.assign(driven->second.begin(),
                                           driven->second.end());

        // COUNTED ONLY WHEN IT IS A NEW LANDING. A property can reach one
        // instance by two routes and lowerProperties keeps both rows; they are
        // one landing, they share one verdict and one key, and counting the
        // second would make the run's summary disagree with the file it is a
        // summary of.
        const auto classification = record.classification;
        const bool drivenElsewhere = !record.internallyDriven.empty();
        const bool grantedHere = record.grantedOverDriven;
        if (!report.records
                 .emplace(proofKey(transport.instance, transport.property),
                          std::move(record))
                 .second)
            continue;

        if (classification == kProved) report.proved++;
        else if (classification == kRefuted) report.refuted++;
        else if (classification == kUndecided) report.undecided++;
        else report.hostPromise++;
        if (drivenElsewhere) report.drivenElsewhere++;
        if (grantedHere) report.grantedHere++;
    }

    // PASS 3 -- what each decided verdict stood on.
    //
    // The premises of an attempt at an instance are every landing THERE that
    // is usable as an assumption (usableAsAssumption), which is every
    // record built above with that instance. The tier is the worst of their
    // classifications, and a host promise is not a defect: it is trust the
    // record discloses, so it never degrades a tier.
    std::map<std::string, std::vector<const AssumptionDependency*>> premisesAt;
    for (const auto& [key, record] : report.records)
        premisesAt[record.instance].push_back(&record);

    // GROUNDED PROOFS. A premise counts as proved because an asserted copy
    // was proved -- but that proof stood on premises of its own, and with
    // split placement two siblings x = ~y and y = ~x each discharged the
    // other's premise: both `proved', both `unconditional', both false. A
    // proof is grounded when every premise it stood on as `proved' is
    // discharged by a grounded proof: the least fixed point from the proofs
    // that stand on nothing circular, as the qualify proof graph computes it.
    std::set<std::string> grounded;
    // Only CYCLES are found here: a premise that is not `proved' already
    // weakens the tier of the proof standing on it directly, and carrying
    // that weakness further downstream is the separate "transitive tiers"
    // ruling, not this check.
    // A premise granted at an instance that drives it is fix B's case: it is
    // disclosed there as `conditional-granted', and what its proof does
    // downstream is that same transitive ruling, so it is not a cycle here.
    auto premiseGrounded = [&](const AssumptionDependency& premise) {
        if (premise.classification != kProved || premise.grantedOverDriven) return true;
        for (const auto& site : premise.discharge)
            if (site.status == kProved && grounded.count(proofKey(site.instance, site.property)))
                return true;
        return false;
    };
    for (bool changed = true; changed;) {
        changed = false;
        for (const auto& [key, site] : settled) {
            if (site.status != kProved || grounded.count(key)) continue;
            bool ok = true;
            auto premises = premisesAt.find(site.instance);
            if (premises != premisesAt.end())
                for (const auto* premise : premises->second)
                    if (!premiseGrounded(*premise)) { ok = false; break; }
            if (ok) changed = grounded.insert(key).second || changed;
        }
    }

    for (const auto& transport : transports) {
        if (!assertCopy(transport)) continue;
        const auto key = proofKey(transport.instance, transport.property);
        auto site = settled.find(key);
        // Undecided verdicts get no tier. A tier is a statement about what a
        // RESULT stood on, and `unknown' is not a result: writing
        // `unconditional' on a landing no engine ever reached would put the
        // word in a table under a row that established nothing.
        if (site == settled.end() || site->second.status == "unknown") continue;
        if (report.premiseTier.count(key) != 0) continue;

        bool anyRefuted = false, anyUndecided = false, anyGranted = false;
        auto premises = premisesAt.find(transport.instance);
        if (premises != premisesAt.end())
            for (const auto* premise : premises->second) {
                if (premise->classification == kRefuted) anyRefuted = true;
                else if (premise->classification == kUndecided)
                    anyUndecided = true;
                // Proved only through a cycle: as undecided as it gets.
                else if (!premiseGrounded(*premise))
                    anyUndecided = true;
                // FIX B. Independent of the classification above and asked
                // separately: this is the case the four classifications have
                // no word for. Such a premise is almost always `host-promise'
                // -- there is no asserted copy, because the author wrote
                // `assume' where an `assert' would have made one -- and a
                // host promise is disclosed trust that never degrades a tier.
                // It is not disclosed trust when the promise is about a net
                // this very instance drives.
                if (premise->grantedOverDriven) anyGranted = true;
            }

        // LOWEST PRECEDENCE, DISPLACING `unconditional' AND NOTHING ELSE --
        // see the header. Fail-closed is the direction that matters: a
        // verdict may move out of `unconditional' and may never move into it.
        const std::string tier = anyRefuted     ? kConditionalRefuted
                                 : anyUndecided ? kConditionalUndecided
                                 : anyGranted   ? kConditionalGranted
                                                : kUnconditional;
        report.premiseTier.emplace(key, tier);
        if (tier == kUnconditional) report.unconditional++;
        else if (tier == kConditionalRefuted) report.conditionalRefuted++;
        else if (tier == kConditionalGranted) report.conditionalGranted++;
        else report.conditionalUndecided++;
    }

    return report;
}

void foldSymEvalPremiseTiers(
    AssumptionDependencyReport& report, const std::vector<PropertyLanding>& transports,
    std::map<std::string, ProofLine>& verdicts,
    std::vector<symbolic::Record>& records) {
    // Source landings and the destinations of every checked symbolic edge are
    // indexed once. A record can feed several transported landings, but a
    // landing has one verdict key and therefore receives one weakest tier.
    std::map<std::string, const PropertyLanding*> landing;
    std::map<std::string, std::vector<const PropertyLanding*>> destinations;
    for (const auto& transport : transports) {
        if (transport.result != LoweringCoverage::Blocked && transport.placed)
            landing.emplace(proofKey(transport.instance, transport.property),
                            &transport);
        const auto key = proofKey(transport.instance, transport.property);
        for (const auto& edge : transport.flowEdges)
            if (edge.kind == "symeval" && !edge.record.empty())
                destinations[edge.record].push_back(&transport);
    }

    std::map<std::string, symbolic::Record*> record;
    for (auto& entry : records) record.emplace(entry.id, &entry);

    // Settle one source predicate into the contribution it makes to a
    // downstream proof. The source can itself be a symeval landing, so the
    // caller repeats this after each newly-weakened destination tier.
    auto settleAntecedent = [&](symbolic::Record& entry) {
        auto& antecedent = entry.antecedent;
        const auto sourceKey = proofKey(antecedent.instance,
                                        antecedent.property);
        auto source = landing.find(sourceKey);
        if (source == landing.end()) {
            if (entry.schema == "consflow-symeval/3" &&
                antecedent.role == "authored-root-assume") {
                antecedent.status = kHostPromise;
                antecedent.tier = kConditionalGranted;
                return antecedent.tier;
            }
            const bool authored = entry.schema == "consflow-symeval/3" &&
                (antecedent.role == "assume" || antecedent.role == "authored-assume");
            antecedent.role = authored ? "authored-assume" : "assert";
            antecedent.status = authored ? "assume-only" : "unknown";
            antecedent.tier = kConditionalUndecided;
            return antecedent.tier;
        }

        const auto& row = *source->second;
        if (usableAsAssumption(row)) {
            antecedent.role = row.isAssumption ? "authored-assume" : "assume";
            const auto* debt = report.at(row.instance, row.property);
            if (debt == nullptr || debt->classification == kHostPromise) {
                antecedent.status = kHostPromise;
                antecedent.tier = kConditionalGranted;
                return antecedent.tier;
            }

            antecedent.status = "assume-only";
            if (debt->classification == kRefuted) {
                antecedent.tier = kConditionalRefuted;
                return antecedent.tier;
            }
            if (debt->classification != kProved) {
                antecedent.tier = kConditionalUndecided;
                return antecedent.tier;
            }

            bool foundOwnerTier = false;
            std::string ownerTier = kUnconditional;
            for (const auto& site : debt->discharge) {
                if (site.status != kProved) continue;
                auto owner = report.premiseTier.find(
                    proofKey(site.instance, site.property.empty()
                                                ? row.property
                                                : site.property));
                if (owner == report.premiseTier.end()) continue;
                ownerTier = foundOwnerTier
                                ? weakerTier(ownerTier, owner->second)
                                : owner->second;
                foundOwnerTier = true;
            }
            antecedent.tier = foundOwnerTier ? ownerTier
                                               : kConditionalUndecided;
            return antecedent.tier;
        }

        antecedent.role = "assert";
        auto verdict = verdicts.find(sourceKey);
        if (verdict == verdicts.end() || verdict->second.status != kProved) {
            antecedent.status = verdict != verdicts.end() &&
                                        verdict->second.status == kRefuted
                                    ? kRefuted
                                    : "unknown";
            antecedent.tier = antecedent.status == kRefuted
                                  ? kConditionalRefuted
                                  : kConditionalUndecided;
            return antecedent.tier;
        }

        antecedent.status = kProved;
        auto tier = report.premiseTier.find(sourceKey);
        antecedent.tier = tier == report.premiseTier.end()
                              ? kUnconditional
                              : tier->second;
        return antecedent.tier;
    };

    // A later edge can take an earlier symeval result as its source. Folding
    // to a fixed point propagates that earlier condition without revisiting
    // an engine result or changing a verdict.
    for (auto& entry : records) settleAntecedent(entry);
    for (std::size_t pass = 0; pass <= records.size(); ++pass) {
        bool changed = false;
        for (const auto& [id, rows] : destinations) {
            auto found = record.find(id);
            if (found == record.end()) continue;
            const auto contribution = settleAntecedent(*found->second);
            for (const auto* row : rows) {
                const auto key = proofKey(row->instance, row->property);
                if (found->second->schema == "consflow-symeval/3" &&
                    usableAsAssumption(*row)) {
                    auto debt = report.records.find(key);
                    if (debt != report.records.end()) {
                        const auto& antecedent = found->second->antecedent;
                        const auto classification = contribution == kConditionalRefuted ? kRefuted
                            : contribution == kConditionalUndecided ? kUndecided
                            : antecedent.status == kProved ? kProved : kHostPromise;
                        if (debt->second.classification != classification) {
                            debt->second.classification = classification;
                            changed = true;
                        }
                        if (classification != kHostPromise) {
                            debt->second.discharge = {{
                                antecedent.instance.empty()
                                    ? found->second->sourceProperty.substr(0, found->second->sourceProperty.rfind('.'))
                                    : antecedent.instance,
                                antecedent.status,
                                "original source dependency; typed AP equivalence is not a hardware proof",
                                antecedent.property}};
                        }
                    }
                }
                auto tier = report.premiseTier.find(key);
                if (tier == report.premiseTier.end()) continue;
                const auto folded = weakerTier(tier->second, contribution);
                if (folded == tier->second) continue;
                tier->second = folded;
                changed = true;
            }
        }
        // A /3 assumed field landing carries its source debt into every
        // actual assertion consumer, even though the premise has no verdict
        // tier of its own. Keep /2's settled behavior unchanged.
        for (const auto& consumer : transports) {
            const auto key = proofKey(consumer.instance, consumer.property);
            auto tier = report.premiseTier.find(key);
            if (tier == report.premiseTier.end()) continue;
            for (const auto& [id, rows] : destinations) {
                const auto relation = record.find(id);
                if (relation == record.end() || relation->second->schema != "consflow-symeval/3") continue;
                for (const auto* premise : rows) {
                    if (premise->instance != consumer.instance || !usableAsAssumption(*premise)) continue;
                    const auto folded = weakerTier(tier->second, relation->second->antecedent.tier);
                    if (folded != tier->second) { tier->second = folded; changed = true; }
                }
            }
        }
        if (!changed) break;
    }
    report.proved = report.refuted = report.undecided = report.hostPromise = 0;
    for (const auto& [key, debt] : report.records) {
        if (debt.classification == kProved) ++report.proved;
        else if (debt.classification == kRefuted) ++report.refuted;
        else if (debt.classification == kUndecided) ++report.undecided;
        else ++report.hostPromise;
    }

    // Re-read each edge once from the fixed point so symeval.json names the
    // settled antecedent, not the intermediate one encountered during the
    // propagation loop.
    for (auto& entry : records) settleAntecedent(entry);
    recountTiers(report);

    // The verdict detail and by-verdict rendering need one visible line per
    // symeval edge. Keep the machine-readable fragment separate from the
    // ordinary engine detail so both presentations use the same words.
    std::map<std::string, std::vector<std::string>> annotations;
    std::map<std::string, std::set<std::string>> seen;
    for (const auto& transport : transports) {
        const auto key = proofKey(transport.instance, transport.property);
        auto tier = report.premiseTier.find(key);
        if (tier == report.premiseTier.end()) continue;
        for (const auto& edge : transport.flowEdges) {
            if (edge.kind != "symeval") continue;
            auto found = record.find(edge.record);
            if (found == record.end()) continue;
            const auto& antecedent = found->second->antecedent;
            const auto annotation = antecedent.status + "/" + antecedent.tier +
                                    " -> tier " + tier->second +
                                    " (" + edge.record + ")";
            if (seen[key].insert(annotation).second)
                annotations[key].push_back(annotation);
        }
    }
    for (const auto& [key, lines] : annotations) {
        auto verdict = verdicts.find(key);
        if (verdict == verdicts.end()) continue;
        std::ostringstream joined;
        for (std::size_t i = 0; i < lines.size(); ++i) {
            if (i != 0) joined << '\n';
            joined << lines[i];
            verdict->second.detail +=
                std::string(verdict->second.detail.empty() ? "" : "; ") +
                "symeval antecedent: " + lines[i];
        }
        verdict->second.symEvalAntecedent = joined.str();
    }
}

std::string describeAssumptionDependency(const AssumptionDependency& record) {
    // No site is what MAKES a host promise, so the two tests are one test.
    // Written as one so that a record built by hand -- a test, a future
    // caller -- cannot ask this function to name a site that is not there.
    if (record.classification == kHostPromise || record.discharge.empty()) {
        // TRUSTED EITHER WAY, AND THE FILE MUST SAY WHICH (ruling, Leiqi,
        // 2026-08-06). Both are trust and neither is a defect -- the tool
        // takes the specification as written -- but `no internal owner' is a
        // claim about the design, and it is false when something inside
        // drives what the property names. Such an entry is trusted because
        // its AUTHOR wrote `assume', which is a different reason, and a
        // reader deciding whether to believe it wants the real one.
        // AND THE THIRD SENTENCE (fix B). `author's assumption' is true of a
        // consumer that receives the signal through an input, where the
        // premise carries real information; it is an understatement at the
        // DRIVER, where the same sentence would have been this module's own
        // obligation. A reader deciding whether to believe a proof needs to
        // be told which of those they are standing on, on the line itself and
        // not by cross-referencing a warning that scrolled past.
        //
        // KEPT INSIDE ONE PAIR OF PARENTHESES AND UNDER THE COLUMN LIMIT.
        // writeProofComment treats a parenthesised aside as one word and
        // overflows rather than break it, so an aside longer than 72
        // characters would push the generated file past column 79.
        if (record.grantedOverDriven)
            return "assumed here; trusted (author's assumption over a net "
                   "this instance drives)";
        if (!record.internallyDriven.empty())
            return "assumed here; trusted (author's assumption)";
        return "assumed here; trusted (host promise, no internal owner)";
    }

    // WHICH SITE THE LINE NAMES: the one that decided the classification. A
    // refutation wins over a proof of the same property elsewhere -- a reader
    // standing on this assumption is standing on a counterexample, and the
    // line has to say where it is rather than name the module that happened
    // to sort first.
    const DischargeSite* decisive = &record.discharge.front();
    for (const auto& site : record.discharge)
        if ((record.classification == kRefuted && site.status == kRefuted) ||
            (record.classification == kProved && site.status == kProved)) {
            decisive = &site;
            break;
        }

    // AND, WHATEVER BECAME OF THE DEBT, WHETHER IT WAS GRANTED TO ITS OWN
    // OWNER (fix B). A paired record is the good case and this clause is
    // rarely on it -- but it is on exactly the entry the relabelling hazard
    // produces, where the pairing finds a `proved' site that is proved BECAUSE
    // this premise was granted there. Without the clause that line reads like
    // an earned discharge.
    //
    // ITS OWN PARENTHESISED ASIDE, for the same reason `(+2 more sites)' is
    // one: writeProofComment keeps an aside whole, so this one wraps onto a
    // line of its own instead of running past the column limit.
    const auto granted =
        record.grantedOverDriven
            ? std::string(" (granted at a driver of what it names)")
            : std::string();

    const auto others = moreSites(record.discharge.size() - 1);
    if (record.classification == kRefuted)
        return "assumed here; discharged at " + decisive->instance +
               ": REFUTED" + others + granted;
    if (record.classification == kProved)
        return "assumed here; discharged at " + decisive->instance +
               ": proved" + others + granted;
    return "assumed here; undecided at " + decisive->instance + others +
           granted;
}

void writeJson(const AssumptionDependencyReport& report, std::ostream& out) {
    // Sorted by property and then by instance -- the order a reader chasing
    // one boundary property wants, and a fixed one, so two regenerations of
    // the same run write the same bytes.
    std::vector<const AssumptionDependency*> ordered;
    ordered.reserve(report.records.size());
    for (const auto& [key, record] : report.records) ordered.push_back(&record);
    std::sort(ordered.begin(), ordered.end(),
              [](const AssumptionDependency* a, const AssumptionDependency* b) {
                  return a->property == b->property
                             ? a->instance < b->instance
                             : a->property < b->property;
              });

    out << "{\n \"discharge\": [\n";
    for (std::size_t i = 0; i < ordered.size(); i++) {
        const auto& record = *ordered[i];
        out << "  {\"property\": \"" << escape(record.property)
            << "\", \"instance\": \"" << escape(record.instance)
            << "\", \"classification\": \"" << escape(record.classification)
            << "\", \"discharge\": [";
        for (std::size_t s = 0; s < record.discharge.size(); s++)
            out << (s ? ", " : "") << "{\"instance\": \""
                << escape(record.discharge[s].instance) << "\", \"status\": \""
                << escape(record.discharge[s].status) << "\", \"detail\": \""
                << escape(record.discharge[s].detail) << "\"}";
        out << "], \"internally_driven\": [";
        for (std::size_t d = 0; d < record.internallyDriven.size(); d++)
            out << (d ? ", " : "") << "\"" << escape(record.internallyDriven[d])
                << "\"";
        out << "], \"granted_over_driven\": "
            << (record.grantedOverDriven ? "true" : "false");
        out << "}" << (i + 1 == ordered.size() ? "\n" : ",\n");
    }
    out << " ],\n \"premise_tiers\": [\n";
    std::size_t written = 0;
    for (const auto& [key, tier] : report.premiseTier) {
        auto tab = key.find('\t');
        out << "  {\"instance\": \"" << escape(key.substr(0, tab))
            << "\", \"property\": \""
            << escape(tab == std::string::npos ? std::string()
                                               : key.substr(tab + 1))
            << "\", \"tier\": \"" << escape(tier) << "\"}"
            << (++written == report.premiseTier.size() ? "\n" : ",\n");
    }
    out << " ],\n \"summary\": {\"proved\": " << report.proved
        << ", \"refuted\": " << report.refuted << ", \"undecided\": "
        << report.undecided << ", \"host_promise\": " << report.hostPromise
        << ", \"driven_elsewhere\": " << report.drivenElsewhere
        << ", \"granted_over_driven\": " << report.grantedHere
        << ", \"unconditional\": " << report.unconditional
        << ", \"conditional_refuted\": " << report.conditionalRefuted
        << ", \"conditional_undecided\": " << report.conditionalUndecided
        << ", \"conditional_granted\": " << report.conditionalGranted
        << "}\n}\n";
}

void writeText(const AssumptionDependencyReport& report, std::ostream& out,
               bool recorded) {
    if (report.records.empty() && report.premiseTier.empty()) return;

    out << "discharge: " << plural(report.records.size(), "assumed landing",
                                   "assumed landings")
        << " -- " << report.proved << " proved, " << report.refuted
        << " REFUTED, " << report.undecided << " undecided, "
        << report.hostPromise << " host promise"
        << (report.hostPromise == 1 ? "" : "s") << "\n";
    // The one number a reader must not have to derive. `host promise' says
    // there is no internal owner, and that sentence is false for a landing
    // whose property something inside the design drives -- an authored
    // `assume' over a driven net, or a landing with no spelling of its own.
    // Those are the ones the product calls the author's assumptions instead.
    if (report.drivenElsewhere != 0) {
        out << "discharge: " << report.drivenElsewhere
            << " of those name a net an instance inside the design drives "
               "and was never asked to assert -- trusted as the author's "
               "assumption";
        out << (recorded ? ", listed under `internally_driven' in "
                           "discharge.json\n"
                         : "\n");
    }
    // THE SUBSET THAT COSTS A TIER (fix B). The line above is about the
    // property -- something inside drives it; this one is about the landing --
    // the instance the engine was asked about drives it, and was handed the
    // sentence anyway. Said separately because they are different facts and
    // the second is the one that moves a column.
    if (report.grantedHere != 0)
        out << "discharge: " << report.grantedHere
            << " of those are granted AT A DRIVER of what they name -- no "
               "verdict at those instances is unconditional"
            << (recorded ? ", flagged `granted_over_driven' in "
                           "discharge.json\n"
                         : "\n");
    out << "premise tiers: "
        << plural(report.premiseTier.size(), "decided verdict",
                  "decided verdicts")
        << " -- " << report.unconditional << " unconditional, "
        << report.conditionalRefuted << " conditional-refuted, "
        << report.conditionalUndecided << " conditional-undecided, "
        << report.conditionalGranted << " conditional-granted\n";
}

}  // namespace lowering
}  // namespace veval
