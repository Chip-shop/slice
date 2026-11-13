#include "../util/JsonEscape.h"
#include "SbyEngine.h"
#include "SbyAdapterProcess.h"
#include "SbyEngineInternal.h"
#include "../util/AtomicOutput.h"
#include "../util/ProcessSession.h"

#include <poll.h>
#include <signal.h>
#include <fcntl.h>
#include <sys/socket.h>
#include <sys/uio.h>
#include <sys/wait.h>
#include <unistd.h>

#include <algorithm>
#include <cctype>
#include <cerrno>
#include <chrono>
#include <cmath>
#include <cstdlib>
#include <cstring>
#include <filesystem>
#include <fstream>
#include <map>
#include <limits>
#include <ostream>
#include <sstream>
#include <system_error>
#include <vector>

namespace veval {
namespace prove {

namespace {

// --- small text helpers ------------------------------------------------------

// A path component every filesystem accepts, from a name the design chose.
// The same rule ProductProof.cpp applies to a counterexample file name, for
// the same reason and with the same result: a reader looking for
// `p_reset_no_accept' finds it spelt the way the specification spells it.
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

std::string jsonEscape(const std::string& text) {
    return veval::util::jsonEscape(text);
}

std::string jsonString(const std::string& text) {
    return "\"" + jsonEscape(text) + "\"";
}

std::string jsonArray(const std::vector<std::string>& items) {
    std::string out = "[";
    for (std::size_t i = 0; i < items.size(); i++) {
        if (i != 0) out += ", ";
        out += jsonString(items[i]);
    }
    return out + "]";
}

bool startsWith(const std::string& text, const std::string& prefix) {
    return text.size() >= prefix.size() &&
           text.compare(0, prefix.size(), prefix) == 0;
}

// --- eligibility -------------------------------------------------------------

// The selection reason for a whole-design landing the in-process pass declined
// to attempt. Named once: it is written into the cell's request.json, printed
// on the progress line, and is what the whole-design split below counts.
const char* const kWholeDesignReason = "whole-design-not-attempted";
const char* const kResponseLivenessReason = "explicit-response-liveness";

// ProductProof's exact fail-closed sentence for a monitor whose negated
// property is not co-safety. Under an explicit --escalate sby request, only
// this specific refusal may reach the native response-fragment compiler;
// other unsupported rows remain out of scope.
bool isExplicitLivenessCandidate(const std::string& status,
                                 const std::string& detail) {
    static const std::string prefix =
        "liveness: no finite-trace violation; safety fragment only -- the "
        "negated property's Buechi automaton is not co-safety "
        "(isSafetyOnly false),";
    return status == "unsupported" && startsWith(detail, prefix);
}

// WHY THIS ROW IS A CANDIDATE, or nothing when it is out of the escalation's
// scope. The same partition the external pass used, and it is a partition of
// intent rather than of text.
//
// TWO KINDS OF CANDIDATE, and the second was added by ruling on 2026-08-10:
//
//   1. WHAT AN ENGINE GAVE UP ON -- a valve fired (timeout, memory cap),
//      including on the narrow whole-design exception where the property's
//      only landing IS the design entire and one ordinary attempt was made.
//   2. THE WHOLE-DESIGN LANDING THIS TOOL DOES NOT ATTEMPT. `not attempted:
//      whole-design instance; monolithic proof is out of scope' is a scope
//      boundary of THIS tool's in-process proving, and it stays one -- see
//      prove/ProductProof.h, which still never forks a child for it. But the
//      question it declines is precisely the one an external monolithic
//      engine exists to answer, and the deep landings that answer it
//      compositionally are ours: handing the chip-level obligation to stock
//      sby is the comparison the paper is about, and refusing to offer it was
//      leaving the interesting cell blank. Whatever comes back -- decided,
//      unencodable, out of time, out of memory -- is recorded with its
//      reason, which is the honest statement: for the properties an external
//      engine cannot encode or cannot finish, we say so plainly.
//
// AND WHAT IS STILL OUT OF SCOPE. A row that reads `not attempted' for any
// OTHER reason was never a question an engine could be handed: an assumed
// landing is discharged where it is asserted (since 2026-08-10 such a row is
// not even `unknown' -- it is `assume-only', and rule 1 below never reads it;
// this test is the second lock on the same door, for a record written by an
// older binary), and a verdict retired by the replay gate is an answer to a
// question this run has not re-asked.
//
// A row whose attempt ERRORED is likewise left alone: nothing here knows why
// it failed, and an escalation that silently repaired a broken harness would
// hide the breakage.
std::string escalationReason(const std::string& detail) {
    std::string low;
    low.reserve(detail.size());
    for (char ch : detail)
        low += static_cast<char>(std::tolower(static_cast<unsigned char>(ch)));
    if (startsWith(low, "not attempted")) {
        // Keyed on the sentence prove::proveProducts writes, and on that
        // sentence only: an unrecognised `not attempted' stays out of scope,
        // so a reason added upstream is offered to the escalation when
        // somebody decides it should be, not by default.
        if (low.find("whole-design instance") != std::string::npos)
            return kWholeDesignReason;
        return {};
    }
    // An ERRORED attempt stays out (see above), whatever its detail goes on
    // to say: ProductProof appends `; BMC scout also failed: timeout' to it,
    // and the valve search below read that clause as the first attempt's.
    if (startsWith(low, "error:")) return {};
    // The narrow exception's own prefix: the whole design WAS attempted here
    // because it is the property's only landing, so an engine did give up.
    if (low.find("only landing") != std::string::npos)
        return "sole-landing-attempted";
    if (low.find("memory cap") != std::string::npos) return "memory";
    if (low.find("timeout") != std::string::npos) return "timeout";
    return {};
}

bool representableAdapterCaps(const SbyOptions& options, std::string& error) {
    if (!std::isfinite(options.wallLimitSeconds) ||
        options.wallLimitSeconds < 0 ||
        static_cast<long double>(options.wallLimitSeconds) >
            static_cast<long double>(std::numeric_limits<long>::max())) {
        error = "escalation wall limit must be finite, nonnegative, and fit in long";
        return false;
    }
    const long double memoryBytes =
        static_cast<long double>(options.memoryGb) * 1024.0L * 1024.0L * 1024.0L;
    if (!std::isfinite(options.memoryGb) || options.memoryGb < 0 ||
        memoryBytes > static_cast<long double>(
                          std::numeric_limits<long long>::max())) {
        error = "escalation memory limit must be finite, nonnegative, and fit in bytes";
        return false;
    }
    return true;
}

// --- the adapter call --------------------------------------------------------

using detail::AdapterResult;
using detail::runAdapter;

}  // namespace

void detail::tallyOutcome(
    SbyStats& stats, bool wholeDesign,
    std::size_t SbyStats::Outcomes::*outcome) {
    ++(stats.all.*outcome);
    if (wholeDesign) ++(stats.wholeDesign.*outcome);
}

void detail::recordAdapterFailure(const detail::AdapterResult& answer,
                                  bool livenessCandidate,
                                  transport::ProofLine& line, SbyStats& stats,
                                  bool wholeDesign, std::ostream& progress) {
    tallyOutcome(stats, wholeDesign, &SbyStats::Outcomes::adapterFailed);
    line.detail += "; sby escalation failed: " + answer.failure;
    if (livenessCandidate) line.status = "unknown";
    progress << "adapter failed (" << answer.failure << ")\n";
}

std::vector<SbyStage> defaultSbyLadder() {
    // prove d5 -> prove d10 -> bmc d25, ruled 2026-08-08. The two induction
    // rungs are ordered cheapest first because a shallow induction that closes
    // costs seconds and a deep one that does not costs the whole cap; the bmc
    // rung exists so that a cell which proves nothing still establishes a
    // bound rather than returning the same `unknown' it was handed.
    return {{"prove_d5", "prove", 5},
            {"prove_d10", "prove", 10},
            {"bmc_d25", "bmc", 25}};
}

std::string resolveSbyAdapter(const std::string& argv0) {
    if (const char* fromEnvironment = std::getenv("VEVAL_SBY_ADAPTER")) {
        std::error_code ignored;
        if (std::filesystem::is_regular_file(fromEnvironment, ignored))
            return fromEnvironment;
        return {};
    }
    std::error_code ignored;
    auto binary = std::filesystem::weakly_canonical(argv0, ignored);
    if (binary.empty()) binary = argv0;
    auto candidate =
        binary.parent_path() / "consflow_sby";
    if (std::filesystem::is_regular_file(candidate, ignored))
        return candidate.string();
    return {};
}

SbyStats escalate(const std::vector<transport::Transport>& transports,
                  const std::map<irep_idt, irep_idt>& aliases,
                  const namespacet& ns,
                  const transport::ModuleSpecOptions& productTemplate,
                  const SbyOptions& options, VerdictMap& verdicts,
                  std::ostream& progress) {
    SbyStats stats;
    stats.solver = options.solver;
    if (!options.enabled) return stats;

    // WHAT LANDS WHERE, computed ONCE. The loop below needs, per escalated
    // row, the transport it belongs to and every transport at its instance;
    // finding either by scanning `transports' per row is a loop over
    // transports inside a loop over verdicts, which on a chip boundary is the
    // quadratic habit Agent.md rule 9 names and has cost four runs.
    std::map<std::string, const transport::Transport*> byKey;
    std::map<std::string, std::vector<const transport::Transport*>> byInstance;
    for (const auto& transport : transports) {
        if (transport.isResetContract) continue;
        byInstance[transport.instance].push_back(&transport);
        if (!veval::transport::isTier1(transport)) continue;
        byKey[veval::transport::proofKey(transport.instance,
                                         transport.property)] = &transport;
    }

    // One rendered product per distinct instance, reused by every landing on
    // it. The map holds the path, or an empty string for an instance whose
    // product could not be rendered -- so a failure is diagnosed once.
    std::map<std::string, std::string> productByInstance;

    std::ostringstream ladder;
    for (std::size_t i = 0; i < options.stages.size(); i++)
        ladder << (i == 0 ? "" : " -> ") << options.stages[i].mode << " d"
               << options.stages[i].depth;

    std::string capsError;
    const bool capsRepresentable = representableAdapterCaps(options, capsError);

    for (auto& [key, line] : verdicts) {
        // RULE 1. Ordinary candidates are unknown. The one explicit exception
        // is ProductProof's exact non-co-safety refusal: --escalate sby asks
        // the native helper to accept its supported response fragment. No
        // other unsupported/errored/retired row crosses this boundary.
        const bool livenessCandidate =
            isExplicitLivenessCandidate(line.status, line.detail);
        if (line.status != "unknown" && !livenessCandidate) continue;
        const auto reason = livenessCandidate
                                ? std::string(kResponseLivenessReason)
                                : escalationReason(line.detail);
        if (reason.empty()) continue;

        auto found = byKey.find(key);
        if (found == byKey.end()) continue;
        const auto& transport = *found->second;

        // Which populations this cell is counted in. `all' always; the
        // whole-design split as well when this is one of the chip-level
        // landings the in-process pass declines -- a SUBSET, never a second
        // population, so every outcome below bumps both through this one
        // helper rather than through two statements that could drift apart.
        const bool wholeDesignCell = reason == kWholeDesignReason;
        auto tally = [&](std::size_t SbyStats::Outcomes::*outcome) {
            detail::tallyOutcome(stats, wholeDesignCell, outcome);
        };

        tally(&SbyStats::Outcomes::considered);
        if (!capsRepresentable) {
            tally(&SbyStats::Outcomes::adapterFailed);
            line.detail += "; sby escalation refused: " + capsError;
            if (livenessCandidate) line.status = "unknown";
            progress << "adapter refused (" << capsError << ")\n";
            continue;
        }
        const auto tab = key.find('\t');
        const auto instance = key.substr(0, tab);
        const auto property =
            tab == std::string::npos ? std::string() : key.substr(tab + 1);
        // The label the product prints, which is the leaf of the dotted name
        // the boundary gave it -- the same rule the product's own label
        // follows, so the adapter can find the statement in the file.
        const auto label = property.substr(property.rfind('.') + 1);

        progress << "escalate " << property << " -> " << instance << " : "
                 << transport.module << "  [" << reason << "]  ";
        progress.flush();

        // The product for this instance, rendered into scratch. NOT the run's
        // own product: that one is written later, from the verdicts this pass
        // is still deciding. Same writer, same sentences, separate directory,
        // so what sby is asked is what the product prints.
        // `-' is the sentinel for "this instance's product could not be
        // written", so a failure is diagnosed once rather than retried for
        // every landing on the same instance.
        auto& productPath = productByInstance[instance];
        if (productPath == "-") {
            line.detail += "; sby escalation blocked: the one-instance product "
                           "for this instance could not be written (reported "
                           "above)";
            tally(&SbyStats::Outcomes::adapterFailed);
            // The same word every other adapter failure leaves (H7).
            if (livenessCandidate) line.status = "unknown";
            progress << "blocked (product)\n";
            continue;
        }
        if (productPath.empty()) {
            std::vector<transport::Transport> here;
            for (const auto* one : byInstance[instance]) here.push_back(*one);
            auto directory = std::filesystem::path(options.productDir) /
                             sanitized(instance);
            auto perInstance = productTemplate;
            perInstance.outDir = directory.string();
            // The discharge report does not exist yet -- it is computed from
            // the verdicts this pass is deciding -- and a null one is legal:
            // the assumed entries then print the sentence that names no
            // discharge site. Nothing the translator reads depends on it.
            perInstance.discharge = nullptr;
            transport::ModuleSpecStats written;
            try {
                std::filesystem::create_directories(directory);
                written = veval::transport::writeModuleSpecs(here, aliases, ns,
                                                             perInstance);
            } catch (const std::exception& error) {
                progress << "blocked (product: " << error.what() << ")\n";
                line.detail += "; sby escalation blocked: the one-instance "
                               "product could not be written: " +
                               std::string(error.what());
                tally(&SbyStats::Outcomes::adapterFailed);
                if (livenessCandidate) line.status = "unknown";
                productPath = "-";
                continue;
            }
            // THE NAME THE WRITER USED, asked of the writer.
            //
            // This line used to rebuild it as `module + "_spec.sv"', which is
            // the stem only for a module name that needs no sanitising and
            // has one instance. A specialised netlist name
            // (`rvv_backend$RvvCore.backend') is sanitised to
            // `rvv_backend_RvvCore_backend', and a module with several
            // instances gains a `__<instance>' component -- so on coral the
            // check below failed for a file that was sitting right there, and
            // 229 of 248 candidates were blocked by a filename. One instance
            // is one module here, so there is exactly one file; anything else
            // is a fact worth printing rather than a name worth guessing.
            if (written.specFiles.size() != 1) {
                progress << "blocked (" << written.specFiles.size()
                         << " product file(s) for this instance)\n";
                line.detail +=
                    "; sby escalation blocked: the writer produced " +
                    std::to_string(written.specFiles.size()) +
                    " specification file(s) for this instance, not one" +
                    (written.specFiles.empty()
                         ? " -- nothing carried here that a prover could be "
                           "handed"
                         : "");
                tally(&SbyStats::Outcomes::adapterFailed);
                if (livenessCandidate) line.status = "unknown";
                productPath = "-";
                continue;
            }
            productPath = written.specFiles.front();
        }
        std::error_code ignored;
        if (!std::filesystem::is_regular_file(productPath, ignored)) {
            progress << "blocked (product vanished: " << productPath << ")\n";
            line.detail +=
                "; sby escalation blocked: the product the writer reported, " +
                productPath + ", is not on disk";
            tally(&SbyStats::Outcomes::adapterFailed);
            if (livenessCandidate) line.status = "unknown";
            productPath = "-";
            continue;
        }

        auto cellDir = std::filesystem::path(options.workDir) /
                       sanitized(instance) / sanitized(label);
        std::filesystem::create_directories(cellDir, ignored);

        // The request. Flat, and written to a file rather than an argument
        // list, so the cell directory holds everything needed to reproduce
        // the run by hand.
        std::ostringstream request;
        request << "{\n"
                << "  \"product\": " << jsonString(productPath) << ",\n"
                << "  \"instance\": " << jsonString(instance) << ",\n"
                << "  \"property\": " << jsonString(property) << ",\n"
                << "  \"label\": " << jsonString(label) << ",\n"
                << "  \"module\": " << jsonString(transport.module) << ",\n"
                << "  \"work_dir\": " << jsonString(cellDir.string()) << ",\n"
                << "  \"design_files\": " << jsonArray(options.designFiles)
                << ",\n"
                << "  \"include_paths\": " << jsonArray(options.includePaths)
                << ",\n"
                << "  \"defines\": " << jsonArray(options.defines) << ",\n"
                << "  \"systemverilog\": "
                << (options.systemVerilog ? "true" : "false") << ",\n"
                << "  \"wall_limit_s\": "
                << static_cast<long>(options.wallLimitSeconds) << ",\n"
                << "  \"engines\": " << jsonString("smtbmc " + options.solver) << ",\n"
                << "  \"process_supervised\": true,\n"
                << "  \"cleanup_margin_s\": 30,\n"
                << "  \"address_space_bytes\": "
                << static_cast<long long>(static_cast<long double>(options.memoryGb) *
                                          1024.0L * 1024.0L * 1024.0L)
                << ",\n"
                << "  \"oss_cad_bin\": " << jsonString(options.ossCadBin)
                << ",\n"
                << "  \"in_process_status\": " << jsonString(line.status)
                << ",\n"
                << "  \"in_process_detail\": " << jsonString(line.detail)
                << ",\n"
                << "  \"selection_reason\": " << jsonString(reason) << ",\n"
                << "  \"stages\": [";
        for (std::size_t i = 0; i < options.stages.size(); i++)
            request << (i == 0 ? "" : ", ") << "["
                    << jsonString(options.stages[i].name) << ", "
                    << jsonString(options.stages[i].mode) << ", "
                    << options.stages[i].depth << "]";
        request << "]\n}\n";

        const auto requestPath = (cellDir / "request.json").string();
        try {
            veval::util::writeAtomic(requestPath, [&](std::ostream& file) {
                file << request.str();
            });
        } catch (const std::exception& error) {
            line.detail += "; sby escalation blocked: cannot publish request " +
                           requestPath + ": " + error.what();
            tally(&SbyStats::Outcomes::adapterFailed);
            progress << "adapter failed (cannot publish request: "
                     << error.what() << ")\n";
            if (livenessCandidate) line.status = "unknown";
            continue;
        }

        const double deadline =
            static_cast<double>(options.stages.size()) *
                (options.wallLimitSeconds + 60.0) +
            300.0;
        std::vector<std::string> adapterCommand{options.adapter, "cell", "--request", requestPath};
        // Explicit Python test doubles remain supported; the installed default
        // is the native consflow_sby executable next to veval.
        if (std::filesystem::path(options.adapter).extension() == ".py")
            adapterCommand.insert(adapterCommand.begin(), options.python);
        auto answer = runAdapter(adapterCommand, deadline);

        if (!answer.failure.empty()) {
            detail::recordAdapterFailure(answer, livenessCandidate, line,
                                         stats, wholeDesignCell, progress);
            continue;
        }

        const auto verdict = answer.fields["sby_verdict"];
        const auto detail = answer.fields["sby_detail"];
        const auto record = answer.fields["record"];
        const auto trace = answer.fields["trace"];
        const auto audit = answer.fields["audit"];
        const auto livenessAudit = answer.fields["liveness_audit"];

        // AND THE ADAPTER DOES NOT GET TO CERTIFY ITS OWN REFUTATION EITHER.
        //
        // The audit is reported as a SEPARATE field from the verdict, and this
        // tool accepts the word `refuted' only when that field says the
        // premises held on the trace. `refuted' with no audit field at all --
        // an older adapter, a stub, a crash between the FAIL and the
        // read-back, a future edit that forgets to emit it -- reads exactly
        // like `refuted-unaudited', because "nobody told me" and "nobody
        // checked" are the same evidence. Absence is the untrusted case by
        // construction: there is no spelling of this field that is missing AND
        // certifying.
        const bool auditCertifies = audit == "all-premises-hold";
        const bool untrustedRefutation =
            verdict == "DROPPED-PREMISE" || verdict == "refuted-unaudited" ||
            (verdict == "refuted" &&
             (!auditCertifies ||
              (!transport.monitor.isSafetyOnly() &&
               livenessAudit != "checked")));

        // WHAT THE ADAPTER'S WORD IS WORTH, in this tool's four. The mapping
        // is here and not in the adapter on purpose: it is the soundness
        // surface, and the thing being driven does not get to decide what its
        // own answer is worth.
        std::string status;
        std::string mapped;
        if (verdict == "proved-by-induction") {
            // Temporal induction is unbounded, which is the only reason this
            // may say `proved' at all. Every other rung of the ladder ends in
            // a bounded word or in no word.
            status = "proved";
            mapped = detail;
            tally(&SbyStats::Outcomes::proved);
        } else if (startsWith(verdict, "bounded-clean-to-K=")) {
            status = "bounded-clean";
            mapped = "k=" + verdict.substr(std::strlen("bounded-clean-to-K=")) +
                     "; " + detail;
            tally(&SbyStats::Outcomes::boundedClean);
        } else if (verdict == "refuted" && !untrustedRefutation) {
            // RULES 2 and 3, and the audit that discharges them is CHECKED
            // just above rather than assumed: the word arrives here only when
            // the adapter also reported that every premise witness was 1 in
            // every timeframe, and, for a liveness monitor, that the lasso
            // was checked. Testing `auditCertifies' alone here let a liveness
            // refutation with no lasso audit through, because the branch
            // below that withholds it was never reached. The outcome is
            // carried onto the line so the claim is readable rather than
            // trusted.
            status = "refuted";
            mapped = "counterexample, from sby-smtbmc-" + options.solver + "; " + detail;
            tally(&SbyStats::Outcomes::refuted);
        } else if (untrustedRefutation) {
            // A refutation this tool will not report. It stays `unknown', and
            // the reason names which guard fired -- including the case where
            // the adapter claimed a refutation and said nothing about the
            // premises, which is the one a reader would otherwise never learn
            // about.
            tally(&SbyStats::Outcomes::withheld);
            line.detail += "; sby escalation found a counterexample and it was "
                           "NOT TRUSTED (" + verdict + ": " + detail +
                           "; premise audit: " +
                           (audit.empty()
                                ? std::string("ABSENT -- the adapter reported "
                                              "none, which is read as "
                                              "unaudited")
                                : audit) +
                           ")";
            if (!transport.monitor.isSafetyOnly())
                line.detail += "; native lasso audit: " +
                               (livenessAudit.empty() ? "ABSENT" : livenessAudit);
            if (!record.empty()) line.detail += "; record: " + record;
            if (livenessCandidate) line.status = "unknown";
            progress << "withheld (" << verdict
                     << (audit.empty() ? ", no audit" : "") << ")\n";
            continue;
        } else if (verdict == "refused-by-translator") {
            // The native helper is the liveness whitelist. Keep a liveness
            // rejection distinct from an ordinary syntax/translation refusal;
            // neither reached a solver and neither is an undecided result.
            if (!transport.monitor.isSafetyOnly()) {
                tally(&SbyStats::Outcomes::refusedLiveness);
                line.detail +=
                    std::string("; sby escalation REFUSED: unsupported liveness ") +
                    "shape: " + detail;
            } else {
                tally(&SbyStats::Outcomes::refusedTranslator);
                line.detail += "; sby escalation REFUSED: " + detail;
            }
            if (!record.empty()) line.detail += "; record: " + record;
            // The row keeps its `unsupported': no engine ran, and rule 7 keeps
            // that word for a property no safety encoding carries and never
            // counts it undecided. (Rule 1's "uncertain attempt becomes
            // unknown" is about an attempt an engine actually made.)
            progress << (!transport.monitor.isSafetyOnly()
                             ? "refused (liveness)\n"
                             : "refused (translator)\n");
            continue;
        } else {
            // `blocked' is SBY or Yosys reporting ERROR, or cleanup that was
            // not confirmed: a failure of the adapter, counted as one so the
            // summary says what blocked the row (rule 8), not as undecided.
            tally(verdict == "blocked" ? &SbyStats::Outcomes::adapterFailed
                                       : &SbyStats::Outcomes::undecided);
            line.detail += "; sby escalation also failed: " + verdict +
                           (detail.empty() ? std::string() : " (" + detail + ")");
            if (!record.empty()) line.detail += "; record: " + record;
            if (livenessCandidate) line.status = "unknown";
            progress << verdict << "\n";
            continue;
        }

        // The row is rewritten, and everything that identifies the QUESTION is
        // carried over untouched: `content' and `environment' are the
        // fingerprints this run already computed, and an escalation asks the
        // same question of the same premises. Retirement therefore behaves
        // exactly as it does for an in-process verdict -- which is the whole
        // requirement.
        const auto previous = line.status;
        const auto previousDetail = line.detail;
        line.status = status;
        line.detail = "sby-smtbmc-" + options.solver + ": " + mapped +
                      "; escalated from " + previous + " (" + previousDetail +
                      ")";
        if (!audit.empty()) line.detail += "; premise audit: " + audit;
        if (!transport.monitor.isSafetyOnly())
            line.detail += "; native lasso audit: " +
                           (livenessAudit.empty() ? "ABSENT" : livenessAudit);
        if (!record.empty()) line.detail += "; record: " + record;
        if (status == "refuted" && !trace.empty()) {
            line.trace = trace;
            line.detail += "; trace: " + trace;
        }
        line.engine = "sby-smtbmc-" + options.solver;
        line.escalatedFrom = previous;

        progress << line.status << " (" << verdict << ")\n";
    }

    return stats;
}

void writeEngineSplit(const VerdictMap& verdicts, const SbyStats& stats,
                      std::ostream& out) {
    std::size_t inProcess = 0, escalated = 0;
    std::map<std::string, std::size_t> byEngineStatus;
    for (const auto& [key, line] : verdicts) {
        (void)key;
        if (line.status == "unknown") continue;
        // AND `assume-only' IS NOT A DECISION EITHER. It is the word for a
        // landing that was never a proof obligation (prove/ProductProof.cpp),
        // so counting it here would move the pollution the word was created
        // to remove out of the undecided column and into "decided
        // in-process". Its own bucket is printed by the proving pass.
        // NEITHER IS `unsupported' (a non-verdict) NOR `bounded-clean' (an
        // answer to a bounded question, not a decision either way): both
        // keep their own bucket in the per-status list below and stay out
        // of the "decided" numbers (rule 7).
        const bool decision = line.status == "proved" || line.status == "refuted";
        if (line.status == "assume-only") continue;
        if (decision) {
            if (line.engine.empty())
                inProcess++;
            else
                escalated++;
        }
        byEngineStatus[(line.engine.empty() ? std::string("in-process")
                                            : line.engine) +
                       " " + line.status]++;
    }

    // TWO DENOMINATORS, NEVER ONE. The two engines answer different encodings
    // of the same obligation -- three-axis disclosure: encoding, algorithm,
    // solver -- so a single "N decided" would be a number with no meaning.
    out << "engine split: " << inProcess
        << " decided in-process, " << escalated
        << " decided by sby-smtbmc-" << stats.solver << " after escalation";
    if (!byEngineStatus.empty()) {
        out << " --";
        bool first = true;
        for (const auto& [what, count] : byEngineStatus) {
            out << (first ? " " : ", ") << count << " " << what;
            first = false;
        }
    }
    out << "\n";
    // The outcome split for one population, in the words the paper quotes.
    // Written once and called twice, so the whole-design line and the total
    // line can never come to mean different things by one of them being
    // edited.
    auto outcomes = [&out](const SbyStats::Outcomes& counted) {
        out << counted.considered << " landing(s) considered -- "
            << counted.proved << " proved, " << counted.refuted << " refuted, "
            << counted.boundedClean << " bounded-clean, " << counted.withheld
            << " refutation(s) WITHHELD by the premise audit, "
            << counted.refusedLiveness << " refused as liveness, "
            << counted.refusedTranslator << " refused by the translator, "
            << counted.undecided << " still undecided, "
            << counted.adapterFailed << " adapter failure(s)\n";
    };

    out << "sby escalation: ";
    outcomes(stats.all);
    // THE CHIP-LEVEL CELLS, ON THEIR OWN LINE (ruling, Leiqi, 2026-08-10).
    // These are the landings the in-process pass declines as out of scope and
    // the escalation now offers anyway, which is the comparison the paper
    // reports; they are already inside the totals above, and the line says so
    // rather than leaving a reader to add or subtract. Printed only when
    // there are any, so a run with none prints byte for byte what it printed
    // before the ruling.
    if (stats.wholeDesign.considered != 0) {
        out << "sby escalation, whole-design landings (a subset of the above; "
               "not attempted in-process -- a monolithic proof is not this "
               "tool's obligation, and is exactly what an external engine is "
               "the comparison for): ";
        outcomes(stats.wholeDesign);
    }
}

}  // namespace prove
}  // namespace veval
