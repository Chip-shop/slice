#include "../util/JsonEscape.h"
#include "../util/ProcessGroup.h"
#include "Redemption.h"
#include "GroupResultLine.h"

#include "Environment.h"

#include "../evaluate/Isolate.h"
#include "../frontend/InstanceHarness.h"
#include "../transport/ConnectionMap.h"
#include "../transport/ModuleSpec.h"

#include <algorithm>
#include <cerrno>
#include <chrono>
#include <csignal>
#include <cstdlib>
#include <cstring>
#include <filesystem>
#include <fstream>
#include <iomanip>
#include <limits>
#include <map>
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

// --- helpers shared in spirit with ProductProof.cpp -------------------------
// Duplicated rather than exported: the production pass's helpers live in its
// anonymous namespace on purpose (one writer, one reader), and this pass is
// an uncommitted measurement driver that must not reshape the frozen file.

bool unbounded(const std::string& engine) {
    return engine == "k-induction" || engine == "bdd" || engine == "ic3" ||
           engine == "new-ic3";
}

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
                out << "k=" << reached;
            }
            break;
        case Verdict::ProvedWithBound:
            out << "k=" << reached;
            break;
        case Verdict::Refuted:
            out << "counterexample";
            if (result.counterexampleAt >= 0)
                out << " at cycle " << result.counterexampleAt;
            out << ", from "
                << (asked.engine.empty() ? "bounded" : asked.engine);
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
    if (derived != 0) out << " and " << derived << " derived premise(s)";
    return out.str();
}

bool allocationFailure(const std::string& detail) {
    static const char* signatures[] = {"bad_alloc", "Cannot allocate memory",
                                       "cannot allocate memory",
                                       "out of memory", "Out of memory",
                                       "died on signal 9"};
    for (const char* signature : signatures)
        if (detail.find(signature) != std::string::npos) return true;
    return false;
}

std::string briefFate(const evaluate::IsolatedResult& isolated, bool capped) {
    if (isolated.timedOut) return "timeout";
    if (isolated.verdict == Verdict::Error)
        return capped && allocationFailure(isolated.detail) ? "memory cap"
                                                            : "error";
    return "no answer";
}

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

// Same scheme as ProductProof's, so a redeemed refutation's evidence reads
// like every other campaign's: <property>__<instance>.txt under cex/.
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

long selfPeakRssKb() {
#ifdef __APPLE__
    struct rusage usage{};
    return ::getrusage(RUSAGE_SELF, &usage) == 0 ? usage.ru_maxrss / 1024 : 0;
#else
    // Line by line: /proc/self/status holds non-numeric values ("Name:
    // veval") that would fail a straight `>> key >> kb' loop before it ever
    // reached VmHWM.
    std::ifstream status("/proc/self/status");
    std::string line;
    while (std::getline(status, line)) {
        if (line.rfind("VmHWM:", 0) == 0)
            return std::atol(line.c_str() + 6);
    }
    return 0;
#endif
}

std::string escapeLine(const std::string& text) {
    return escapeGroupReceipt(text);
}

std::string unescapeLine(const std::string& text) {
    return unescapeGroupReceipt(text);
}

std::string packNames(const std::vector<std::string>& names) {
    std::ostringstream out;
    for (std::size_t i = 0; i < names.size(); i++) {
        if (i != 0) out << '\n';
        out << names[i];
    }
    return out.str();
}

std::vector<std::string> unpackNames(const std::string& text) {
    std::vector<std::string> names;
    std::istringstream in(text);
    std::string name;
    while (std::getline(in, name)) names.push_back(name);
    return names;
}

std::string jsonEscape(const std::string& text) {
    return veval::util::jsonEscape(text);
}

double nowEpoch() {
    return std::chrono::duration<double>(
               std::chrono::system_clock::now().time_since_epoch())
        .count();
}

struct Target {
    std::string instance;
    std::string property;
    std::string deathClass;  // echoed into the ledger untouched
};

struct Job {
    const transport::Transport* row = nullptr;
    std::string key;
    std::string deathClass;
    std::string traceFile;
    // Filled by the parent from the group's result lines.
    std::string status;
    std::string detail;
    double seconds = 0;
    long peakRssKb = 0;
    std::vector<std::string> assumptionsInForce;
    std::vector<std::string> assumptionsDropped;
    bool decided = false;
};

struct Group {
    std::string instance;
    std::vector<std::size_t> members;  // indices into jobs, in target order
};

}  // namespace

VerdictMap redeemProducts(const std::vector<transport::Transport>& transports,
                          const RedemptionOptions& options,
                          std::ostream& progress) {
    VerdictMap verdicts;

    // --- the targets, in their stated priority order ------------------------
    std::vector<Target> targets;
    std::map<std::string, std::size_t> targetIndex;  // key -> targets index
    {
        std::ifstream in(options.targetsPath);
        std::string line;
        while (std::getline(in, line)) {
            if (line.empty() || line[0] == '#') continue;
            std::istringstream row(line);
            Target target;
            if (!std::getline(row, target.instance, '\t')) continue;
            if (!std::getline(row, target.property, '\t')) continue;
            std::getline(row, target.deathClass, '\t');
            const auto key = veval::transport::proofKey(target.instance,
                                                        target.property);
            if (targetIndex.count(key)) continue;
            targetIndex[key] = targets.size();
            targets.push_back(target);
        }
    }
    progress << "redemption: " << targets.size() << " target landing(s) from "
             << options.targetsPath << "\n";
    if (targets.empty()) return verdicts;

    // --- match targets to this run's transports -----------------------------
    std::vector<Job> jobs(targets.size());
    std::size_t matched = 0;
    for (const auto& transport : transports) {
        if (transport.isResetContract) continue;
        if (!veval::transport::isTier1(transport)) continue;
        const auto key =
            veval::transport::proofKey(transport.instance, transport.property);
        auto found = targetIndex.find(key);
        if (found == targetIndex.end()) continue;
        auto& job = jobs[found->second];
        if (job.row != nullptr) continue;  // first landing wins; one per key
        if (veval::transport::usableAsAssumption(transport)) {
            // A target that is an assumption at its instance is not an
            // obligation and was mis-enumerated; say so loudly and skip.
            progress << "redemption: TARGET IS ASSUME-ONLY, skipped: "
                     << key << "\n";
            continue;
        }
        job.row = &transport;
        job.key = key;
        job.deathClass = targets[found->second].deathClass;
        matched++;
    }
    progress << "redemption: " << matched << " matched against this run's "
             << "transports";
    if (matched != targets.size()) {
        progress << " -- " << (targets.size() - matched)
                 << " TARGET(S) HAVE NO TIER-1 LANDING HERE, each is "
                    "recorded 'unmatched' in the ledger";
    }
    progress << "\n";

    // --- the budgets --------------------------------------------------------
    double sharedCapGb = options.sharedMemoryGb;
#ifdef __APPLE__
    if (sharedCapGb != 0)
        throw std::runtime_error("proof context memory limits are unavailable on macOS");
#else
    if (sharedCapGb <= 0) {
        sharedCapGb = std::min(200.0, availableMemoryGb() - 30.0);
        if (sharedCapGb < 1) sharedCapGb = 1;
    }
#endif
    const long sharedCapKb = util::groupMemoryKb(sharedCapGb);
    progress << "redemption budgets: ";
    if (sharedCapKb > 0)
        progress << "context cap " << sharedCapGb << "G (RLIMIT_AS, group and every attempt), ";
    else
        progress << "no memory cap, ";
    progress << options.base.timeoutSeconds << "s per obligation, BMC scout "
             << (options.base.scoutBound == 0
                     ? std::string("off")
                     : "k=" + std::to_string(options.base.scoutBound) + " at " +
                           std::to_string(
                               (long)options.base.scoutTimeoutSeconds) + "s");
    if (options.coverAntecedent)
        progress << ", antecedent cover at depth " << options.coverBound;
    if (options.deadlineEpoch > 0) {
        progress << ", wall deadline in "
                 << (long)((options.deadlineEpoch - nowEpoch()) / 60)
                 << " min";
    }
    progress << "\n";

    // --- trace files, computed and cleared up front -------------------------
    if (!options.base.traceDir.empty()) {
        std::filesystem::create_directories(options.base.traceDir);
        for (auto& job : jobs) {
            if (job.row == nullptr) continue;
            job.traceFile = tracePath(options.base.traceDir,
                                      job.row->property, job.row->instance);
            std::error_code ignored;
            std::filesystem::remove(job.traceFile, ignored);
        }
    }

    // --- groups, in target order --------------------------------------------
    std::vector<Group> groups;
    std::map<std::string, std::size_t> groupOf;
    for (std::size_t i = 0; i < jobs.size(); i++) {
        if (jobs[i].row == nullptr) continue;
        const auto& instance = jobs[i].row->instance;
        auto found = groupOf.find(instance);
        if (found == groupOf.end()) {
            groupOf[instance] = groups.size();
            groups.push_back({instance, {i}});
        } else {
            groups[found->second].members.push_back(i);
        }
    }
    progress << "redemption: " << groups.size()
             << " context group(s), one elaboration each\n";

    const std::string ledgerHint =
        options.ledgerPath.empty() ? std::string() : options.ledgerPath;
    std::ofstream ledger;
    if (!ledgerHint.empty()) {
        std::filesystem::create_directories(
            std::filesystem::path(ledgerHint).parent_path());
        // Appending to an interrupted uncommitted tail would merge two JSON
        // records. Refuse that history rather than making it look committed.
        std::ifstream previous(ledgerHint, std::ios::binary);
        if (previous.is_open()) {
            previous.seekg(0, std::ios::end);
            const auto size = previous.tellg();
            if (size < 0) throw std::runtime_error("cannot inspect streaming redemption ledger: " + ledgerHint);
            if (size > 0) {
                previous.seekg(-1, std::ios::end); char last = 0; previous.get(last);
                if (!previous || last != '\n') throw std::runtime_error("uncommitted streaming redemption ledger tail: " + ledgerHint);
            }
        } else {
            std::error_code error;
            if (std::filesystem::exists(ledgerHint, error) || error)
                throw std::runtime_error("cannot inspect streaming redemption ledger: " + ledgerHint);
        }
        ledger.open(ledgerHint, std::ios::app);
        if (!ledger) throw std::runtime_error("cannot open streaming redemption ledger: " + ledgerHint);
    }

    auto ledgerRow = [&](const Job& job, const std::string& instance,
                         const std::string& property, double elabSeconds,
                         long groupElabRssKb) {
        if (!ledger.is_open()) return;
        std::ostringstream row;
        row << "{\"instance\": \"" << jsonEscape(instance)
               << "\", \"property\": \"" << jsonEscape(property)
               << "\", \"class\": \"" << jsonEscape(job.deathClass)
               << "\", \"status\": \"" << jsonEscape(job.status)
               << "\", \"detail\": \"" << jsonEscape(job.detail)
               << "\", \"seconds\": " << std::fixed << std::setprecision(2)
               << job.seconds << ", \"peak_rss_kb\": " << job.peakRssKb
               << ", \"context_elaboration_seconds\": " << elabSeconds
               << ", \"context_elaboration_rss_kb\": " << groupElabRssKb
               << ", \"cap_gb\": " << sharedCapGb << ", \"timeout_s\": "
               << options.base.timeoutSeconds << ", \"decided_at\": "
               << (long)nowEpoch() << "}\n";
        if (!row) throw std::runtime_error("cannot construct streaming redemption ledger row: " + ledgerHint);
        ledger << row.str(); ledger.flush();
        if (!ledger) throw std::runtime_error("streaming redemption ledger write/flush failed: " + ledgerHint);
    };

    // Targets with no landing: recorded now so the ledger's row count always
    // equals the target count.
    for (std::size_t i = 0; i < jobs.size(); i++) {
        if (jobs[i].row != nullptr) continue;
        jobs[i].status = "unmatched";
        jobs[i].detail =
            "no Tier-1 assert landing with this (instance, property) in "
            "this run's transports";
        jobs[i].deathClass = targets[i].deathClass;
        ledgerRow(jobs[i], targets[i].instance, targets[i].property, 0, 0);
    }

    // --- decide, one model per context --------------------------------------
    for (const auto& group : groups) {
        const auto& first = *jobs[group.members.front()].row;
        const bool wholeDesign =
            !options.base.wholeDesignInstance.empty() &&
            group.instance == options.base.wholeDesignInstance;

        progress << "\n=== redemption group: " << group.instance << " ("
                 << first.module << "), " << group.members.size()
                 << " obligation(s)"
                 << (wholeDesign ? ", THE DESIGN ENTIRE, attempted in-process"
                                 : "")
                 << " ===\n";
        progress.flush();

        // Deadline already passed: the whole group is a disclosed cut.
        if (options.deadlineEpoch > 0 && nowEpoch() >= options.deadlineEpoch) {
            for (auto index : group.members) {
                auto& job = jobs[index];
                job.status = "unknown";
                job.detail =
                    "not attempted in redemption: wall cap reached before "
                    "this context group started";
                verdicts[job.key] = {job.status, job.detail};
                progress << "  " << job.row->property << "  " << job.status
                         << " (" << job.detail << ")\n";
                ledgerRow(job, job.row->instance, job.row->property, 0, 0);
            }
            continue;
        }

        veval::frontend::Harness built;
        HarnessFile harnessFile;
        std::string harnessError;
        try {
            built = veval::frontend::harness(options.base.design, first.module,
                                             first.edge->parameters,
                                             options.base.workDir);
            harnessFile.path = built.file;
        } catch (const std::exception& error) {
            harnessError = error.what();
        }
        if (!harnessError.empty()) {
            for (auto index : group.members) {
                auto& job = jobs[index];
                job.status = "unknown";
                job.detail = "the harness could not be written: " + harnessError;
                verdicts[job.key] = {job.status, job.detail};
                ledgerRow(job, job.row->instance, job.row->property, 0, 0);
            }
            continue;
        }

        const auto resultsPath =
            (std::filesystem::path(options.base.workDir) /
             ("veval_redemption_" + std::to_string(::getpid()) + "_" +
              veval::transport::fingerprintOf(group.instance) + ".results"))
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
            // The group process: one elaboration, RLIMIT_AS at the context
            // cap. Grandchildren inherit the address space and the limit.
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
                const auto elabStarted = std::chrono::steady_clock::now();
                auto child =
                    veval::frontend::ElaboratedDesign::elaborate(built.options);
                const auto childScope = child.top() + '.' + built.instancePath;
                // Not the instance (a dropped type or real parameter): the
                // group fails and every obligation in it stays undecided.
                if (options.base.parent != nullptr) {
                    const auto mismatch = veval::transport::elaborationMismatch(
                        *options.base.parent, *first.edge, child.transitionSystem(), childScope);
                    if (!mismatch.empty()) throw std::runtime_error("not attempted: " + mismatch);
                }
                const double elabSeconds =
                    std::chrono::duration<double>(
                        std::chrono::steady_clock::now() - elabStarted)
                        .count();
                results << "ELAB\t" << elabSeconds << '\t' << selfPeakRssKb()
                        << "\n";
                results.flush();
                if (!results) ::_exit(125);

                for (auto index : group.members) {
                    auto& job = jobs[index];
                    const auto& transport = *job.row;

                    if (options.deadlineEpoch > 0 &&
                        nowEpoch() >= options.deadlineEpoch) {
                        results << "DEADLINE\t" << index << "\n";
                        results.flush();
                        if (!results) ::_exit(125);
                        break;
                    }

                    auto attempt = [&](const ProveOptions& asked,
                                       double seconds) {
                        auto work = [&]() -> evaluate::Work {
                            evaluate::Work computed;
                            try {
                                ProveOptions withTrace = asked;
                                withTrace.trace.childScope = childScope;

                                std::vector<automaton::Monitor> given;
                                for (const auto& other : transports) {
                                    if (other.instance != transport.instance)
                                        continue;
                                    if (!veval::transport::usableAsAssumption(
                                            other))
                                        continue;
                                    if (!useEnvironmentAssumption(options.base,
                                                                 other.instance,
                                                                 other.property))
                                        continue;
                                    given.push_back(
                                        veval::transport::rerootToChild(
                                            other, childScope));
                                    if (!withTrace.trace.path.empty())
                                        withTrace.trace.assumptions.push_back(
                                            other.property);
                                }

                                auto found = options.base.environment.find(
                                    transport.instance);
                                Environment premises =
                                    found == options.base.environment.end()
                                        ? Environment{}
                                        : forChild(found->second,
                                                   transport.instance,
                                                   childScope);

                                auto rerooted =
                                    veval::transport::rerootToChild(
                                        transport, childScope);
                                if (options.coverAntecedent) {
                                    std::string refusal;
                                    auto cover =
                                        automaton::antecedentCoverMonitor(
                                            rerooted, child.messageHandler(),
                                            refusal);
                                    if (!cover.has_value()) {
                                        computed.verdict = Verdict::Unsupported;
                                        computed.detail =
                                            "antecedent cover unavailable: " +
                                            refusal;
                                        return computed;
                                    }
                                    withTrace.trace.property =
                                        transport.property + " antecedent cover";
                                    auto result = prove(child, *cover, withTrace,
                                                        given, premises);
                                    computed.verdict = result.verdict;
                                    computed.detail =
                                        "antecedent cover (refuted means "
                                        "reached): " +
                                        renderDetail(result, asked, given.size(),
                                                     premises.size());
                                    computed.assumptionsInForce =
                                        result.assumptionsInForce;
                                    computed.assumptionsDropped =
                                        result.assumptionsDropped;
                                    return computed;
                                }
                                auto result = prove(child, rerooted, withTrace,
                                                    given, premises);
                                computed.verdict = result.verdict;
                                computed.detail =
                                    renderDetail(result, asked, given.size(),
                                                 premises.size());
                                computed.assumptionsInForce =
                                    result.assumptionsInForce;
                                computed.assumptionsDropped =
                                    result.assumptionsDropped;
                            } catch (const std::exception& error) {
                                computed.verdict = Verdict::Error;
                                computed.detail =
                                    std::string(
                                        "the attempt did not complete: ") +
                                    error.what();
                            }
                            return computed;
                        };
                        return evaluate::isolate(work, seconds, sharedCapKb);
                    };

                    auto classify =
                        [&](const evaluate::IsolatedResult& isolated,
                            const ProveOptions& asked, double seconds,
                            const std::string& note) -> transport::ProofLine {
                        transport::ProofLine line;
                        if (isolated.timedOut) {
                            std::ostringstream detail;
                            detail << "timeout " << seconds << "s";
                            line = {"unknown", detail.str()};
                        } else if (isolated.verdict == Verdict::Error &&
                                   allocationFailure(isolated.detail)) {
                            std::ostringstream detail;
                            detail << "memory cap " << sharedCapGb << "G";
                            if (!isolated.detail.empty())
                                detail << " -- " << isolated.detail;
                            line = {"unknown", detail.str()};
                        } else if (isolated.verdict == Verdict::Error) {
                            line = {"unknown",
                                    "error: " +
                                        (isolated.detail.empty()
                                             ? std::string(
                                                   "the attempt produced "
                                                   "no answer")
                                             : isolated.detail)};
                        } else if (isolated.verdict == Verdict::Proved &&
                                   unbounded(asked.engine)) {
                            line = {"proved", isolated.detail};
                        } else if (isolated.verdict ==
                                       Verdict::ProvedWithBound ||
                                   (isolated.verdict == Verdict::Proved &&
                                    !unbounded(asked.engine))) {
                            line = {"bounded-clean", isolated.detail};
                        } else if (isolated.verdict == Verdict::Unsupported &&
                                   isolated.detail == livenessRefusalDetail()) {
                            // The non-verdict is for a property no safety
                            // encoding carries, and for that only. MonitorProof
                            // also answers Unsupported for a missing signal or
                            // a type mismatch, which leave the obligation
                            // undecided; those fall to `unknown' below, as
                            // they do in ProductProof's copy of this function.
                            line = {"unsupported", isolated.detail};
                        } else if (isolated.verdict == Verdict::Refuted) {
                            auto detail = isolated.detail;
                            if (!note.empty()) detail += "; " + note;
                            if (!options.base.verdictsPath.empty())
                                detail += "; recorded in " +
                                          options.base.verdictsPath;
                            std::string trace;
                            if (!job.traceFile.empty() &&
                                std::filesystem::exists(job.traceFile)) {
                                trace = job.traceFile;
                                detail += "; trace: " + job.traceFile;
                            }
                            line = {"refuted", detail, std::string(),
                                    std::string(), trace};
                        } else {
                            line = {"unknown",
                                    isolated.detail.empty()
                                        ? "the attempt produced no answer"
                                        : isolated.detail};
                        }
                        if (!note.empty() && line.status != "refuted")
                            line.detail += "; " + note;
                        line.assumptionsInForce =
                            isolated.assumptionsInForce;
                        line.assumptionsDropped =
                            isolated.assumptionsDropped;
                        return line;
                    };

                    TraceRequest traceRequest = options.base.prove.trace;
                    traceRequest.path = job.traceFile;
                    traceRequest.property = transport.property;
                    traceRequest.instance = transport.instance;
                    traceRequest.module = transport.module;

                    ProveOptions induction = options.base.prove;
                    induction.trace = traceRequest;
                    if (options.coverAntecedent) {
                        induction.engine.clear();
                        induction.bound = options.coverBound;
                    }

                    auto isolated =
                        attempt(induction, options.base.timeoutSeconds);
                    auto line = classify(isolated, induction,
                                         options.base.timeoutSeconds,
                                         std::string());
                    double seconds = isolated.seconds;
                    long peakRssKb = isolated.peakRssKb;

                    if (!options.coverAntecedent && line.status == "unknown" &&
                        options.base.scoutBound != 0) {
                        ProveOptions scoutOptions = induction;
                        scoutOptions.engine.clear();
                        scoutOptions.bound = options.base.scoutBound;
                        auto scouted =
                            attempt(scoutOptions,
                                    options.base.scoutTimeoutSeconds);
                        auto scoutLine = classify(
                            scouted, scoutOptions,
                            options.base.scoutTimeoutSeconds,
                            "by the BMC scout, after the first attempt "
                            "returned unknown");
                        seconds += scouted.seconds;
                        peakRssKb = std::max(peakRssKb, scouted.peakRssKb);
                        if (scoutLine.status == "refuted" ||
                            scoutLine.status == "bounded-clean") {
                            line = scoutLine;
                        } else {
                            line.detail += "; BMC scout also failed: " +
                                           briefFate(scouted, true);
                        }
                    }

                    if (wholeDesign)
                        line.detail =
                            "whole-design instance, attempted in-process at "
                            "the redemption budget" +
                            (line.detail.empty() ? std::string()
                                                 : "; " + line.detail);

                    results << index << '\t' << line.status << '\t'
                            << escapeLine(line.detail) << '\t' << seconds
                            << '\t' << peakRssKb << '\t'
                            << escapeLine(packNames(line.assumptionsInForce))
                            << '\t'
                            << escapeLine(packNames(line.assumptionsDropped))
                            << "\n";
                    results.flush();
                    if (!results) ::_exit(125);
                }
            } catch (const std::exception& error) {
                results << "GROUPFAIL\t"
                        << escapeLine(
                               std::string("the context did not elaborate: ") +
                               error.what())
                        << "\n";
                results.flush();
                if (!results) ::_exit(125);
            }
            results.close();
            if (results.fail()) ::_exit(125);
            ::_exit(0);
        }

        // --- parent: watchdog + incremental result relay ---------------------
        double groupBudget =
            3600.0 +
            group.members.size() * (options.base.timeoutSeconds +
                                    options.base.scoutTimeoutSeconds + 60.0) +
            300.0;
        bool groupWallLimited = false;
        if (options.deadlineEpoch > 0) {
            // A group never outlives the deadline by more than one full
            // obligation plus grace: whatever was started before the wall
            // gets its budget, nothing new starts after it.
            const double untilDeadline =
                std::max(0.0, options.deadlineEpoch - nowEpoch());
            const double wallGroupBudget =
                untilDeadline + options.base.timeoutSeconds +
                options.base.scoutTimeoutSeconds + 180.0;
            groupWallLimited = wallGroupBudget <= groupBudget;
            groupBudget = std::min(groupBudget, wallGroupBudget);
        }

        const auto startedGroup = std::chrono::steady_clock::now();
        int status = 0;
        bool killedGroup = false;
        double elabSeconds = 0;
        long elabRssKb = 0;
        std::string cleanupFailure;
        bool sawDeadline = false;
        std::set<std::size_t> announced;
        std::ifstream results;
        const std::set<std::size_t> members(group.members.begin(), group.members.end());
        GroupReceiptReader receipts(members, 7);

        auto drainResults = [&](bool final = false) {
            if (!results.is_open()) {
                results.open(resultsPath);
                if (!results.is_open()) {
                    if (final && pid > 0) receipts.receiptFailure = "cannot open context group receipt: " + resultsPath;
                    return;
                }
            }
            receipts.read(results, final, [&](const GroupResultLine& parsed) {
                if (parsed.elaboration) {
                    elabSeconds = parsed.seconds; elabRssKb = parsed.peakRssKb;
                    progress << "  context elaborated in " << elabSeconds << "s, group RSS " << (elabRssKb / 1048576.0) << "G\n";
                    progress.flush(); return;
                }
                if (parsed.groupFailure) return;
                if (parsed.deadline) { sawDeadline = true; return; }
                const auto index = parsed.index;
                auto& job = jobs[index];
                job.status = parsed.verdict; job.detail = unescapeLine(parsed.escapedDetail);
                job.seconds = parsed.seconds; job.peakRssKb = parsed.peakRssKb;
                job.assumptionsInForce = unpackNames(unescapeLine(parsed.escapedInForce));
                job.assumptionsDropped = unpackNames(unescapeLine(parsed.escapedDropped));
                job.decided = true;
                if (announced.insert(index).second) {
                    progress << "  " << job.row->property << "  " << job.status << " (" << job.detail << ")  " << job.seconds
                             << "s  rss " << (job.peakRssKb / 1048576.0) << "G\n";
                    progress.flush();
                    ledgerRow(job, job.row->instance, job.row->property, elabSeconds, elabRssKb);
                }
            });
        };

        if (pid > 0) {
            const auto waited = util::waitForProofContext(
                pid, startedGroup +
                    std::chrono::duration_cast<std::chrono::steady_clock::duration>(
                        std::chrono::duration<double>(groupBudget)),
                std::chrono::milliseconds(200), [&] { drainResults(); });
            status = waited.status;
            killedGroup = waited.timedOut;
            cleanupFailure = waited.error;
#ifdef __APPLE__
            if (!cleanupFailure.empty()) throw std::runtime_error(cleanupFailure);
#endif
            drainResults(true);
        }
        if (!receipts.receiptFailure.empty() && receipts.receiptFailure.find(resultsPath) == std::string::npos)
            receipts.receiptFailure += ": " + resultsPath;
        const auto groupFailure = receipts.sawGroupFailure ?
            (receipts.escapedGroupFailure.empty() ? "context group reported failure" : unescapeLine(receipts.escapedGroupFailure)) : std::string();
        if (results.is_open()) results.close();
        {
            std::error_code ignored;
            std::filesystem::remove(resultsPath, ignored);
        }

        // Every member the group never reached gets the honest reason.
        for (auto index : group.members) {
            auto& job = jobs[index];
            if (job.decided) {
                std::string trace;
                if (job.status == "refuted" && !job.traceFile.empty() &&
                    std::filesystem::exists(job.traceFile))
                    trace = job.traceFile;
                transport::ProofLine line = {job.status, job.detail,
                                              std::string(), std::string(),
                                              trace};
                line.seconds = job.seconds;
                line.peakRssKb = job.peakRssKb;
                line.assumptionsInForce = job.assumptionsInForce;
                line.assumptionsDropped = job.assumptionsDropped;
                verdicts[job.key] = line;
                continue;
            }
            job.status = "unknown";
            job.seconds = 0;
            std::string budgetReason, fallback;
            // Budget attribution requires observed worker DEADLINE or the
            // group watchdog timeout; later bookkeeping time proves neither.
            if (groupWallCapReached(sawDeadline, killedGroup, groupWallLimited))
                budgetReason = "not attempted in redemption: wall cap reached before this obligation ran";
            else if (killedGroup) {
                std::ostringstream detail;
                detail << "the context group's budget (" << groupBudget << "s) was exhausted before this obligation ran";
                budgetReason = detail.str();
            }
            if (pid < 0) fallback = std::string("fork: ") + std::strerror(forkError);
            else if (WIFSIGNALED(status)) fallback = "the context group's process died on signal " + std::to_string(WTERMSIG(status)) + " before this obligation ran";
            else if (WIFEXITED(status) && WEXITSTATUS(status) == 125) fallback = "context receipt writer failed: " + resultsPath;
            else fallback = "the context group's process ended before this obligation ran";
            std::string actualFailure;
            if (!groupFailure.empty()) actualFailure = allocationFailure(groupFailure)
                ? "memory cap " + std::to_string((long)sharedCapGb) + "G -- " + groupFailure : groupFailure;
            job.detail = groupReceiptDiagnostic(actualFailure, budgetReason, fallback,
                                                receipts.receiptFailure, cleanupFailure);
            if (wholeDesign) job.detail = "whole-design instance, attempted in-process at the redemption budget; " + job.detail;
            verdicts[job.key] = {job.status, job.detail};
            progress << "  " << job.row->property << "  " << job.status
                     << " (" << job.detail << ")\n";
            ledgerRow(job, job.row->instance, job.row->property, elabSeconds,
                      elabRssKb);
        }
    }

    // --- summary -------------------------------------------------------------
    std::map<std::string, std::size_t> byStatus;
    for (const auto& job : jobs)
        if (job.row != nullptr) byStatus[job.status]++;
    progress << "\nredemption summary:";
    for (const auto& [word, count] : byStatus)
        progress << "  " << word << " " << count;
    progress << "\n";

    if (ledger.is_open()) {
        ledger.close();
        if (ledger.fail()) throw std::runtime_error("streaming redemption ledger close failed: " + ledgerHint);
    }
    return verdicts;
}

}  // namespace prove
}  // namespace veval
