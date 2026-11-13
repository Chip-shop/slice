#include "GroupResultLine.h"
#include "../util/JsonEscape.h"
#include "../util/ProcessGroup.h"
#include "PremiseValidation.h"

#include "../evaluate/Isolate.h"
#include "../frontend/InstanceHarness.h"
#include "../transport/ModuleSpec.h"

#include <util/format_expr.h>
#include <util/replace_expr.h>
#include <util/std_expr.h>

#include <temporal-logic/ltl.h>
#include <temporal-logic/ltl_to_buechi.h>
#include <trans-word-level/next_symbol.h>

#include <algorithm>
#include <cerrno>
#include <chrono>
#include <csignal>
#include <cstdlib>
#include <cstring>
#include <filesystem>
#include <fstream>
#include <functional>
#include <limits>
#include <optional>
#include <ostream>
#include <set>
#include <sstream>
#include <system_error>

#include <sys/resource.h>
#include <sys/wait.h>
#include <unistd.h>

namespace veval {
namespace prove {

namespace {

std::string display(const irep_idt& id) {
    return frontend::displayName(id2string(id));
}

std::string asString(const exprt& expr) {
    std::ostringstream out;
    out << format(expr);
    return out.str();
}

// The same signature test ProductProof applies: only a failure that SAYS
// allocation is read as the memory cap firing. Kept a private copy on
// purpose -- the two passes classify independently, and a shared helper would
// couple this record to the campaign classifier's wording.
bool allocationFailure(const std::string& detail) {
    static const char* signatures[] = {"bad_alloc", "Cannot allocate memory",
                                       "cannot allocate memory",
                                       "out of memory", "Out of memory",
                                       "died on signal 9"};
    for (const char* signature : signatures)
        if (detail.find(signature) != std::string::npos) return true;
    return false;
}

// The generated harness file, removed however the attempt ends -- same
// ownership rule as ProductProof's HarnessFile, for the same leak.
struct HarnessFile {
    std::string path;
    ~HarnessFile() {
        if (path.empty()) return;
        std::error_code ignored;
        std::filesystem::remove(path, ignored);
    }
};

std::string sanitized(const std::string& name) {
    std::string out;
    out.reserve(name.size());
    for (char ch : name) {
        const bool plain = (ch >= 'a' && ch <= 'z') ||
                           (ch >= 'A' && ch <= 'Z') ||
                           (ch >= '0' && ch <= '9') || ch == '.' ||
                           ch == '_' || ch == '-';
        out += plain ? ch : '_';
    }
    return out;
}

std::string tracePath(const std::string& directory, const std::string& stem) {
    const auto name = sanitized(stem);
    constexpr std::size_t room = 180;
    const auto cut =
        name.size() <= room
            ? name
            : name.substr(0, room) + "-" + transport::fingerprintOf(name);
    return (std::filesystem::path(directory) / (cut + ".txt")).string();
}

// Re-root a monitor from one instance prefix onto another scope: atoms shown
// as `<from>.member' become `<toScope>.member'. transport::rerootToChild is
// this exact rename with `from' fixed to the landing's own instance; the
// obligation needs it with `from' set to the JUSTIFYING context, which is an
// ancestor of the landing, so the prefix is a parameter here.
automaton::Monitor rerootPrefix(const automaton::Monitor& monitor,
                                const std::string& from,
                                const std::string& toScope) {
    const auto prefix = from + '.';
    std::map<irep_idt, exprt> substitution;
    for (const auto& symbol : monitor.atomSymbols()) {
        auto shown = display(symbol.get_identifier());
        if (shown.compare(0, prefix.size(), prefix) != 0) continue;
        auto renamed = toScope + '.' + shown.substr(prefix.size());
        substitution.emplace(symbol.get_identifier(),
                             symbol_exprt{renamed, symbol.type()});
    }
    return automaton::substituteAtoms(monitor, substitution);
}

// Every symbol of `expr' shown under `from', renamed onto `toScope'; nullopt
// when any symbol falls outside, which is the fail-closed answer -- an
// obligation about a signal the context does not have is not an obligation of
// that context. The same walk prove::forChild performs on a premise, with the
// prefix a parameter for the same reason as rerootPrefix's.
std::optional<exprt> rerootExpr(const exprt& expr, const std::string& from,
                                const std::string& toScope) {
    const auto prefix = from + '.';
    replace_mapt map;
    bool outside = false;

    std::function<void(const exprt&)> gather = [&](const exprt& e) {
        if (e.id() == ID_symbol || e.id() == ID_next_symbol) {
            const auto id = e.get(ID_identifier);
            const auto shown = display(id);
            if (shown.compare(0, prefix.size(), prefix) != 0) {
                outside = true;
                return;
            }
            const auto renamed = toScope + '.' + shown.substr(prefix.size());
            if (e.id() == ID_symbol)
                map.insert({symbol_exprt{id, e.type()},
                            symbol_exprt{renamed, e.type()}});
            else
                map.insert({next_symbol_exprt{id, e.type()},
                            next_symbol_exprt{renamed, e.type()}});
            return;
        }
        for (const auto& op : e.operands()) gather(op);
    };
    gather(expr);
    if (outside) return std::nullopt;

    exprt renamed = expr;
    replace_expr(map, renamed);
    return renamed;
}

// Are all of the monitor's atoms under `instance'? The assert side of the
// same question rerootExpr answers: a copy naming anything outside the
// justifying context cannot be asserted there.
bool atomsUnder(const automaton::Monitor& monitor,
                const std::string& instance) {
    const auto prefix = instance + '.';
    for (const auto& symbol : monitor.atomSymbols()) {
        auto shown = display(symbol.get_identifier());
        if (shown.compare(0, prefix.size(), prefix) != 0) return false;
    }
    return true;
}

// `always <body>' as a monitor, built the way automaton::monitors builds one:
// the automaton of the NEGATION, so its error line firing is the fact
// failing. The body here is always a plain state predicate (a tie-off, a
// clamp bound, an implication between two reset predicates), so the result is
// safety by construction; the caller still checks.
std::optional<automaton::Monitor> alwaysMonitor(const exprt& body,
                                                const std::string& name,
                                                message_handlert& handler,
                                                std::string& error) {
    try {
        // LTL `G' rather than `sva_always': the SVA node carries the property
        // type, which `not_exprt' refuses, while the LTL form is the boolean
        // ltl_to_buechi negates -- and the two spell the same thing for a
        // state predicate, which is all a derived fact or a reset predicate
        // ever is.
        G_exprt always{body};
        auto buechi = ltl_to_buechi(not_exprt{always}, handler);
        automaton::Monitor monitor;
        monitor.property = name;
        monitor.sourceProperty = always;
        monitor.sourceExpr = asString(monitor.sourceProperty);
        monitor.stateSymbol = buechi.state_symbol;
        monitor.init = buechi.init;
        monitor.trans = buechi.trans;
        monitor.errorSignal = buechi.error_signal;
        monitor.livenessSignal = buechi.liveness_signal;
        return monitor;
    } catch (const ltl_to_buechi_unsupportedt& refused) {
        error = refused.expr.id_string() + " does not convert to a monitor";
    } catch (const std::exception& what) {
        error = what.what();
    } catch (...) {
        error = "the monitor could not be built";
    }
    return std::nullopt;
}

// The premises of one instance, in the run's own (top) naming -- the shape
// the shared-context attempts feed. forChild is the same list re-rooted onto
// a standalone elaboration; here the model IS the run's elaboration, so the
// constraints are fed as derived.
Environment inRunNaming(const InstanceEnvironment* instanceEnvironment) {
    Environment environment;
    if (instanceEnvironment == nullptr) return environment;
    for (const auto& premise : instanceEnvironment->premises) {
        (premise.when == Premise::When::Initial ? environment.initial
                                                : environment.always)
            .push_back(premise.constraint);
        environment.shown.push_back(
            (premise.when == Premise::When::Initial ? "initial: "
                                                    : "always:  ") +
            premise.shown);
    }
    return environment;
}

// One obligation, fully assembled in the parent; the fork decides it.
struct Job {
    PremiseObligation record;
    // Decided in the run's own elaboration (context is the top or the
    // whole-design instance) rather than in a standalone harness.
    bool sharedModel = false;
    // The obligation's monitor, in the run's (top) naming. The fork re-roots
    // it onto the standalone context where one is built.
    automaton::Monitor obligation;
    // Landings at the context that its attempts stand on -- exactly the set
    // proveProducts feeds an attempt there.
    std::vector<const transport::Transport*> givenRows;
    // The ancestor's own copy of the property, granted for this obligation
    // when it is not already among givenRows (an assert landing at the
    // context, or the authored entry at the top).
    const transport::Transport* extraRow = nullptr;
    const automaton::Monitor* extraAuthored = nullptr;
    // The context's premises. For a shared context, in run naming; for a
    // standalone one, the InstanceEnvironment forChild re-roots in the fork.
    const InstanceEnvironment* contextEnvironment = nullptr;
    Environment topEnvironment;  // only for the top-boundary context
    // Standalone context: module and parameters, from the connection map.
    std::vector<std::pair<std::string, std::string>> parameters;
    // Where this obligation's refutation trace would go; computed (and any
    // stale file cleared) before the groups run, because a group process
    // cannot be asked afterwards.
    std::string traceFile;
};

// MemAvailable, in gigabytes; 0 when the platform does not say, which makes
// the shared-context cap fall back to the deep-context budget.
#ifndef __APPLE__
double availableMemoryGb() {
    std::ifstream meminfo("/proc/meminfo");
    std::string key;
    long kb = 0;
    while (meminfo >> key >> kb) {
        if (key == "MemAvailable:") return kb / (1024.0 * 1024.0);
        meminfo.ignore(std::numeric_limits<std::streamsize>::max(), '\n');
    }
    return 0;
}
#endif

// One result line per obligation crosses the group-process pipe as text;
// tabs and newlines are the separators, so they are the escapes.
std::string escapeLine(const std::string& text) {
    return escapeGroupReceipt(text);
}

std::string unescapeLine(const std::string& text) {
    return unescapeGroupReceipt(text);
}

std::string escape(const std::string& text) {
    return veval::util::jsonEscape(text);
}

}  // namespace

PremiseValidationReport validatePremises(
    frontend::ElaboratedDesign& design,
    const std::vector<transport::Transport>& transports,
    const automaton::MonitorSet& set,
    const std::vector<transport::InstanceEdge>& edges,
    const std::map<std::string, InstanceEnvironment>& environment,
    const PremiseValidationOptions& options, std::ostream& progress) {
    PremiseValidationReport report;

    const auto top = display(design.topInstance());

    // --- the indexes, built once (Agent.md rule 9) --------------------------

    // property -> instance -> its landing there (non-blocked; first wins,
    // matching the verdict map's one-row-per-proofKey rule).
    std::map<std::string, std::map<std::string, const transport::Transport*>>
        landings;
    // instance -> the landings there that are usable as assumptions: the
    // premise set proveProducts feeds an attempt at that instance.
    std::map<std::string, std::vector<const transport::Transport*>> usableAt;
    // The instances that received anything: the population the product writes
    // files for, which is where a derived premise is actually planted.
    std::set<std::string> landed;
    for (const auto& row : transports) {
        if (row.result == transport::TransportResult::Blocked || !row.placed) continue;
        landed.insert(row.instance);
        landings[row.property].emplace(row.instance, &row);
        if (transport::usableAsAssumption(row) &&
            options.environmentProfile.usesAssumption(row.instance, row.property))
            usableAt[row.instance].push_back(&row);
    }

    // instance -> (module, parameters), for standalone contexts. From the
    // connection map, so a context that has no landing of its own -- a parent
    // whose only role is to drive a child's input -- can still be built.
    std::map<std::string,
             std::pair<std::string,
                       std::vector<std::pair<std::string, std::string>>>>
        moduleOf;
    for (const auto& edge : edges)
        moduleOf.emplace(edge.instance,
                         std::make_pair(edge.module, edge.parameters));

    // The authored entries, by name: the top boundary's own copies.
    std::map<std::string, const automaton::Monitor*> authored;
    for (const auto& monitor : set.monitors)
        authored.emplace(monitor.property, &monitor);

    // The top boundary's premise set: the reset contract at the initial
    // instant, read with the same eyes prove::environment reads a landed
    // copy. The authored assumptions join as monitors, not here.
    Environment topEnvironment;
    for (const auto& monitor : set.monitors) {
        if (!monitor.isResetContract) continue;
        auto predicate =
            resetContractStatePredicate(monitor.sourceProperty);
        if (!predicate.has_value()) continue;
        topEnvironment.initial.push_back(*predicate);
        topEnvironment.shown.push_back(
            "initial: reset asserted at the initial instant, from `" +
            monitor.property + "'");
    }
    std::vector<const automaton::Monitor*> topGiven;
    for (const auto& monitor : set.monitors)
        if (monitor.isAssumption && !monitor.isResetContract)
            topGiven.push_back(&monitor);

    // --- the trust ledger ---------------------------------------------------
    //
    // The authored entries at the top get no obligation, and the record says
    // so per entry rather than leaving the absence to be inferred.
    for (const auto& monitor : set.monitors) {
        if (monitor.isResetContract) {
            report.trust.push_back(
                {"reset-contract-top", monitor.property,
                 "environment fact stated at the top boundary; disclosed "
                 "trust -- the environment is not ours to prove. Its "
                 "transported copies carry `reset-contract-copy' obligations "
                 "below; in sby products the same contract is restated by "
                 "the exporter's started-gadget, which the sby regression "
                 "corpus pins"});
        } else if (monitor.isAssumption) {
            report.trust.push_back(
                {"host-promise", monitor.property,
                 "authored assumption at the top boundary; disclosed trust "
                 "-- the environment is not ours to prove. Every transported "
                 "copy of it carries an `assume-copy' obligation below"});
        }
    }

    // --- enumerate the obligations ------------------------------------------

    std::vector<Job> jobs;

    // The nearest proper ancestor of `instance' that has a landing of
    // `property'; empty means the top boundary is the ancestor.
    auto ancestorOf = [&](const std::string& property,
                          const std::string& instance) -> std::string {
        auto at = instance;
        for (;;) {
            auto dot = at.rfind('.');
            if (dot == std::string::npos) return {};
            at = at.substr(0, dot);
            if (at == top) return {};
            auto found = landings.find(property);
            if (found != landings.end() && found->second.count(at) != 0)
                return at;
        }
    };

    // Assemble the context half of a job: model choice, premise set, and the
    // ancestor's own copy. Returns false after recording `unconstructible'.
    auto withContext = [&](Job& job, const std::string& context,
                           const transport::Transport* ancestorRow,
                           bool needAncestorCopy,
                           const transport::Transport* symevalSource = nullptr)
                           -> bool {
        const bool isTop = context.empty() || context == top;
        job.record.context = isTop ? top : context;
        job.sharedModel =
            isTop || (!options.wholeDesignInstance.empty() &&
                      context == options.wholeDesignInstance);
        job.record.contextModel =
            job.sharedModel ? "run-elaboration" : "standalone-harness";

        if (isTop) {
            job.record.contextModule = options.design.top;
            job.topEnvironment = topEnvironment;
            if (needAncestorCopy) {
                if (symevalSource != nullptr) {
                    // T was introduced at a sibling by a checked symeval
                    // edge, rather than authored at the top. Its assertion
                    // is the premise that licenses an ordinary copy below;
                    // the edge's own semantic obligation is recorded in
                    // symeval.json.
                    job.extraRow = symevalSource;
                    job.record.ancestorCopy =
                        "granted for this obligation (symeval source assertion)";
                } else {
                    auto found = authored.find(job.record.property);
                    if (found == authored.end()) {
                        job.record.verdict = "unconstructible";
                        job.record.detail =
                            "no authored entry of this name at the top boundary "
                            "to justify the copy against";
                        return false;
                    }
                    if (found->second->isAssumption) {
                        // Already among the monitors every top-context attempt
                        // is given.
                        job.record.ancestorCopy = "in the context's premise set";
                    } else {
                        job.extraAuthored = found->second;
                        job.record.ancestorCopy =
                            "granted for this obligation (asserted-at-context)";
                    }
                }
            }
            return true;
        }

        auto module = moduleOf.find(context);
        if (module == moduleOf.end()) {
            job.record.verdict = "unconstructible";
            job.record.detail =
                "the justifying context is not on the connection map, so no "
                "model of it can be built";
            return false;
        }
        job.record.contextModule = module->second.first;
        job.parameters = module->second.second;

        auto found = environment.find(context);
        job.contextEnvironment =
            found == environment.end() ? nullptr : &found->second;
        auto usable = usableAt.find(context);
        if (usable != usableAt.end()) job.givenRows = usable->second;

        if (needAncestorCopy) {
            // ancestorRow is the landing the ancestor search found; it may
            // already be in givenRows (an assume chain), in which case the
            // premise set carries it and nothing extra is granted.
            bool alreadyGiven = false;
            for (const auto* row : job.givenRows)
                if (row == ancestorRow) alreadyGiven = true;
            if (alreadyGiven) {
                job.record.ancestorCopy = "in the context's premise set";
            } else if (ancestorRow != nullptr && ancestorRow->roundTrips) {
                job.extraRow = ancestorRow;
                job.record.ancestorCopy =
                    "granted for this obligation (asserted-at-context)";
            } else {
                job.record.verdict = "unconstructible";
                job.record.detail =
                    "the ancestor's copy at the context did not round-trip, "
                    "so it cannot be granted as a premise";
                return false;
            }
        }
        return true;
    };

    // 1. assume->assume copies: every landing granted as a premise.
    {
        std::set<std::string> seen;
        for (const auto& row : transports) {
            if (!transport::usableAsAssumption(row)) continue;
            if (!options.environmentProfile.usesAssumption(row.instance, row.property)) continue;
            const auto key = transport::proofKey(row.instance, row.property);
            if (!seen.insert(key).second) continue;

            Job job;
            job.record.kind = "assume-copy";
            job.record.property = row.property;
            job.record.consumer = row.instance;
            job.record.belowSymEval = std::any_of(
                row.flowEdges.begin(), row.flowEdges.end(),
                [](const auto& edge) { return edge.kind == "symeval"; });
            // The copy's OWN sentence, re-rendered: `sourceExpr' is the
            // string as the boundary author wrote it, and this record must
            // show the claim about the CONSUMER's nets -- the thing being
            // validated -- not the sentence it was transported from.
            job.record.obligation = asString(row.monitor.sourceProperty);
            job.obligation = row.monitor;

            const auto context = ancestorOf(row.property, row.instance);
            const transport::Transport* ancestorRow =
                context.empty() ? nullptr
                                : landings[row.property][context];
            const transport::Transport* symevalSource = nullptr;
            if (job.record.belowSymEval && context.empty())
                for (const auto& candidate : transports)
                    if (candidate.property == row.property &&
                        candidate.instance != row.instance &&
                        candidate.result != transport::TransportResult::Blocked &&
                        candidate.placed &&
                        !transport::usableAsAssumption(candidate) &&
                        !candidate.flowEdges.empty()) {
                        symevalSource = &candidate;
                        break;
                    }
            if (!withContext(job, context, ancestorRow, true, symevalSource)) {
                jobs.push_back(std::move(job));
                continue;
            }

            // FAIL CLOSED, in the two ways an assume copy can fall outside
            // the fragment: a liveness-shaped copy has no finite-trace
            // violation for the engine to look for, and a copy naming
            // signals outside the context (a Partial landing that kept a
            // parent atom) cannot be asserted there.
            if (!row.monitor.isSafetyOnly()) {
                job.record.verdict = "unconstructible";
                job.record.detail = livenessRefusalDetail();
            } else if (!job.sharedModel &&
                       !atomsUnder(row.monitor, job.record.context)) {
                job.record.verdict = "unconstructible";
                job.record.detail =
                    "the copy names a signal outside the justifying context " +
                    job.record.context;
            }
            jobs.push_back(std::move(job));
        }
    }

    // 2. derived premises: tie-off and clamp facts, validated in the model
    // they were read from -- the consumer's parent, whose own driving
    // expressions they are.
    for (const auto& [instance, own] : environment) {
        if (landed.count(instance) == 0) continue;
        auto dot = instance.rfind('.');
        const auto parent =
            dot == std::string::npos ? std::string() : instance.substr(0, dot);

        for (const auto& premise : own.premises) {
            if (premise.source == Premise::Source::ResetContract) continue;

            Job job;
            job.record.kind = premise.source == Premise::Source::Clamp
                                  ? "derived-clamp"
                                  : "derived-tie-off";
            job.record.property = premise.shown;
            job.record.consumer = instance;

            std::string buildError;
            auto monitor = alwaysMonitor(
                premise.constraint,
                job.record.kind + " at " + instance,
                design.messageHandler(), buildError);
            if (!monitor.has_value()) {
                job.record.verdict = "unconstructible";
                job.record.detail = buildError;
                job.record.context = parent.empty() ? top : parent;
                jobs.push_back(std::move(job));
                continue;
            }
            job.obligation = std::move(*monitor);
            job.record.obligation = job.obligation.sourceExpr;

            if (!withContext(job, parent, nullptr, false)) {
                jobs.push_back(std::move(job));
                continue;
            }
            if (!job.sharedModel &&
                !atomsUnder(job.obligation, job.record.context)) {
                job.record.verdict = "unconstructible";
                job.record.detail =
                    "the derived fact names a signal outside the justifying "
                    "context " + job.record.context;
            }
            jobs.push_back(std::move(job));
        }
    }

    // 3. reset-contract copies: the transported initial premises. The fed
    // premise is the C predicate at the initial instant; the obligation is
    // the strictly stronger `always (ancestor predicate -> C predicate)' in
    // the ancestor's model, from which the initial premise follows given the
    // ancestor's own.
    {
        std::set<std::string> seen;
        for (const auto& row : transports) {
            if (!row.isResetContract) continue;
            if (row.result == transport::TransportResult::Blocked) continue;
            // The copies that FED a premise -- the same three gates
            // prove::environment applies; a copy that fed nothing planted
            // nothing and owes nothing (its drop is already said aloud
            // there).
            if (!row.roundTrips || !row.isAssumptionHere) continue;
            auto predicate =
                resetContractStatePredicate(row.monitor.sourceProperty);
            if (!predicate.has_value()) continue;
            const auto key = transport::proofKey(row.instance, row.property);
            if (!seen.insert(key).second) continue;

            Job job;
            job.record.kind = "reset-contract-copy";
            job.record.property = row.property;
            job.record.consumer = row.instance;

            const auto context = ancestorOf(row.property, row.instance);
            const transport::Transport* ancestorRow =
                context.empty() ? nullptr
                                : landings[row.property][context];

            // The ancestor's own predicate. At the top that is the authored
            // entry; below it, the ancestor's landed copy.
            std::optional<exprt> ancestorPredicate;
            if (context.empty()) {
                auto entry = authored.find(row.property);
                if (entry != authored.end())
                    ancestorPredicate = resetContractStatePredicate(
                        entry->second->sourceProperty);
            } else if (ancestorRow != nullptr) {
                ancestorPredicate = resetContractStatePredicate(
                    ancestorRow->monitor.sourceProperty);
            }
            if (!ancestorPredicate.has_value()) {
                job.record.verdict = "unconstructible";
                job.record.detail =
                    "the ancestor's copy has no state predicate to imply "
                    "this one from";
                job.record.context = context.empty() ? top : context;
                jobs.push_back(std::move(job));
                continue;
            }

            std::string buildError;
            auto monitor = alwaysMonitor(
                implies_exprt{*ancestorPredicate, *predicate},
                row.property + " carried to " + row.instance,
                design.messageHandler(), buildError);
            if (!monitor.has_value()) {
                job.record.verdict = "unconstructible";
                job.record.detail = buildError;
                job.record.context = context.empty() ? top : context;
                jobs.push_back(std::move(job));
                continue;
            }
            job.obligation = std::move(*monitor);
            job.record.obligation = job.obligation.sourceExpr;

            // The ancestor copy enters through the implication itself, not
            // as a granted monitor, so no ancestor copy is requested here.
            if (!withContext(job, context, nullptr, false)) {
                jobs.push_back(std::move(job));
                continue;
            }
            if (!job.sharedModel &&
                !atomsUnder(job.obligation, job.record.context)) {
                job.record.verdict = "unconstructible";
                job.record.detail =
                    "the contract names a signal outside the justifying "
                    "context " + job.record.context;
            }
            jobs.push_back(std::move(job));
        }
    }

    // Deterministic order, so two runs of the same input write the same file
    // and print the same progress.
    std::sort(jobs.begin(), jobs.end(), [](const Job& a, const Job& b) {
        if (a.record.kind != b.record.kind) return a.record.kind < b.record.kind;
        if (a.record.property != b.record.property)
            return a.record.property < b.record.property;
        return a.record.consumer < b.record.consumer;
    });

    // --- decide, one model per context (ruling, Leiqi, 2026-08-12) ----------
    //
    // The first cut forked and built a fresh model for EVERY obligation,
    // which priced a context's whole elaboration into each of its
    // obligations and asked the chip model to fit the deep-context budget --
    // on coral that was 13 obligations decided in the first hour, every
    // chip-context attempt dying at the 32 GiB cap. Restructured to batch by
    // justifying context:
    //
    //   standalone contexts   ONE forked group process per context. It
    //                         elaborates the context ONCE; each obligation is
    //                         then decided in its own grandchild fork, which
    //                         shares that elaboration copy-on-write under the
    //                         ordinary per-obligation budgets. Results stream
    //                         back one line per obligation as they land, so a
    //                         group death costs the undecided remainder an
    //                         honest `unknown', never the ledger.
    //   shared contexts       (the top boundary and the whole-design
    //                         instance) already share the run's own
    //                         elaboration copy-on-write; what killed them was
    //                         the cap, not the elaboration -- the chip model
    //                         does not BUILD inside the deep-context budget.
    //                         Their ruled cap is min(190 G, MemAvailable -
    //                         30 G), never below the deep budget; and when a
    //                         group's first attempt still exhausts that cap,
    //                         the REST of the group is recorded unknown at
    //                         the stated cap rather than burned through --
    //                         the model that could not build for one
    //                         obligation cannot build for its neighbours.

    const long memoryKb =
        options.memoryGb > 0
            ? static_cast<long>(options.memoryGb * 1024 * 1024)
            : 0;

    double sharedCapGb = options.sharedMemoryGb;
#ifdef __APPLE__
    if (sharedCapGb != 0 || options.memoryGb != 0)
        throw std::runtime_error("proof context memory limits are unavailable on macOS");
#else
    if (sharedCapGb <= 0) {
        sharedCapGb = std::min(190.0, availableMemoryGb() - 30.0);
        if (sharedCapGb < options.memoryGb) sharedCapGb = options.memoryGb;
    }
#endif
    const long sharedCapKb = util::groupMemoryKb(sharedCapGb);

    const bool unboundedEngine = options.prove.engine == "k-induction" ||
                                 options.prove.engine == "bdd" ||
                                 options.prove.engine == "ic3" ||
                                 options.prove.engine == "new-ic3";

    // Where every refutation's evidence would go, computed and cleared up
    // front: a stale file from an earlier run must not outlive the verdict
    // that would explain it, wherever in a group the new verdict lands.
    if (!options.traceDir.empty())
        for (auto& job : jobs) {
            if (job.record.verdict == "unconstructible") continue;
            job.traceFile = tracePath(
                options.traceDir, job.record.kind + "__" +
                                      job.record.property + "__" +
                                      job.record.consumer);
            std::error_code ignored;
            std::filesystem::remove(job.traceFile, ignored);
        }

    // The isolate's outcome in this ledger's words. `capGb' is the cap the
    // attempt ran under, which the detail must state -- a budget the row does
    // not name is a budget nobody can audit.
    auto classify = [&](PremiseObligation& record,
                        const evaluate::IsolatedResult& isolated,
                        double capGb, const std::string& traceFile) {
        if (isolated.timedOut) {
            std::ostringstream detail;
            detail << "timeout " << options.timeoutSeconds << "s";
            record.verdict = "unknown";
            record.detail = detail.str();
        } else if (capGb > 0 && isolated.verdict == Verdict::Error &&
                   allocationFailure(isolated.detail)) {
            std::ostringstream detail;
            detail << "memory cap " << capGb << "G";
            if (!isolated.detail.empty()) detail << " -- " << isolated.detail;
            record.verdict = "unknown";
            record.detail = detail.str();
        } else if (isolated.verdict == Verdict::Refuted) {
            record.verdict = "refuted";
            record.detail = isolated.detail;
            if (!traceFile.empty() && std::filesystem::exists(traceFile))
                record.trace = traceFile;
        } else if (isolated.verdict == Verdict::Proved && unboundedEngine) {
            record.verdict = "proved";
            record.detail = isolated.detail;
        } else {
            // Everything else established no proof: an error, an engine that
            // could not decide, or a bounded result -- twenty clean cycles
            // are twenty clean cycles, and this ledger records proofs.
            record.verdict = "unknown";
            record.detail = isolated.detail.empty()
                                ? "the attempt produced no answer"
                                : isolated.detail;
        }
    };

    std::size_t at = 0;
    auto announce = [&](const PremiseObligation& record) {
        at++;
        progress << "premise-validate [" << at << "/" << jobs.size() << "] "
                 << record.kind << " " << record.property << " @ "
                 << record.consumer << " in " << record.context << "  "
                 << record.verdict;
        if (!record.detail.empty()) progress << " (" << record.detail << ")";
        if (record.verdict != "unconstructible")
            progress << "  " << record.seconds << "s";
        progress << "\n";

        // LOUD, at the moment it exists and again in the summary: a refuted
        // obligation means a premise the tool planted does NOT follow in the
        // context that was supposed to justify it -- a transport defect or an
        // over-claim, never routine.
        if (record.verdict == "refuted") {
            progress
                << "PREMISE VALIDATION REFUTED -- a planted premise's "
                   "justification FAILED\n"
                << "  kind:       " << record.kind << "\n"
                << "  property:   " << record.property << "\n"
                << "  granted at: " << record.consumer << "\n"
                << "  context:    " << record.context << " : "
                << record.contextModule << "\n"
                << "  obligation: " << record.obligation << "\n"
                << "  detail:     " << record.detail << "\n";
            if (!record.trace.empty())
                progress << "  trace:      " << record.trace << "\n";
        }
        progress.flush();
    };

    // The obligations that never reach an engine, first.
    for (const auto& job : jobs)
        if (job.record.verdict == "unconstructible") announce(job.record);

    // The groups, in first-appearance order over the sorted jobs, so two
    // runs of the same input visit the same contexts in the same order.
    struct Group {
        bool shared = false;
        std::vector<std::size_t> members;
    };
    std::vector<Group> groups;
    std::map<std::string, std::size_t> groupOf;
    for (std::size_t i = 0; i < jobs.size(); ++i) {
        if (jobs[i].record.verdict == "unconstructible") continue;
        const auto key =
            jobs[i].record.contextModel + '\x1f' + jobs[i].record.context;
        auto found = groupOf.find(key);
        if (found == groupOf.end()) {
            groupOf.emplace(key, groups.size());
            groups.push_back(Group{jobs[i].sharedModel, {i}});
        } else {
            groups[found->second].members.push_back(i);
        }
    }

    progress << "premise-validation: " << jobs.size() << " obligation(s) in "
             << groups.size() << " context group(s); "
             << options.timeoutSeconds << "s/" << options.memoryGb
             << "G per obligation, shared-context cap " << sharedCapGb
             << "G\n";
    progress.flush();

    for (const auto& group : groups) {
        auto& first = jobs[group.members.front()];
        progress << "premise-validate group " << first.record.context << " : "
                 << first.record.contextModule << "  "
                 << group.members.size() << " obligation(s), "
                 << first.record.contextModel << "\n";
        progress.flush();

        if (group.shared) {
            bool exhausted = false;
            for (auto index : group.members) {
                auto& job = jobs[index];
                auto& record = job.record;
                if (exhausted) {
                    std::ostringstream detail;
                    detail << "memory cap " << sharedCapGb
                           << "G -- the context model exhausted the cap on "
                              "this group's first attempt; recorded for the "
                              "whole group";
                    record.verdict = "unknown";
                    record.detail = detail.str();
                    record.seconds = 0;
                    announce(record);
                    continue;
                }

                // The shared-context attempt: the run's own elaboration,
                // mutated only in the fork's copy-on-write image.
                auto work = [&]() -> evaluate::Work {
                    evaluate::Work computed;
                try {
                    ProveOptions asked = options.prove;
                    asked.trace.path = job.traceFile;
                    asked.trace.property =
                        record.kind + ": " + record.property;
                    asked.trace.instance = record.context;
                    asked.trace.module = record.contextModule;

                    std::vector<automaton::Monitor> given;
                    // At the top boundary the premise set is the authored
                    // assumptions themselves (plus the reset contract, fed
                    // through topEnvironment); at the whole-design instance
                    // it is the landings there, exactly as an attempt at
                    // that instance would be fed.
                    if (record.context == top)
                        for (const auto* monitor : topGiven) {
                            given.push_back(*monitor);
                            if (!asked.trace.path.empty())
                                asked.trace.assumptions.push_back(
                                    monitor->property);
                        }
                    for (const auto* row : job.givenRows) {
                        given.push_back(row->monitor);
                        if (!asked.trace.path.empty())
                            asked.trace.assumptions.push_back(row->property);
                    }
                    if (job.extraRow != nullptr) {
                        given.push_back(job.extraRow->monitor);
                        if (!asked.trace.path.empty())
                            asked.trace.assumptions.push_back(
                                job.extraRow->property + " (ancestor copy)");
                    }
                    if (job.extraAuthored != nullptr) {
                        given.push_back(*job.extraAuthored);
                        if (!asked.trace.path.empty())
                            asked.trace.assumptions.push_back(
                                job.extraAuthored->property +
                                " (authored at the top)");
                    }
                    Environment premises =
                        record.context == top
                            ? job.topEnvironment
                            : inRunNaming(job.contextEnvironment);
                    auto result = prove(design, job.obligation, asked, given,
                                        premises);

                    computed.verdict = result.verdict;
                    std::ostringstream detail;
                    detail << result.detail;
                    if (result.verdict == Verdict::Refuted &&
                        result.counterexampleAt >= 0)
                        detail << (result.detail.empty() ? "" : "; ")
                               << "counterexample at cycle "
                               << result.counterexampleAt;
                    computed.detail = detail.str();
                } catch (const std::exception& error) {
                    computed.verdict = Verdict::Error;
                    computed.detail = error.what();
                }
                    return computed;
                };

                auto isolated = evaluate::isolate(
                    work, options.timeoutSeconds, sharedCapKb);
                record.seconds = isolated.seconds;
                classify(record, isolated, sharedCapGb, job.traceFile);
                if (record.verdict == "unknown" &&
                    record.detail.compare(0, 10, "memory cap") == 0)
                    exhausted = true;
                announce(record);
            }
            continue;
        }

        // A standalone context. The harness is written once for the group,
        // by the parent so the parent can remove it (see HarnessFile).
        frontend::Harness built;
        HarnessFile harnessFile;
        try {
            built = frontend::harness(options.design,
                                      first.record.contextModule,
                                      first.parameters, options.workDir);
            harnessFile.path = built.file;
        } catch (const std::exception& error) {
            for (auto index : group.members) {
                auto& record = jobs[index].record;
                record.verdict = "unconstructible";
                record.detail =
                    std::string("the justifying context's harness could not "
                                "be written: ") + error.what();
                announce(record);
            }
            continue;
        }

        const auto resultsPath =
            (std::filesystem::path(options.workDir) /
             ("veval_premise_group_" + std::to_string(::getpid()) + "_" +
              transport::fingerprintOf(first.record.context) + ".results"))
                .string();
        {
            // A failed reset must not let a new failed writer expose an old
            // completed receipt as this invocation's proof evidence.
            std::error_code error;
            std::filesystem::remove(resultsPath, error);
            if (error) throw std::runtime_error("cannot reset context receipt: " + resultsPath + ": " + error.message());
        }

        progress.flush();
        auto pid = util::forkProofContext();
        const int forkError = errno;

        if (pid == 0) {
#ifndef __APPLE__
            if (::setpgid(0, 0) < 0) ::_exit(126);
#endif
            // The group process. RLIMIT_AS at the shared cap: one context's
            // elaboration must not take the machine down with it. Grand-
            // children lower the limit to the deep budget for themselves.
            std::ofstream results(resultsPath);
            if (!results) ::_exit(125);
            const auto capFailure = util::applyGroupMemoryLimit(sharedCapKb);
            if (!capFailure.empty()) {
                results << "GROUPFAIL\t" << escapeLine(capFailure) << "\n";
                results.flush();
                if (!results) ::_exit(125);
                ::_exit(126);
            }
            try {
                auto child =
                    frontend::ElaboratedDesign::elaborate(built.options);
                const auto scope = child.top() + '.' + built.instancePath;

                for (auto index : group.members) {
                    auto& job = jobs[index];
                    auto& record = job.record;

                    auto work = [&]() -> evaluate::Work {
                        evaluate::Work computed;
                        try {
                            ProveOptions asked = options.prove;
                            asked.trace.path = job.traceFile;
                            asked.trace.property =
                                record.kind + ": " + record.property;
                            asked.trace.instance = record.context;
                            asked.trace.module = record.contextModule;
                            asked.trace.childScope = scope;

                            std::vector<automaton::Monitor> given;
                            for (const auto* row : job.givenRows) {
                                given.push_back(
                                    transport::rerootToChild(*row, scope));
                                if (!asked.trace.path.empty())
                                    asked.trace.assumptions.push_back(
                                        row->property);
                            }
                            if (job.extraRow != nullptr) {
                                given.push_back(transport::rerootToChild(
                                    *job.extraRow, scope));
                                if (!asked.trace.path.empty())
                                    asked.trace.assumptions.push_back(
                                        job.extraRow->property +
                                        " (ancestor copy)");
                            }
                            Environment premises =
                                job.contextEnvironment == nullptr
                                    ? Environment{}
                                    : forChild(*job.contextEnvironment,
                                               record.context, scope);

                            auto obligation = rerootPrefix(
                                job.obligation, record.context, scope);
                            auto result = prove(child, obligation, asked,
                                                given, premises);

                            computed.verdict = result.verdict;
                            std::ostringstream detail;
                            detail << result.detail;
                            if (result.verdict == Verdict::Refuted &&
                                result.counterexampleAt >= 0)
                                detail << (result.detail.empty() ? "" : "; ")
                                       << "counterexample at cycle "
                                       << result.counterexampleAt;
                            computed.detail = detail.str();
                        } catch (const std::exception& error) {
                            computed.verdict = Verdict::Error;
                            computed.detail = error.what();
                        }
                        return computed;
                    };

                    auto isolated = evaluate::isolate(
                        work, options.timeoutSeconds, memoryKb);
                    record.seconds = isolated.seconds;
                    classify(record, isolated, options.memoryGb,
                             job.traceFile);
                    results << index << '\t' << record.verdict << '\t'
                            << escapeLine(record.detail) << '\t'
                            << record.seconds << "\n";
                    results.flush();
                    if (!results) ::_exit(125);
                }
            } catch (const std::exception& error) {
                // In practice only the elaboration throws here: the per-
                // obligation attempts are isolated in their own forks.
                results << "GROUPFAIL\t"
                        << escapeLine(
                               std::string("the context did not elaborate: ") +
                               error.what())
                        << "\n";
                results.flush();
                if (!results) ::_exit(125);
            }
            // _exit rather than exit: the parent's iostream buffers were
            // duplicated by fork (see Isolate.cpp for the same rule).
            results.close();
            if (results.fail()) ::_exit(125);
            ::_exit(0);
        }

        // Parent: wait, with a watchdog the group cannot outlive -- its
        // elaboration allowance plus every member's own budget.
        const double groupBudget =
            900.0 + options.timeoutSeconds * group.members.size() + 120.0;
        int status = 0;
        bool killedGroup = false;
        std::string cleanupFailure;
        if (pid > 0) {
            const auto waited = util::waitForProofContext(
                pid, std::chrono::steady_clock::now() +
                    std::chrono::duration_cast<std::chrono::steady_clock::duration>(
                        std::chrono::duration<double>(groupBudget)),
                std::chrono::milliseconds(20));
            status = waited.status;
            killedGroup = waited.timedOut;
            cleanupFailure = waited.error;
#ifdef __APPLE__
            if (!cleanupFailure.empty()) throw std::runtime_error(cleanupFailure);
#endif
        }

        GroupReceiptReader receipts({group.members.begin(), group.members.end()});
        {
            std::ifstream results(resultsPath);
            if (results.is_open()) receipts.read(results, true, [&](const GroupResultLine& parsed) {
                if (parsed.groupFailure || parsed.deadline || parsed.elaboration) return;
                auto& record = jobs[parsed.index].record;
                record.verdict = parsed.verdict;
                record.detail = unescapeLine(parsed.escapedDetail);
                record.seconds = parsed.seconds;
                if (record.verdict == "refuted" && !jobs[parsed.index].traceFile.empty() &&
                    std::filesystem::exists(jobs[parsed.index].traceFile)) record.trace = jobs[parsed.index].traceFile;
            });
            else if (pid > 0) receipts.receiptFailure = "cannot open context group receipt: " + resultsPath;
        }
        const auto& decided = receipts.completed;
        if (!receipts.receiptFailure.empty() && receipts.receiptFailure.find(resultsPath) == std::string::npos)
            receipts.receiptFailure += ": " + resultsPath;
        const auto groupFailure = receipts.sawGroupFailure ?
            (receipts.escapedGroupFailure.empty() ? "context group reported failure" : unescapeLine(receipts.escapedGroupFailure)) : std::string();
        {
            std::error_code ignored;
            std::filesystem::remove(resultsPath, ignored);
        }

        for (auto index : group.members) {
            auto& record = jobs[index].record;
            if (decided.count(index) == 0) {
                record.verdict = "unknown";
                record.seconds = 0;
                std::string fallback, budget;
                if (pid < 0) fallback = std::string("fork: ") + std::strerror(forkError);
                else if (killedGroup) {
                    std::ostringstream detail;
                    detail << "the context group's budget (" << groupBudget << "s) was exhausted before this obligation ran";
                    budget = detail.str();
                } else if (WIFSIGNALED(status)) fallback = "the context group's process died on signal " + std::to_string(WTERMSIG(status)) + " before this obligation ran";
                else if (WIFEXITED(status) && WEXITSTATUS(status) == 125) fallback = "context receipt writer failed: " + resultsPath;
                else fallback = "the context group's process ended before this obligation ran";
                record.detail = groupReceiptDiagnostic(groupFailure, budget, fallback,
                                                       receipts.receiptFailure, cleanupFailure);
            }
            announce(record);
        }
    }

    // The record, in the enumeration's own sorted order -- the execution
    // order above is grouped, the ledger's is not.
    for (auto& job : jobs) {
        const auto& verdict = job.record.verdict;
        if (verdict == "proved") report.proved++;
        else if (verdict == "refuted") report.refuted++;
        else if (verdict == "unconstructible") report.unconstructible++;
        else report.unknown++;
        if (job.record.belowSymEval) report.belowSymEval++;
        report.obligations.push_back(job.record);
    }

    return report;
}

void writeJson(const PremiseValidationReport& report, std::ostream& out) {
    out << "{\n  \"obligations\": [\n";
    bool first = true;
    for (const auto& record : report.obligations) {
        out << (first ? "" : ",\n") << "    {\"kind\": \""
            << escape(record.kind) << "\", \"property\": \""
            << escape(record.property) << "\", \"consumer\": \""
            << escape(record.consumer) << "\", \"context\": \""
            << escape(record.context) << "\", \"context_module\": \""
            << escape(record.contextModule) << "\", \"context_model\": \""
            << escape(record.contextModel) << "\", \"ancestor_copy\": \""
            << escape(record.ancestorCopy) << "\", \"obligation\": \""
            << escape(record.obligation) << "\", \"verdict\": \""
            << escape(record.verdict) << "\", \"detail\": \""
            << escape(record.detail) << "\", \"seconds\": " << record.seconds
            << ", \"trace\": \"" << escape(record.trace)
            << "\", \"below_symeval\": "
            << (record.belowSymEval ? "true" : "false") << "}";
        first = false;
    }
    out << "\n  ],\n  \"trust\": [\n";
    first = true;
    for (const auto& trust : report.trust) {
        out << (first ? "" : ",\n") << "    {\"kind\": \""
            << escape(trust.kind) << "\", \"property\": \""
            << escape(trust.property) << "\", \"note\": \""
            << escape(trust.note) << "\"}";
        first = false;
    }
    out << "\n  ],\n  \"summary\": {\"obligations\": "
        << report.obligations.size() << ", \"proved\": " << report.proved
        << ", \"refuted\": " << report.refuted
        << ", \"unknown\": " << report.unknown
        << ", \"unconstructible\": " << report.unconstructible
        << ", \"trust\": " << report.trust.size()
        << ", \"below_symeval\": " << report.belowSymEval << "}\n}\n";
}

void writeSummary(const PremiseValidationReport& report, std::ostream& out,
                  const std::string& jsonPath) {
    out << "premise validation: " << report.obligations.size()
        << " obligation(s) -- " << report.proved << " proved, "
        << report.refuted << " refuted, " << report.unknown << " unknown, "
        << report.unconstructible << " unconstructible; "
        << report.trust.size()
        << " authored top-boundary entr"
        << (report.trust.size() == 1 ? "y" : "ies")
        << " recorded as disclosed trust (no obligation: the environment is "
           "not ours to prove)\n";
    out << "premise validation: " << report.belowSymEval
        << " validated premise(s) below a symeval edge\n";
    if (!jsonPath.empty())
        out << "wrote premise validation record to " << jsonPath << "\n";
    // The refutations again, at the tail, where a reader of a long log looks:
    // a defect that appeared once, mid-scroll, is a defect nobody saw.
    for (const auto& record : report.obligations) {
        if (record.verdict != "refuted") continue;
        out << "PREMISE VALIDATION REFUTED: " << record.kind << " "
            << record.property << " granted at " << record.consumer
            << " does NOT follow in " << record.context
            << (record.trace.empty() ? "" : " -- trace: " + record.trace)
            << "\n";
    }
}

}  // namespace prove
}  // namespace veval
