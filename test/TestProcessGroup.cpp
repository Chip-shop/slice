// Process ownership tests; no hardware or solver behavior is modeled here.
#include "../src/util/process/ProcessGroup.h"
#include <iostream>
#include <poll.h>
#include <stdexcept>
#include <sys/prctl.h>

static void require(bool condition, const char* message) {
    if (!condition) throw std::runtime_error(message);
}

static void runCase(bool timeout, bool callbackThrows) {
    using namespace std::chrono;
    int channel[2];
    require(::pipe(channel) == 0, "pipe failed");
    const pid_t parentGroup = ::getpgrp();
    const pid_t leader = ::fork();
    require(leader >= 0, "fork failed");
    if (leader == 0) {
        ::close(channel[0]);
        if (::setpgid(0, 0) < 0) ::_exit(126);
        const pid_t attempt = ::fork();
        if (attempt < 0) ::_exit(125);
        if (attempt == 0) {
            const pid_t self = ::getpid();
            if (::write(channel[1], &self, sizeof(self)) != sizeof(self)) ::_exit(124);
            ::close(channel[1]);
            for (;;) ::pause();
        }
        ::close(channel[1]);
        if (!timeout && !callbackThrows) ::_exit(7);
        for (;;) ::pause();
    }
    ::close(channel[1]);
    pid_t attempt = -1;
    try {
        pollfd readable{channel[0], POLLIN, 0};
        require(::poll(&readable, 1, 2000) == 1, "descendant did not start");
        require(::read(channel[0], &attempt, sizeof(attempt)) == sizeof(attempt),
                "missing descendant identity");
        ::close(channel[0]);
        channel[0] = -1;
        bool threw = false;
        veval::util::GroupWait result;
        try {
            result = veval::util::waitForProcessGroup(
                leader, steady_clock::now() + milliseconds(150), milliseconds(5), [&] {
                    if (callbackThrows) throw std::runtime_error("progress failure");
                });
        } catch (const std::runtime_error&) { threw = true; }
        require(threw == callbackThrows, "progress exception lost");
        if (!threw) {
            require(result.error.empty(), "group wait failed");
            require(result.timedOut == timeout, "incorrect timeout classification");
            if (timeout)
                require(WIFSIGNALED(result.status) && WTERMSIG(result.status) == SIGKILL,
                        "leader survived timeout");
            else
                require(WIFEXITED(result.status) && WEXITSTATUS(result.status) == 7,
                        "leader exit status lost");
        }
        int status = 0;
        const auto end = steady_clock::now() + seconds(2);
        pid_t got;
        do {
            got = ::waitpid(attempt, &status, WNOHANG);
            if (got == attempt) break;
            ::usleep(1000);
        } while (steady_clock::now() < end);
        require(got == attempt && WIFSIGNALED(status) && WTERMSIG(status) == SIGKILL,
                "descendant survived context cleanup");
        require(::getpgrp() == parentGroup, "parent process group changed");
        require(::waitpid(leader, &status, WNOHANG) < 0 && errno == ECHILD,
                "leader was not reaped");
    } catch (...) {
        if (channel[0] >= 0) ::close(channel[0]);
        if (::getpgid(leader) == leader) ::kill(-leader, SIGKILL);
        ::kill(leader, SIGKILL);
        if (attempt > 0) ::kill(attempt, SIGKILL);
        ::waitpid(leader, nullptr, 0);
        if (attempt > 0) ::waitpid(attempt, nullptr, 0);
        throw;
    }
}

static void parentEstablishment() {
    using namespace std::chrono;
    const auto parentGroup = ::getpgrp();
    const auto child = ::fork();
    require(child >= 0, "parent-only establishment fork failed");
    if (child == 0) for (;;) ::pause(); // deliberately never calls setpgid
    const auto result = veval::util::waitForProcessGroup(child,
        steady_clock::now() + milliseconds(40), milliseconds(2));
    require(result.error.empty() && result.timedOut && WIFSIGNALED(result.status) &&
            WTERMSIG(result.status) == SIGKILL, "parent failed to establish/terminate child group");
    require(::getpgrp() == parentGroup, "parent-only establishment changed caller group");
    int status;
    require(::waitpid(child, &status, WNOHANG) < 0 && errno == ECHILD,
            "parent-only establishment failed to reap child");
}

int main() {
    require(::prctl(PR_SET_CHILD_SUBREAPER, 1) == 0, "subreaper setup failed");
    parentEstablishment();
    runCase(true, false);
    runCase(false, false);
    runCase(false, true);
    std::cout << "process group: timeout, normal exit, progress exception passed\n";
}
