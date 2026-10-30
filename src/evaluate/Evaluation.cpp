#include "../util/JsonEscape.h"
#include "Evaluation.h"

#include "../automaton/BuechiMonitor.h"
#include "../frontend/InstanceHarness.h"
#include "../prove/CompletionCone.h"
#include "../prove/Environment.h"
#include "Isolate.h"
#include "../transport/ConnectionMap.h"
#include "../transport/Landing.h"
#include <ebmc/transition_system.h>
#include <util/namespace.h>

#include <chrono>
#include <cstdio>
#include <map>
#include <optional>
#include <iostream>
#include <ostream>
#include <set>
#include <stdexcept>

namespace veval {
namespace evaluate {

namespace {

using Clock = std::chrono::steady_clock;

double since(Clock::time_point start) {
    return std::chrono::duration<double>(Clock::now() - start).count();
}

void recordProof(Work& work, const prove::ProofResult& result) {
    work.premisesReported = false;
    work.verdict = result.verdict;
    work.detail = result.detail;
    work.bound = result.bound;
    work.assumptionsInForce = result.assumptionsInForce;
    work.assumptionsDropped = result.assumptionsDropped;
    work.environmentInForce = result.environmentInForce;
    work.environmentDropped = result.environmentDropped;
    work.premisesReported = true;
}

void recordPremises(Attempt& attempt, const IsolatedResult& result) {
    attempt.premisesReported = result.premisesReported;
    attempt.assumptionsInForce = result.assumptionsInForce;
    attempt.assumptionsDropped = result.assumptionsDropped;
    attempt.environmentInForce = result.environmentInForce;
    attempt.environmentDropped = result.environmentDropped;
}

// This classification needs only the already built monitor. Do it before
// resource admission, so an unsupported question never becomes a solver loss.
void unsupportedAttempt(Attempt& attempt, const std::string& detail) {
    attempt.attempted = true;
    attempt.verdict = prove::Verdict::Unsupported;
    attempt.detail = detail;
}

// Decide `monitor' against a fresh elaboration of `options', in a child
// process.
//
// The elaboration has to be fresh every time: prove() splices the monitor
// into the transition system, so a design can carry one property and no
// more. That is also why elaboration time belongs IN the measurement rather
// than amortised away -- a caller who wants to decide n properties pays it
// n times, and the whole claim is that paying it for a child is cheap.
Attempt decide(const frontend::ElaborateOptions& options,
               const automaton::Monitor& monitor,
               const std::vector<automaton::Monitor>& assumptions,
               const prove::Environment& environment,
               const prove::ProveOptions& proveOptions, double timeoutSeconds,
               long memoryLimitKb) {
    Attempt attempt;
    for (const auto& premise : assumptions) attempt.assumptionsRequested.push_back(premise.property);
    attempt.environmentRequested = environment.shown;
    attempt.environmentRejected = environment.rejected;
    if (!monitor.isSafetyOnly()) {
        unsupportedAttempt(attempt, prove::livenessRefusalDetail());
        return attempt;
    }
    auto isolated = isolate(
        [&]() -> Work {
            Work work;
            auto started = Clock::now();
            try {
                auto design = frontend::ElaboratedDesign::elaborate(options);
                work.elaborationSeconds = since(started);
                auto result = prove::prove(design, monitor, proveOptions, assumptions, environment);
                recordProof(work, result);
            } catch (const std::exception& error) {
                work.verdict = prove::Verdict::Error;
                work.detail = error.what();
            }
            return work;
        },
        timeoutSeconds, memoryLimitKb);

    attempt.attempted = true;
    attempt.verdict = isolated.verdict;
    attempt.bound = isolated.bound;
    attempt.detail = isolated.detail;
    attempt.seconds = isolated.seconds;
    attempt.elaborationSeconds = isolated.elaborationSeconds;
    attempt.peakRssKb = isolated.peakRssKb;
    recordPremises(attempt, isolated);
    return attempt;
}

// Identity landing: use the shared role policy on the unchanged source.
// Source assertions remain obligations even over inputs. Reset contracts
// retain environment()'s input-direction gate at this boundary too.
transport::Transport sourceBoundary(const automaton::Monitor& monitor,
                                    const frontend::ElaboratedDesign& parent) {
    transport::Transport row;
    row.property = monitor.property;
    row.instance = frontend::displayName(parent.topInstance());
    row.result = transport::TransportResult::Full;
    row.monitor = monitor;
    row.certified = row.roundTrips = true;
    row.isAssumption = monitor.isAssumption;
    row.isResetContract = monitor.isResetContract;
    if (row.isResetContract) {
        row.isAssumptionHere = true;
        const auto prefix = parent.topInstance() + '.';
        for (const auto& atom : monitor.atomSymbols()) {
            const auto id = id2string(atom.get_identifier());
            const auto* symbol = parent.transitionSystem().symbol_table.lookup(atom.get_identifier());
            if (!symbol || !symbol->is_input || id.compare(0, prefix.size(), prefix) != 0 ||
                id.find('.', prefix.size()) != std::string::npos) row.isAssumptionHere = false;
        }
    }
    return row;
}

// A verdict either way. A timeout, an error and an "inconclusive" are all
// the engine declining to answer, and lumping them in with the answers is
// exactly how a decomposition flatters itself. A bounded answer is not a
// decision either way and is counted in its own bucket (rule 7): the
// engine the user asked for defines which words can appear, and the summary
// never folds bounded-clean into proved.
bool decided(const Attempt& attempt) {
    return attempt.attempted && (attempt.verdict == prove::Verdict::Proved ||
                                 attempt.verdict == prove::Verdict::Refuted);
}

bool held(const Attempt& attempt) {
    return attempt.attempted && attempt.verdict == prove::Verdict::Proved;
}

// Did the engine answer the question it was asked -- proved, refuted or
// bounded-clean? These are the attempts whose cost is worth comparing.
bool answered(const Attempt& attempt) {
    return attempt.attempted && (attempt.verdict == prove::Verdict::Proved ||
                                 attempt.verdict == prove::Verdict::Refuted ||
                                 attempt.verdict == prove::Verdict::ProvedWithBound);
}

// The detail of a landing whose standalone child is not the instance: it is
// counted as not attempted.
const std::string kHarnessDiffers = "not attempted: ";

// The engine declined: inconclusive, timeout or error. A verdict word of its
// own in every summary, so an attempt that ran out of time is counted and
// not lost between the buckets.
bool unknown(const Attempt& attempt) {
    return attempt.attempted && (attempt.verdict == prove::Verdict::Inconclusive ||
                                 attempt.verdict == prove::Verdict::Timeout ||
                                 attempt.verdict == prove::Verdict::Error);
}

bool boundedClean(const Attempt& attempt) {
    return attempt.attempted && attempt.verdict == prove::Verdict::ProvedWithBound;
}

// Not a verdict: the engine cannot take the property at all.
bool unsupported(const Attempt& attempt) {
    return attempt.attempted && attempt.verdict == prove::Verdict::Unsupported;
}

std::string escape(const std::string& text) {
    return veval::util::jsonEscape(text);
}

void writeAttempt(std::ostream& out, const char* name, const Attempt& a) {
    out << "  \"" << name << "\": ";
    if (!a.attempted) {
        out << "null";
        return;
    }
    out << "{\"verdict\": \"" << prove::toString(a.verdict) << "\""
        << ", \"bound\": " << a.bound
        << ", \"seconds\": " << a.seconds
        << ", \"elaboration_seconds\": " << a.elaborationSeconds
        << ", \"peak_rss_kb\": " << a.peakRssKb;
    if (!a.detail.empty()) out << ", \"detail\": \"" << escape(a.detail) << '"';
    auto list = [&](const char* key, const std::vector<std::string>& values) {
        out << ", \"" << key << "\": [";
        for (std::size_t i = 0; i < values.size(); ++i)
            out << (i ? ", " : "") << '"' << escape(values[i]) << '"';
        out << ']';
    };
    list("assumptions_requested", a.assumptionsRequested);
    list("environment_requested", a.environmentRequested);
    list("environment_rejected", a.environmentRejected);
    out << ", \"premises_reported\": " << (a.premisesReported ? "true" : "false");
    auto actual = [&](const char* key, const std::vector<std::string>& values) {
        if (a.premisesReported) list(key, values);
        else out << ", \"" << key << "\": null";
    };
    actual("assumptions_in_force", a.assumptionsInForce);
    actual("assumptions_dropped", a.assumptionsDropped);
    actual("environment_in_force", a.environmentInForce);
    actual("environment_dropped", a.environmentDropped);
    out << "}";
}

void writePremises(std::ostream& out, const Attempt& attempt) {
    out << "  [query premises:";
    for (const auto& name : attempt.assumptionsRequested) out << " " << name << ';';
    for (const auto& fact : attempt.environmentRequested) out << " " << fact << ';';
    out << ']';
    auto list = [&](const char* name, const std::vector<std::string>& values) {
        if (values.empty()) return;
        out << " [" << name << ':';
        for (const auto& value : values) out << ' ' << value << ';';
        out << ']';
    };
    list("environment rejected before submission", attempt.environmentRejected);
    if (!attempt.premisesReported) out << " [backend premises: not reported]";
    else {
        out << " [backend premises: reported]";
        list("assumptions in force", attempt.assumptionsInForce);
        list("assumptions dropped", attempt.assumptionsDropped);
        list("environment in force", attempt.environmentInForce);
        list("environment dropped", attempt.environmentDropped);
    }
}

}  // namespace

Evaluation evaluate(const EvaluateOptions& options) {
    Evaluation evaluation;
    evaluation.top = options.design.top;

    // The parent, once, to get the properties, the monitors and sigma. Every
    // decision below re-elaborates, so this copy is read-only.
    auto started = Clock::now();
    automaton::MonitorSet set;
    std::vector<transport::InstanceEdge> edges;
    std::map<irep_idt, irep_idt> aliases;

    // The parent is kept alive for the whole run, not dropped after its
    // monitors have been read: elaborationMismatch compares each child
    // against the instance, and that comparison needs the parent's symbol
    // table. Recomputing it per property would mean re-elaborating the
    // whole design each time.
    std::optional<frontend::ElaboratedDesign> parent;

    try {
        parent = frontend::ElaboratedDesign::elaborate(options.design);
        evaluation.topElaborationSeconds = since(started);
        set = automaton::monitors(parent->transitionSystem(), parent->messageHandler());
        edges = transport::connectionMap(parent->transitionSystem());
        aliases = transport::signalAliases(parent->transitionSystem());
    } catch (const std::exception& error) {
        evaluation.topElaborationSeconds = since(started);
        evaluation.topElaborationError = error.what();
        return evaluation;
    }
    // Outside the elaboration catch: an unmatched --property is not a design
    // that failed to elaborate.
    set = automaton::filter(std::move(set), options.propertyFilters);

    // Ruling 8, the gate prove and transport apply, before anything is
    // decided: an `assert' under the reserved prefix is never checked and
    // over inputs alone is granted as a premise.
    for (const auto& monitor : set.monitors)
        if (monitor.isResetContract && !monitor.isAssumption)
            evaluation.reservedLabelAsserts.push_back(monitor.property);
    if (!evaluation.reservedLabelAsserts.empty()) return evaluation;

    evaluation.propertiesFound = set.monitors.size() + set.unsupported.size();
    evaluation.propertiesConverted = set.monitors.size();

    for (const auto& unsupported : set.unsupported) {
        PropertyRow row;
        row.property = unsupported.property;
        row.converted = false;
        row.monolithic.detail = unsupported.reason;
        evaluation.properties.push_back(std::move(row));
    }

    auto transports = transport::transportAll(
        set, edges, aliases, {},
        transport::blackboxInstances(parent->transitionSystem(), edges));

    transport::warnAuthoredAssumesOverDriven(
        transport::authoredAssumesOverDriven(transports), std::cerr, false);
    namespacet environmentNs(parent->transitionSystem().symbol_table);
    const auto environments = prove::environment(transports, edges, parent->transitionSystem(), environmentNs);
    std::vector<transport::Transport> boundary;
    for (const auto& monitor : set.monitors) boundary.push_back(sourceBoundary(monitor, *parent));
    const auto boundaryEnvironments = prove::environment(boundary, {}, parent->transitionSystem(), environmentNs);
    prove::Environment topEnvironment;
    if (const auto found = boundaryEnvironments.find(frontend::displayName(parent->topInstance()));
        found != boundaryEnvironments.end())
        topEnvironment = prove::forChild(found->second, found->first, parent->topInstance());

    std::size_t index = 0;

    for (const auto& monitor : set.monitors) {
        // Progress to stderr, not stdout: the report is one document written
        // at the end, and a run over a real design takes long enough that a
        // silent hour is indistinguishable from a hang.
        std::cerr << "[" << ++index << "/" << set.monitors.size() << "] "
                  << monitor.property << std::flush;

        PropertyRow row;
        row.property = monitor.property;
        row.sourceExpr = monitor.sourceExpr;
        row.assumptionOnly = monitor.isAssumption && !monitor.isResetContract;
        row.resetContract = monitor.isResetContract;

        // The baseline: the same monitor, against the top with everything
        // elaborated into it.
        std::vector<automaton::Monitor> sourceAssumptions;
        for (const auto& source : boundary)
            if (source.property != monitor.property &&
                transport::admitLanding(source, transport::LandingUse::Assumption) &&
                options.environmentProfile.usesAssumption(source.instance, source.property))
                sourceAssumptions.push_back(source.monitor);
        const auto original = sourceBoundary(monitor, *parent);
        if (!options.skipMonolithic && transport::admitLanding(original, transport::LandingUse::Obligation))
            row.monolithic =
                decide(options.design, monitor, sourceAssumptions, topEnvironment, options.prove,
                       options.timeoutSeconds,
                       static_cast<long>(options.memoryLimitGb * 1024 * 1024));

        for (const auto& transport : transports) {
            if (transport.property != monitor.property) continue;

            if (transport::usableAsAssumption(transport)) {
                ++row.assumedLandings;
                continue;
            }
            const auto landing = transport::admitLanding(transport, transport::LandingUse::Obligation);
            if (!landing) {
                switch (landing.refusal()) {
                    case transport::LandingRefusal::Blocked: ++row.blockedEdges; break;
                    case transport::LandingRefusal::RoundTripFailed: ++row.roundTripFailed; break;
                    case transport::LandingRefusal::MissingMonitor:
                    case transport::LandingRefusal::Partial: ++row.incompleteLandings; break;
                    default: break;
                }
                continue;
            }

            if (transport.depth < options.minDepth) {
                ++row.filteredLandings;
                continue;
            }

            // In entailment mode only a contextual property is worth
            // asserting. A self property is one of the assumptions, and
            // asserting a thing one has just assumed proves nothing.
            if (options.entailment && !transport.mentionsInput) {
                ++row.filteredLandings;
                continue;
            }

            TransportedProperty landed;
            landed.property = transport.property;
            landed.instance = transport.instance;
            landed.module = transport.module;
            landed.result = transport.result;
            std::vector<const transport::Transport*> premises;
            for (const auto& other : transports) {
                if (other.instance != transport.instance || other.property == transport.property) continue;
                if (!transport::admitLanding(other, options.entailment ? transport::LandingUse::SelfAssumption
                                                                       : transport::LandingUse::Assumption)) continue;
                if (!options.environmentProfile.usesAssumption(other.instance, other.property)) continue;
                premises.push_back(&other);
                landed.transported.assumptionsRequested.push_back(other.property);
            }
            const auto context = environments.find(transport.instance);
            if (context != environments.end()) {
                // Eligibility depends on the source instance prefix, not on
                // the new harness name. Run the same re-rooting gate here so
                // requested conditions remain available even if the worker
                // times out. Actual installation comes only from its receipt.
                const auto prepared = prove::forChild(context->second, transport.instance, transport.instance);
                landed.transported.environmentRequested = prepared.shown;
                landed.transported.environmentRejected = prepared.rejected;
            }

            if (!transport.monitor.isSafetyOnly() || (options.entailment && premises.empty())) {
                unsupportedAttempt(landed.transported, !transport.monitor.isSafetyOnly()
                    ? prove::livenessRefusalDetail()
                    : "no self-contained property at this module to assume; the entailment question is not posed here");
                row.landed.push_back(std::move(landed));
                continue;
            }

            // Not `top = transport.module': that elaborates the module
            // with its DEFAULT parameters, which is usually a different
            // module from the one instantiated here. The harness gives it
            // the instance's own parameters.
            auto built = frontend::harness(options.design, transport.module,
                                           transport.edge->parameters,
                                           options.harnessDirectory);

            // Re-rooting needs the child's own top instance, which is only
            // known once the child has been elaborated, so this cannot reuse
            // decide() -- but it runs in an isolate for the same reasons.
            auto isolated = isolate(
                [&]() -> Work {
                    Work work;
                    auto childStarted = Clock::now();
                    try {
                        auto child =
                            frontend::ElaboratedDesign::elaborate(built.options);
                        work.elaborationSeconds = since(childStarted);

                        // The harness is a best effort -- it cannot express a
                        // type or string parameter -- so check rather than
                        // trust. Nothing else catches a mismatch: the
                        // property's signals are often single bits, and a bit
                        // is one bit wide whatever the parameters say.
                        auto childScope =
                            child.top() + '.' + built.instancePath;
                        auto mismatch = transport::elaborationMismatch(
                            parent->transitionSystem(), *transport.edge,
                            child.transitionSystem(), childScope);
                        if (!mismatch.empty()) {
                            // Nothing was attempted: an undecided landing,
                            // never `unsupported' (rule 7 keeps that word for
                            // a property no safety encoding can carry).
                            work.verdict = prove::Verdict::Unsupported;
                            work.detail = kHarnessDiffers + mismatch;
                            return work;
                        }

                        auto rerooted = landing.forChild(childScope);

                        // Everything that arrived at this same module as an
                        // assumption. A module cannot be expected to
                        // establish anything about signals it only receives,
                        // so without these its assertions are refuted for
                        // reasons that have nothing to do with it.
                        std::vector<automaton::Monitor> given;
                        for (const auto* other : premises) {
                            // In entailment mode the assumptions are the
                            // module-only specification -- everything a person
                            // handed this module and nothing else could have
                            // written -- rather than what arrived from above.
                            const auto premise = transport::admitLanding(
                                *other, options.entailment ? transport::LandingUse::SelfAssumption
                                                          : transport::LandingUse::Assumption);
                            if (!premise) continue;
                            given.push_back(premise.forChild(childScope));
                        }
                        const auto environment = context == environments.end() ? prove::Environment{}
                            : prove::forChild(context->second, transport.instance, childScope);

                        // Nothing to assume means nothing was learned either
                        // way: a refutation would only say the property does
                        // not hold of a module with no specification at all.
                        if (options.entailment && given.empty()) {
                            work.verdict = prove::Verdict::Unsupported;
                            work.detail =
                                "no self-contained property at this module to "
                                "assume; the entailment question is not posed "
                                "here";
                            return work;
                        }

                        // Before proving: could a don't-care have decided
                        // this? Cheap, and it scopes the re-runs the
                        // two-sided verdict protocol needs.
                        if (!options.taintedSignals.empty()) {
                            std::vector<exprt> constraints = environment.initial;
                            constraints.insert(constraints.end(), environment.always.begin(),
                                               environment.always.end());
                            auto cone = prove::completionCone(
                                child.transitionSystem(), rerooted,
                                options.taintedSignals, given, constraints);
                            work.completionIndependent =
                                cone.completionIndependent;
                            if (!cone.completionIndependent) {
                                std::string names;
                                for (const auto& name : cone.tainted) {
                                    if (!names.empty()) names += " ";
                                    names += name;
                                    if (names.size() > 200) {
                                        names += " ...";
                                        break;
                                    }
                                }
                                work.completionTaint = names;
                            }
                        }

                        auto result = prove::prove(child, rerooted,
                                                   options.prove, given, environment);
                        recordProof(work, result);

                        // A refutation whose counterexample runs to the very
                        // end of the bound may be an artefact of the bound.
                        //
                        // An assumed property whose consequence appears a
                        // cycle later cannot constrain the last step: there is
                        // no next step in the window for its violation to
                        // appear in, so the engine is free to set an input to
                        // whatever breaks the asserted property there. Every
                        // entailment that reasons BACKWARDS -- from what a
                        // module drives to what must have been fed to it --
                        // has exactly that shape, which is to say the artefact
                        // strikes precisely the cases this experiment is
                        // about, and it strikes them in the direction that
                        // flatters it.
                        //
                        // So the same question is put again with room to
                        // spare. A real counterexample stays where it is; an
                        // artefact slides to the new horizon, and is reported
                        // as inconclusive rather than counted as a module-only
                        // specification failing to entail something.
                        //
                        // The solver returns SOME counterexample, not the
                        // earliest, so a check with a genuine early failure
                        // can still come back twice at the horizon and be
                        // discarded. That direction is the safe one: it
                        // throws away evidence for the experiment's own
                        // claim rather than inventing it.
                        if (options.entailment &&
                            work.verdict == prove::Verdict::Refuted &&
                            result.counterexampleAt >=
                                static_cast<long>(options.prove.bound)) {
                            auto wider = options.prove;
                            // Five steps of extra room, not a multiple of
                            // the bound. An artefact slides to whatever the
                            // new horizon is, so any increase exposes it,
                            // and a big one only makes every check that
                            // triggers this dearer than the check itself.
                            wider.bound = options.prove.bound + 5;

                            // The final answer will belong to the retry. If
                            // it fails before returning, the first attempt's
                            // receipt cannot describe that unfinished query.
                            work.premisesReported = false;
                            work.assumptionsInForce.clear();
                            work.assumptionsDropped.clear();
                            work.environmentInForce.clear();
                            work.environmentDropped.clear();

                            auto again =
                                frontend::ElaboratedDesign::elaborate(
                                    built.options);
                            auto againScope =
                                again.top() + '.' + built.instancePath;
                            auto againRerooted =
                                transport::rerootToChild(transport,
                                                         againScope);
                            std::vector<automaton::Monitor> againGiven;
                            for (const auto& one : given)
                                againGiven.push_back(one);

                            auto retry = prove::prove(again, againRerooted,
                                                      wider, againGiven, environment);
                            recordProof(work, retry);
                            if (retry.verdict == prove::Verdict::Refuted &&
                                retry.counterexampleAt >=
                                    static_cast<long>(wider.bound)) {
                                work.verdict = prove::Verdict::Inconclusive;
                                work.detail =
                                    "the counterexample sits at the end of the "
                                    "window at bound " +
                                    std::to_string(options.prove.bound) +
                                    " and again at " +
                                    std::to_string(wider.bound) +
                                    ", so it is the window and not the module";
                            } else {
                                work.verdict = retry.verdict;
                                work.bound = retry.bound;
                                work.detail =
                                    retry.detail +
                                    (retry.verdict == prove::Verdict::Refuted
                                         ? " (counterexample survives a wider "
                                           "window)"
                                         : " (the refutation at bound " +
                                               std::to_string(
                                                   options.prove.bound) +
                                               " was the window, not the "
                                               "module)");
                            }
                        }

                        // How many properties were assumed is part of the
                        // verdict, not decoration: a refutation with nothing
                        // assumed means something quite different from one
                        // where a module's whole self-contained specification
                        // was on the table and still did not suffice.
                        if (options.entailment) {
                            std::string names;
                            for (const auto& one : given) {
                                if (!names.empty()) names += ", ";
                                names += one.property;
                            }
                            work.detail =
                                "assuming " + std::to_string(given.size()) +
                                " (" + names + ")" +
                                (work.detail.empty() ? "" : "; " + work.detail);
                        }
                    } catch (const std::exception& error) {
                        work.verdict = prove::Verdict::Error;
                        work.detail = error.what();
                    }
                    return work;
                },
                options.timeoutSeconds,
                static_cast<long>(options.memoryLimitGb * 1024 * 1024));

            landed.transported.attempted =
                !(isolated.verdict == prove::Verdict::Unsupported &&
                  isolated.detail.rfind(kHarnessDiffers, 0) == 0);
            landed.transported.verdict = isolated.verdict;
            landed.transported.detail = isolated.detail;
            landed.transported.bound = isolated.bound;
            recordPremises(landed.transported, isolated);

            // An allocation failure under the cap surfaces as whatever the
            // frontend or engine said when malloc failed -- "did not
            // elaborate", "bad_alloc" -- none of which names the budget.
            // Say it here, where the budget is known: the row must read as
            // "exceeded the stated limit", not as a mysterious failure.
            if (options.memoryLimitGb > 0 &&
                isolated.verdict == prove::Verdict::Error &&
                isolated.peakRssKb >=
                    static_cast<long>(options.memoryLimitGb * 1024 * 1024 * 0.9))
                landed.transported.detail =
                    "exceeded the memory budget of " +
                    std::to_string(options.memoryLimitGb) + " GB" +
                    (isolated.detail.empty() ? "" : "; " + isolated.detail);
            landed.transported.completionIndependent =
                isolated.completionIndependent;
            landed.transported.completionTaint = isolated.completionTaint;
            landed.transported.seconds = isolated.seconds;
            landed.transported.elaborationSeconds =
                isolated.elaborationSeconds;
            landed.transported.peakRssKb = isolated.peakRssKb;

            // The harness has done its job. Keep it when the attempt failed:
            // the first thing to look at then is what was actually
            // elaborated.
            if (landed.transported.verdict != prove::Verdict::Error &&
                landed.transported.verdict != prove::Verdict::Unsupported)
                std::remove(built.file.c_str());

            row.landed.push_back(std::move(landed));
        }

        std::cerr << "  monolithic " << (row.assumptionOnly ? "assume-only" : row.resetContract ? "initial-state contract"
            : !row.monolithic.attempted ? "not attempted" : prove::toString(row.monolithic.verdict))
                  << " " << row.monolithic.seconds << "s; " << row.landed.size()
                  << " landed\n" << std::flush;

        evaluation.properties.push_back(std::move(row));
    }

    return evaluation;
}

void writeText(const Evaluation& evaluation, std::ostream& out) {
    out << "top: " << evaluation.top << "\n";

    if (!evaluation.topElaborationError.empty()) {
        out << "the top did not elaborate: " << evaluation.topElaborationError
            << "\n\nNothing can be measured from here. Note that this is the "
               "case\ntransport is FOR -- but the properties live at the top, "
               "so they\ncannot be read either.\n";
        return;
    }

    out << "elaborated in " << evaluation.topElaborationSeconds << "s; "
        << evaluation.propertiesConverted << " of "
        << evaluation.propertiesFound << " properties converted\n\n";

    std::size_t monolithicHeld = 0, monolithicDecided = 0, monolithicBounded = 0, monolithicUnsupported = 0,
                monolithicUnknown = 0, monolithicUnattempted = 0, monolithicAssumed = 0,
                monolithicContracts = 0;
    std::size_t transportedHeld = 0, transportedDecided = 0, transportedBounded = 0, transportedUnsupported = 0,
                transportedUnknown = 0, transportedUnattempted = 0, transportedAssumed = 0;
    double monolithicSeconds = 0, monolithicAnsweredSeconds = 0, transportedSeconds = 0;
    // Slowest among the properties that were ANSWERED (proved, refuted or
    // bounded-clean). An attempt that ran
    // out of memory after six minutes is not a cost of the decomposition and
    // reporting it as one invites exactly the wrong comparison.
    double slowestAnswered = 0;
    std::size_t properties = 0, blocked = 0;
    long monolithicPeakKb = 0, transportedPeakKb = 0;
    std::set<std::string> modulesReached;

    for (const auto& row : evaluation.properties) {
        if (!row.converted) {
            out << row.property << "\n  NOT CONVERTED  " << row.monolithic.detail
                << "\n\n";
            continue;
        }

        out << row.property << "\n";
        transportedAssumed += row.assumedLandings;
        if (row.assumedLandings)
            out << "  (" << row.assumedLandings << " assume-only landing(s))\n";

        if (row.assumptionOnly) {
            ++monolithicAssumed;
            out << "  monolithic   assume-only\n";
        } else if (row.resetContract) {
            ++monolithicContracts;
            out << "  monolithic   initial-state contract\n";
        } else if (row.monolithic.attempted) {
            monolithicSeconds += row.monolithic.seconds;
            if (answered(row.monolithic)) monolithicAnsweredSeconds += row.monolithic.seconds;
            if (row.monolithic.peakRssKb > monolithicPeakKb)
                monolithicPeakKb = row.monolithic.peakRssKb;
            if (decided(row.monolithic)) monolithicDecided++;
            if (held(row.monolithic)) monolithicHeld++;
            if (boundedClean(row.monolithic)) monolithicBounded++;
            if (unsupported(row.monolithic)) monolithicUnsupported++;
            if (unknown(row.monolithic)) monolithicUnknown++;

            out << "  monolithic   " << prove::toString(row.monolithic.verdict);
            if (row.monolithic.bound != 0 || boundedClean(row.monolithic)) out << " (bound " << row.monolithic.bound << ")";
            out << "  " << row.monolithic.seconds << "s ("
                << row.monolithic.elaborationSeconds << "s elaborating)  "
                << row.monolithic.peakRssKb / 1024 << "MB";
            if (!row.monolithic.detail.empty())
                out << "  " << row.monolithic.detail;
            writePremises(out, row.monolithic);
            out << "\n";
        } else {
            monolithicUnattempted++;
        }

        for (const auto& landed : row.landed) {
            properties++;
            modulesReached.insert(landed.module);
            transportedSeconds += landed.transported.seconds;
            if (landed.transported.peakRssKb > transportedPeakKb)
                transportedPeakKb = landed.transported.peakRssKb;
            if (answered(landed.transported) && landed.transported.seconds > slowestAnswered)
                slowestAnswered = landed.transported.seconds;
            if (decided(landed.transported)) transportedDecided++;
            if (held(landed.transported)) transportedHeld++;
            if (boundedClean(landed.transported)) transportedBounded++;
            if (unsupported(landed.transported)) transportedUnsupported++;
            if (unknown(landed.transported)) transportedUnknown++;
            if (!landed.transported.attempted) transportedUnattempted++;

            out << "  -> " << landed.instance << " : " << landed.module
                << "  (" << transport::toString(landed.result) << ")  "
                << (landed.transported.attempted ? prove::toString(landed.transported.verdict)
                                                 : std::string())
                << (landed.transported.bound != 0 || boundedClean(landed.transported) ? " (bound " + std::to_string(landed.transported.bound) + ")" : "")
                << "  "
                << landed.transported.seconds << "s ("
                << landed.transported.elaborationSeconds
                << "s elaborating)  "
                << landed.transported.peakRssKb / 1024 << "MB";
            // Whether a don't-care could have decided it, when the check
            // ran at all. Silence means the check was not asked for, not
            // that the verdict is independent -- the two must not look the
            // same.
            if (!landed.transported.completionIndependent)
                out << "  [completion-dependent: "
                    << landed.transported.completionTaint << "]";
            if (!landed.transported.detail.empty())
                out << "  " << landed.transported.detail;
            writePremises(out, landed.transported);
            out << "\n";
        }

        blocked += row.blockedEdges;
        if (row.roundTripFailed)
            out << "  (" << row.roundTripFailed
                << " landing(s) withheld: round trip failed)\n";
        if (row.incompleteLandings)
            out << "  (" << row.incompleteLandings
                << " landing(s) withheld: incomplete transport)\n";
        if (row.filteredLandings)
            out << "  (" << row.filteredLandings
                << " landing(s) left out by --min-depth or --entailment)\n";
        if (row.landed.empty() && row.filteredLandings == 0)
            out << "  (reached no child; " << row.blockedEdges
                << " edge(s) blocked)\n";

        out << "\n";
    }

    out << "----\n";
    out << "landings     " << properties << " at " << modulesReached.size()
        << " module(s); " << blocked << " edge(s) blocked\n";
    // Each word in its own bucket (rule 7): proved, refuted, bounded-clean,
    // unknown and unsupported are never added together, and every attempt
    // falls into exactly one of them.
    out << "monolithic    " << monolithicHeld << " proved, "
        << monolithicDecided - monolithicHeld << " refuted, " << monolithicBounded
        << " bounded-clean, " << monolithicUnknown << " unknown, " << monolithicUnsupported
        << " unsupported; " << monolithicAssumed << " assume-only, " << monolithicContracts
        << " initial-state contracts; " << monolithicSeconds << "s total ("
        << monolithicAnsweredSeconds << "s over answered attempts), " << monolithicPeakKb / 1024 << "MB peak";
    if (monolithicUnattempted != 0)
        out << "; " << monolithicUnattempted << " not attempted";
    out << "\n";
    out << "transported   " << transportedHeld << " proved, "
        << transportedDecided - transportedHeld << " refuted, " << transportedBounded
        << " bounded-clean, " << transportedUnknown << " unknown, " << transportedUnsupported
        << " unsupported; " << transportedAssumed << " assume-only; " << transportedSeconds << "s total, ";
    if (slowestAnswered > 0)
        out << slowestAnswered << "s slowest answered, ";
    else
        out << "no answered attempt to time, ";
    out << transportedPeakKb / 1024 << "MB peak";
    if (transportedUnattempted != 0)
        out << "; " << transportedUnattempted << " not attempted";
    out << "\n";
    out << "\nThe slowest ANSWERED landing (proved, refuted or bounded-clean) is the "
           "number to\ncompare against the monolithic time over ANSWERED attempts: "
           "the landings are\nindependent, so a real flow runs them in parallel. "
           "Unknown and unattempted\nattempts are counted, not timed, on both "
           "sides -- comparing an answered\npopulation with one that includes "
           "timeouts compares two different things.\n";
}

void writeJson(const Evaluation& evaluation, std::ostream& out) {
    out << "{\n \"top\": \"" << escape(evaluation.top) << "\",\n";
    out << " \"top_elaboration_seconds\": " << evaluation.topElaborationSeconds
        << ",\n";
    if (!evaluation.topElaborationError.empty())
        out << " \"top_elaboration_error\": \""
            << escape(evaluation.topElaborationError) << "\",\n";
    out << " \"properties_found\": " << evaluation.propertiesFound << ",\n";
    out << " \"properties_converted\": " << evaluation.propertiesConverted
        << ",\n";
    out << " \"properties\": [\n";

    bool firstRow = true;
    for (const auto& row : evaluation.properties) {
        if (!firstRow) out << ",\n";
        firstRow = false;

        out << "  {\"property\": \"" << escape(row.property) << "\""
            << ", \"converted\": " << (row.converted ? "true" : "false")
            << ", \"assume_only\": " << (row.assumptionOnly ? "true" : "false")
            << ", \"reset_contract\": " << (row.resetContract ? "true" : "false")
            << ", \"assume_only_landings\": " << row.assumedLandings
            << ", \"blocked_edges\": " << row.blockedEdges
            << ", \"round_trip_failed\": " << row.roundTripFailed
            << ", \"incomplete_landings\": " << row.incompleteLandings << ",\n ";
        writeAttempt(out, "monolithic", row.monolithic);
        out << ",\n   \"properties\": [";

        bool firstProperty = true;
        for (const auto& landed : row.landed) {
            if (!firstProperty) out << ",";
            firstProperty = false;
            out << "\n    {\"instance\": \"" << escape(landed.instance)
                << "\", \"module\": \"" << escape(landed.module)
                << "\", \"transport\": \""
                << transport::toString(landed.result) << "\",\n   ";
            writeAttempt(out, "transported", landed.transported);
            out << "}";
        }

        out << "]}";
    }

    out << "\n ]\n}\n";
}

}  // namespace evaluate
}  // namespace veval
