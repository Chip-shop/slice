#include "../src/util/process/ProcessSession.h"
#include <chrono>
#include <csignal>
#include <iostream>
#include <fcntl.h>
#include <poll.h>
#include <stdexcept>
#include <sys/wait.h>
#include <unistd.h>

static void need(bool ok, const std::string& why) { if (!ok) throw std::runtime_error(why); }
static void staleIdentity() {
    int go[2], execDone[2]; need(pipe(go) == 0 && pipe(execDone) == 0, "stale token pipes failed");
    need(fcntl(execDone[1], F_SETFD, FD_CLOEXEC) == 0, "stale token pipe setup failed");
    const auto child = fork(); need(child >= 0, "stale token fork failed");
    if (!child) {
        close(go[1]); close(execDone[0]); char byte;
        if (read(go[0], &byte, 1) != 1) _exit(125);
        execl("/bin/sleep", "sleep", "30", nullptr); _exit(127);
    }
    close(go[0]); close(execDone[1]);
    try {
        audit_token_t old{}; std::string error;
        need(veval::util::mac_session_detail::token(child, old, error), "cannot get initial identity: " + error);
        need(write(go[1], "G", 1) == 1, "cannot allow exec"); close(go[1]); go[1] = -1;
        pollfd fd{execDone[0], POLLIN | POLLHUP, 0};
        need(poll(&fd, 1, 3000) == 1, "exec did not complete");
        char byte; need(read(execDone[0], &byte, 1) == 0, "exec handshake failed"); close(execDone[0]); execDone[0] = -1;
        audit_token_t current{};
        need(veval::util::mac_session_detail::token(child, current, error), "cannot get executed identity: " + error);
        const auto stale = proc_signal_with_audittoken(&old, SIGTERM);
        need(stale == ESRCH && kill(child, 0) == 0, "stale identity signalled a different execution");
        need(proc_signal_with_audittoken(&current, SIGKILL) == 0, "current identity could not signal child");
        int status; need(waitpid(child, &status, 0) == child && WIFSIGNALED(status), "identity test child not reaped");
    } catch (...) {
        kill(child, SIGKILL); waitpid(child, nullptr, 0);
        if (go[1] >= 0) close(go[1]);
        if (execDone[0] >= 0) close(execDone[0]);
        throw;
    }
}
int main() {
    try { staleIdentity(); }
    catch (const std::exception& e) { std::cerr << e.what() << '\n'; return 1; }
    int ready[2], commands[2];
    if (pipe(ready) || pipe(commands)) return 1;
    pid_t leader = fork();
    if (leader < 0) return 1;
    if (leader == 0) {
        close(ready[0]); close(commands[1]);
        if (setsid() < 0 || signal(SIGCONT, SIG_DFL) == SIG_ERR) _exit(120);
        char byte = 'R'; if (write(ready[1], &byte, 1) != 1 || read(commands[0], &byte, 1) != 1 || byte != 'G') _exit(121);
        const auto child = fork();
        if (child < 0) _exit(122);
        if (child == 0) {
            if (setpgid(0, 0) < 0) _exit(123);
            const auto self = getpid();
            if (write(ready[1], &self, sizeof self) != sizeof self) _exit(124);
            for (;;) pause();
        }
        if (read(commands[0], &byte, 1) != 1 || byte != 'E') _exit(125);
        _exit(0);
    }
    close(ready[1]); close(commands[0]);
    pid_t child = -1;
    try {
        pollfd fd{ready[0], POLLIN, 0};
        need(poll(&fd, 1, 3000) == 1, "leader setup timed out");
        char byte = 0; need(read(ready[0], &byte, 1) == 1 && byte == 'R', "leader setup failed");
        std::string error;
        need(veval::util::probePidfd(leader, leader, error), "preflight failed: " + error);
        byte = 'G'; need(write(commands[1], &byte, 1) == 1, "cannot start descendant");
        need(poll(&fd, 1, 3000) == 1 && read(ready[0], &child, sizeof child) == sizeof child,
             "descendant setup failed");
        std::size_t active = 0;
        need(veval::util::inspectSession(leader, active, error) && active >= 2,
             "session did not include a second process group: " + error);
        byte = 'E'; need(write(commands[1], &byte, 1) == 1, "cannot finish leader");
        siginfo_t info{}; need(waitid(P_PID, leader, &info, WEXITED | WNOWAIT) == 0 && info.si_pid == leader,
                               "cannot retain exited leader");
        need(veval::util::inspectSession(leader, active, error) && active == 1,
             "exited leader invalidated its retained session: " + error);
        need(veval::util::signalSession(leader, SIGKILL, error), "session signal failed: " + error);
        const auto deadline = std::chrono::steady_clock::now() + std::chrono::seconds(3);
        do {
            need(veval::util::inspectSession(leader, active, error), "cleanup inventory failed: " + error);
            if (!active) break;
            usleep(10000);
        } while (std::chrono::steady_clock::now() < deadline);
        need(active == 0, "descendant survived cleanup");
        int status = 0; need(waitpid(leader, &status, 0) == leader, "cannot reap leader");
        close(ready[0]); close(commands[1]);
        std::cout << "macOS retained session and changed-process-group cleanup passed\n";
        return 0;
    } catch (const std::exception& e) {
        if (child > 0) kill(child, SIGKILL);
        kill(leader, SIGKILL); waitpid(leader, nullptr, 0);
        close(ready[0]); close(commands[1]);
        std::cerr << e.what() << '\n'; return 1;
    }
}
