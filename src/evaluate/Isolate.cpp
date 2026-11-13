#include "../util/Platform.h"
#include "Isolate.h"
#include "IsolateInternal.h"
#include "../util/ChildProcess.h"

#include <cerrno>
#include <chrono>
#include <charconv>
#include <cmath>
#include <csignal>
#include <cstdint>
#include <cstring>
#include <limits>
#include <string>
#include <vector>
#include <fcntl.h>
#include <poll.h>
#include <sys/resource.h>
#include <sys/wait.h>
#include <unistd.h>

namespace veval {
namespace evaluate {
namespace {
using Clock = std::chrono::steady_clock;
// This is an answer-transport bound, never a proof/solver bound. Oversized
// receipts are errors; they must never preserve a partially decoded verdict.
constexpr std::size_t maxPayload = 64u * 1024u * 1024u;
double since(Clock::time_point start) {
    return std::chrono::duration<double>(Clock::now() - start).count();
}

// RLIMIT_AS only refuses NEW mappings. A child can otherwise run entirely
// inside the parent's inherited allocator arenas while already over its cap.
// Inspect before lowering the limit, so even a tiny cap can return a receipt.
std::string inheritedAddressSpaceRefusal(rlim_t bytes) {
    const auto pageSize = ::sysconf(_SC_PAGESIZE);
    const int fd = ::open("/proc/self/statm", O_RDONLY | O_CLOEXEC);
    if (fd < 0 || pageSize <= 0) {
        if (fd >= 0) ::close(fd);
        return "cannot inspect inherited address space for RLIMIT_AS";
    }
    char buffer[128];
    ssize_t count;
    do { count = ::read(fd, buffer, sizeof buffer); } while (count < 0 && errno == EINTR);
    ::close(fd);
    unsigned long long pages = 0;
    if (count <= 0) return "cannot read inherited address space for RLIMIT_AS";
    const auto parsed = std::from_chars(buffer, buffer + count, pages);
    if (parsed.ec != std::errc{} || parsed.ptr == buffer + count || *parsed.ptr != ' ')
        return "cannot parse inherited address space for RLIMIT_AS";
    if (pages > bytes / static_cast<rlim_t>(pageSize))
        return "out of memory budget: inherited address space already exceeds RLIMIT_AS cap";
    return {};
}
} // namespace

detail::WriteStatus detail::writeResult(int fd, const Work& work) {
    const auto verdict = static_cast<std::int32_t>(work.verdict);
    const auto independent = static_cast<std::int32_t>(work.completionIndependent);
    const auto length = static_cast<std::uint32_t>(work.detail.size());
    const auto taintLength = static_cast<std::uint32_t>(work.completionTaint.size());
    const auto inForce = static_cast<std::uint32_t>(work.assumptionsInForce.size());
    const auto dropped = static_cast<std::uint32_t>(work.assumptionsDropped.size());
    const auto reported = static_cast<std::int32_t>(work.premisesReported);
    const auto environmentInForce = static_cast<std::uint32_t>(work.environmentInForce.size());
    const auto environmentDropped = static_cast<std::uint32_t>(work.environmentDropped.size());
    const std::uint64_t bound = work.bound;
    // Preflight and writing use the same fields, with no struct padding or
    // separately maintained header size. A new field is counted when written.
    const struct { const void* data; std::size_t size; } header[] = {
        {&verdict, sizeof verdict},
        {&work.elaborationSeconds, sizeof work.elaborationSeconds},
        {&bound, sizeof bound},
        {&independent, sizeof independent},
        {&length, sizeof length},
        {&taintLength, sizeof taintLength},
        {&inForce, sizeof inForce},
        {&dropped, sizeof dropped},
        {&reported, sizeof reported},
        {&environmentInForce, sizeof environmentInForce},
        {&environmentDropped, sizeof environmentDropped},
    };
    std::size_t bytes = 0;
    auto fits = [&](std::size_t size) {
        if (size > std::numeric_limits<std::uint32_t>::max() || size > maxPayload - bytes) return false;
        bytes += size;
        return true;
    };
    for (const auto& field : header) if (!fits(field.size)) return WriteStatus::Oversized;
    if (!fits(work.detail.size()) || !fits(work.completionTaint.size())) return WriteStatus::Oversized;
    for (const auto* names : {&work.assumptionsInForce, &work.assumptionsDropped,
                             &work.environmentInForce, &work.environmentDropped}) {
        if (names->size() > std::numeric_limits<std::uint32_t>::max()) return WriteStatus::Oversized;
        for (const auto& name : *names) if (!fits(sizeof(std::uint32_t)) || !fits(name.size())) return WriteStatus::Oversized;
    }
    auto writeAll = [fd](const void* data, std::size_t size) {
        const char* p = static_cast<const char*>(data);
        while (size) {
            const auto written = ::write(fd, p, size);
            if (written < 0 && errno == EINTR) continue;
            if (written <= 0) return false;
            p += written; size -= static_cast<std::size_t>(written);
        }
        return true;
    };
    for (const auto& field : header) if (!writeAll(field.data, field.size)) return WriteStatus::Failed;
    if (!writeAll(work.detail.data(), work.detail.size()) ||
        !writeAll(work.completionTaint.data(), work.completionTaint.size())) return WriteStatus::Failed;
    for (const auto* names : {&work.assumptionsInForce, &work.assumptionsDropped,
                             &work.environmentInForce, &work.environmentDropped})
        for (const auto& name : *names) {
            const auto size = static_cast<std::uint32_t>(name.size());
            if (!writeAll(&size, sizeof size) || !writeAll(name.data(), name.size())) return WriteStatus::Failed;
        }
    return WriteStatus::Complete;
}

namespace {
bool decode(const std::string& payload, Work& answer) {
    std::size_t pos = 0;
    auto take = [&](void* into, std::size_t size) {
        if (size > payload.size() - pos) return false;
        std::memcpy(into, payload.data() + pos, size); pos += size; return true;
    };
    std::int32_t verdict, independent, reported;
    double elapsed;
    std::uint64_t bound;
    std::uint32_t length, taint, inForce, dropped, environmentInForce, environmentDropped;
    if (!take(&verdict, sizeof verdict) || !take(&elapsed, sizeof elapsed) || !take(&bound, sizeof bound) ||
        !take(&independent, sizeof independent) || !take(&length, sizeof length) ||
        !take(&taint, sizeof taint) || !take(&inForce, sizeof inForce) || !take(&dropped, sizeof dropped) ||
        !take(&reported, sizeof reported) || !take(&environmentInForce, sizeof environmentInForce) ||
        !take(&environmentDropped, sizeof environmentDropped)) return false;
    if (verdict < static_cast<std::int32_t>(prove::Verdict::Proved) ||
        verdict > static_cast<std::int32_t>(prove::Verdict::Error) ||
        (independent != 0 && independent != 1) || (reported != 0 && reported != 1) ||
        !std::isfinite(elapsed) || elapsed < 0) return false;
    auto text = [&](std::uint32_t size, std::string& into) {
        if (size > payload.size() - pos) return false;
        into.assign(payload, pos, size); pos += size; return true;
    };
    if (!text(length, answer.detail) || !text(taint, answer.completionTaint)) return false;
    auto names = [&](std::uint32_t count, std::vector<std::string>& into) {
        if (count > (payload.size() - pos) / sizeof(std::uint32_t)) return false;
        for (std::uint32_t i = 0; i < count; ++i) {
            std::uint32_t size; std::string name;
            if (!take(&size, sizeof size) || !text(size, name)) return false;
            into.push_back(std::move(name));
        }
        return true;
    };
    if (!names(inForce, answer.assumptionsInForce) || !names(dropped, answer.assumptionsDropped) ||
        !names(environmentInForce, answer.environmentInForce) ||
        !names(environmentDropped, answer.environmentDropped) || pos != payload.size()) return false;
    // Commit the verdict only after the complete, exact frame is validated.
    answer.verdict = static_cast<prove::Verdict>(verdict);
    answer.elaborationSeconds = elapsed;
    answer.bound = bound;
    answer.completionIndependent = independent != 0;
    answer.premisesReported = reported != 0;
    return true;
}
} // namespace

IsolatedResult isolate(const std::function<Work()>& work, double timeoutSeconds, long memoryLimitKb) {
    IsolatedResult result;
    if (!std::isfinite(timeoutSeconds) || timeoutSeconds < 0) {
        result.detail = "isolate timeout must be finite and nonnegative";
        return result;
    }
#ifdef __APPLE__
    // Darwin cannot enforce RLIMIT_AS (setrlimit returns EINVAL). Do not
    // start work under an unenforced memory limit or report a solver verdict.
    if (memoryLimitKb > 0) {
        result.detail = "memory limits are not supported on macOS";
        return result;
    }
#endif
    std::string childError;
    if (!veval::util::ensureWaitableChildren(childError)) {
        result.detail = "isolate cannot own child wait status: " + childError;
        return result;
    }
    const auto started = Clock::now();
    int pipes[2];
    if (veval::util::closeOnExecPair(pipes, false) != 0) { result.detail = std::string("pipe2(O_CLOEXEC): ") + std::strerror(errno); return result; }
    std::string descriptorError;
    if (!veval::util::moveAboveStandardDescriptors(pipes[0], descriptorError,
                                                   "isolate result pipe") ||
        !veval::util::moveAboveStandardDescriptors(pipes[1], descriptorError,
                                                   "isolate result pipe")) {
        ::close(pipes[0]); ::close(pipes[1]);
        result.detail = descriptorError;
        return result;
    }
    const auto flags = ::fcntl(pipes[0], F_GETFL);
    if (flags < 0 || ::fcntl(pipes[0], F_SETFL, flags | O_NONBLOCK) < 0) {
        result.detail = std::string("nonblocking pipe: ") + std::strerror(errno);
        ::close(pipes[0]); ::close(pipes[1]); return result;
    }
    const auto pid = ::fork();
    if (pid < 0) {
        ::close(pipes[0]); ::close(pipes[1]); result.detail = std::string("fork: ") + std::strerror(errno); return result;
    }
    if (pid == 0) {
        // Keep the inherited process group so an outer watchdog owns the whole
        // attempt. _exit also avoids flushing fork-duplicated parent buffers.
        ::close(pipes[0]);
        try {
            Work computed;
            bool limited = true;
            std::string clamped;
            if (memoryLimitKb > 0) {
                if (static_cast<unsigned long long>(memoryLimitKb) > std::numeric_limits<rlim_t>::max() / 1024u) {
                    limited = false; computed.detail = "RLIMIT_AS cap overflow";
                } else {
                    rlim_t bytes = static_cast<rlim_t>(memoryLimitKb) * 1024u;
                    // A cap above the inherited hard limit cannot be set (EPERM)
                    // and turned every attempt into an error; the stricter
                    // inherited limit is what the attempt runs under, and the
                    // row says so.
                    rlimit inherited{};
                    if (::getrlimit(RLIMIT_AS, &inherited) == 0 && inherited.rlim_max != RLIM_INFINITY &&
                        inherited.rlim_max < bytes) {
                        bytes = inherited.rlim_max;
                        clamped = "memory cap lowered to the inherited RLIMIT_AS of " +
                                  std::to_string(bytes >> 20) + " MiB";
                    }
                    const rlimit cap{bytes, bytes};
                    computed.detail = inheritedAddressSpaceRefusal(bytes);
                    if (!computed.detail.empty()) {
                        limited = false;
                    } else if (::setrlimit(RLIMIT_AS, &cap) != 0) {
                        limited = false; computed.detail = std::string("RLIMIT_AS: ") + std::strerror(errno);
                    }
                }
            }
            if (limited) {
                try { computed = work(); }
                catch (...) { computed.verdict = prove::Verdict::Error; computed.detail = "the attempt threw out of the isolate"; }
                if (!clamped.empty())
                    computed.detail = computed.detail.empty() ? clamped : computed.detail + "; " + clamped;
            }
            auto written = detail::writeResult(pipes[1], computed);
            if (written == detail::WriteStatus::Oversized) {
                // Size validation precedes any write, so this error is a clean
                // frame, not a truncation of an otherwise successful verdict.
                Work failed;
                failed.detail = "isolate answer exceeds 64 MiB transport limit";
                written = detail::writeResult(pipes[1], failed);
            }
            ::close(pipes[1]); ::_exit(written == detail::WriteStatus::Complete ? 0 : 1);
        } catch (...) { ::close(pipes[1]); ::_exit(1); }
    }
    ::close(pipes[1]);
    int status = 0;
    rusage usage{};
    bool exited = false, eof = false, ownsChild = true;
    std::string payload, failure;
    // Drain while the child runs. Waiting first deadlocks when its serialized
    // answer is larger than the pipe; a deadline must also cover serialization.
    while (!exited && failure.empty()) {
        try {
            char buffer[16384];
            while (!eof) {
                if (timeoutSeconds > 0 && detail::deadlineReached(since(started), timeoutSeconds)) break;
                const auto n = ::read(pipes[0], buffer, sizeof buffer);
                if (n > 0) {
                    if (static_cast<std::size_t>(n) > maxPayload - payload.size()) { failure = "isolate answer exceeds 64 MiB transport limit"; break; }
                    payload.append(buffer, static_cast<std::size_t>(n));
                } else if (n == 0) { eof = true; break; }
                else if (errno == EINTR) continue;
                else if (errno == EAGAIN || errno == EWOULDBLOCK) break;
                else { failure = std::string("isolate answer read: ") + std::strerror(errno); break; }
            }
        } catch (...) { failure = "cannot buffer isolate answer"; }
        const auto got = ::wait4(pid, &status, WNOHANG, &usage);
        if (got == pid) {
            exited = true;
            if (timeoutSeconds > 0 && detail::deadlineReached(since(started), timeoutSeconds)) result.timedOut = true;
            break;
        }
        if (got < 0 && errno != EINTR) {
            if (errno == ECHILD) ownsChild = false;
            failure = std::string("wait4: ") + std::strerror(errno); break;
        }
        if (timeoutSeconds > 0 && detail::deadlineReached(since(started), timeoutSeconds)) { result.timedOut = true; break; }
        if (!failure.empty()) break;
        pollfd fd{pipes[0], static_cast<short>(POLLIN | POLLHUP), 0};
        // Once EOF arrives, do not spin on persistent POLLHUP while work exits.
        const auto ready = ::poll(eof ? nullptr : &fd, eof ? 0 : 1, 2);
        if (ready < 0 && errno != EINTR) failure = std::string("poll: ") + std::strerror(errno);
    }
    if (!exited && ownsChild && (result.timedOut || !failure.empty())) {
        ::kill(pid, SIGKILL);
        pid_t got;
        do { got = ::wait4(pid, &status, 0, &usage); } while (got < 0 && errno == EINTR);
        exited = got == pid;
    }
    // Reaping the direct writer means all its bytes are already in the pipe.
    // Do not wait for EOF from an inherited grandchild descriptor.
    if (exited && !result.timedOut && failure.empty()) {
        try {
            char buffer[16384];
            while (true) {
                const auto n = ::read(pipes[0], buffer, sizeof buffer);
                if (n > 0) {
                    if (static_cast<std::size_t>(n) > maxPayload - payload.size()) { failure = "isolate answer exceeds 64 MiB transport limit"; break; }
                    payload.append(buffer, static_cast<std::size_t>(n));
                } else if (n < 0 && errno == EINTR) continue;
                else if (n < 0 && errno != EAGAIN && errno != EWOULDBLOCK) { failure = std::string("isolate answer read: ") + std::strerror(errno); break; }
                else break;
            }
        } catch (...) { failure = "cannot buffer isolate answer"; }
    }
    ::close(pipes[0]);
    result.seconds = since(started);
#ifdef __APPLE__
    result.peakRssKb = usage.ru_maxrss / 1024; // Darwin reports bytes, Linux reports KiB.
#else
    result.peakRssKb = usage.ru_maxrss;
#endif
    if (result.timedOut) { result.verdict = prove::Verdict::Timeout; result.detail = "killed after " + std::to_string(timeoutSeconds) + "s"; return result; }
    if (!failure.empty()) { result.detail = failure; return result; }
    if (!exited || !WIFEXITED(status) || WEXITSTATUS(status) != 0) {
        result.detail = exited && WIFSIGNALED(status) ? "the attempt died on signal " + std::to_string(WTERMSIG(status)) : "the attempt exited without a complete answer";
        return result;
    }
    Work answer;
    try {
        if (!decode(payload, answer)) { result.detail = "the attempt produced a malformed or truncated answer"; return result; }
    } catch (...) { result.detail = "cannot decode isolate answer"; return result; }
    result.verdict = answer.verdict; result.detail = std::move(answer.detail);
    result.bound = answer.bound;
    result.elaborationSeconds = answer.elaborationSeconds;
    result.completionIndependent = answer.completionIndependent;
    result.completionTaint = std::move(answer.completionTaint);
    result.assumptionsInForce = std::move(answer.assumptionsInForce);
    result.assumptionsDropped = std::move(answer.assumptionsDropped);
    result.premisesReported = answer.premisesReported;
    result.environmentInForce = std::move(answer.environmentInForce);
    result.environmentDropped = std::move(answer.environmentDropped);
    return result;
}
} // namespace evaluate
} // namespace veval
