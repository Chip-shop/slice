// Focused process-lifecycle regression for SbyEngine::runAdapter.
// Build as a standalone translation unit so this exercises the private
// production function with a short test deadline, without a solver or a
// production-only environment switch.

#include <cerrno>
#include <chrono>
#include <csignal>
#include <cstdarg>
#include <cstdio>
#include <cstdlib>
#include <fstream>
#include <iostream>
#include <poll.h>
#include <string>
#include <sys/wait.h>
#include <sys/socket.h>
#include <sys/stat.h>
#include <sys/syscall.h>
#include <thread>
#include <unistd.h>

namespace lifecycle_test {
bool injectWaitidEintr = false;
bool injectWaitidEchild = false;
bool injectPollEintr = false;
bool injectReadEintr = false;
bool injectAckEpipe = false;
int injectPidfdOpenErrno = 0;
bool childResponseRead = false;
}  // namespace lifecycle_test

int testWaitid(idtype_t, id_t, siginfo_t*, int);
int testPoll(pollfd*, nfds_t, int);
ssize_t testRead(int, void*, size_t);
ssize_t testSendmsg(int, const msghdr*, int);
long testSyscall(long, ...);

#define waitid testWaitid
#define poll testPoll
#define read testRead
#define sendmsg testSendmsg
#define syscall testSyscall
#include "../../src/prove/SbyEngine.cpp"
#undef syscall
#undef sendmsg
#undef read
#undef poll
#undef waitid

namespace {

int childMode(int argc, char** argv) {
    if (argc < 3 || std::string(argv[1]) != "--child") return -1;
    const std::string mode = argv[2];
    if (mode == "normal") {
        std::cout << "sby_verdict\tproved-by-induction\n" << std::flush;
        return 0;
    }
    if (mode == "large-response") {
        const std::string payload(1024 * 1024, 'q');
        std::cout << "payload\t" << payload << "\n"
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
    return 5;
}

bool check(bool ok, const char* label) {
    std::cout << (ok ? "ok   " : "FAIL ") << label << '\n';
    return ok;
}

bool processStillExecuting(pid_t pid) {
    std::ifstream stat("/proc/" + std::to_string(pid) + "/stat");
    if (!stat) return false;
    std::string content;
    std::getline(stat, content);
    // A killed orphan can briefly remain as a zombie until init reaps it.
    // It is no longer executing, which is the property this check needs.
    const auto close = content.rfind(')');
    return close != std::string::npos && close + 2 < content.size() &&
           content[close + 2] != 'Z';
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
    return ::sendmsg(fd, message, flags);
}

long testSyscall(long number, ...) {
    va_list arguments;
    va_start(arguments, number);
    if (number == SYS_pidfd_open && lifecycle_test::injectPidfdOpenErrno) {
        const int error = lifecycle_test::injectPidfdOpenErrno;
        lifecycle_test::injectPidfdOpenErrno = 0;
        va_end(arguments);
        errno = error;
        return -1;
    }
    if (number == SYS_pidfd_open) {
        const int pid = va_arg(arguments, int);
        const unsigned int flags = va_arg(arguments, unsigned int);
        va_end(arguments);
        return ::syscall(number, pid, flags);
    }
    if (number == SYS_pidfd_send_signal) {
        const int fd = va_arg(arguments, int);
        const int signal = va_arg(arguments, int);
        const auto* info = va_arg(arguments, const siginfo_t*);
        const unsigned int flags = va_arg(arguments, unsigned int);
        va_end(arguments);
        return ::syscall(number, fd, signal, info, flags);
    }
    va_end(arguments);
    errno = ENOSYS;
    return -1;
}

int main(int argc, char** argv) {
    const int childResult = childMode(argc, argv);
    if (childResult >= 0) return childResult;

    const std::string self = std::filesystem::canonical(argv[0]).string();
    bool ok = true;

    auto started = std::chrono::steady_clock::now();
    auto closed = veval::prove::runAdapter(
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
    auto streaming = veval::prove::runAdapter(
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
    auto residue = veval::prove::runAdapter(
        {self, "--child", "leave-grandchild", markerTemplate}, 1.0);
    pid_t grandchild = -1;
    auto id = residue.fields.find("grandchild_pid");
    if (id != residue.fields.end()) grandchild = std::atoi(id->second.c_str());
    std::this_thread::sleep_for(std::chrono::milliseconds(800));
    ok &= check(residue.failure.empty() && residue.exitStatus == 0 &&
                grandchild > 0 && !processStillExecuting(grandchild) &&
                !std::filesystem::exists(markerTemplate),
                "successful response kills a descendant that inherited stdout");

    auto closedOutputResidue = veval::prove::runAdapter(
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

    auto regroupedResidue = veval::prove::runAdapter(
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

    auto timeoutMarker = veval::prove::runAdapter(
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
    auto lostOwnership = veval::prove::runAdapter(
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

    auto failedExec = veval::prove::runAdapter(
        {"/this/path/does/not/exist/veval-sby-adapter"}, 0.5);
    ok &= check(failedExec.ran && failedExec.exitStatus == 127 &&
                failedExec.failure.find("exited 127") != std::string::npos,
                "exec failure is reaped and reported");

    lifecycle_test::injectWaitidEintr = true;
    lifecycle_test::injectPollEintr = true;
    lifecycle_test::injectReadEintr = true;
    auto normal = veval::prove::runAdapter({self, "--child", "normal"}, 1.0);
    ok &= check(normal.failure.empty() && normal.exitStatus == 0 &&
                normal.fields["sby_verdict"] == "proved-by-induction" &&
                !lifecycle_test::injectWaitidEintr &&
                !lifecycle_test::injectPollEintr &&
                !lifecycle_test::injectReadEintr,
                "normal response survives injected poll/read/waitid EINTR");

    lifecycle_test::injectAckEpipe = true;
    auto rejectedAck = veval::prove::runAdapter(
        {self, "--child", "normal"}, 1.0);
    ok &= check(!lifecycle_test::injectAckEpipe && rejectedAck.ran &&
                rejectedAck.failure.find("cannot acknowledge ownership") != std::string::npos,
                "failed ownership acknowledgement reports EPIPE without SIGPIPE");

    lifecycle_test::injectPidfdOpenErrno = EPERM;
    auto noPidfdPermission = veval::prove::runAdapter(
        {self, "--child", "normal"}, 1.0);
    ok &= check(!lifecycle_test::injectPidfdOpenErrno && !noPidfdPermission.ran &&
                noPidfdPermission.failure.find("pidfd_open preflight") != std::string::npos &&
                noPidfdPermission.failure.find("Operation not permitted") != std::string::npos,
                "pidfd EPERM prevents adapter exec with a concrete reason");
    lifecycle_test::injectPidfdOpenErrno = ENOSYS;
    auto noPidfdSyscall = veval::prove::runAdapter(
        {self, "--child", "normal"}, 1.0);
    ok &= check(!lifecycle_test::injectPidfdOpenErrno && !noPidfdSyscall.ran &&
                noPidfdSyscall.failure.find("pidfd_open preflight") != std::string::npos &&
                noPidfdSyscall.failure.find("Function not implemented") != std::string::npos,
                "pidfd ENOSYS prevents adapter exec with a concrete reason");

    auto large = veval::prove::runAdapter(
        {self, "--child", "large-response"}, 2.0);
    const auto payload = large.fields.find("payload");
    ok &= check(large.failure.empty() && large.exitStatus == 0 &&
                payload != large.fields.end() &&
                payload->second.size() == 1024 * 1024 &&
                payload->second.front() == 'q' &&
                payload->second.back() == 'q',
                "large adapter response is collected completely");

    return ok ? 0 : 1;
}
