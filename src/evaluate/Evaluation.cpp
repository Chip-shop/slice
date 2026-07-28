#include "Evaluation.h"

#include "../automaton/BuechiMonitor.h"
#include "../frontend/InstanceHarness.h"
#include "Isolate.h"
#include "../transport/ConnectionMap.h"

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

// Decide `monitor' against a fresh elaboration of `options', in a child
// process.
//
// The elaboration has to be fresh every time: prove() splices the monitor
// into the transition system, so a design can carry one obligation and no
// more. That is also why elaboration time belongs IN the measurement rather
// than amortised away -- a caller who wants to decide n obligations pays it
// n times, and the whole claim is that paying it for a child is cheap.
Attempt decide(const frontend::ElaborateOptions& options,
               const automaton::Monitor& monitor,
               const prove::ProveOptions& proveOptions, double timeoutSeconds) {
    auto isolated = isolate(
        [&]() -> Work {
            Work work;
            auto started = Clock::now();
            try {
                auto design = frontend::ElaboratedDesign::elaborate(options);
                work.elaborationSeconds = since(started);
                auto result = prove::prove(design, monitor, proveOptions);
                work.verdict = result.verdict;
                work.detail = result.detail;
            } catch (const std::exception& error) {
                work.verdict = prove::Verdict::Error;
                work.detail = error.what();
            }
            return work;
        },
        timeoutSeconds);

    Attempt attempt;
    attempt.attempted = true;
    attempt.verdict = isolated.verdict;
    attempt.detail = isolated.detail;
    attempt.seconds = isolated.seconds;
    attempt.elaborationSeconds = isolated.elaborationSeconds;
    attempt.peakRssKb = isolated.peakRssKb;
    return attempt;
}

// A verdict either way. A timeout, an error and an "inconclusive" are all
// the engine declining to answer, and lumping them in with the answers is
// exactly how a decomposition flatters itself.
bool decided(const Attempt& attempt) {
    switch (attempt.verdict) {
        case prove::Verdict::Proved:
        case prove::Verdict::ProvedWithBound:
        case prove::Verdict::Refuted:
            return attempt.attempted;
        default:
            return false;
    }
}

bool held(const Attempt& attempt) {
    return attempt.attempted && (attempt.verdict == prove::Verdict::Proved ||
                                 attempt.verdict == prove::Verdict::ProvedWithBound);
}

std::string escape(const std::string& text) {
    std::string out;
    out.reserve(text.size() + 8);
    for (char c : text) {
        switch (c) {
            case '"': out += "\\\""; break;
            case '\\': out += "\\\\"; break;
            case '\n': out += "\\n"; break;
            case '\t': out += "\\t"; break;
            default:
                if (static_cast<unsigned char>(c) < 0x20)
                    out += ' ';
                else
                    out += c;
        }
    }
    return out;
}

void writeAttempt(std::ostream& out, const char* name, const Attempt& a) {
    out << "  \"" << name << "\": ";
    if (!a.attempted) {
        out << "null";
        return;
    }
    out << "{\"verdict\": \"" << prove::toString(a.verdict) << "\""
        << ", \"seconds\": " << a.seconds
        << ", \"elaboration_seconds\": " << a.elaborationSeconds
        << ", \"peak_rss_kb\": " << a.peakRssKb;
    if (!a.detail.empty()) out << ", \"detail\": \"" << escape(a.detail) << '"';
    out << "}";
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
    // table. Recomputing it per obligation would mean re-elaborating the
    // whole design each time.
    std::optional<frontend::ElaboratedDesign> parent;

    try {
        parent = frontend::ElaboratedDesign::elaborate(options.design);
        evaluation.topElaborationSeconds = since(started);
        set = automaton::filter(
            automaton::monitors(parent->transitionSystem(),
                                parent->messageHandler()),
            options.propertyFilters);
        edges = transport::connectionMap(parent->transitionSystem());
        aliases = transport::signalAliases(parent->transitionSystem());
    } catch (const std::exception& error) {
        evaluation.topElaborationSeconds = since(started);
        evaluation.topElaborationError = error.what();
        return evaluation;
    }

    evaluation.propertiesFound = set.monitors.size() + set.unsupported.size();
    evaluation.propertiesConverted = set.monitors.size();

    for (const auto& unsupported : set.unsupported) {
        PropertyRow row;
        row.property = unsupported.property;
        row.converted = false;
        row.monolithic.detail = unsupported.reason;
        evaluation.properties.push_back(std::move(row));
    }

    auto transports = transport::transportAll(set, edges, aliases);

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

        // The baseline: the same monitor, against the top with everything
        // elaborated into it.
        if (!options.skipMonolithic)
            row.monolithic =
                decide(options.design, monitor, options.prove,
                       options.timeoutSeconds);

        for (const auto& transport : transports) {
            if (transport.property != monitor.property) continue;

            if (transport.result == transport::TransportResult::Blocked) {
                row.blockedEdges++;
                continue;
            }

            if (transport.depth < options.minDepth) continue;

            Obligation obligation;
            obligation.property = transport.property;
            obligation.instance = transport.instance;
            obligation.module = transport.module;
            obligation.result = transport.result;

            // Not `top = transport.module': that elaborates the module
            // with its DEFAULT parameters, which is usually a different
            // module from the one instantiated here. The harness gives it
            // the instance's own parameters.
            auto built = frontend::harness(options.design, transport.module,
                                           transport.edge.parameters,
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
                            parent->transitionSystem(), transport.edge,
                            child.transitionSystem(), childScope);
                        if (!mismatch.empty()) {
                            work.verdict = prove::Verdict::Unsupported;
                            work.detail = mismatch;
                            return work;
                        }

                        auto rerooted =
                            transport::rerootToChild(transport, childScope);
                        auto result =
                            prove::prove(child, rerooted, options.prove);
                        work.verdict = result.verdict;
                        work.detail = result.detail;
                    } catch (const std::exception& error) {
                        work.verdict = prove::Verdict::Error;
                        work.detail = error.what();
                    }
                    return work;
                },
                options.timeoutSeconds);

            obligation.transported.attempted = true;
            obligation.transported.verdict = isolated.verdict;
            obligation.transported.detail = isolated.detail;
            obligation.transported.seconds = isolated.seconds;
            obligation.transported.elaborationSeconds =
                isolated.elaborationSeconds;
            obligation.transported.peakRssKb = isolated.peakRssKb;

            // The harness has done its job. Keep it when the attempt failed:
            // the first thing to look at then is what was actually
            // elaborated.
            if (obligation.transported.verdict != prove::Verdict::Error &&
                obligation.transported.verdict != prove::Verdict::Unsupported)
                std::remove(built.file.c_str());

            row.obligations.push_back(std::move(obligation));
        }

        std::cerr << "  monolithic " << prove::toString(row.monolithic.verdict)
                  << " " << row.monolithic.seconds << "s; " << row.obligations.size()
                  << " obligation(s)\n" << std::flush;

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

    std::size_t monolithicHeld = 0, monolithicDecided = 0;
    std::size_t transportedHeld = 0, transportedDecided = 0;
    double monolithicSeconds = 0, transportedSeconds = 0;
    // Slowest among the obligations that were DECIDED. An attempt that ran
    // out of memory after six minutes is not a cost of the decomposition and
    // reporting it as one invites exactly the wrong comparison.
    double slowestDecided = 0;
    std::size_t undecided = 0;
    std::size_t obligations = 0, blocked = 0;
    long monolithicPeakKb = 0, transportedPeakKb = 0;
    std::set<std::string> modulesReached;

    for (const auto& row : evaluation.properties) {
        if (!row.converted) {
            out << row.property << "\n  NOT CONVERTED  " << row.monolithic.detail
                << "\n\n";
            continue;
        }

        out << row.property << "\n";

        if (row.monolithic.attempted) {
            monolithicSeconds += row.monolithic.seconds;
            if (row.monolithic.peakRssKb > monolithicPeakKb)
                monolithicPeakKb = row.monolithic.peakRssKb;
            if (decided(row.monolithic)) monolithicDecided++;
            if (held(row.monolithic)) monolithicHeld++;

            out << "  monolithic   " << prove::toString(row.monolithic.verdict)
                << "  " << row.monolithic.seconds << "s ("
                << row.monolithic.elaborationSeconds << "s elaborating)  "
                << row.monolithic.peakRssKb / 1024 << "MB";
            if (!row.monolithic.detail.empty())
                out << "  " << row.monolithic.detail;
            out << "\n";
        }

        for (const auto& obligation : row.obligations) {
            obligations++;
            modulesReached.insert(obligation.module);
            transportedSeconds += obligation.transported.seconds;
            if (obligation.transported.peakRssKb > transportedPeakKb)
                transportedPeakKb = obligation.transported.peakRssKb;
            if (decided(obligation.transported)) {
                if (obligation.transported.seconds > slowestDecided)
                    slowestDecided = obligation.transported.seconds;
            } else {
                undecided++;
            }
            if (decided(obligation.transported)) transportedDecided++;
            if (held(obligation.transported)) transportedHeld++;

            out << "  -> " << obligation.instance << " : " << obligation.module
                << "  (" << transport::toString(obligation.result) << ")  "
                << prove::toString(obligation.transported.verdict) << "  "
                << obligation.transported.seconds << "s ("
                << obligation.transported.elaborationSeconds
                << "s elaborating)  "
                << obligation.transported.peakRssKb / 1024 << "MB";
            if (!obligation.transported.detail.empty())
                out << "  " << obligation.transported.detail;
            out << "\n";
        }

        blocked += row.blockedEdges;
        if (row.obligations.empty())
            out << "  (reached no child; " << row.blockedEdges
                << " edge(s) blocked)\n";

        out << "\n";
    }

    out << "----\n";
    out << "obligations   " << obligations << " at " << modulesReached.size()
        << " module(s); " << blocked << " edge(s) blocked\n";
    out << "monolithic    " << monolithicHeld << " held, " << monolithicDecided
        << " decided, " << monolithicSeconds << "s total, "
        << monolithicPeakKb / 1024 << "MB peak\n";
    out << "transported   " << transportedHeld << " held, " << transportedDecided
        << " decided, " << transportedSeconds << "s total, " << slowestDecided
        << "s slowest decided, " << transportedPeakKb / 1024 << "MB peak";
    if (undecided != 0)
        out << "; " << undecided << " not decided";
    out << "\n";
    out << "\nThe slowest DECIDED obligation is the number to compare against "
           "the\nmonolithic time: the obligations are independent, so a real "
           "flow runs\nthem in parallel. Obligations that were not decided "
           "are counted, not\ntimed -- an attempt that ran out of memory "
           "after six minutes is not a\ncost of the decomposition.\n";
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
            << ", \"blocked_edges\": " << row.blockedEdges << ",\n ";
        writeAttempt(out, "monolithic", row.monolithic);
        out << ",\n   \"obligations\": [";

        bool firstObligation = true;
        for (const auto& obligation : row.obligations) {
            if (!firstObligation) out << ",";
            firstObligation = false;
            out << "\n    {\"instance\": \"" << escape(obligation.instance)
                << "\", \"module\": \"" << escape(obligation.module)
                << "\", \"transport\": \""
                << transport::toString(obligation.result) << "\",\n   ";
            writeAttempt(out, "transported", obligation.transported);
            out << "}";
        }

        out << "]}";
    }

    out << "\n ]\n}\n";
}

}  // namespace evaluate
}  // namespace veval
