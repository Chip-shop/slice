#include <fcntl.h>
// Focused lifecycle regression for the production runAdapter translation unit.
// The test links veval_prove and supplies only narrow AdapterOps hooks for
// deterministic syscall failures and a short cleanup window; no solver runs.

#include <cerrno>
#include <chrono>
#include <csignal>
#include <cstdarg>
#include <cstdio>
#include <cstdlib>
#include <fstream>
#include <filesystem>
#include <iostream>
#include <limits>
#include <poll.h>
#include <sstream>
#include <string>
#include <sys/wait.h>
#include <sys/socket.h>
#include <sys/stat.h>
#include <sys/syscall.h>
#include <thread>
#include <unistd.h>
#include <vector>
#include "../../src/prove/SbyAdapterProcess.h"
#include "../../src/prove/SbyEngineInternal.h"
#include "../../src/util/ProcessSession.h"

namespace lifecycle_test {
bool injectWaitidEintr = false;
bool injectWaitidEchild = false;
bool injectPollEintr = false;
bool injectReadEintr = false;
bool injectAckEpipe = false;
int injectPidfdOpenErrno = 0;
bool childResponseRead = false;
veval::prove::detail::AdapterOps ops;
bool exactDeadlineAfterAck = false;
bool fakeClockAtDeadline = false;
std::chrono::steady_clock::time_point fakeStart;
std::chrono::steady_clock::time_point fakeDeadline;
}  // namespace lifecycle_test

namespace {

veval::prove::detail::AdapterResult runAdapter(
    const std::vector<std::string>& argv, double deadline) {
    return veval::prove::detail::runAdapter(argv, deadline,
                                            &lifecycle_test::ops);
}

int childMode(int argc, char** argv) {
    if (argc < 3 || std::string(argv[1]) != "--child") return -1;
    const std::string mode = argv[2];
    if (mode == "normal") {
        std::cout << "sby_verdict\tproved-by-induction\n" << std::flush;
        return 0;
    }
    if (mode == "pid-response") {
        std::cout << "child_pid\t" << getpid() << "\n"
                  << "sby_verdict\tproved-by-induction\n" << std::flush;
        return 0;
    }
    if (mode == "large-response") {
        const std::string payload(1024 * 1024, 'q');
        std::cout << "payload\t" << payload << "\n"
                  << "sby_verdict\tproved-by-induction\n" << std::flush;
        return 0;
    }
    if (mode == "check-descriptor-leak") {
        bool leaked = false;
        for (int fd = 3; fd < 128; ++fd) {
            struct stat st {};
            if (fstat(fd, &st) == 0 &&
                (S_ISFIFO(st.st_mode) || S_ISSOCK(st.st_mode))) leaked = true;
        }
        std::cout << "leaked_pipe_or_socket\t" << (leaked ? "1" : "0") << "\n"
                  << "sby_verdict\tproved-by-induction\n" << std::flush;
        return 0;
    }
    if (mode == "continuous-output") {
        const std::string chunk(4096, 'x');
        for (;;) {
            if (write(STDOUT_FILENO, chunk.data(), chunk.size()) < 0 && errno != EINTR)
                return 6;
        }
    }
    if (mode == "close-stdout-sleep") {
        close(STDOUT_FILENO);
        sleep(5);
        return 0;
    }
    if (mode == "leave-grandchild") {
        if (argc != 4) return 2;
        const pid_t grandchild = fork();
        if (grandchild < 0) return 3;
        if (grandchild == 0) {
            usleep(700000);
            std::ofstream marker(argv[3]);
            marker << "survived\n";
            _exit(marker ? 0 : 4);
        }
        std::cout << "grandchild_pid\t" << grandchild << "\n"
                  << "sby_verdict\tproved-by-induction\n" << std::flush;
        return 0;
    }
    if (mode == "closed-stdout-grandchild") {
        if (argc != 4) return 2;
        const pid_t grandchild = fork();
        if (grandchild < 0) return 3;
        if (grandchild == 0) {
            close(STDOUT_FILENO);
            usleep(700000);
            std::ofstream marker(argv[3]);
            marker << "survived\n";
            _exit(marker ? 0 : 4);
        }
        std::cout << "grandchild_pid\t" << grandchild << "\n"
                  << "sby_verdict\tproved-by-induction\n" << std::flush;
        return 0;
    }
    if (mode == "leave-regrouped-grandchild") {
        if (argc != 4) return 2;
        const pid_t grandchild = fork();
        if (grandchild < 0) return 3;
        if (grandchild == 0) {
            if (setpgid(0, 0) != 0) _exit(5);
            close(STDOUT_FILENO);
            usleep(700000);
            std::ofstream marker(argv[3]);
            marker << "survived\n";
            _exit(marker ? 0 : 4);
        }
        std::cout << "grandchild_pid\t" << grandchild << "\n"
                  << "sby_verdict\tproved-by-induction\n" << std::flush;
        return 0;
    }
    if (mode == "closed-stdout-sleep-grandchild") {
        if (argc != 4) return 2;
        const pid_t grandchild = fork();
        if (grandchild < 0) return 3;
        if (grandchild == 0) {
            close(STDOUT_FILENO);
            usleep(700000);
            std::ofstream marker(argv[3]);
            marker << "survived\n";
            _exit(marker ? 0 : 4);
        }
        std::cout << "grandchild_pid\t" << grandchild << "\n" << std::flush;
        close(STDOUT_FILENO);
        sleep(5);
        return 0;
    }
    if (mode == "witness-process-group") {
        if (argc != 4) return 2;
        const pid_t grandchild = fork();
        if (grandchild < 0) return 3;
        if (grandchild == 0) {
            close(STDOUT_FILENO);
            sleep(5);
            _exit(0);
        }
        std::cout << "adapter_pid\t" << getpid() << "\n"
                  << "group_id\t" << getpgrp() << "\n"
                  << "grandchild_pid\t" << grandchild << "\n"
                  << "sby_verdict\tproved-by-induction\n" << std::flush;
        return 0;
    }
    if (mode == "term-ignoring-grandchild") {
        if (argc != 4) return 2;
        int ready[2];
        if (pipe(ready) != 0) return 3;
        const pid_t grandchild = fork();
        if (grandchild < 0) return 4;
        if (grandchild == 0) {
            close(ready[0]);
            signal(SIGTERM, SIG_IGN);
            const char byte = '1';
            (void)write(ready[1], &byte, 1);
            close(ready[1]);
            close(STDOUT_FILENO);
            usleep(700000);
            std::ofstream marker(argv[3]);
            marker << "survived\n";
            _exit(marker ? 0 : 5);
        }
        close(ready[1]);
        char byte = 0;
        if (read(ready[0], &byte, 1) != 1 || byte != '1') return 6;
        close(ready[0]);
        std::cout << "grandchild_pid\t" << grandchild << "\n"
                  << "sby_verdict\tproved-by-induction\n" << std::flush;
        return 0;
    }
    if (mode == "escape-session-grandchild") {
        if (argc != 4) return 2;
        const pid_t grandchild = fork();
        if (grandchild < 0) return 3;
        if (grandchild == 0) {
            if (setsid() < 0) _exit(4);
            close(STDOUT_FILENO);
            usleep(300000);
            std::ofstream marker(argv[3]);
            marker << "escaped\n";
            _exit(marker ? 0 : 5);
        }
        std::cout << "grandchild_pid\t" << grandchild << "\n"
                  << "sby_verdict\tproved-by-induction\n" << std::flush;
        return 0;
    }
    return 5;
}

bool check(bool ok, const char* label) {
    std::cout << (ok ? "ok   " : "FAIL ") << label << '\n';
    return ok;
}

bool processStillExecuting(pid_t pid) {
#ifdef __APPLE__
    // getsid returns ESRCH for exited/zombie processes on Darwin.
    return pid > 0 && ::getsid(pid) >= 0;
#else
    std::ifstream stat("/proc/" + std::to_string(pid) + "/stat");
    if (!stat) return false;
    std::string content;
    std::getline(stat, content);
    // A killed orphan can briefly remain as a zombie until init reaps it.
    // It is no longer executing, which is the property this check needs.
    const auto close = content.rfind(')');
    return close != std::string::npos && close + 2 < content.size() &&
           content[close + 2] != 'Z';
#endif
}

}  // namespace

int testWaitid(idtype_t type, id_t id, siginfo_t* info, int options) {
    if (lifecycle_test::injectWaitidEchild &&
        lifecycle_test::childResponseRead) {
        lifecycle_test::injectWaitidEchild = false;
        errno = ECHILD;
        return -1;
    }
    if (lifecycle_test::injectWaitidEintr) {
        lifecycle_test::injectWaitidEintr = false;
        errno = EINTR;
        return -1;
    }
    return ::waitid(type, id, info, options);
}

int testPoll(pollfd* fds, nfds_t count, int timeout) {
    if (lifecycle_test::injectPollEintr) {
        lifecycle_test::injectPollEintr = false;
        errno = EINTR;
        return -1;
    }
    return ::poll(fds, count, timeout);
}

ssize_t testRead(int fd, void* data, size_t size) {
    if (lifecycle_test::injectReadEintr) {
        lifecycle_test::injectReadEintr = false;
        errno = EINTR;
        return -1;
    }
    const ssize_t got = ::read(fd, data, size);
    struct stat metadata {};
    if (got > 1 && fstat(fd, &metadata) == 0 && S_ISFIFO(metadata.st_mode))
        lifecycle_test::childResponseRead = true;
    return got;
}

ssize_t testSendmsg(int fd, const msghdr* message, int flags) {
    if (lifecycle_test::injectAckEpipe) {
        lifecycle_test::injectAckEpipe = false;
        errno = EPIPE;
        return -1;
    }
    const auto sent = ::sendmsg(fd, message, flags);
    if (sent == 1 && lifecycle_test::exactDeadlineAfterAck) {
        lifecycle_test::exactDeadlineAfterAck = false;
        lifecycle_test::fakeClockAtDeadline = true;
    }
    return sent;
}

std::chrono::steady_clock::time_point exactBoundaryNow() {
    return lifecycle_test::fakeClockAtDeadline
        ? lifecycle_test::fakeDeadline : lifecycle_test::fakeStart;
}

bool failSessionSignal(pid_t, int, std::string& error) {
    error = "injected session signal permission failure";
    return false;
}

bool incompleteSessionInspect(pid_t, std::size_t& active, std::string& error) {
    active = 1;
    error = "injected incomplete session inventory";
    return false;
}

std::chrono::steady_clock::duration shortCleanupWindow() {
    return std::chrono::milliseconds(25);
}

bool testProbePidfd(pid_t pid, pid_t sid, std::string& error) {
    if (lifecycle_test::injectPidfdOpenErrno) {
        const int code = lifecycle_test::injectPidfdOpenErrno;
        lifecycle_test::injectPidfdOpenErrno = 0;
        error = std::string("pidfd_open preflight pid ") +
                std::to_string(pid) + ": " + std::strerror(code);
        return false;
    }
    return veval::util::probePidfd(pid, sid, error);
}

int main(int argc, char** argv) {
    const int childResult = childMode(argc, argv);
    if (childResult >= 0) return childResult;

    lifecycle_test::ops = veval::prove::detail::systemAdapterOps();
    lifecycle_test::ops.waitidCall = testWaitid;
    lifecycle_test::ops.pollCall = testPoll;
    lifecycle_test::ops.readCall = testRead;
    lifecycle_test::ops.sendmsgCall = testSendmsg;
    lifecycle_test::ops.probePidfdCall = testProbePidfd;

    const std::string self = std::filesystem::canonical(argv[0]).string();
    bool ok = true;

    auto started = std::chrono::steady_clock::now();
    auto closed = runAdapter(
        {self, "--child", "close-stdout-sleep"}, 0.20);
    auto spent = std::chrono::duration<double>(
        std::chrono::steady_clock::now() - started).count();
    const bool closeOk = closed.timedOut && closed.ran && spent < 1.5;
    if (!closeOk) std::cerr << "close-stdout result: " << closed.failure
                            << " timedOut=" << closed.timedOut
                            << " ran=" << closed.ran << " seconds=" << spent
                            << '\n';
    ok &= check(closeOk, "EOF before child exit still observes the shared deadline");

    started = std::chrono::steady_clock::now();
    auto streaming = runAdapter(
        {self, "--child", "continuous-output"}, 0.20);
    spent = std::chrono::duration<double>(
        std::chrono::steady_clock::now() - started).count();
    ok &= check(streaming.timedOut && streaming.ran && spent < 1.5,
                "continuous stdout cannot keep output draining past the deadline");

    char markerTemplate[] = "/tmp/veval-sby-grandchild-XXXXXX";
    int markerFd = mkstemp(markerTemplate);
    if (markerFd >= 0) {
        close(markerFd);
        unlink(markerTemplate);
    }
    auto residue = runAdapter(
        {self, "--child", "leave-grandchild", markerTemplate}, 1.0);
    pid_t grandchild = -1;
    auto id = residue.fields.find("grandchild_pid");
    if (id != residue.fields.end()) grandchild = std::atoi(id->second.c_str());
    std::this_thread::sleep_for(std::chrono::milliseconds(800));
    ok &= check(residue.failure.empty() && residue.exitStatus == 0 &&
                grandchild > 0 && !processStillExecuting(grandchild) &&
                !std::filesystem::exists(markerTemplate),
                "successful response kills a descendant that inherited stdout");

    auto closedOutputResidue = runAdapter(
        {self, "--child", "closed-stdout-grandchild", markerTemplate}, 1.0);
    pid_t closedOutputGrandchild = -1;
    id = closedOutputResidue.fields.find("grandchild_pid");
    if (id != closedOutputResidue.fields.end())
        closedOutputGrandchild = std::atoi(id->second.c_str());
    std::this_thread::sleep_for(std::chrono::milliseconds(800));
    ok &= check(closedOutputResidue.failure.empty() &&
                closedOutputGrandchild > 0 &&
                !processStillExecuting(closedOutputGrandchild) &&
                !std::filesystem::exists(markerTemplate),
                "successful response cleans descendants even after they close stdout");

    auto regroupedResidue = runAdapter(
        {self, "--child", "leave-regrouped-grandchild", markerTemplate}, 1.0);
    pid_t regroupedGrandchild = -1;
    id = regroupedResidue.fields.find("grandchild_pid");
    if (id != regroupedResidue.fields.end())
        regroupedGrandchild = std::atoi(id->second.c_str());
    std::this_thread::sleep_for(std::chrono::milliseconds(800));
    ok &= check(regroupedResidue.failure.empty() && regroupedGrandchild > 0 &&
                !processStillExecuting(regroupedGrandchild) &&
                !std::filesystem::exists(markerTemplate),
                "successful response cleans descendants that created a new process group");

    auto termIgnored = runAdapter(
        {self, "--child", "term-ignoring-grandchild", markerTemplate}, 1.0);
    pid_t termIgnoredPid = -1;
    id = termIgnored.fields.find("grandchild_pid");
    if (id != termIgnored.fields.end())
        termIgnoredPid = static_cast<pid_t>(std::atoi(id->second.c_str()));
    std::this_thread::sleep_for(std::chrono::milliseconds(800));
    ok &= check(termIgnored.failure.empty() && termIgnoredPid > 0 &&
                !processStillExecuting(termIgnoredPid) &&
                !std::filesystem::exists(markerTemplate),
                "TERM-ignoring descendant is removed by the cleanup KILL sweep");

    auto escaped = runAdapter(
        {self, "--child", "escape-session-grandchild", markerTemplate}, 1.0);
    std::this_thread::sleep_for(std::chrono::milliseconds(450));
    ok &= check(escaped.failure.empty() &&
                std::filesystem::exists(markerTemplate),
                "a descendant that deliberately creates a new session is outside the owned-SID cleanup boundary");
    std::filesystem::remove(markerTemplate);

    auto timeoutMarker = runAdapter(
        {self, "--child", "closed-stdout-sleep-grandchild", markerTemplate},
        0.20);
    pid_t timeoutGrandchild = -1;
    id = timeoutMarker.fields.find("grandchild_pid");
    if (id != timeoutMarker.fields.end())
        timeoutGrandchild = std::atoi(id->second.c_str());
    std::this_thread::sleep_for(std::chrono::milliseconds(800));
    ok &= check(timeoutMarker.timedOut && timeoutGrandchild > 0 &&
                !processStillExecuting(timeoutGrandchild) &&
                !std::filesystem::exists(markerTemplate),
                "timeout after stdout EOF cleans the leader and residual descendant");

    lifecycle_test::childResponseRead = false;
    lifecycle_test::injectWaitidEchild = true;
    auto lostOwnership = runAdapter(
        {self, "--child", "witness-process-group", markerTemplate}, 1.0);
    auto fieldPid = [&](const char* name) -> pid_t {
        auto found = lostOwnership.fields.find(name);
        return found == lostOwnership.fields.end()
                   ? -1 : static_cast<pid_t>(std::atoi(found->second.c_str()));
    };
    const pid_t lostLeader = fieldPid("adapter_pid");
    const pid_t lostGroup = fieldPid("group_id");
    const pid_t lostGrandchild = fieldPid("grandchild_pid");
    const bool refusedUnsafeSignal =
        lostOwnership.failure.find("already reaped") != std::string::npos &&
        lifecycle_test::injectWaitidEchild == false && lostLeader > 0 &&
        lostGroup > 0 && lostGrandchild > 0 &&
        processStillExecuting(lostGrandchild);
    if (!refusedUnsafeSignal)
        std::cerr << "ECHILD result: " << lostOwnership.failure
                  << " inject=" << lifecycle_test::injectWaitidEchild
                  << " leader=" << lostLeader << " group=" << lostGroup
                  << " grandchild=" << lostGrandchild
                  << " running=" << processStillExecuting(lostGrandchild) << '\n';
    if (lostGroup > 0) kill(-lostGroup, SIGKILL);
    if (lostLeader > 0) {
        int ignored = 0;
        while (waitpid(lostLeader, &ignored, 0) < 0 && errno == EINTR) {}
    }
    ok &= check(refusedUnsafeSignal,
                "ECHILD fails closed without signalling a stale PID/PGID");

    auto failedExec = runAdapter(
        {"/this/path/does/not/exist/veval-sby-adapter"}, 0.5);
    ok &= check(failedExec.ran && failedExec.exitStatus == 127 &&
                failedExec.failure.find("exited 127") != std::string::npos,
                "exec failure is reaped and reported");

    lifecycle_test::injectWaitidEintr = true;
    lifecycle_test::injectPollEintr = true;
    lifecycle_test::injectReadEintr = true;
    auto normal = runAdapter({self, "--child", "normal"}, 1.0);
    ok &= check(normal.failure.empty() && normal.exitStatus == 0 &&
                normal.fields["sby_verdict"] == "proved-by-induction" &&
                !lifecycle_test::injectWaitidEintr &&
                !lifecycle_test::injectPollEintr &&
                !lifecycle_test::injectReadEintr,
                "normal response survives injected poll/read/waitid EINTR");

    lifecycle_test::injectAckEpipe = true;
    auto rejectedAck = runAdapter(
        {self, "--child", "normal"}, 1.0);
    ok &= check(!lifecycle_test::injectAckEpipe && rejectedAck.ran &&
                rejectedAck.failure.find("cannot acknowledge ownership") != std::string::npos,
                "failed ownership acknowledgement reports EPIPE without SIGPIPE");

    lifecycle_test::injectPidfdOpenErrno = EPERM;
    auto noPidfdPermission = runAdapter(
        {self, "--child", "normal"}, 1.0);
    ok &= check(!lifecycle_test::injectPidfdOpenErrno && !noPidfdPermission.ran &&
                noPidfdPermission.failure.find("pidfd_open preflight") != std::string::npos &&
                noPidfdPermission.failure.find("Operation not permitted") != std::string::npos,
                "pidfd EPERM prevents adapter exec with a concrete reason");
    lifecycle_test::injectPidfdOpenErrno = ENOSYS;
    auto noPidfdSyscall = runAdapter(
        {self, "--child", "normal"}, 1.0);
    ok &= check(!lifecycle_test::injectPidfdOpenErrno && !noPidfdSyscall.ran &&
                noPidfdSyscall.failure.find("pidfd_open preflight") != std::string::npos &&
                noPidfdSyscall.failure.find("Function not implemented") != std::string::npos,
                "pidfd ENOSYS prevents adapter exec with a concrete reason");

    auto large = runAdapter(
        {self, "--child", "large-response"}, 2.0);
    const auto payload = large.fields.find("payload");
    ok &= check(large.failure.empty() && large.exitStatus == 0 &&
                payload != large.fields.end() &&
                payload->second.size() == 1024 * 1024 &&
                payload->second.front() == 'q' &&
                payload->second.back() == 'q',
                "large adapter response is collected completely");
    auto descriptors = runAdapter(
        {self, "--child", "check-descriptor-leak"}, 1.0);
    ok &= check(descriptors.failure.empty() && descriptors.exitStatus == 0 &&
                descriptors.fields["leaked_pipe_or_socket"] == "0",
                "adapter handshake/output descriptors are all close-on-exec");

    std::cout.flush();
    const int savedStdout = fcntl(STDOUT_FILENO, F_DUPFD_CLOEXEC, 128);
    if (savedStdout >= 0 && close(STDOUT_FILENO) == 0) {
        auto closedParentStdout = runAdapter({self, "--child", "normal"}, 1.0);
        const bool restored = dup2(savedStdout, STDOUT_FILENO) == STDOUT_FILENO;
        close(savedStdout);
        ok &= check(restored && closedParentStdout.failure.empty() &&
                    closedParentStdout.exitStatus == 0 &&
                    closedParentStdout.fields["sby_verdict"] == "proved-by-induction",
                    "adapter internal descriptors cannot alias stdout when parent fd 1 is closed");
    } else {
        if (savedStdout >= 0) close(savedStdout);
        ok &= check(false, "could not prepare parent-stdout-closed descriptor regression");
    }

    auto hugeDeadline = runAdapter({self, "--child", "normal"},
                                   std::numeric_limits<double>::max());
    ok &= check(hugeDeadline.failure.empty() && hugeDeadline.exitStatus == 0,
                "finite extreme deadline saturates instead of overflowing time_point");
    auto zeroDeadline = runAdapter({self, "--child", "normal"}, 0.0);
    ok &= check(zeroDeadline.timedOut &&
                zeroDeadline.failure.find("deadline") != std::string::npos,
                "zero adapter deadline retains immediate-expiration semantics");
    auto negativeDeadline = runAdapter({self, "--child", "normal"}, -1.0);
    auto infiniteDeadline = runAdapter({self, "--child", "normal"},
                                       std::numeric_limits<double>::infinity());
    auto nanDeadline = runAdapter({self, "--child", "normal"},
                                  std::numeric_limits<double>::quiet_NaN());
    ok &= check(!negativeDeadline.ran && !infiniteDeadline.ran &&
                !nanDeadline.ran &&
                negativeDeadline.failure.find("finite and nonnegative") != std::string::npos &&
                infiniteDeadline.failure.find("finite and nonnegative") != std::string::npos &&
                nanDeadline.failure.find("finite and nonnegative") != std::string::npos,
                "negative and nonfinite adapter deadlines fail before fork");

    lifecycle_test::fakeStart = std::chrono::steady_clock::now();
    lifecycle_test::fakeDeadline = lifecycle_test::fakeStart +
                                   std::chrono::seconds(1);
    lifecycle_test::fakeClockAtDeadline = false;
    lifecycle_test::exactDeadlineAfterAck = true;
    lifecycle_test::ops.now = exactBoundaryNow;
    auto exactBoundary = runAdapter({self, "--child", "normal"}, 1.0);
    lifecycle_test::ops.now = nullptr;
    lifecycle_test::fakeClockAtDeadline = false;
    ok &= check(exactBoundary.timedOut &&
                exactBoundary.failure.find("deadline") != std::string::npos,
                "adapter deadline is end-exclusive: equality expires before accepting a response");

    lifecycle_test::ops.signalSessionCall = failSessionSignal;
    auto failedCleanup = runAdapter({self, "--child", "normal"}, 1.0);
    lifecycle_test::ops.signalSessionCall =
        veval::prove::detail::systemAdapterOps().signalSessionCall;
    veval::transport::ProofLine livenessLine;
    livenessLine.status = "unsupported";
    livenessLine.detail = "liveness: no finite-trace violation";
    veval::prove::SbyStats escalationStats;
    std::ostringstream failureProgress;
    veval::prove::detail::recordAdapterFailure(
        failedCleanup, true, livenessLine, escalationStats, true, failureProgress);
    ok &= check(failedCleanup.failure.find("cannot clean the sby adapter session") != std::string::npos &&
                failedCleanup.failure.find("injected session signal permission failure") != std::string::npos &&
                livenessLine.status == "unknown" && escalationStats.all.adapterFailed == 1 &&
                escalationStats.wholeDesign.adapterFailed == 1 &&
                livenessLine.detail.find(failedCleanup.failure) != std::string::npos &&
                failureProgress.str().find("adapter failed") != std::string::npos,
                "real cleanup failure reaches the production escalation handler and withholds a verdict");

    lifecycle_test::ops.inspectSessionCall = incompleteSessionInspect;
    lifecycle_test::ops.cleanupWindow = shortCleanupWindow;
    auto unconfirmed = runAdapter({self, "--child", "pid-response"}, 1.0);
    lifecycle_test::ops.inspectSessionCall =
        veval::prove::detail::systemAdapterOps().inspectSessionCall;
    lifecycle_test::ops.cleanupWindow =
        veval::prove::detail::systemAdapterOps().cleanupWindow;
    auto pendingPid = unconfirmed.fields.find("child_pid");
    const pid_t retainedPid = pendingPid == unconfirmed.fields.end()
        ? -1 : static_cast<pid_t>(std::atoi(pendingPid->second.c_str()));
    siginfo_t retainedInfo{};
    const int retainedBeforeRetry = retainedPid > 0
        ? ::waitid(P_PID, static_cast<id_t>(retainedPid), &retainedInfo,
                   WEXITED | WNOHANG | WNOWAIT)
        : -1;
    auto followingRun = runAdapter({self, "--child", "normal"}, 1.0);
    siginfo_t retainedAfter{};
    errno = 0;
    const int retainedAfterRetry = retainedPid > 0
        ? ::waitid(P_PID, static_cast<id_t>(retainedPid), &retainedAfter,
                   WEXITED | WNOHANG | WNOWAIT)
        : 0;
    ok &= check(unconfirmed.failure.find("cannot clean the sby adapter session") != std::string::npos &&
                unconfirmed.failure.find("injected incomplete session inventory") != std::string::npos &&
                retainedPid > 0 && retainedBeforeRetry == 0 &&
                retainedInfo.si_pid == retainedPid &&
                followingRun.failure.empty() && retainedAfterRetry < 0 &&
                errno == ECHILD,
                "uncertain session retains its zombie leader and the next adapter run rechecks and reaps it");

    return ok ? 0 : 1;
}
