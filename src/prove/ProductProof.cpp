#include "../util/JsonEscape.h"
#include "ProductProof.h"

#include "Environment.h"
#include "../transport/Landing.h"
#include "../qualify/Json.h"

#include "../evaluate/Isolate.h"
#include "../frontend/InstanceHarness.h"
#include "../transport/ConnectionMap.h"

#include <algorithm>
#include <cmath>
#include <limits>
#include <filesystem>
#include <iomanip>
#include <ostream>
#include <istream>
#include <sstream>
#include <system_error>

namespace veval {
namespace prove {

namespace {

// Which engines decide a property for all time. Everything else answers a
// question about the first N cycles, and the product must say so: a bounded
// run that finds nothing is `unknown (bounded k=N clean)', never `proved'.
bool unbounded(const std::string& engine) {
    return engine == "k-induction" || engine == "bdd" || engine == "ic3" ||
           engine == "new-ic3";
}

// What the attempt has to say, in the words the `proof:' line uses. Rendered
// inside the child, where the ProofResult still exists -- what crosses back
// from an isolated attempt is a verdict and one string, and packing four
// fields into that string to unpack them again in the parent would be the
// same rendering written twice.
std::string renderDetail(const ProofResult& result, const ProveOptions& asked,
                         std::size_t assumed, std::size_t derived) {
    std::ostringstream out;
    const auto reached = result.bound != 0 ? result.bound : asked.bound;
    switch (result.verdict) {
        case Verdict::Proved:
            if (unbounded(asked.engine)) {
                out << asked.engine;
                if (result.bound != 0) out << ", k=" << result.bound;
            } else {
                // A bounded engine that finds nothing is `bounded-clean', its
                // own status -- never folded into `proved' and never folded
                // into `unknown' either.
                out << "k=" << reached;
            }
            break;
        case Verdict::ProvedWithBound:
            // The red line. The engine found nothing as far as it looked, and
            // how far it looked is the whole of what it established.
            out << "k=" << reached;
            break;
        case Verdict::Refuted:
            out << "counterexample";
            if (result.counterexampleAt >= 0)
                out << " at cycle " << result.counterexampleAt;
            out << ", from " << (asked.engine.empty() ? "bounded"
                                                      : asked.engine);
            break;
        case Verdict::Inconclusive:
            out << "the engine could not decide";
            break;
        case Verdict::Unsupported:
            out << "the engine cannot take this property";
            break;
        case Verdict::Timeout:
            out << "timeout";
            break;
        case Verdict::Error:
            out << "the attempt failed";
            break;
    }
    if (!result.detail.empty()) out << "; " << result.detail;
    out << "; assuming " << assumed << " environment constraint(s)";
    // The derived premises are counted SEPARATELY and only when there are
    // any. Separately because they are a different kind of claim -- a carried
    // assumption is discharged elsewhere in the same run, a derived premise
    // is true by construction of the parent's own instantiation -- and only
    // when there are any because a line that says `and 0 derived' on every
    // corpus that has none is noise on every line to hide one number.
    if (derived != 0)
        out << " and " << derived << " derived premise(s)";
    return out.str();
}

// Does this failure actually say `allocation'? Only two things do: the
// engine's own bad_alloc, and a kill that the kernel delivers for memory.
// Everything else -- an invariant violation, a frontend abort, a child that
// answered nothing -- would happen with or without a cap in force, and
// printing `memory cap NG' over it hands a reader a diagnosis nobody made.
bool allocationFailure(const std::string& detail) {
    static const char* signatures[] = {"bad_alloc", "Cannot allocate memory",
                                       "cannot allocate memory",
                                       "out of memory", "Out of memory",
                                       // SIGKILL: what an OOM killer sends.
                                       // RLIMIT_AS itself fails the
                                       // allocation instead, which lands in
                                       // one of the strings above.
                                       "died on signal 9"};
    for (const char* signature : signatures)
        if (detail.find(signature) != std::string::npos) return true;
    return false;
}

// The generated harness, owned by whoever holds this. The file used to be
// created inside the forked child, where its name died with the child: the
// parent never learned it, so nothing could remove it, and one
// veval_harness_*.sv was left behind per Tier-1 attempt (1017 of them in one
// reviewed session). Built in the parent instead, the name outlives every way
// a child can end -- answer, timeout, kill, throw -- and this destructor is
// the one place that removes it.
struct HarnessFile {
    std::string path;
    ~HarnessFile() {
        if (path.empty()) return;
        std::error_code ignored;
        std::filesystem::remove(path, ignored);
    }
};

// How an attempt ended, in as few words as a following clause can carry.
//
// This is what goes on the end of somebody else's line -- `unknown (memory
// cap 32G; BMC scout also failed: memory cap)' -- so it says which valve or
// which failure and nothing more. The attempt that owns the line keeps its
// own full detail; two full details on one line is how a reader stops reading
// them.
std::string briefFate(const evaluate::IsolatedResult& isolated, bool capped) {
    if (isolated.timedOut) return "timeout";
    if (isolated.verdict == Verdict::Error)
        return capped && allocationFailure(isolated.detail) ? "memory cap"
                                                            : "error";
    return "no answer";
}

// --- where a counterexample goes -------------------------------------------

// A name component every filesystem accepts, from a name the design chose.
//
// Dots stay: they are how a hierarchical name reads, and a reader looking for
// `p_reset_no_accept' in `log/<bench>/cex/' should find it spelt the way the
// specification spells it. Everything a path or a shell would argue with --
// separators, the brackets a generate block puts in an instance name
// (`gen[0].u_pe'), whitespace -- becomes an underscore.
std::string sanitized(const std::string& name) {
    std::string out;
    out.reserve(name.size());
    for (char ch : name) {
        const bool plain = (ch >= 'a' && ch <= 'z') || (ch >= 'A' && ch <= 'Z') ||
                           (ch >= '0' && ch <= '9') || ch == '.' || ch == '_' ||
                           ch == '-';
        out += plain ? ch : '_';
    }
    return out;
}

// The trace file for one landing: deterministic, so a second run overwrites
// the file the first wrote rather than accumulating one per run, and unique,
// because one landing is one (property, instance) pair.
//
// Long names are cut and fingerprinted rather than truncated bare: a chip's
// property and instance names together can exceed what a filesystem takes for
// one component, and two properties that agree in their first hundred
// characters would otherwise silently share a file.
std::string tracePath(const std::string& directory,
                      const std::string& property,
                      const std::string& instance) {
    const auto stem = sanitized(property) + "__" + sanitized(instance);
    constexpr std::size_t room = 180;
    const auto name =
        stem.size() <= room
            ? stem
            : stem.substr(0, room) + "-" +
                  veval::transport::fingerprintOf(stem);
    return (std::filesystem::path(directory) / (name + ".txt")).string();
}

}  // namespace

bool useEnvironmentAssumption(const ProductProofOptions& options,
                              const std::string& instance,
                              const std::string& property) {
    return options.environmentProfile.usesAssumption(instance, property);
}

std::string wholeDesignInstance(
    const std::vector<transport::InstanceEdge>& edges) {
    std::string only;
    for (const auto& edge : edges) {
        // Depth is the number of dots in the hierarchical name: `top.u_dut'
        // is one level below the top, `top.u_dut.u_pe' two. The same count
        // transport::Transport::depth is computed from, so the two agree by
        // construction rather than by both being maintained.
        if (std::count(edge.instance.begin(), edge.instance.end(), '.') != 1)
            continue;
        // A second child, so the top is not a specification wrapper and none
        // of its children is the design entire.
        if (!only.empty()) return {};
        only = edge.instance;
    }
    return only;
}

VerdictMap proveProducts(const std::vector<transport::Transport>& transports,
                         const ProductProofOptions& options,
                         std::ostream& progress) {
    VerdictMap verdicts;

    // How many landings the liveness fail-closed check refused, for the run
    // summary at the bottom: a refusal that appears only on its own progress
    // line is a refusal a reader of the tail of the log never learns about.
    std::size_t livenessRefusals = 0;

    // And how many landings were assumptions rather than obligations, for the
    // same reason and in its own bucket: folding them into the undecided
    // count is what the `assume-only' status exists to stop, and a summary
    // that fixed the record but kept the old headline would have moved the
    // error rather than removed it.
    std::size_t assumeOnly = 0;

    const long memoryKb =
        options.memoryGb > 0
            ? static_cast<long>(options.memoryGb * 1024 * 1024)
            : 0;

    // WHICH PROPERTIES HAVE SOMEWHERE ELSE TO LAND (ruling D2). Counted once,
    // over the Tier-1 landings, rather than rescanned per landing: the shape
    // this replaces is a loop over transports inside a loop over transports,
    // which on a chip boundary is the quadratic habit Agent.md rule 9 names.
    std::map<std::string, std::size_t> landingsElsewhere;
    for (const auto& transport : transports) {
        // A reset contract has no landings in this sense: it is never an
        // obligation, so it is never skipped and never excepted, and the
        // count is never read for it. Filtered here all the same, so that
        // what this map holds is what its name says -- the loop below applies
        // exactly this filter, and two filters that must agree should be
        // written once each rather than one of them left implicit.
        if (transport.isResetContract) continue;
        if (!veval::transport::isTier1(transport)) continue;
        if (!options.wholeDesignInstance.empty() &&
            transport.instance == options.wholeDesignInstance)
            continue;
        landingsElsewhere[transport.property]++;
    }

    for (const auto& transport : transports) {
        // A reset contract is not an obligation and is not a landing: it is
        // an environment fact, stated once at the chip boundary, and it has
        // already been turned into a premise. It gets no verdict, no proof
        // line and no row in any table.
        if (transport.isResetContract) continue;
        if (!veval::transport::isTier1(transport)) continue;

        const auto key =
            veval::transport::proofKey(transport.instance, transport.property);

        // WHERE THIS LANDING'S COUNTEREXAMPLE WILL GO, if it has one, and the
        // removal of whatever an earlier run left there.
        //
        // BEFORE EVERY `continue' BELOW, and that is the whole point of its
        // position: a landing that was refuted yesterday and is skipped today
        // -- a property flipped to an assumption, a second landing appearing
        // so the whole-design skip takes over, a harness that no longer
        // builds -- would otherwise keep a trace file that its `proof:' line
        // no longer mentions and no run would ever clear. Evidence for a
        // verdict that does not exist is worse than no evidence.
        //
        // Computed in the parent for the same reason the harness file is: the
        // child that writes it is about to exit, and the parent has to be
        // able to name the file afterwards. What goes into it is
        // prove::writeTrace's business.
        const std::string traceFile =
            options.traceDir.empty()
                ? std::string()
                : tracePath(options.traceDir, transport.property,
                            transport.instance);
        if (!traceFile.empty()) {
            std::error_code ignored;
            std::filesystem::remove(traceFile, ignored);
        }

        // An assumption is not an obligation. A module cannot be asked to
        // establish something about signals it only receives, and asking
        // anyway produces a refutation that says nothing about the module --
        // it is the same property, assumed a few lines below in the same
        // file, so proving it here would be proving what has just been
        // granted. The product says so on the line rather than leaving a
        // reader to wonder why no engine ran.
        // ITS OWN STATUS WORD, `assume-only' (Leiqi, 2026-08-10). It used to
        // be recorded `unknown', which put a landing that was NEVER A PROOF
        // OBLIGATION into the undecided column of every table that counts
        // statuses -- the one column that is supposed to mean "we tried and
        // could not". The word is the paper's own: the fate cell of the three
        // specification tables already reads `assume-only' for exactly these
        // rows, so the record and the table now spell the same fact the same
        // way. Two further properties come with the word rather than with a
        // rule someone has to remember: the sby escalation looks at `unknown'
        // and only at `unknown' (SbyEngine.cpp rule 1), so an assumed landing
        // is out of its reach by construction; and discharge.json is
        // unaffected, because the discharge report's sites are the ASSERTED
        // copies (Discharge.cpp assertCopy) and these landings were never
        // among them -- there is nothing here to double-count.
        if (veval::transport::usableAsAssumption(transport)) {
            verdicts[key] = {"assume-only",
                             "not attempted: assumed here, discharged where "
                             "it is asserted"};
            assumeOnly++;
            continue;
        }

        const auto obligation = transport::admitLanding(transport, transport::LandingUse::Obligation);
        if (!obligation) continue;

        // Neither is the design entire an obligation this tool takes on --
        // WHEN THE PROPERTY HAS SOMEWHERE ELSE TO LAND. The landing on the
        // wrapper's own child asks for the monolithic proof, the baseline
        // this tool is measured against, and an hour of wall clock spent
        // failing at it would be reported as a tool that cannot cope rather
        // than as a question that was never this tool's.
        //
        // THE NARROW EXCEPTION (ruling D2, 2026-08-02). When the whole design
        // is a property's ONLY landing, skipping it means the property is
        // never asked at all -- ten of coral's fifty-two intents were
        // untestable under the old rule, and "not attempted" is not a
        // measurement of anything. So it gets one real attempt on the ordinary
        // budget. Failing to prove the whole design is the expected outcome
        // and is recorded as what it is; what is not acceptable is a silent
        // exclusion that reads like a result.
        if (!options.wholeDesignInstance.empty() &&
            transport.instance == options.wholeDesignInstance &&
            landingsElsewhere[transport.property] != 0) {
            verdicts[key] = {"unknown",
                             "not attempted: whole-design instance; "
                             "monolithic proof is out of scope"};
            continue;
        }
        const bool soleWholeDesign =
            !options.wholeDesignInstance.empty() &&
            transport.instance == options.wholeDesignInstance;

        // FAIL CLOSED ON LIVENESS, before a harness is written or a child is
        // forked. prove() itself refuses the same monitor (see the block at
        // the top of it, and why), but the verdict word matters HERE: the
        // refusal is recorded `unsupported' -- a status of its own, never
        // `unknown' -- so the sby escalation's rule 1 (only an unknown is
        // ever looked at) can never hand the property to an outside engine,
        // no scout re-asks it, and a table reading verdicts.json can cite the
        // refusal rather than fold it into the undecided. Checked on
        // transport.monitor: the acceptance kind is preserved by
        // substitution, which test_property_transport.cpp pins.
        if (!transport.monitor.isSafetyOnly()) {
            transport::ProofLine refused = {"unsupported",
                                            livenessRefusalDetail()};
            progress << "prove " << transport.property << " -> "
                     << transport.instance << " : " << transport.module
                     << "  " << refused.status << " (" << refused.detail
                     << ")\n";
            verdicts[key] = refused;
            livenessRefusals++;
            continue;
        }

        progress << "prove " << transport.property << " -> "
                 << transport.instance << " : " << transport.module << "  ";
        progress.flush();

        // The wrapper the child will elaborate, written HERE. Not
        // `top = transport.module': a module elaborated on its own takes its
        // DEFAULT parameters, which is usually not the module the design
        // instantiated. The harness gives it the instance's own. The parent
        // writes it so the parent can delete it; see HarnessFile.
        veval::frontend::Harness built;
        HarnessFile harnessFile;
        std::string harnessError;
        try {
            built = veval::frontend::harness(options.design, transport.module,
                                             transport.edge->parameters,
                                             options.workDir);
            harnessFile.path = built.file;
        } catch (const std::exception& error) {
            harnessError = error.what();
        }

        if (!harnessError.empty()) {
            transport::ProofLine failed = {
                "unknown", "the harness could not be written: " + harnessError};
            progress << failed.status << " (" << failed.detail << ")\n";
            verdicts[key] = failed;
            continue;
        }

        // Started from what the run asked for, so the caps the command line
        // set survive; only this landing's own four facts are filled in here.
        TraceRequest traceRequest = options.prove.trace;
        traceRequest.path = traceFile;
        traceRequest.property = transport.property;
        traceRequest.instance = transport.instance;
        traceRequest.module = transport.module;

        // ONE ATTEMPT, engine and clock given. The induction attempt and the
        // BMC scout differ in nothing else -- same child, same assumptions,
        // same memory cap -- so they are one lambda called twice rather than
        // two spellings of the same thirty lines that could drift apart.
        auto attempt = [&](const ProveOptions& asked, double seconds) {
            // The child, on its own. This is the claim being tested: that the
            // property can be discharged without the parent in the picture.
            auto work = [&]() -> evaluate::Work {
                evaluate::Work computed;
                try {
                    auto child = veval::frontend::ElaboratedDesign::elaborate(
                        built.options);
                    auto childScope = child.top() + '.' + built.instancePath;

                    // Not the instance: nothing is decided (`unknown' with the
                    // reason), never a verdict about the default module.
                    if (options.parent != nullptr) {
                        const auto mismatch = transport::elaborationMismatch(
                            *options.parent, *transport.edge, child.transitionSystem(), childScope);
                        if (!mismatch.empty()) {
                            computed.verdict = Verdict::Unsupported;
                            computed.detail = "not attempted: " + mismatch;
                            return computed;
                        }
                    }

                    // What the trace can only learn on this side of the fork:
                    // the scope the child was elaborated in, and the labels
                    // of the assumptions -- the latter collected in the loop
                    // that builds them rather than in a second pass over the
                    // transports, which would be a scan of the whole set per
                    // landing (Agent.md rule 9).
                    ProveOptions withTrace = asked;
                    withTrace.trace.childScope = childScope;

                    std::vector<automaton::Monitor> given;
                    for (const auto& other : transports) {
                        if (other.instance != transport.instance) continue;
                        // A reset contract never enters here: usable-as-
                        // assumption already refuses it, because granting it
                        // at every instant would hold the design in reset.
                        // It arrives below, as an initial-state premise.
                        const auto premise = transport::admitLanding(other, transport::LandingUse::Assumption);
                        if (!premise) continue;
                        if (!useEnvironmentAssumption(options, other.instance,
                                                      other.property))
                            continue;
                        given.push_back(premise.forChild(childScope));
                        if (!withTrace.trace.path.empty())
                            withTrace.trace.assumptions.push_back(other.property);
                    }

                    // THE DERIVED ENVIRONMENT. Nothing here was written by a
                    // person: a reset contract carried from the chip
                    // boundary, the constants the parent ties this instance
                    // to, the ranges the parent's own driving expression
                    // clamps it to. See prove/Environment.h.
                    auto found = options.environment.find(transport.instance);
                    Environment premises =
                        found == options.environment.end()
                            ? Environment{}
                            : forChild(found->second, transport.instance,
                                       childScope);

                    auto rerooted = obligation.forChild(childScope);
                    auto result =
                        prove(child, rerooted, withTrace, given, premises);

                    computed.verdict = result.verdict;
                    computed.detail = renderDetail(result, asked, given.size(),
                                                   premises.size());
                    computed.assumptionsInForce = result.assumptionsInForce;
                    computed.assumptionsDropped = result.assumptionsDropped;
                } catch (const std::exception& error) {
                    computed.verdict = Verdict::Error;
                    computed.detail =
                        std::string("the child did not elaborate: ") +
                        error.what();
                }
                return computed;
            };
            return evaluate::isolate(work, seconds, memoryKb);
        };

        // What one attempt's outcome is called, in the product's four words.
        // `note' is the provenance of a verdict that did not come from the
        // engine the run asked for -- the scout's, and nothing else uses it.
        auto classify = [&](const evaluate::IsolatedResult& isolated,
                            const ProveOptions& asked, double seconds,
                            const std::string& note) -> transport::ProofLine {
            transport::ProofLine line;
            if (isolated.timedOut) {
                std::ostringstream detail;
                detail << "timeout " << seconds << "s";
                line = {"unknown", detail.str()};
            } else if (memoryKb > 0 && isolated.verdict == Verdict::Error &&
                       allocationFailure(isolated.detail)) {
                // An allocation failed while a cap was in force. The honest
                // reading is the cap: the answer is a property of the budget,
                // so the budget is printed with it and the engine's own words
                // are kept behind it. Only when the failure SAYS allocation --
                // a generic death under a cap is not evidence about memory,
                // and used to be filed as one.
                std::ostringstream detail;
                detail << "memory cap " << options.memoryGb << "G";
                if (!isolated.detail.empty())
                    detail << " -- " << isolated.detail;
                line = {"unknown", detail.str()};
            } else if (isolated.verdict == Verdict::Error) {
                // The attempt failed and nothing here knows why. Print what
                // the engine or the isolate said, labelled as the error it is,
                // rather than a cause this code guessed at.
                line = {"unknown",
                        "error: " + (isolated.detail.empty()
                                         ? std::string("the attempt produced "
                                                       "no answer")
                                         : isolated.detail)};
            } else if (isolated.verdict == Verdict::Proved &&
                       unbounded(asked.engine)) {
                line = {"proved", isolated.detail};
            } else if (isolated.verdict == Verdict::ProvedWithBound ||
                       (isolated.verdict == Verdict::Proved &&
                        !unbounded(asked.engine))) {
                // FOUR values, not three (Leiqi, 2026-08-03). A bounded run
                // that reached its bound with no counterexample established
                // something -- that no execution of N cycles breaks the
                // property -- and filing it under `unknown' throws that away.
                // It is not a proof either, and the status says so in the word
                // itself, so no reader and no table can promote it by mistake.
                line = {"bounded-clean", isolated.detail};
            } else if (isolated.verdict == Verdict::Refuted) {
                auto detail = isolated.detail;
                if (!note.empty()) detail += "; " + note;
                // The two pointers stay last, in the order a reader follows
                // them: the record, then the counterexample the record's
                // verdict came from. Nothing is appended behind them.
                if (!options.verdictsPath.empty())
                    detail += "; recorded in " + options.verdictsPath;
                // ONLY IF THE FILE IS THERE. The child writes it and the
                // child can die in ways that leave nothing behind, so the
                // pointer is a statement about the filesystem and is checked
                // against the filesystem -- a `trace:' pointing at nothing is
                // worse than no pointer.
                std::string trace;
                if (!traceFile.empty() && std::filesystem::exists(traceFile)) {
                    trace = traceFile;
                    detail += "; trace: " + traceFile;
                }
                line = {"refuted", detail, std::string(), std::string(), trace};
            } else {
                line = {"unknown", isolated.detail.empty()
                                       ? "the attempt produced no answer"
                                       : isolated.detail};
            }
            if (!note.empty() && line.status != "refuted")
                line.detail += "; " + note;
            line.assumptionsInForce = isolated.assumptionsInForce;
            line.assumptionsDropped = isolated.assumptionsDropped;
            return line;
        };

        ProveOptions induction = options.prove;
        induction.trace = traceRequest;

        auto isolated = attempt(induction, options.timeoutSeconds);
        auto line = classify(isolated, induction, options.timeoutSeconds,
                             std::string());
        double seconds = isolated.seconds;
        long peakRssKb = isolated.peakRssKb;

        // THE BMC SCOUT. An unknown has established nothing; a bounded run of
        // the same obligation is minutes at most and often establishes
        // something. Only after an unknown -- a refutation and a proof are
        // both final, and asking again would only cost time.
        if (line.status == "unknown" && options.scoutBound != 0) {
            // The trace request rides along: a counterexample the scout finds
            // is a counterexample, and it is written to the same file the
            // first attempt would have written.
            ProveOptions scoutOptions = induction;
            // The empty name IS bounded model checking; the scout is never
            // whatever unbounded engine the run asked for and failed with.
            scoutOptions.engine.clear();
            scoutOptions.bound = options.scoutBound;

            progress << "unknown -> BMC scout k=" << options.scoutBound << "  ";
            progress.flush();

            auto scouted = attempt(scoutOptions, options.scoutTimeoutSeconds);
            auto scoutLine =
                classify(scouted, scoutOptions, options.scoutTimeoutSeconds,
                         "by the BMC scout, after the first attempt returned "
                         "unknown");
            seconds += scouted.seconds;
            peakRssKb = std::max(peakRssKb, scouted.peakRssKb);

            if (scoutLine.status == "refuted" ||
                scoutLine.status == "bounded-clean") {
                line = scoutLine;
            } else {
                // The scout failed too. The first attempt keeps the line --
                // it is the one the run asked for -- and the scout's fate is
                // appended in as many words as it takes to say which valve,
                // so that a reader can tell "not attempted" from "attempted
                // twice and beaten twice".
                line.detail +=
                    "; BMC scout also failed: " + briefFate(scouted, memoryKb > 0);
            }
        }

        // The narrow exception says so on the line. A reader has to be able
        // to tell an attempt on the whole design from an attempt on a module
        // -- the two cost different things and mean different things -- and
        // the record pointer of a refutation stays last, so this goes first.
        if (soleWholeDesign)
            line.detail =
                line.detail.empty()
                    ? std::string("whole-design instance, and this property's "
                                  "only landing, so it was attempted")
                    : "whole-design instance, and this property's only "
                      "landing, so it was attempted; " + line.detail;

        line.seconds = seconds;
        line.peakRssKb = peakRssKb;

        progress << line.status;
        if (!line.detail.empty()) progress << " (" << line.detail << ")";
        progress << "  " << seconds << "s\n";

        verdicts[key] = line;
    }

    // THE RUN SUMMARY LINE for the refusals, printed only when there were
    // any: a corpus with no liveness prints what it always printed, byte for
    // byte, and a corpus with one gets a line a table can cite.
    if (livenessRefusals != 0)
        progress << "liveness fail-closed: " << livenessRefusals
                 << " landing(s) refused `unsupported' -- no finite-trace "
                    "violation; safety fragment only. Never attempted, never "
                    "escalated\n";

    // THE ASSUMPTIONS, IN THEIR OWN BUCKET. Same rule, same shape: printed
    // only when there were any, so a corpus with none prints what it always
    // printed. A reader of the tail of the log is told how many rows of the
    // record are not obligations at all, which is the number that must NOT be
    // read as "undecided".
    if (assumeOnly != 0)
        progress << "assume-only: " << assumeOnly
                 << " landing(s) recorded `assume-only' (not obligations) -- "
                    "the property is assumed at that instance and discharged "
                    "where it is asserted. Never attempted, never escalated, "
                    "never part of the unknown count\n";

    return verdicts;
}

// --- the verdict record -----------------------------------------------------
//
// Preserve the historical writer layout. Read through the shared linear JSON
// parser, then validate the complete record before returning any verdict.

namespace {

std::string escape(const std::string& text) {
    return veval::util::jsonEscape(text);
}

void writeStringArray(std::ostream& out, const std::vector<std::string>& values) {
    out << '[';
    for (std::size_t i = 0; i < values.size(); i++) {
        if (i != 0) out << ", ";
        out << '"' << escape(values[i]) << '"';
    }
    out << ']';
}

std::string verdictString(const json_objectt& row, const std::string& name,
                          bool required = false) {
    const auto& value = row[name];
    if (value.is_null() && !required) return {};
    if (!value.is_string())
        throw std::runtime_error("invalid verdict string field: " + name);
    return value.value;
}

std::vector<std::string> verdictStrings(const json_objectt& row,
                                        const std::string& name) {
    const auto& value = row[name];
    if (value.is_null()) return {};
    if (!value.is_array())
        throw std::runtime_error("invalid verdict string-array field: " + name);
    std::vector<std::string> result;
    for (const auto& element : to_json_array(value)) {
        if (!element.is_string())
            throw std::runtime_error("invalid verdict string-array element: " + name);
        result.push_back(element.value);
    }
    return result;
}

std::optional<double> verdictSeconds(const json_objectt& row) {
    const auto& value = row["seconds"];
    if (value.is_null()) return {};
    if (!value.is_number()) throw std::runtime_error("invalid verdict seconds type");
    std::size_t consumed = 0;
    const auto number = std::stod(value.value, &consumed);
    if (consumed != value.value.size() || !std::isfinite(number) || number < 0)
        throw std::runtime_error("invalid verdict seconds value");
    return number;
}

std::optional<long> verdictRss(const json_objectt& row) {
    const auto& value = row["peak_rss_kb"];
    if (value.is_null()) return {};
    if (!value.is_number()) throw std::runtime_error("invalid verdict RSS type");
    std::size_t consumed = 0;
    const auto number = std::stold(value.value, &consumed);
    if (consumed != value.value.size() || !std::isfinite(number) || number < 0 ||
        std::trunc(number) != number ||
        number > static_cast<long double>(std::numeric_limits<long>::max()))
        throw std::runtime_error("invalid verdict RSS value");
    return static_cast<long>(number);
}

}  // namespace

void writeVerdicts(const VerdictMap& verdicts, std::ostream& out) {
    out << "{\n  \"verdicts\": [\n";
    bool first = true;
    for (const auto& [key, line] : verdicts) {
        auto tab = key.find('\t');
        auto instance = key.substr(0, tab);
        auto property = tab == std::string::npos ? std::string()
                                                 : key.substr(tab + 1);
        out << (first ? "" : ",\n") << "    {\"instance\": \""
            << escape(instance) << "\", \"property\": \"" << escape(property)
            << "\", \"status\": \"" << escape(line.status)
            << "\", \"detail\": \"" << escape(line.detail)
            // What the engine was asked. A verdict replayed onto a property
            // whose text has since changed would be an answer to a question
            // nobody asked; with this in the record, the product can tell.
            << "\", \"content\": \"" << escape(line.content)
            // ... and what it was allowed to stand on while answering.
            << "\", \"environment\": \"" << escape(line.environment)
            // WHERE THE COUNTEREXAMPLE IS. A path, and nothing about it is
            // fingerprinted: the trace is DERIVED EVIDENCE, regenerated by
            // whichever run decides the property, and not part of what the
            // verdict says. Fingerprinting it would retire a verdict because
            // a file it points at was rewritten byte-identically, which is a
            // fact about the filesystem and not about the question or the
            // environment.
            << "\", \"trace\": \"" << escape(line.trace)
            // WHAT IT STOOD ON. Additive, always written -- a table that
            // reads this record must be able to ask every row the question
            // and get an answer, and the empty string is the answer for a
            // row that has no verdict to qualify. Not fingerprinted and not
            // compared: it retires nothing (see ProofLine::premiseTier).
            << "\", \"premise_tier\": \"" << escape(line.premiseTier) << "\"";
        // THE TWO ESCALATION FIELDS, WRITTEN ONLY WHEN THEY SAY SOMETHING.
        //
        // Additive in the strict sense: a run that escalated nothing writes
        // the record it has always written, byte for byte, so the stability
        // sweep against an older binary compares files rather than schemas.
        // A reader that does not know the fields is unaffected; a reader that
        // does treats an absent field exactly as it treats an absent
        // `content' -- as "this record predates the question", which for the
        // engine is the same answer as "the in-process engine".
        if (!line.engine.empty())
            out << ", \"engine\": \"" << escape(line.engine) << "\"";
        if (!line.escalatedFrom.empty())
            out << ", \"escalated_from\": \"" << escape(line.escalatedFrom)
                << "\"";
        if (!line.route.empty())
            out << ", \"route\": \"" << escape(line.route) << "\"";
        if (!line.symEvalRecord.empty())
            out << ", \"symeval\": true, \"symeval_record\": \""
                << escape(line.symEvalRecord) << "\"";
        if (!line.evidenceOrigin.empty())
            out << ", \"evidence_origin\": \""
                << escape(line.evidenceOrigin) << "\"";
        if (!line.symEvalAntecedent.empty())
            out << ", \"symeval_antecedent\": \""
                << escape(line.symEvalAntecedent) << "\"";
        // Appended after every pre-existing key. Historical missing values
        // and null both mean this landing had no in-process attempt.
        out << ", \"seconds\": ";
        if (line.seconds)
            out << *line.seconds;
        else
            out << "null";
        out << ", \"peak_rss_kb\": ";
        if (line.peakRssKb)
            out << *line.peakRssKb;
        else
            out << "null";
        out << ", \"assumptions_in_force\": ";
        writeStringArray(out, line.assumptionsInForce);
        out << ", \"assumptions_dropped\": ";
        writeStringArray(out, line.assumptionsDropped);
        out << "}";
        first = false;
    }
    out << "\n  ]\n}\n";
}

VerdictMap readVerdicts(std::istream& in, const std::string& sourcePath) {
    try {
        const std::string text((std::istreambuf_iterator<char>(in)),
                               std::istreambuf_iterator<char>());
        if (in.bad()) throw std::runtime_error("could not read verdict JSON");
        const auto document = qualify::parse(text);
        if (!document.is_object() || !to_json_object(document)["verdicts"].is_array())
            throw std::runtime_error("invalid verdict JSON document");

        // No partially validated map escapes if any row is malformed.
        VerdictMap verdicts;
        for (const auto& entry : to_json_array(to_json_object(document)["verdicts"])) {
            if (!entry.is_object()) throw std::runtime_error("invalid verdict JSON row");
            const auto& row = to_json_object(entry);
            const auto instance = verdictString(row, "instance", true);
            const auto property = verdictString(row, "property", true);
            if (instance.find('\t') != std::string::npos)
                throw std::runtime_error("ambiguous tab in verdict instance key");
            transport::ProofLine line;
            line.status = verdictString(row, "status", true);
            line.detail = verdictString(row, "detail");
            line.content = verdictString(row, "content");
            line.environment = verdictString(row, "environment");
            line.trace = verdictString(row, "trace");
            line.premiseTier = verdictString(row, "premise_tier");
            line.engine = verdictString(row, "engine");
            line.escalatedFrom = verdictString(row, "escalated_from");
            line.route = verdictString(row, "route");
            line.symEvalRecord = verdictString(row, "symeval_record");
            line.evidenceOrigin = verdictString(row, "evidence_origin");
            line.symEvalAntecedent = verdictString(row, "symeval_antecedent");
            if (!row["symeval"].is_null() && !row["symeval"].is_boolean())
                throw std::runtime_error("invalid verdict symeval marker");
            line.seconds = verdictSeconds(row);
            line.peakRssKb = verdictRss(row);
            line.assumptionsInForce = verdictStrings(row, "assumptions_in_force");
            line.assumptionsDropped = verdictStrings(row, "assumptions_dropped");
            const auto key = transport::proofKey(instance, property);
            if (!verdicts.emplace(key, std::move(line)).second)
                throw std::runtime_error("duplicate verdict landing");
        }
        return verdicts;
    } catch (const std::exception& error) {
        if (sourcePath.empty()) throw;
        throw std::runtime_error("cannot read verdict ledger " + sourcePath + ": " + error.what());
    }
}

}  // namespace prove
}  // namespace veval
