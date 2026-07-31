#include "Isolate.h"

#include <cerrno>
#include <chrono>
#include <csignal>
#include <cstdint>
#include <cstring>
#include <string>
#include <vector>

#include <sys/resource.h>
#include <sys/wait.h>
#include <unistd.h>

namespace veval {
namespace evaluate {

namespace {

using Clock = std::chrono::steady_clock;

double since(Clock::time_point start) {
    return std::chrono::duration<double>(Clock::now() - start).count();
}

// The child's answer, as bytes: verdict, elaboration time, message length,
// message. Fixed layout rather than any serialisation library, because the
// only reader is thirty lines below the only writer.
void writeResult(int fd, const Work& work) {
    auto verdict = static_cast<std::int32_t>(work.verdict);
    double elaboration = work.elaborationSeconds;
    auto length = static_cast<std::uint32_t>(work.detail.size());

    auto writeAll = [fd](const void* data, std::size_t size) {
        const char* p = static_cast<const char*>(data);
        while (size > 0) {
            auto written = ::write(fd, p, size);
            if (written <= 0) {
                if (errno == EINTR) continue;
                return;
            }
            p += written;
            size -= static_cast<std::size_t>(written);
        }
    };

    writeAll(&verdict, sizeof verdict);
    writeAll(&elaboration, sizeof elaboration);
    writeAll(&length, sizeof length);
    writeAll(work.detail.data(), work.detail.size());
}

// Everything the child wrote, up to end of file.
std::string readAll(int fd) {
    std::string out;
    char buffer[4096];
    while (true) {
        auto got = ::read(fd, buffer, sizeof buffer);
        if (got > 0) {
            out.append(buffer, static_cast<std::size_t>(got));
        } else if (got == 0) {
            break;
        } else if (errno != EINTR) {
            break;
        }
    }
    return out;
}

}  // namespace

IsolatedResult isolate(const std::function<Work()>& work,
                       double timeoutSeconds, long memoryLimitKb) {
    IsolatedResult result;
    auto started = Clock::now();

    int pipes[2];
    if (::pipe(pipes) != 0) {
        result.detail = std::string("pipe: ") + std::strerror(errno);
        return result;
    }

    auto pid = ::fork();

    if (pid < 0) {
        ::close(pipes[0]);
        ::close(pipes[1]);
        result.detail = std::string("fork: ") + std::strerror(errno);
        return result;
    }

    if (pid == 0) {
        // Child. _exit rather than exit: the parent's iostream buffers were
        // duplicated by fork and flushing them here would print everything
        // the parent has already queued a second time.
        ::close(pipes[0]);
        if (memoryLimitKb > 0) {
            struct rlimit cap;
            cap.rlim_cur = cap.rlim_max =
                static_cast<rlim_t>(memoryLimitKb) * 1024;
            ::setrlimit(RLIMIT_AS, &cap);
        }
        Work computed;
        try {
            computed = work();
        } catch (...) {
            computed.verdict = prove::Verdict::Error;
            computed.detail = "the attempt threw out of the isolate";
        }
        writeResult(pipes[1], computed);
        ::close(pipes[1]);
        ::_exit(0);
    }

    // Parent.
    ::close(pipes[1]);

    // Poll rather than block, so the timeout does not need a signal handler
    // racing with waitpid. The interval is short enough to be invisible next
    // to any attempt worth measuring and long enough not to spin.
    int status = 0;
    rusage usage{};
    bool exited = false;

    while (true) {
        auto got = ::wait4(pid, &status, WNOHANG, &usage);
        if (got == pid) {
            exited = true;
            break;
        }
        if (got < 0 && errno != EINTR) break;

        if (timeoutSeconds > 0 && since(started) > timeoutSeconds) {
            ::kill(pid, SIGKILL);
            ::wait4(pid, &status, 0, &usage);
            result.timedOut = true;
            exited = true;
            break;
        }

        ::usleep(2000);
    }

    auto payload = readAll(pipes[0]);
    ::close(pipes[0]);

    result.seconds = since(started);
    result.peakRssKb = usage.ru_maxrss;

    if (result.timedOut) {
        result.verdict = prove::Verdict::Timeout;
        result.detail = "killed after " + std::to_string(timeoutSeconds) + "s";
        return result;
    }

    constexpr std::size_t header = sizeof(std::int32_t) + sizeof(double) +
                                   sizeof(std::uint32_t);

    if (payload.size() < header) {
        // The child died without answering -- an abort() inside the engine,
        // or the kernel's OOM killer. Both are results, not crashes of ours.
        result.verdict = prove::Verdict::Error;
        if (exited && WIFSIGNALED(status))
            result.detail = std::string("the attempt died on signal ") +
                            std::to_string(WTERMSIG(status));
        else
            result.detail = "the attempt produced no answer";
        return result;
    }

    std::int32_t verdict = 0;
    double elaboration = 0;
    std::uint32_t length = 0;
    std::memcpy(&verdict, payload.data(), sizeof verdict);
    std::memcpy(&elaboration, payload.data() + sizeof verdict, sizeof elaboration);
    std::memcpy(&length, payload.data() + sizeof verdict + sizeof elaboration,
                sizeof length);

    result.verdict = static_cast<prove::Verdict>(verdict);
    result.elaborationSeconds = elaboration;
    if (payload.size() >= header + length)
        result.detail.assign(payload, header, length);

    return result;
}

}  // namespace evaluate
}  // namespace veval
