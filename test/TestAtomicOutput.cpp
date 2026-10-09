// Filesystem failure tests; these make no claims about hardware properties.
#include "util/AtomicOutput.h"
#include <csignal>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <poll.h>
#include <stdexcept>
#include <sys/resource.h>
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
        char pattern[] = "/tmp/veval-atomic-XXXXXX";
        const auto created = ::mkdtemp(pattern);
        require(created != nullptr, "mkdtemp failed");
        path = created;
    }
    ~Directory() { std::error_code ignored; std::filesystem::remove_all(path, ignored); }
};

int main() {
    using veval::util::writeAtomic;
    Directory dir;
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
        catch (...) { ::_exit(0); }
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
    std::cout << "atomic output: bytes, permissions, writer/stream/OS errors, interruption, rename, retry passed\n";
}
