// Filesystem failure tests; these make no claims about hardware properties.
#include "util/AtomicOutput.h"
#include <csignal>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <poll.h>
#include <stdexcept>
#include <sys/resource.h>
#include <sys/socket.h>
#include <sys/un.h>
#include <sys/wait.h>

static void require(bool condition, const char* message) {
    if (!condition) throw std::runtime_error(message);
}
static std::string read(const std::string& path) {
    std::ifstream stream(path, std::ios::binary);
    return {std::istreambuf_iterator<char>(stream), std::istreambuf_iterator<char>()};
}
struct Directory {
    std::string path;
    Directory() {
        auto pattern = (std::filesystem::temp_directory_path() /
                        "veval-atomic-XXXXXX").string();
        const auto created = ::mkdtemp(pattern.data());
        require(created != nullptr, "mkdtemp failed");
        path = created;
    }
    ~Directory() { std::error_code ignored; std::filesystem::remove_all(path, ignored); }
};

static void longFilenames() {
    using veval::util::writeAtomic;
    Directory dir;
    const long limit = ::pathconf(dir.path.c_str(), _PC_NAME_MAX);
    require(limit >= 254, "long-filename test requires NAME_MAX >= 254");
    // PLENA's failing Tier2 note had a valid 254-byte final basename.
    // Exercise both that length and the filesystem's exact boundary.
    for (const auto length : {std::size_t{254}, static_cast<std::size_t>(limit)}) {
        const auto name = std::string(length - 1, 'n');
        const auto first = dir.path + "/" + name + "a";
        const auto second = dir.path + "/" + name + "b";
        writeAtomic(first, [&](std::ostream& out) {
            out << "first complete output\n";
            // Two simultaneously open writes must retain independent temporaries.
            writeAtomic(second, [](std::ostream& nested) { nested << "second output\n"; });
        });
        require(read(first) == "first complete output\n" && read(second) == "second output\n",
                "long outputs collided or bytes changed");
        require(::chmod(first.c_str(), 0640) == 0, "long-target chmod failed");
        writeAtomic(first, [](std::ostream& out) { out << "replacement\n"; });
        struct stat saved{};
        require(read(first) == "replacement\n" && ::stat(first.c_str(), &saved) == 0 &&
                (saved.st_mode & 0777) == 0640, "long replacement lost bytes or permissions");
        bool failed = false;
        try {
            writeAtomic(first, [](std::ostream& out) {
                out << "incomplete";
                throw std::runtime_error("controlled long-output failure");
            });
        } catch (const std::runtime_error&) { failed = true; }
        require(failed && read(first) == "replacement\n", "long failed write lost old output");
        std::filesystem::remove(first);
        std::filesystem::remove(second);
        require(std::filesystem::is_empty(dir.path), "long-output temporary leaked");
    }
}

int main() {
    using veval::util::writeAtomic;
    Directory dir;
    // Each child captures its startup mask independently, before any atomic write.
    for (const mode_t mask : {0022, 0027, 0077}) {
        const auto child = ::fork();
        require(child >= 0, "permission-test fork failed");
        if (child == 0) {
            ::umask(mask);
            veval::util::atomicOutputCreationMode();
            const auto ordinary = dir.path + "/ordinary";
            const auto atomic = dir.path + "/atomic";
            { std::ofstream out(ordinary); out << "new ledger\n"; }
            writeAtomic(atomic, [](std::ostream& out) { out << "new ledger\n"; });
            struct stat direct{}, published{};
            const bool sameMode = ::stat(ordinary.c_str(), &direct) == 0 &&
                ::stat(atomic.c_str(), &published) == 0 &&
                (direct.st_mode & 0777) == (published.st_mode & 0777) &&
                (published.st_mode & 0777) == (0666 & ~mask);
            const mode_t current = ::umask(mask);
            ::unlink(ordinary.c_str());
            ::unlink(atomic.c_str());
            ::_exit(sameMode && current == mask ? 0 : 1);
        }
        int status;
        require(::waitpid(child, &status, 0) == child && WIFEXITED(status) &&
                WEXITSTATUS(status) == 0, "new atomic file changed mode or umask");
    }
    longFilenames();
    const std::string target = dir.path + "/verdicts.json";
    const std::string old = "previous complete ledger\n";
    const std::string large(2 * 1024 * 1024, 'x');
    { std::ofstream out(target); out << old; }
    require(::chmod(target.c_str(), 0640) == 0, "chmod failed");
    writeAtomic(target, [&](std::ostream& out) { out << large; });
    require(read(target) == large, "successful output bytes differ");
    struct stat saved{};
    require(::stat(target.c_str(), &saved) == 0 && (saved.st_mode & 0777) == 0640,
            "existing permissions changed");
    { std::ofstream out(target); out << old; }
    auto failurePreserves = [&](const std::function<void(std::ostream&)>& writer) {
        bool failed = false;
        try { writeAtomic(target, writer); } catch (const std::exception&) { failed = true; }
        require(failed, "write failure reported success");
        require(read(target) == old, "failed write replaced old destination");
        for (const auto& entry : std::filesystem::directory_iterator(dir.path))
            require(entry.path().filename() == "verdicts.json", "temporary file leaked");
    };
    failurePreserves([&](std::ostream& out) {
        out << large << std::flush;
        throw std::runtime_error("writer failed");
    });
    failurePreserves([](std::ostream& out) { out.setstate(std::ios::badbit); });
    failurePreserves([](std::ostream& out) {
        out.exceptions(std::ios::goodbit);
        out.setstate(std::ios::failbit);
    });

    const pid_t limited = ::fork();
    require(limited >= 0, "fork failed");
    if (limited == 0) {
        ::signal(SIGXFSZ, SIG_IGN);
        const rlimit cap{1024, 1024};
        if (::setrlimit(RLIMIT_FSIZE, &cap) != 0) ::_exit(3);
        try { writeAtomic(target, [&](std::ostream& out) { out << large; }); }
        catch (const veval::util::AtomicOutputError& error) {
            ::_exit(!error.published() && error.code().value() == EFBIG &&
                std::string(error.what()).find(target) != std::string::npos ? 0 : 7);
        }
        catch (...) { ::_exit(8); }
        ::_exit(4);
    }
    int status;
    require(::waitpid(limited, &status, 0) == limited && WIFEXITED(status) &&
            WEXITSTATUS(status) == 0, "filesystem limit did not fail the write");
    require(read(target) == old, "filesystem error destroyed old output");

    int channel[2];
    require(::pipe(channel) == 0, "pipe failed");
    const pid_t interrupted = ::fork();
    require(interrupted >= 0, "fork failed");
    if (interrupted == 0) {
        ::close(channel[0]);
        writeAtomic(target, [&](std::ostream& out) {
            out << large << std::flush;
            if (::write(channel[1], "x", 1) != 1) ::_exit(5);
            for (;;) ::pause();
        });
        ::_exit(6);
    }
    ::close(channel[1]);
    pollfd ready{channel[0], POLLIN, 0};
    const bool started = ::poll(&ready, 1, 2000) == 1;
    char marker = 0;
    const bool written = started && ::read(channel[0], &marker, 1) == 1 && marker == 'x';
    ::close(channel[0]);
    ::kill(interrupted, SIGKILL);
    require(::waitpid(interrupted, &status, 0) == interrupted, "interrupted writer not reaped");
    require(written && read(target) == old, "interruption destroyed old output");
    for (const auto& entry : std::filesystem::directory_iterator(dir.path))
        if (entry.path().filename() != "verdicts.json") std::filesystem::remove(entry.path());

    const std::string blocked = dir.path + "/directory";
    std::filesystem::create_directory(blocked);
    bool failed = false;
    try { writeAtomic(blocked, [](std::ostream& out) { out << "no"; }); }
    catch (const std::exception&) { failed = true; }
    require(failed && std::filesystem::is_directory(blocked), "rename failure ignored");
    writeAtomic(target, [&](std::ostream& out) { out << "new complete ledger\n"; });
    require(read(target) == "new complete ledger\n", "retry failed");
    using veval::util::AtomicOutputError;
    bool streamError = false;
    try { writeAtomic(target, [](std::ostream& out) { out.setstate(std::ios::badbit); }); }
    catch (const AtomicOutputError& error) {
        streamError = !error.published() && error.code().value() == EIO &&
            std::string(error.what()).find(target) != std::string::npos;
    }
    require(streamError, "stream failure lacks path/errno/publication state");
    for (const auto& destination : {target, dir.path + "/missing"}) {
        const auto link = dir.path + "/link";
        require(::symlink(destination.c_str(), link.c_str()) == 0, "symlink failed");
        bool called = false, rejected = false;
        try { writeAtomic(link, [&](std::ostream&) { called = true; }); }
        catch (const AtomicOutputError& error) {
            rejected = !error.published() && error.code().value() == ELOOP;
        }
        require(rejected && !called && std::filesystem::is_symlink(link),
                "existing/dangling symlink mutated");
        ::unlink(link.c_str());
    }
    auto rejectsSpecial = [&](const std::string& path) {
        struct stat before{}, after{};
        require(::lstat(path.c_str(), &before) == 0, "special target missing");
        bool called = false, rejected = false;
        try { writeAtomic(path, [&](std::ostream&) { called = true; }); }
        catch (const AtomicOutputError& error) {
            rejected = !error.published() && error.code().value() == EINVAL &&
                std::string(error.what()).find(path) != std::string::npos;
        }
        require(rejected && !called && ::lstat(path.c_str(), &after) == 0 &&
                before.st_ino == after.st_ino && before.st_mode == after.st_mode,
                "nonregular target replaced or callback invoked");
    };
    const auto fifo = dir.path + "/fifo";
    require(::mkfifo(fifo.c_str(), 0600) == 0, "mkfifo failed");
    rejectsSpecial(fifo);
    rejectsSpecial(blocked);
    rejectsSpecial("/dev/null");
    const auto socketPath = dir.path + "/socket";
    const int socketFd = ::socket(AF_UNIX, SOCK_STREAM | SOCK_CLOEXEC, 0);
    sockaddr_un address{}; address.sun_family = AF_UNIX;
    require(socketFd >= 0 && socketPath.size() < sizeof(address.sun_path), "socket setup failed");
    socketPath.copy(address.sun_path, socketPath.size());
    require(::bind(socketFd, reinterpret_cast<sockaddr*>(&address), sizeof(address)) == 0,
            "socket bind failed");
    rejectsSpecial(socketPath); ::close(socketFd);
    // Recheck after the callback: a replaced destination must not be published over.
    const auto changed = dir.path + "/changed";
    bool rechecked = false;
    try { writeAtomic(changed, [&](std::ostream& out) {
        out << "new bytes";
        require(::mkfifo(changed.c_str(), 0600) == 0, "callback fifo failed");
    }); } catch (const AtomicOutputError& error) {
        rechecked = !error.published() && error.code().value() == EINVAL;
    }
    struct stat changedStatus{};
    require(rechecked && ::lstat(changed.c_str(), &changedStatus) == 0 &&
            S_ISFIFO(changedStatus.st_mode), "prepublish nonregular recheck missing");
    // A controlled descriptor fault invokes the real fsync(EBADF) AFTER rename.
    // No syscall is mocked; the newly published complete file must remain.
    bool publishedFailure = false;
    try {
        writeAtomic(target, [&](std::ostream& out) {
            int parentFd = -1;
            for (const auto& entry : std::filesystem::directory_iterator("/proc/self/fd")) {
                std::error_code error;
                if (std::filesystem::read_symlink(entry.path(), error) == dir.path)
                    parentFd = std::stoi(entry.path().filename().string());
            }
            require(parentFd >= 0 && ::close(parentFd) == 0, "directory FD fault failed");
            out << "published despite durability fault\n";
        });
    } catch (const AtomicOutputError& error) {
        publishedFailure = error.published() && error.code().value() == EBADF &&
            std::string(error.what()).find("published but directory durability unconfirmed") != std::string::npos;
    }
    require(publishedFailure && read(target) == "published despite durability fault\n",
            "post-rename failure misreported or publication lost");
    std::cout << "atomic output: 254-byte/NAME_MAX filenames, independent temporaries, three creation umasks, existing permissions, bytes, writer/stream/OS errors, interruption, rename, retry, symlinks, nonregular targets/recheck, post-publication durability failure passed\n";
}
