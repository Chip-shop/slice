// Protocol/process fault peer, not a hardware model or solver oracle.
#include <csignal>
#include <cstdlib>
#include <fstream>
#include <iostream>
#include <string>
#include <sys/wait.h>
#include <unistd.h>

namespace {
[[noreturn]] void stall() {
    ::signal(SIGTERM, SIG_IGN);
    while (true) ::pause();
}
std::string environment(const char* name) {
    const auto* value = std::getenv(name); return value ? value : "";
}
void record(pid_t pid) {
    const auto path = environment("FR_TEST_PIDS");
    if (!path.empty()) { std::ofstream file(path, std::ios::app); file << pid << '\n'; }
}
bool isCheck(const std::string& line) {
    return line == "(check-sat)" || line.rfind("(check-sat-assuming ", 0) == 0 ||
           line.rfind("(check-sat-using ", 0) == 0;
}
int proxy() {
    const auto executable = environment("FR_TEST_REAL_SOLVER");
    const auto stopAt = std::stoul(environment("FR_TEST_QUERY"));
    const auto action = environment("FR_TEST_ACTION");
    unsigned session = 1;
    const auto sessionsPath = environment("FR_TEST_SESSIONS");
    if (!sessionsPath.empty()) {
        std::ifstream prior(sessionsPath);
        pid_t pid;
        while (prior >> pid) ++session;
        std::ofstream receipt(sessionsPath, std::ios::app);
        receipt << ::getpid() << '\n';
        if (!receipt) return 95;
    }
    const auto selected = environment("FR_TEST_SESSION");
    const auto target = selected.empty() ? 1 : std::stoul(selected);
    int channel[2];
    if (::pipe(channel) < 0) return 96;
    const auto child = ::fork();
    if (child < 0) return 97;
    if (!child) {
        ::close(channel[1]);
        if (::dup2(channel[0], STDIN_FILENO) < 0) ::_exit(98);
        ::close(channel[0]);
        ::execl(executable.c_str(), executable.c_str(), "-smt2", "-in", static_cast<char*>(nullptr));
        ::_exit(99);
    }
    record(child);
    ::close(channel[0]);
    std::string line; unsigned count = 0;
    while (std::getline(std::cin, line)) {
        if (isCheck(line) && ++count == stopAt && session == target) {
            if (action == "stall") stall();
            if (action == "unknown") { std::cout << "unknown\n" << std::flush; continue; }
            if (action == "error") { std::cout << "(error \"injected transport failure\")\n" << std::flush; continue; }
        }
        line += '\n';
        std::size_t offset = 0;
        while (offset < line.size()) {
            const auto sent = ::write(channel[1], line.data() + offset, line.size() - offset);
            if (sent < 0 && errno == EINTR) continue;
            if (sent <= 0) return 100;
            offset += static_cast<std::size_t>(sent);
        }
        if (line == "(exit)\n") break;
    }
    ::close(channel[1]);
    int status = 0;
    while (::waitpid(child, &status, 0) < 0 && errno == EINTR) {}
    return WIFEXITED(status) ? WEXITSTATUS(status) : 101;
}
}

int main(int argc, char** argv) {
    record(::getpid());
    const auto configured = environment("FR_TEST_MODE");
    const std::string mode = !configured.empty() ? configured : argc > 1 ? argv[1] : "normal";
    if (mode == "proxy") return proxy();
    if (mode == "exit") return 23;
    if (mode == "no-read") stall();
    std::string line;
    while (std::getline(std::cin, line)) {
        if (line == "(spawn-child)") {
            int ready[2];
            if (::pipe(ready) < 0) return 90;
            const auto child = ::fork();
            if (child < 0) return 91;
            if (!child) {
                ::close(ready[0]);
                if (::setpgid(0, 0) < 0) ::_exit(92);
                ::signal(SIGTERM, SIG_IGN);
                if (::write(ready[1], "R", 1) != 1) ::_exit(93);
                ::close(ready[1]);
                stall();
            }
            ::close(ready[1]);
            char byte;
            if (::read(ready[0], &byte, 1) != 1) return 94;
            ::close(ready[0]);
            std::cout << "(child " << child << ")\n" << std::flush;
        } else if (isCheck(line)) {
            if (mode == "stall" || mode == "descendant") stall();
            if (mode == "truncate") { std::cout << "(partial\n" << std::flush; return 24; }
            if (mode == "signal") { ::kill(::getpid(), SIGKILL); return 95; }
            if (mode == "error") std::cout << "(error \"unexpected ( token )\")\n";
            else if (mode == "invalid") std::cout << "sat unsat\n";
            else if (mode == "unknown" || mode == "unknown-late") std::cout << "unknown\n";
            else if (mode == "stderr") {
                for (int i = 0; i < 256; ++i) std::cerr << std::string(4096, 'e');
                std::cerr << std::flush;
                std::cout << "unknown\n";
            } else std::cout << "sat\n";
        } else if (line == "(get-unsat-core)") {
            std::cout << "(\nfr_context_1\nfr_context_22\n)\n";
        } else if (line.rfind("(get-value", 0) == 0) {
            if (mode == "wrong-value") std::cout << "((wrong #b0))\n";
            else std::cout << "((|a ( ; name| #b1))\n";
        } else if (line.rfind("(echo", 0) == 0) {
            std::cout << "\"veval-fr-finished\"\n";
        } else if (line == "(exit)") {
            if (mode == "exit-stall") stall();
            return mode == "late-error" || mode == "unknown-late" ? 25 : 0;
        }
        std::cout << std::flush;
    }
    return 0;
}
