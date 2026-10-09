#include "../util/JsonEscape.h"
#include "SbyEngine.h"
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
#include <cstdlib>
#include <cstring>
#include <filesystem>
#include <fstream>
#include <map>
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
    // The narrow exception's own prefix: the whole design WAS attempted here
    // because it is the property's only landing, so an engine did give up.
    if (low.find("only landing") != std::string::npos)
        return "sole-landing-attempted";
    if (low.find("memory cap") != std::string::npos) return "memory";
    if (low.find("timeout") != std::string::npos) return "timeout";
    return {};
}

// --- the adapter call --------------------------------------------------------

struct AdapterResult {
    bool ran = false;              // the adapter started and exited
    int exitStatus = -1;
    bool timedOut = false;
    std::map<std::string, std::string> fields;
    std::string failure;           // why `ran' is false, or the exit was not 0
};

class ScopedFd {
public:
    explicit ScopedFd(int fd = -1) : fd_(fd) {}
    ~ScopedFd() { closeNow(); }
    ScopedFd(const ScopedFd&) = delete;
    ScopedFd& operator=(const ScopedFd&) = delete;
    int get() const { return fd_; }
    void closeNow() {
        if (fd_ >= 0) {
            close(fd_);
            fd_ = -1;
        }
    }

private:
    int fd_;
};

// Owns the child until waitpid reaps it. In particular, waitid(WNOWAIT)
// observes exit without releasing the PID/session identity, so we can tear
// down descendants before that identifier can be reused.
class AdapterChild {
public:
    explicit AdapterChild(pid_t pid) : pid_(pid) {}
    ~AdapterChild() { cleanup(nullptr, nullptr); }
    AdapterChild(const AdapterChild&) = delete;
    AdapterChild& operator=(const AdapterChild&) = delete;

    void ownsProcessSession(bool value) { sessionOwned_ = value; }
    bool leaderOwned() const { return leaderOwned_; }
    bool cleanupAttempted() const { return cleanupAttempted_; }
    void loseOwnership() { leaderOwned_ = false; }

    bool signal(int signalNumber, std::string& error) const {
        if (!leaderOwned_) return false;
        if (sessionOwned_)
            return veval::util::signalSession(pid_, signalNumber, error);
        const int rc = kill(pid_, signalNumber);
        if (rc < 0 && errno != ESRCH) {
            error = std::string("signal adapter child: ") + std::strerror(errno);
            return false;
        }
        return rc == 0 || errno == ESRCH;
    }

    bool reap(int* status) {
        int localStatus = 0;
        pid_t waited;
        do {
            waited = waitpid(pid_, &localStatus, 0);
        } while (waited < 0 && errno == EINTR);
        if (waited == pid_) {
            leaderOwned_ = false;
            if (status) *status = localStatus;
            return true;
        }
        if (waited < 0 && errno == ECHILD) leaderOwned_ = false;
        return false;
    }

    bool cleanup(int* status, std::string* failure) noexcept {
        if (!leaderOwned_) return false;
        if (cleanupAttempted_) {
            if (failure) {
                try { *failure = "session cleanup was already attempted and remains unconfirmed"; }
                catch (...) {}
            }
            return false;
        }
        cleanupAttempted_ = true;
        try {
            std::string error;
            std::string problems;
            const auto cleanupEnd = std::chrono::steady_clock::now() +
                                    std::chrono::seconds(30);
            if (sessionOwned_) {
                if (!signal(SIGTERM, error))
                    veval::util::process_session_detail::appendError(problems, error);
                const auto graceEnd = std::min(
                    cleanupEnd, std::chrono::steady_clock::now() +
                                    std::chrono::milliseconds(10));
                while (std::chrono::steady_clock::now() < graceEnd) {
                    std::size_t active = 0;
                    if (!veval::util::inspectSession(pid_, active, error))
                        veval::util::process_session_detail::appendError(problems, error);
                    else if (active == 0) break;
                    const auto left = std::chrono::duration_cast<
                        std::chrono::microseconds>(graceEnd -
                                                   std::chrono::steady_clock::now()).count();
                    if (left > 0)
                        usleep(static_cast<useconds_t>(std::min<std::int64_t>(left, 20000)));
                }
                while (std::chrono::steady_clock::now() < cleanupEnd) {
                    std::size_t active = 0;
                    if (!veval::util::inspectSession(pid_, active, error)) {
                        veval::util::process_session_detail::appendError(problems, error);
                        if (!signal(SIGKILL, error))
                            veval::util::process_session_detail::appendError(problems, error);
                    } else if (active == 0) break;
                    else if (!signal(SIGKILL, error))
                        veval::util::process_session_detail::appendError(problems, error);
                    usleep(20000);
                }
                std::size_t active = 0;
                const bool finalKnown = veval::util::inspectSession(pid_, active, error);
                if (!finalKnown)
                    veval::util::process_session_detail::appendError(problems, error);
                else if (active != 0)
                    veval::util::process_session_detail::appendError(
                        problems, "active members remain in owned session after cleanup deadline");
                if (!finalKnown || active != 0) {
                    // Retain the unreaped leader as the session ownership token.
                    // Its private group is a best-effort signal, not proof that
                    // members in other groups were cleaned.
                    ::kill(-pid_, SIGKILL);
                    ::kill(pid_, SIGKILL);
                    if (failure) *failure = problems;
                    return false;
                }
            } else {
                signal(SIGTERM, error);
                usleep(10000);
                if (!signal(SIGKILL, error))
                    veval::util::process_session_detail::appendError(problems, error);
            }
            int ignored = 0;
            if (!reap(status ? status : &ignored))
                veval::util::process_session_detail::appendError(
                    problems, "waitpid failed during adapter cleanup");
            if (!problems.empty()) {
                if (failure) *failure = problems;
                return false;
            }
            return true;
        } catch (...) {
            // Never allow cleanup allocation/formatting errors to terminate
            // during stack unwinding. Keep the still-owned direct child safe.
            if (leaderOwned_) {
                if (sessionOwned_) ::kill(-pid_, SIGKILL);
                ::kill(pid_, SIGKILL);
            }
            if (failure) {
                try { *failure = "exception during adapter process cleanup"; }
                catch (...) {}
            }
        }
        return false;
    }

private:
    pid_t pid_;
    bool sessionOwned_ = false;
    bool leaderOwned_ = true;
    bool cleanupAttempted_ = false;
};

std::string unescapeField(const std::string& text) {
    std::string out;
    for (std::size_t i = 0; i < text.size(); i++) {
        if (text[i] == '\\' && i + 1 < text.size()) {
            char next = text[++i];
            out += next == 'n' ? '\n' : next;
            continue;
        }
        out += text[i];
    }
    return out;
}

// Run the adapter, collect its stdout, and stop waiting after `deadline'.
//
// Its own session, so cleanup reaches the whole tree even when SBY changes a
// descendant's process group. Killing only the interpreter would leave a
// solver running. The adapter caps each sby stage by itself; this deadline
// exists so that a hung ADAPTER cannot hang the run, and is generous rather
// than tight.
AdapterResult runAdapter(const std::vector<std::string>& argv,
                         double deadlineSeconds) {
    AdapterResult result;

    int pipeFds[2];
    if (pipe(pipeFds) != 0) {
        result.failure = "cannot create a pipe to the sby adapter";
        return result;
    }
    int groupFds[2];
    if (pipe(groupFds) != 0) {
        close(pipeFds[0]);
        close(pipeFds[1]);
        result.failure = "cannot create the sby adapter process-group handshake";
        return result;
    }
    int ackFds[2];
    if (socketpair(AF_UNIX, SOCK_STREAM, 0, ackFds) != 0) {
        close(pipeFds[0]);
        close(pipeFds[1]);
        close(groupFds[0]);
        close(groupFds[1]);
        result.failure = "cannot create the sby adapter ownership acknowledgement";
        return result;
    }
    ScopedFd outputRead(pipeFds[0]);
    ScopedFd outputWrite(pipeFds[1]);
    ScopedFd groupRead(groupFds[0]);
    ScopedFd groupWrite(groupFds[1]);
    ScopedFd ackRead(ackFds[0]);
    ScopedFd ackWrite(ackFds[1]);
    const int readFlags = fcntl(pipeFds[0], F_GETFL, 0);
    if (readFlags < 0 || fcntl(pipeFds[0], F_SETFL, readFlags | O_NONBLOCK) < 0) {
        result.failure = "cannot make the sby adapter output pipe nonblocking";
        return result;
    }

    std::vector<char*> raw;
    raw.reserve(argv.size() + 1);
    for (const auto& argument : argv)
        raw.push_back(const_cast<char*>(argument.c_str()));
    raw.push_back(nullptr);

    const auto started = std::chrono::steady_clock::now();
    const auto budget = std::chrono::duration_cast<
        std::chrono::steady_clock::duration>(
            std::chrono::duration<double>(std::max(0.0, deadlineSeconds)));
    const auto deadline = started + budget;

    pid_t child = fork();
    if (child < 0) {
        result.failure = "cannot fork for the sby adapter";
        return result;
    }
    if (child == 0) {
        groupRead.closeNow();
        ackWrite.closeNow();
        const int session = setsid();
        // The adapter owns and cleans descendants by SID, including SBY
        // grandchildren that create their own process groups. Fail closed if
        // this child cannot establish a private session; a private PGID alone
        // is not enough to make that ownership claim.
        const bool ownsSession = session >= 0;
        char groupReady = ownsSession ? '1' : '0';
        ssize_t sent;
        do {
            sent = write(groupWrite.get(), &groupReady, 1);
        } while (sent < 0 && errno == EINTR);
        groupWrite.closeNow();
        if (sent != 1 || groupReady != '1') _exit(126);
        char acknowledged = 0;
        ssize_t acked;
        do {
            acked = read(ackRead.get(), &acknowledged, 1);
        } while (acked < 0 && errno == EINTR);
        ackRead.closeNow();
        if (acked != 1 || acknowledged != '1') _exit(126);
        if (dup2(outputWrite.get(), STDOUT_FILENO) < 0) _exit(126);
        outputRead.closeNow();
        outputWrite.closeNow();
        execvp(raw[0], raw.data());
        _exit(127);
    }
    outputWrite.closeNow();
    groupWrite.closeNow();
    ackRead.closeNow();
    AdapterChild life(child);

    const auto remainingMs = [&]() -> int {
        const auto now = std::chrono::steady_clock::now();
        if (now >= deadline) return 0;
        const auto ms = std::chrono::duration_cast<std::chrono::milliseconds>(
            deadline - now).count();
        return static_cast<int>(std::min<std::int64_t>(ms, 100));
    };
    bool ownsProcessSession = false;
    char groupReady = 0;
    for (;;) {
        struct pollfd waiting {groupRead.get(), POLLIN | POLLHUP | POLLERR, 0};
        int ready = poll(&waiting, 1, remainingMs());
        if (ready < 0 && errno == EINTR) continue;
        if (ready < 0) {
            result.failure = "poll failed during the sby process-group handshake";
            break;
        }
        if (ready == 0) {
            if (std::chrono::steady_clock::now() < deadline) continue;
            result.timedOut = true;
            result.failure = "the sby adapter did not start before its deadline";
            break;
        }
        if (waiting.revents & POLLNVAL) {
            result.failure = "invalid pipe during the sby process-group handshake";
            break;
        }
        ssize_t got;
        do {
            got = read(groupRead.get(), &groupReady, 1);
        } while (got < 0 && errno == EINTR);
        if (got == 1) ownsProcessSession = groupReady == '1';
        if (got != 1 || !ownsProcessSession) {
            result.failure = got == 1
                ? "cannot create an owned process session for the sby adapter"
                : "the sby adapter exited before creating its process session";
        }
        break;
    }
    groupRead.closeNow();
    if (ownsProcessSession) {
        std::string probeError;
        if (!veval::util::probePidfd(child, child, probeError)) {
            result.failure = "pidfd session cleanup unavailable before adapter exec: " + probeError;
            ownsProcessSession = false;
        } else {
            char acknowledged = '1';
            struct iovec payload {&acknowledged, 1};
            struct msghdr message {};
            message.msg_iov = &payload;
            message.msg_iovlen = 1;
            ssize_t sent;
            do {
                sent = sendmsg(ackWrite.get(), &message, MSG_NOSIGNAL);
            } while (sent < 0 && errno == EINTR);
            if (sent != 1)
                result.failure = "cannot acknowledge ownership of the sby adapter session";
        }
    }
    ackWrite.closeNow();
    life.ownsProcessSession(ownsProcessSession);

    if (!ownsProcessSession) {
        // If setsid failed, signal only the direct child. The adapter never
        // execs without the private session ownership contract.
        int status = 0;
        std::string cleanupError;
        const bool reaped = life.cleanup(&status, &cleanupError);
        if (!reaped && result.failure.empty())
            result.failure = "cannot reap ungrouped sby adapter: " + cleanupError;
        outputRead.closeNow();
        result.exitStatus = reaped && WIFEXITED(status)
                                ? WEXITSTATUS(status) : -1;
        return result;
    }

    std::string output;
    int status = 0;
    bool statusKnown = false;
    bool childExited = false;
    bool outputEof = false;
    bool ioFailed = false;
    auto drainOutput = [&]() -> bool {
        char buffer[4096];
        for (;;) {
            // A continuously-writing child must not keep this drain loop
            // alive past the same absolute deadline used by poll/waitid.
            if (std::chrono::steady_clock::now() >= deadline) {
                result.timedOut = true;
                return false;
            }
            ssize_t got = read(outputRead.get(), buffer, sizeof(buffer));
            if (got > 0) {
                output.append(buffer, static_cast<std::size_t>(got));
                continue;
            }
            if (got == 0) {
                outputEof = true;
                return true;
            }
            if (errno == EINTR) continue;
            if (errno == EAGAIN || errno == EWOULDBLOCK) return true;
            result.failure = "read failed while collecting sby adapter output";
            ioFailed = true;
            return false;
        }
    };

    try {
        for (;;) {
            if (std::chrono::steady_clock::now() >= deadline) {
                result.timedOut = true;
                break;
            }

            siginfo_t info {};
            int waited = waitid(P_PID, static_cast<id_t>(child), &info,
                                WEXITED | WNOHANG | WNOWAIT);
            if (waited < 0) {
                if (errno == EINTR) continue;
                if (errno == ECHILD) {
                    life.loseOwnership();
                    result.failure = "waitid reports the sby child was already reaped";
                } else {
                    result.failure = "waitid failed while waiting for the sby adapter";
                }
                ioFailed = true;
                break;
            }
            childExited = info.si_pid == child;
            if (childExited) {
                // Drain all bytes already written before terminating any
                // successful adapter's remaining descendants.
                if (!drainOutput()) break;
                if (life.leaderOwned()) {
                    std::string cleanupError;
                    const bool cleaned = life.cleanup(&status, &cleanupError);
                    statusKnown = cleaned || !life.leaderOwned();
                    if (!cleaned) {
                        result.failure = "cannot clean the sby adapter session: " + cleanupError;
                        ioFailed = true;
                    }
                    if (!ioFailed && !drainOutput()) ioFailed = true;
                }
                break;
            }

            if (outputEof) {
                // EOF does not prove the leader exited. Wait briefly on the
                // same absolute deadline rather than spinning.
                poll(nullptr, 0, std::min(remainingMs(), 20));
                continue;
            }
            struct pollfd waiting {outputRead.get(),
                                   POLLIN | POLLHUP | POLLERR, 0};
            int ready = poll(&waiting, 1, remainingMs());
            if (ready < 0 && errno == EINTR) continue;
            if (ready < 0 || (ready > 0 && (waiting.revents & POLLNVAL))) {
                result.failure = "poll failed while reading the sby adapter";
                ioFailed = true;
                break;
            }
            if (ready > 0 && !drainOutput()) break;
        }
    } catch (const std::exception&) {
        result.failure = "exception while collecting sby adapter output";
        ioFailed = true;
    } catch (...) {
        result.failure = "unknown exception while collecting sby adapter output";
        ioFailed = true;
    }

    if (result.timedOut || ioFailed) {
        // The guard keeps the leader unreaped until this owned group has been
        // signalled. If waitid returned ECHILD, loseOwnership() prevents any
        // signal using a PID/PGID that could already have been reused.
        if (life.leaderOwned() && !life.cleanupAttempted()) {
            std::string cleanupError;
            const bool cleaned = life.cleanup(&status, &cleanupError);
            statusKnown = cleaned || !life.leaderOwned();
            if (!cleaned) {
                try {
                    if (result.failure.empty())
                        result.failure = "cannot clean the sby adapter session: " + cleanupError;
                    else
                        result.failure += "; cleanup failed: " + cleanupError;
                } catch (...) {}
            }
        }
    }
    outputRead.closeNow();

    result.ran = true;
    result.exitStatus = statusKnown && WIFEXITED(status) ? WEXITSTATUS(status) : -1;

    try {
        std::istringstream lines(output);
        std::string line;
        while (std::getline(lines, line)) {
            auto tab = line.find('\t');
            if (tab == std::string::npos) continue;
            result.fields[line.substr(0, tab)] = unescapeField(line.substr(tab + 1));
        }
    } catch (...) {
        if (result.failure.empty())
            result.failure = "exception while parsing sby adapter output";
    }

    if (result.timedOut) {
        if (result.failure.empty())
            result.failure = "the sby adapter did not return within its deadline";
        else if (result.failure.find("deadline") == std::string::npos)
            result.failure += "; adapter deadline exceeded";
    }
    else if (result.failure.empty() && result.exitStatus != 0)
        result.failure = "the sby adapter exited " +
                         std::to_string(result.exitStatus);
    else if (result.failure.empty() &&
             result.fields.find("sby_verdict") == result.fields.end())
        result.failure = "the sby adapter answered nothing";
    return result;
}

}  // namespace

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
        binary.parent_path().parent_path() / "scripts" / "sby_engine.py";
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
            stats.all.*outcome += 1;
            if (wholeDesignCell) stats.wholeDesign.*outcome += 1;
        };

        tally(&SbyStats::Outcomes::considered);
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
                << "  \"process_supervised\": true,\n"
                << "  \"cleanup_margin_s\": 30,\n"
                << "  \"address_space_bytes\": "
                << static_cast<long long>(options.memoryGb * 1024.0 * 1024.0 *
                                          1024.0)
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
        {
            std::ofstream file(requestPath);
            file << request.str();
        }

        const double deadline =
            static_cast<double>(options.stages.size()) *
                (options.wallLimitSeconds + 60.0) +
            300.0;
        auto answer = runAdapter(
            {options.python, options.adapter, "cell", "--request", requestPath},
            deadline);

        if (!answer.failure.empty()) {
            tally(&SbyStats::Outcomes::adapterFailed);
            line.detail += "; sby escalation failed: " + answer.failure;
            if (livenessCandidate) line.status = "unknown";
            progress << "adapter failed (" << answer.failure << ")\n";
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
        } else if (verdict == "refuted" && auditCertifies) {
            // RULES 2 and 3, and the audit that discharges them is CHECKED
            // just above rather than assumed: the word arrives here only when
            // the adapter also reported that every premise witness was 1 in
            // every timeframe. The outcome is carried onto the line so the
            // claim is readable rather than trusted.
            status = "refuted";
            mapped = "counterexample, from sby-smtbmc-boolector; " + detail;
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
            if (livenessCandidate) line.status = "unknown";
            progress << (!transport.monitor.isSafetyOnly()
                             ? "refused (liveness)\n"
                             : "refused (translator)\n");
            continue;
        } else {
            tally(&SbyStats::Outcomes::undecided);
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
        line.detail = "sby-smtbmc-boolector: " + mapped +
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
        line.engine = "sby-smtbmc-boolector";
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
        if (line.status == "assume-only") continue;
        if (line.engine.empty())
            inProcess++;
        else
            escalated++;
        byEngineStatus[(line.engine.empty() ? std::string("in-process")
                                            : line.engine) +
                       " " + line.status]++;
    }

    // TWO DENOMINATORS, NEVER ONE. The two engines answer different encodings
    // of the same obligation -- three-axis disclosure: encoding, algorithm,
    // solver -- so a single "N decided" would be a number with no meaning.
    out << "engine split: " << inProcess
        << " decided in-process, " << escalated
        << " decided by sby-smtbmc-boolector after escalation";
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
