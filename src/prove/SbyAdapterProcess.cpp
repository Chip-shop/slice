#include "../util/Platform.h"
#include "SbyAdapterProcess.h"
#include "../util/ChildProcess.h"
#include "../util/ProcessSession.h"
#include <cstdint>
#include <algorithm>
#include <cerrno>
#include <chrono>
#include <cmath>
#include <cstdio>
#include <cstring>
#include <fcntl.h>
#include <poll.h>
#include <signal.h>
#include <sstream>
#include <sys/socket.h>
#include <sys/uio.h>
#include <sys/wait.h>
#include <unistd.h>
namespace veval::prove::detail {
namespace {
// Cleanup covers descendants that remain in this private SID, including
// descendants that change process groups. A descendant that deliberately
// calls setsid() leaves this boundary and is not covered by the guarantee.
int realPoll(pollfd* fds,nfds_t count,int timeout) { return ::poll(fds,count,timeout); }
std::chrono::steady_clock::time_point realNow() { return std::chrono::steady_clock::now(); }
ssize_t realRead(int fd,void* data,size_t size) { return ::read(fd,data,size); }
int realWaitid(idtype_t type,id_t id,siginfo_t* info,int options) { return ::waitid(type,id,info,options); }
ssize_t realSendmsg(int fd,const msghdr* msg,int flags) { return ::sendmsg(fd,msg,flags); }
bool realProbe(pid_t pid,pid_t sid,std::string& error) { return veval::util::probePidfd(pid,sid,error); }
bool realSignal(pid_t sid,int signal,std::string& error) { return veval::util::signalSession(sid,signal,error); }
bool realInspect(pid_t sid,std::size_t& active,std::string& error) { return veval::util::inspectSession(sid,active,error); }
std::chrono::steady_clock::duration realCleanupWindow() {
    return std::chrono::seconds(30);
}
class ScopedFd {
public:
 explicit ScopedFd(int fd=-1):fd_(fd){} ~ScopedFd(){closeNow();}
 ScopedFd(const ScopedFd&)=delete; ScopedFd& operator=(const ScopedFd&)=delete;
 int get() const{return fd_;}
 void closeNow(){if(fd_>=0){::close(fd_);fd_=-1;}}
private:int fd_;
};

// A failed inventory keeps its session leader unreaped so its PID/SID cannot
// be reused while cleanup is uncertain. One run escalates each eligible row
// at most once, so the retained list is bounded by the number of eligible
// verdict rows in that run (one pid_t per unresolved row).
class PendingSessionRegistry {
public:
    ~PendingSessionRegistry() {
        retry(std::chrono::milliseconds(250));
        if (!sessions_.empty()) {
            char message[192];
            const int size = std::snprintf(
                message, sizeof(message),
                "sby adapter: %zu session leader(s) remain unconfirmed after the bounded exit cleanup; process exit will reparent them\n",
                sessions_.size());
            if (size > 0)
                (void)::write(STDERR_FILENO, message,
                              std::min<std::size_t>(size, sizeof(message) - 1));
        }
    }

    void retain(pid_t sid) {
        if (std::find(sessions_.begin(), sessions_.end(), sid) == sessions_.end())
            sessions_.push_back(sid);
    }

    void retry(std::chrono::steady_clock::duration budget) noexcept {
        try {
            const auto end = std::chrono::steady_clock::now() + budget;
            while (!sessions_.empty() && std::chrono::steady_clock::now() < end) {
                bool progress = false;
                for (auto it = sessions_.begin(); it != sessions_.end();) {
                    if (std::chrono::steady_clock::now() >= end) break;
                    siginfo_t info{};
                    if (::waitid(P_PID, static_cast<id_t>(*it), &info,
                                 WEXITED | WNOHANG | WNOWAIT) < 0) {
                        if (errno == ECHILD) {
                            it = sessions_.erase(it);
                            progress = true;
                        } else ++it;
                        continue;
                    }
                    std::size_t active = 0;
                    std::string error;
                    if (veval::util::inspectSession(*it, active, error) &&
                        active == 0) {
                        int status = 0;
                        pid_t reaped;
                        do { reaped = ::waitpid(*it, &status, WNOHANG); }
                        while (reaped < 0 && errno == EINTR);
                        if (reaped == *it || (reaped < 0 && errno == ECHILD)) {
                            it = sessions_.erase(it);
                            progress = true;
                            continue;
                        }
                    } else {
                        // waitid above confirms this PID remains our child;
                        // signalSession then validates the retained SID and
                        // member identities again before each pidfd signal.
                        (void)veval::util::signalSession(*it, SIGKILL, error);
                    }
                    ++it;
                }
                if (std::chrono::steady_clock::now() >= end || sessions_.empty())
                    break;
                if (!progress) ::usleep(10000);
            }
        } catch (...) {
            // Exit cleanup is bounded and best effort. Unconfirmed IDs remain
            // unreaped until process exit, when the kernel reparents them.
        }
    }

private:
    // runAdapter is called serially by the single-threaded escalation loop.
    std::vector<pid_t> sessions_;
};

PendingSessionRegistry& pendingSessions() {
    static PendingSessionRegistry registry;
    return registry;
}
void retainPendingNoexcept(pid_t sid) noexcept {
    try { pendingSessions().retain(sid); }
    catch (...) {}
}

class AdapterChild {
public:
    AdapterChild(pid_t pid, const AdapterOps& ops) : pid_(pid), ops_(ops) {}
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
            return ops_.signalSessionCall(pid_, signalNumber, error);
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
                                    ops_.cleanupWindow();
            if (sessionOwned_) {
                if (!signal(SIGTERM, error))
                    veval::util::process_session_detail::appendError(problems, error);
                const auto graceEnd = std::min(
                    cleanupEnd, std::chrono::steady_clock::now() +
                                    std::chrono::milliseconds(10));
                while (std::chrono::steady_clock::now() < graceEnd) {
                    std::size_t active = 0;
                    if (!ops_.inspectSessionCall(pid_, active, error))
                        veval::util::process_session_detail::appendError(problems, error);
                    else if (active == 0) break;
                    const auto left = std::chrono::duration_cast<std::chrono::microseconds>(
                        graceEnd - std::chrono::steady_clock::now()).count();
                    if (left > 0)
                        usleep(static_cast<useconds_t>(std::min<std::int64_t>(left, 20000)));
                }
                while (std::chrono::steady_clock::now() < cleanupEnd) {
                    std::size_t active = 0;
                    if (!ops_.inspectSessionCall(pid_, active, error)) {
                        veval::util::process_session_detail::appendError(problems, error);
                        if (!signal(SIGKILL, error))
                            veval::util::process_session_detail::appendError(problems, error);
                    } else if (active == 0) break;
                    else if (!signal(SIGKILL, error))
                        veval::util::process_session_detail::appendError(problems, error);
                    usleep(20000);
                }
                std::size_t active = 0;
                const bool finalKnown = ops_.inspectSessionCall(pid_, active, error);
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
                    retainPendingNoexcept(pid_);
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
                // Any incomplete/failed sweep is intentionally fail-closed,
                // even if a later complete inventory is empty. It may have
                // missed a member during the failed observation window.
                if (sessionOwned_ && leaderOwned_)
                    retainPendingNoexcept(pid_);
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
                if (sessionOwned_) retainPendingNoexcept(pid_);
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
    const AdapterOps& ops_;
    bool sessionOwned_ = false;
    bool leaderOwned_ = true;
    bool cleanupAttempted_ = false;
};

std::string unescapeField(const std::string& text) {
    std::string out;
    for (std::size_t i=0;i<text.size();i++) {
        if(text[i]=='\\'&&i+1<text.size()){char next=text[++i];out+=next=='n'?'\n':next;continue;}
        out+=text[i];
    }
    return out;
}
} // namespace

AdapterOps systemAdapterOps() {
    AdapterOps ops;
    ops.now=realNow;
    ops.cleanupWindow=realCleanupWindow;
    ops.pollCall=realPoll; ops.readCall=realRead; ops.waitidCall=realWaitid;
    ops.sendmsgCall=realSendmsg; ops.probePidfdCall=realProbe;
    ops.signalSessionCall=realSignal; ops.inspectSessionCall=realInspect;
    return ops;
}

AdapterResult runAdapter(const std::vector<std::string>& argv,
                         double deadlineSeconds, const AdapterOps* injectedOps) {
    AdapterOps ops = systemAdapterOps();
    if (injectedOps) {
        if (injectedOps->now) ops.now=injectedOps->now;
        if (injectedOps->cleanupWindow) ops.cleanupWindow=injectedOps->cleanupWindow;
        if (injectedOps->pollCall) ops.pollCall=injectedOps->pollCall;
        if (injectedOps->readCall) ops.readCall=injectedOps->readCall;
        if (injectedOps->waitidCall) ops.waitidCall=injectedOps->waitidCall;
        if (injectedOps->sendmsgCall) ops.sendmsgCall=injectedOps->sendmsgCall;
        if (injectedOps->probePidfdCall) ops.probePidfdCall=injectedOps->probePidfdCall;
        if (injectedOps->signalSessionCall) ops.signalSessionCall=injectedOps->signalSessionCall;
        if (injectedOps->inspectSessionCall) ops.inspectSessionCall=injectedOps->inspectSessionCall;
    }
    AdapterResult result;

    if (!std::isfinite(deadlineSeconds) || deadlineSeconds < 0) {
        result.failure = "sby adapter deadline must be finite and nonnegative";
        return result;
    }
    std::string childError;
    if (!veval::util::ensureWaitableChildren(childError)) {
        result.failure = "sby adapter cannot own child wait status: " + childError;
        return result;
    }
    pendingSessions().retry(std::chrono::milliseconds(100));

    int pipeFds[2];
    if (veval::util::closeOnExecPair(pipeFds, false) != 0) {
        result.failure = "cannot create a close-on-exec pipe to the sby adapter";
        return result;
    }
    int groupFds[2];
    if (veval::util::closeOnExecPair(groupFds, false) != 0) {
        close(pipeFds[0]);
        close(pipeFds[1]);
        result.failure = "cannot create the sby adapter process-group handshake";
        return result;
    }
    int ackFds[2];
    if (veval::util::closeOnExecPair(ackFds, true) != 0) {
        close(pipeFds[0]);
        close(pipeFds[1]);
        close(groupFds[0]);
        close(groupFds[1]);
        result.failure = "cannot create the sby adapter ownership acknowledgement";
        return result;
    }
    std::string descriptorError;
    bool descriptorsMoved = true;
    for (int* pair : {pipeFds, groupFds, ackFds}) {
        for (int index = 0; index < 2; ++index) {
            if (!veval::util::moveAboveStandardDescriptors(
                    pair[index], descriptorError,
                    "sby adapter internal descriptor")) {
                descriptorsMoved = false;
                break;
            }
        }
        if (!descriptorsMoved) break;
    }
    if (!descriptorsMoved) {
        close(pipeFds[0]); close(pipeFds[1]);
        close(groupFds[0]); close(groupFds[1]);
        close(ackFds[0]); close(ackFds[1]);
        result.failure = descriptorError;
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

    const auto started = ops.now();
    const auto remaining = std::chrono::steady_clock::time_point::max() - started;
    using Clock = std::chrono::steady_clock;
    using Rep = Clock::duration::rep;
    const long double requestedTicks =
        static_cast<long double>(deadlineSeconds) *
        static_cast<long double>(Clock::period::den) /
        static_cast<long double>(Clock::period::num);
    const long double availableTicks = static_cast<long double>(remaining.count());
    Clock::time_point deadline = Clock::time_point::max();
    // Compare integer tick capacity in long double before converting; a
    // duration<double> comparison loses several ticks near the ~292-year
    // limit and can let the subsequent time_point addition overflow.
    if (std::isfinite(requestedTicks) && requestedTicks < availableTicks) {
        const auto ticks = static_cast<Rep>(requestedTicks);
        const Clock::duration budget(ticks);
        if (budget < remaining) deadline = started + budget;
    }

    pid_t child = fork();
    if (child < 0) {
        result.failure = "cannot fork for the sby adapter";
        return result;
    }
    if (child == 0) {
        groupRead.closeNow();
        ackWrite.closeNow();
        const int session = setsid();
#ifdef __APPLE__
        if (::signal(SIGCONT, SIG_DFL) == SIG_ERR) _exit(126);
#endif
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
            acked = ops.readCall(ackRead.get(), &acknowledged, 1);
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
    AdapterChild life(child, ops);

    const auto remainingMs = [&]() -> int {
        const auto now = ops.now();
        if (now >= deadline) return 0;
        const auto ms = std::chrono::duration_cast<std::chrono::milliseconds>(
            deadline - now).count();
        return static_cast<int>(std::min<std::int64_t>(ms, 100));
    };
    bool ownsProcessSession = false;
    char groupReady = 0;
    for (;;) {
        struct pollfd waiting {groupRead.get(), POLLIN | POLLHUP | POLLERR, 0};
        int ready = ops.pollCall(&waiting, 1, remainingMs());
        if (ready < 0 && errno == EINTR) continue;
        if (ready < 0) {
            result.failure = "poll failed during the sby process-group handshake";
            break;
        }
        if (ready == 0) {
            if (ops.now() < deadline) continue;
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
            got = ops.readCall(groupRead.get(), &groupReady, 1);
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
        if (!ops.probePidfdCall(child, child, probeError)) {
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
                sent = ops.sendmsgCall(ackWrite.get(), &message, MSG_NOSIGNAL);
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
            if (ops.now() >= deadline) {
                result.timedOut = true;
                return false;
            }
            ssize_t got = ops.readCall(outputRead.get(), buffer, sizeof(buffer));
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
            if (ops.now() >= deadline) {
                result.timedOut = true;
                break;
            }

            siginfo_t info {};
            int waited = ops.waitidCall(P_PID, static_cast<id_t>(child), &info,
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
                ops.pollCall(nullptr, 0, std::min(remainingMs(), 20));
                continue;
            }
            struct pollfd waiting {outputRead.get(),
                                   POLLIN | POLLHUP | POLLERR, 0};
            int ready = ops.pollCall(&waiting, 1, remainingMs());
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

} // namespace veval::prove::detail
