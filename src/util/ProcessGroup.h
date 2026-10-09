#pragma once

#include <algorithm>
#include <cerrno>
#include <chrono>
#include <cmath>
#include <limits>
#include <stdexcept>
#include <csignal>
#include <cstring>
#include <functional>
#include <string>
#include <thread>
#include <sys/wait.h>
#include <sys/resource.h>
#include <unistd.h>

namespace veval::util {

inline long groupMemoryKb(double gib) {
    const long double kb = static_cast<long double>(gib) * 1024 * 1024;
    if (!std::isfinite(gib) || gib < 0 ||
        kb > static_cast<long double>(std::numeric_limits<long>::max()))
        throw std::invalid_argument("context RLIMIT_AS cap conversion overflow/invalid");
    return static_cast<long>(kb);
}

inline std::string applyGroupMemoryLimit(long kilobytes) {
    if (kilobytes <= 0) return {};
    if (static_cast<unsigned long long>(kilobytes) >
        std::numeric_limits<rlim_t>::max() / 1024u)
        return "context RLIMIT_AS cap overflow";
    const auto bytes = static_cast<rlim_t>(kilobytes) * 1024u;
    const rlimit cap{bytes, bytes};
    if (::setrlimit(RLIMIT_AS, &cap) < 0)
        return std::string("context RLIMIT_AS: ") + std::strerror(errno);
    return {};
}

struct GroupWait {
    int status = 0;
    bool timedOut = false;
    std::string error;
};

// Call setpgid(0, 0) in the child before it can create descendants. Its
// attempts must inherit this group rather than create their own sessions.
// The parent repeats setpgid to close the scheduling race. Keep the leader
// unreaped until the group is killed, so its PID cannot be reused meanwhile.
inline GroupWait waitForProcessGroup(
    pid_t pid, std::chrono::steady_clock::time_point deadline,
    std::chrono::milliseconds pollInterval,
    const std::function<void()>& progress = [] {}) {
    GroupWait result;
    if (pid <= 0) {
        result.error = "invalid context group pid";
        return result;
    }
    const bool ownsGroup = ::setpgid(pid, pid) == 0 || ::getpgid(pid) == pid;
    auto cleanup = [&] {
        if (::kill(ownsGroup ? -pid : pid, SIGKILL) < 0 && errno != ESRCH &&
            result.error.empty())
            result.error = std::string("kill context group: ") + std::strerror(errno);
        pid_t waited;
        do { waited = ::waitpid(pid, &result.status, 0); }
        while (waited < 0 && errno == EINTR);
        if (waited < 0 && result.error.empty())
            result.error = std::string("wait context group: ") + std::strerror(errno);
    };
    if (!ownsGroup) {
        result.error = "could not isolate context process group";
        cleanup();
        return result;
    }
    try {
        for (;;) {
            siginfo_t info{};
            int waited = ::waitid(P_PID, pid, &info, WEXITED | WNOHANG | WNOWAIT);
            if (waited < 0) {
                if (errno == EINTR) continue;
                const int error = errno;
                result.error = std::string("wait context group: ") + std::strerror(error);
                // ECHILD means the PID is no longer reserved by this parent.
                if (error != ECHILD) cleanup();
                return result;
            }
            progress();
            if (info.si_pid == pid) break;
            if (std::chrono::steady_clock::now() >= deadline) {
                result.timedOut = true;
                break;
            }
            std::this_thread::sleep_until(
                std::min(deadline, std::chrono::steady_clock::now() + pollInterval));
        }
    } catch (...) {
        cleanup();
        throw;
    }
    cleanup();
    return result;
}

} // namespace veval::util
