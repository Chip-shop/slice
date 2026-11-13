#include "SolverSession.h"
#include "util/ChildProcess.h"
#include "util/Platform.h"
#include "util/ProcessSession.h"

#include <algorithm>
#include <array>
#include <cerrno>
#include <climits>
#include <cstring>
#include <fcntl.h>
#include <poll.h>
#include <signal.h>
#include <sys/socket.h>
#include <sys/wait.h>
#include <thread>
#include <unistd.h>
#include <utility>

namespace veval::fast_refute {
namespace {
using Clock = std::chrono::steady_clock;
using Deadline = Clock::time_point;

struct Fd {
    int value = -1;
    Fd() = default;
    explicit Fd(int fd) : value(fd) {}
    Fd(Fd&& other) noexcept : value(std::exchange(other.value, -1)) {}
    Fd& operator=(Fd&& other) noexcept {
        if (this != &other) { reset(); value = std::exchange(other.value, -1); }
        return *this;
    }
    ~Fd() { reset(); }
    void reset() { if (value >= 0) ::close(std::exchange(value, -1)); }
};

[[noreturn]] void fail(FailureKind kind, const std::string& what) {
    throw SolverFailure(kind, what + ": " + std::strerror(errno));
}

std::array<Fd, 2> descriptors(bool socket) {
    int raw[2];
    const int status = util::closeOnExecPair(raw, socket);
    if (status < 0) fail(FailureKind::startup, "Create solver pipe");
    std::array<Fd, 2> pair{Fd(raw[0]), Fd(raw[1])};
    for (auto& fd : pair) {
        std::string error;
        if (!util::moveAboveStandardDescriptors(fd.value, error, "solver pipe"))
            throw SolverFailure(FailureKind::startup, error);
    }
    return pair;
}

void nonblocking(int fd) {
    const int flags = ::fcntl(fd, F_GETFL);
    if (flags < 0 || ::fcntl(fd, F_SETFL, flags | O_NONBLOCK) < 0)
        fail(FailureKind::startup, "Set nonblocking solver pipe");
}

// Only async-signal-safe functions are used between fork and exec.
[[noreturn]] void childFailure(int control, int code) {
    (void)::send(control, &code, sizeof code, MSG_NOSIGNAL);
    ::_exit(127);
}

SatResult satResult(const Expr& answer) {
    if (!answer.list) {
        if (answer.atom == "sat") return SatResult::sat;
        if (answer.atom == "unsat") return SatResult::unsat;
        if (answer.atom == "unknown") return SatResult::unknown;
    }
    throw SolverFailure(FailureKind::protocol, "Unexpected check-sat response: " + emit(answer));
}
} // namespace

struct SolverSession::Impl {
    SolverOptions options;
    pid_t child = -1;
    bool ownedSession = false;
    bool closed = false;
    bool stdoutEof = false;
    Fd input, output, errors;
    std::string buffer, stderrTail;
    CleanupResult cleanup;

    explicit Impl(SolverOptions value) : options(std::move(value)) {}

    Deadline deadline() const { return Clock::now() + options.timeout; }
    void check(Deadline end) const {
        if (options.cancelled && options.cancelled())
            throw SolverFailure(FailureKind::cancelled, "Solver operation cancelled");
        if (Clock::now() >= end)
            throw SolverFailure(FailureKind::timeout, "Solver communication deadline exceeded");
    }

    int pollUntil(pollfd* fds, nfds_t count, Deadline end) const {
        while (true) {
            check(end);
            const auto left = std::chrono::duration_cast<std::chrono::milliseconds>(end - Clock::now()).count();
            // A cancellation callback can also be set by another thread, with
            // no signal to interrupt this thread's poll.
            const int result = ::poll(fds, count, static_cast<int>(std::clamp<long long>(left + 1, 1, 50)));
            if (result < 0 && errno == EINTR) continue;
            if (result < 0) fail(FailureKind::io, "Poll solver pipes");
            check(end);
            if (result > 0) return result;
        }
    }

    // EOF is success only after the parent allowed exec. The CLOEXEC control
    // channel distinguishes an exec failure from an ordinary empty stdout.
    bool startupWord(int fd, int& code, Deadline end) {
        std::size_t size = 0;
        while (size < sizeof code) {
            pollfd descriptor{fd, POLLIN, 0};
            pollUntil(&descriptor, 1, end);
            const auto got = ::recv(fd, reinterpret_cast<char*>(&code) + size, sizeof code - size, 0);
            if (got < 0 && (errno == EINTR || errno == EAGAIN)) continue;
            if (got < 0) fail(FailureKind::startup, "Read solver startup receipt");
            if (got == 0) {
                if (size) throw SolverFailure(FailureKind::startup, "Truncated solver startup receipt");
                return false;
            }
            size += static_cast<std::size_t>(got);
        }
        return true;
    }

    void start() {
        if (options.command.empty() || options.command.front().empty())
            throw SolverFailure(FailureKind::startup, "Missing solver executable");
        if (options.timeout.count() <= 0 || options.timeout > std::chrono::hours(24))
            throw SolverFailure(FailureKind::startup, "Solver timeout must be in (0, 24 hours]");
        struct sigaction disposition {};
        if (::sigaction(SIGCHLD, nullptr, &disposition) < 0)
            fail(FailureKind::startup, "Inspect SIGCHLD");
        if (disposition.sa_handler != SIG_DFL || (disposition.sa_flags & SA_NOCLDWAIT))
            throw SolverFailure(FailureKind::startup, "Solver ownership requires default, waitable SIGCHLD");
        auto in = descriptors(true), out = descriptors(false), err = descriptors(false), control = descriptors(true);
        std::vector<char*> argv;
        for (auto& arg : options.command) argv.push_back(arg.data());
        argv.push_back(nullptr);
        const auto end = deadline();
        check(end);
        child = ::fork();
        if (child < 0) fail(FailureKind::startup, "Fork solver");
        if (child == 0) {
            ::close(in[0].value); ::close(out[0].value); ::close(err[0].value); ::close(control[0].value);
            if (::setsid() < 0) childFailure(control[1].value, errno);
            if (::dup2(in[1].value, STDIN_FILENO) < 0 || ::dup2(out[1].value, STDOUT_FILENO) < 0 ||
                ::dup2(err[1].value, STDERR_FILENO) < 0) childFailure(control[1].value, errno);
            ::close(in[1].value); ::close(out[1].value); ::close(err[1].value);
            struct sigaction normal {};
            normal.sa_handler = SIG_DFL;
            sigemptyset(&normal.sa_mask);
            for (int sig : {SIGINT, SIGTERM, SIGHUP, SIGPIPE, SIGCONT})
                if (::sigaction(sig, &normal, nullptr) < 0) childFailure(control[1].value, errno);
            sigset_t empty;
            sigemptyset(&empty);
            if (::sigprocmask(SIG_SETMASK, &empty, nullptr) < 0) childFailure(control[1].value, errno);
            int code = 0;
            if (::send(control[1].value, &code, sizeof code, MSG_NOSIGNAL) != sizeof code) ::_exit(126);
            char allowed = 0;
            ssize_t received;
            do { received = ::recv(control[1].value, &allowed, 1, 0); } while (received < 0 && errno == EINTR);
            if (received != 1 || allowed != 'G') ::_exit(126);
            ::execvp(argv.front(), argv.data());
            childFailure(control[1].value, errno);
        }
        in[1].reset(); out[1].reset(); err[1].reset(); control[1].reset();
        input = std::move(in[0]); output = std::move(out[0]); errors = std::move(err[0]);
        nonblocking(input.value); nonblocking(output.value); nonblocking(errors.value);
        nonblocking(control[0].value);
        int code = 0;
        if (!startupWord(control[0].value, code, end))
            throw SolverFailure(FailureKind::startup, "Solver child exited before session setup");
        if (code) throw SolverFailure(FailureKind::startup, "Solver child setup: " + std::string(std::strerror(code)));
        ownedSession = true;
        std::string error;
        if (!util::probePidfd(child, child, error)) {
            // The child is held before exec and cannot have descendants.
            ownedSession = false;
            throw SolverFailure(FailureKind::startup, error);
        }
        if (::send(control[0].value, "G", 1, MSG_NOSIGNAL) != 1) fail(FailureKind::startup, "Allow solver exec");
        if (startupWord(control[0].value, code, end))
            throw SolverFailure(FailureKind::startup, "Exec solver '" + options.command.front() + "': " + std::strerror(code));
    }

    void pump(Deadline end, bool writing) {
        std::array<pollfd, 3> fds{{{output.value, POLLIN, 0}, {errors.value, POLLIN, 0},
                                  {writing ? input.value : -1, POLLOUT, 0}}};
        pollUntil(fds.data(), fds.size(), end);
        for (std::size_t i = 0; i < 2; ++i) {
            if (!(fds[i].revents & (POLLIN | POLLHUP | POLLERR))) continue;
            char data[65536];
            const auto size = ::read(fds[i].fd, data, sizeof data);
            if (size < 0 && (errno == EINTR || errno == EAGAIN)) continue;
            if (size < 0) fail(FailureKind::io, "Read solver output");
            if (!size) {
                if (i == 0) { stdoutEof = true; output.reset(); }
                else errors.reset();
            } else if (i == 0) {
                buffer.append(data, static_cast<std::size_t>(size));
                if (buffer.size() > 64 * 1024 * 1024)
                    throw SolverFailure(FailureKind::protocol, "Solver response exceeds 64 MiB");
            } else {
                stderrTail.append(data, static_cast<std::size_t>(size));
                if (stderrTail.size() > 8192) stderrTail.erase(0, stderrTail.size() - 8192);
            }
        }
    }

    void send(const std::string& statement, Deadline end) {
        if (closed) throw SolverFailure(FailureKind::io, "Solver session is closed");
        if (options.dump) {
            *options.dump << statement << '\n'; options.dump->flush();
            if (!*options.dump) throw SolverFailure(FailureKind::io, "Write SMT transcript failed");
        }
        const auto text = statement + '\n';
        std::size_t offset = 0;
        while (offset < text.size()) {
            check(end);
            const auto sent = ::send(input.value, text.data() + offset, text.size() - offset, MSG_NOSIGNAL);
            if (sent < 0 && errno == EINTR) continue;
            if (sent < 0 && (errno == EAGAIN || errno == EWOULDBLOCK)) { pump(end, true); continue; }
            if (sent < 0) fail(FailureKind::io, "Write solver input");
            if (!sent) throw SolverFailure(FailureKind::io, "Solver input made no progress");
            offset += static_cast<std::size_t>(sent);
        }
    }

    Expr receive(Deadline end) {
        std::size_t cursor = 0;
        int depth = 0;
        char quote = 0;
        bool started = false, comment = false;
        while (true) {
            check(end);
            while (cursor < buffer.size()) {
                if ((cursor & 65535) == 0) check(end);
                const auto ch = buffer[cursor++];
                if (comment) { if (ch == '\n') comment = false; }
                else if (quote) { if (ch == quote) quote = 0; }
                else if (ch == ';') comment = true;
                else if (ch == '|' || ch == '"') { quote = ch; started = true; }
                else if (ch == '(') { ++depth; started = true; }
                else if (ch == ')') {
                    if (--depth < 0) throw SolverFailure(FailureKind::protocol, "Unbalanced solver response");
                } else if (!std::isspace(static_cast<unsigned char>(ch))) started = true;
                if (ch == '\n' && started && depth == 0 && !quote) {
                    const auto text = buffer.substr(0, cursor);
                    buffer.erase(0, cursor);
                    Expr expr;
                    try { expr = parseOne(text, [&] { check(end); }); }
                    catch (const SolverFailure&) { throw; }
                    catch (const std::exception& error) {
                        throw SolverFailure(FailureKind::protocol, "Malformed solver response: " + std::string(error.what()));
                    }
                    if (expr.list && !expr.items.empty() && expr.items.front().atom == "error")
                        throw SolverFailure(FailureKind::protocol, "Solver rejected a command: " + emit(expr));
                    return expr;
                }
            }
            if (stdoutEof)
                throw SolverFailure(FailureKind::io, "Solver exited before completing its response" +
                                    (stderrTail.empty() ? std::string() : ": " + stderrTail));
            pump(end, false);
        }
    }

    CleanupResult close() {
        if (closed) return cleanup;
        closed = true;
        input.reset(); output.reset(); errors.reset();
        if (child < 0) { cleanup.complete = true; return cleanup; }
        const auto end = Clock::now() + std::chrono::milliseconds(750);
        const auto grace = Clock::now() + std::chrono::milliseconds(30);
        std::string latest;
        while (Clock::now() < end) {
            siginfo_t info {};
            if (::waitid(P_PID, child, &info, WEXITED | WNOWAIT | WNOHANG) < 0) {
                if (errno == EINTR) continue;
                cleanup.error = "Lost wait ownership of solver: " + std::string(std::strerror(errno));
                return cleanup;
            }
            bool empty = !ownedSession && info.si_pid == child;
            if (ownedSession) {
                std::size_t active = 0;
                empty = util::inspectSession(child, active, latest) && active == 0;
            }
            if (empty && info.si_pid == child) {
                int status = 0;
                const auto reaped = ::waitpid(child, &status, WNOHANG);
                if (reaped < 0 && errno == EINTR) continue;
                if (reaped != child) { cleanup.error = "Failed to reap solver leader"; return cleanup; }
                cleanup.complete = true;
                cleanup.exitStatus = WIFEXITED(status) ? WEXITSTATUS(status) : 128 + WTERMSIG(status);
                return cleanup;
            }
            const int signum = Clock::now() < grace ? SIGTERM : SIGKILL;
            if (ownedSession) (void)util::signalSession(child, signum, latest);
            else if (::kill(child, signum) < 0 && errno != ESRCH) latest = std::strerror(errno);
            std::this_thread::sleep_for(std::chrono::milliseconds(5));
        }
        // An unconfirmed leader stays unreaped; never reuse its numeric SID.
        cleanup.error = "Solver session cleanup was not confirmed before deadline" +
                        (latest.empty() ? std::string() : ": " + latest);
        return cleanup;
    }
};

SolverSession::SolverSession(SolverOptions options) : impl_(std::make_unique<Impl>(std::move(options))) {
    try { impl_->start(); }
    catch (SolverFailure& error) {
        const auto cleanup = impl_->close();
        if (!cleanup.complete) throw SolverFailure(FailureKind::cleanup, cleanup.error);
        error.cleanupConfirmed = true;
        throw;
    }
    catch (...) {
        const auto cleanup = impl_->close();
        if (!cleanup.complete) throw SolverFailure(FailureKind::cleanup, cleanup.error);
        throw;
    }
}
SolverSession::~SolverSession() { try { (void)impl_->close(); } catch (...) {} }
void SolverSession::write(const std::string& statement) { impl_->send(statement, impl_->deadline()); }
Expr SolverSession::request(const std::string& statement) {
    const auto end = impl_->deadline();
    impl_->send(statement, end);
    return impl_->receive(end);
}
SatResult SolverSession::checkSat() {
    return satResult(request("(check-sat)"));
}
SatResult SolverSession::checkSatAssuming(const std::vector<Expr>& literals) {
    // Some SMT-LIB 2 parsers reject an empty assuming list. A plain check
    // has exactly the same semantics and clears the previous assumptions.
    if (literals.empty()) return checkSat();
    for (const auto& literal : literals) {
        if (literal.list && (literal.items.size() != 2 || literal.items[0] != Expr::symbol("not") ||
                             literal.items[1].list))
            throw SolverFailure(FailureKind::protocol, "Expected a propositional assumption literal");
    }
    return satResult(request("(check-sat-assuming " + emit(Expr::sequence(literals)) + ")"));
}
std::vector<Expr> SolverSession::values(const std::vector<Expr>& expressions) {
    if (expressions.empty()) return {};
    const auto response = request("(get-value " + emit(Expr::sequence(expressions)) + ")");
    if (!response.list || response.items.size() != expressions.size())
        throw SolverFailure(FailureKind::protocol, "Incomplete get-value response");
    std::vector<Expr> result;
    for (std::size_t i = 0; i < expressions.size(); ++i) {
        const auto& pair = response.items[i];
        if (!pair.list || pair.items.size() != 2 || pair.items[0] != expressions[i])
            throw SolverFailure(FailureKind::protocol, "Mismatched get-value expression");
        result.push_back(pair.items[1]);
    }
    return result;
}
std::vector<std::string> SolverSession::unsatCore() {
    const auto response = request("(get-unsat-core)");
    if (!response.list) throw SolverFailure(FailureKind::protocol, "Expected an unsat-core list");
    std::vector<std::string> result;
    for (const auto& label : response.items) {
        if (label.list) throw SolverFailure(FailureKind::protocol, "Expected an unsat-core symbol");
        result.push_back(label.atom);
    }
    return result;
}
std::vector<Expr> SolverSession::unsatAssumptions() {
    const auto response = request("(get-unsat-assumptions)");
    if (!response.list) throw SolverFailure(FailureKind::protocol, "Expected an unsat-assumptions list");
    return response.items;
}
void SolverSession::finish() {
    const auto echo = request("(echo \"veval-fr-finished\")");
    if (echo.list || (echo.atom != "\"veval-fr-finished\"" && echo.atom != "veval-fr-finished"))
        throw SolverFailure(FailureKind::protocol, "Solver did not acknowledge the end of the session");
    const auto end = impl_->deadline();
    impl_->send("(exit)", end);
    siginfo_t info {};
    while (true) {
        impl_->check(end);
        if (::waitid(P_PID, impl_->child, &info, WEXITED | WNOWAIT | WNOHANG) < 0) {
            if (errno == EINTR) continue;
            fail(FailureKind::io, "Wait for solver exit");
        }
        if (info.si_pid) break;
        std::this_thread::sleep_for(std::chrono::milliseconds(2));
    }
    const auto cleanup = close();
    if (!cleanup.complete) throw SolverFailure(FailureKind::cleanup, cleanup.error);
    if (info.si_code != CLD_EXITED || info.si_status != 0)
        throw SolverFailure(FailureKind::io, "Solver exited abnormally (status " + std::to_string(cleanup.exitStatus) + ")");
}
CleanupResult SolverSession::close() { return impl_->close(); }
int SolverSession::pid() const { return impl_->child; }

} // namespace veval::fast_refute
