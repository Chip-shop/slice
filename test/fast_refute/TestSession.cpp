// Native M1 transport checks. Failure peers model OS/protocol faults, never RTL.
#include "fast_refute/SolverSession.h"

#include <algorithm>
#include <cerrno>
#include <csignal>
#include <fstream>
#include <iostream>
#include <sstream>
#include <stdexcept>
#ifdef __linux__
#include <sys/prctl.h>
#endif
#include <sys/wait.h>
#include <thread>
#include <unistd.h>

using namespace veval::fast_refute;
using namespace std::chrono_literals;

namespace {
unsigned passed = 0;
volatile sig_atomic_t cancelled = 0;
void cancel(int) { cancelled = 1; }
void need(bool condition, const std::string& message) {
    if (!condition) throw std::runtime_error(message);
}
template<class Function> void test(const std::string& name, Function function) {
    function(); ++passed; std::cout << "PASS " << name << '\n' << std::flush;
}
template<class Function> void failure(FailureKind kind, Function function) {
    try { function(); }
    catch (const SolverFailure& error) {
        need(error.kind == kind, "Wrong failure category: " + std::string(error.what()));
        return;
    }
    throw std::runtime_error("Expected a solver failure");
}
void cleaned(SolverSession& solver) {
    const auto result = solver.close();
    need(result.complete, "Incomplete cleanup: " + result.error);
    need(solver.close().exitStatus == result.exitStatus, "Close is not idempotent");
    int status = 0;
    need(::waitpid(solver.pid(), &status, WNOHANG) == -1 && errno == ECHILD,
         "Solver leader was not reaped");
}
SolverOptions peer(const std::string& program, const std::string& mode) {
    return {{program, mode}, 250ms, {}, nullptr};
}
void noChildren() {
    int status = 0;
    need(::waitpid(-1, &status, WNOHANG) == -1 && errno == ECHILD, "Leaked a child process");
}
}

int main(int argc, char** argv) {
    try {
        need(argc == 2, "Usage: test_fast_refute_session /path/to/solver_peer");
        const std::string program = argv[1];
#ifdef __linux__
        need(::prctl(PR_SET_CHILD_SUBREAPER, 1) == 0, "Cannot adopt test descendants");
#endif
        test("strict SMT syntax and quoted tokens", [] {
            const auto expr = parseOne("(a |(quoted ; name)| \"text ( \"\" quote )\" ; comment\n #b01)");
            need(parseOne(emit(expr)) == expr, "SMT round trip changed an expression");
            for (const std::string bad : {"(a |unterminated)", "(a", "a)", "a\"quoted\""}) {
                bool rejected = false;
                try { (void)parseOne(bad); } catch (const std::runtime_error&) { rejected = true; }
                need(rejected, "Malformed SMT was accepted: " + bad);
            }
            need(bitString(parseOne("#x2f")) == "00101111", "Hex value changed width");
            need(bitString(parseOne("#b0001")) == "0001", "Binary value changed width");
            need(bitString(parseOne("true")) == "1", "Boolean value mismatch");
        });
        test("missing executable cleans constructor state", [] {
            failure(FailureKind::startup, [] { SolverSession solver({{"/nonexistent/veval-fr-solver"}, 250ms, {}, nullptr}); });
            noChildren();
        });
        test("SMT source ranges preserve comments and quoted delimiters", [] {
            const std::string text = "; leading\n(a |;) (| \"quote \"\" (\") ; between\n bare\n(b ; inner\n c) ; trailing";
            std::vector<SourceRange> ranges;
            const auto forms = parseSmt(text, {}, &ranges);
            need(forms.size() == 3 && ranges.size() == forms.size(), "Wrong source range count");
            for (size_t i = 0; i < forms.size(); ++i) {
                const auto [begin, end] = ranges[i];
                need(begin < end && end <= text.size() && parseOne(text.substr(begin, end - begin)) == forms[i],
                     "Source range does not identify its complete expression");
                if (i) need(ranges[i - 1].second < begin, "Source ranges overlap");
            }
        });
        test("invalid options start no process", [] {
            failure(FailureKind::startup, [] { SolverSession solver({{}, 250ms, {}, nullptr}); });
            failure(FailureKind::startup, [] { SolverSession solver({{"unused"}, 0ms, {}, nullptr}); });
            noChildren();
        });
        test("normal query, multiline core and quoted value", [&] {
            SolverSession solver(peer(program, "normal"));
            need(solver.checkSat() == SatResult::sat, "SAT changed");
            need(solver.unsatCore() == std::vector<std::string>{"fr_context_1", "fr_context_22"},
                 "Multiline core symbols merged");
            const auto values = solver.values({parseOne("|a ( ; name|")});
            need(values.size() == 1 && bitString(values.front()) == "1", "Quoted get-value failed");
            solver.finish(); cleaned(solver);
        });
        test("UNKNOWN remains UNKNOWN", [&] {
            SolverSession solver(peer(program, "unknown"));
            need(solver.checkSat() == SatResult::unknown, "UNKNOWN became a verdict");
            solver.finish(); cleaned(solver);
        });
        for (const std::string name : {"z3", "cvc5"}) {
            test(name + " query assumptions and scoped constraints do not leak", [&] {
                const std::vector<std::string> args = name == "z3" ?
                    std::vector<std::string>{"z3", "-smt2", "-in"} :
                    std::vector<std::string>{"cvc5", "--incremental", "--lang", "smt2"};
                SolverSession solver({args, 2s, {}, nullptr});
                solver.write("(set-option :produce-models true)");
                if (name == "cvc5") solver.write("(set-option :produce-unsat-assumptions true)");
                else solver.write("(set-option :produce-unsat-cores true)");
                solver.write("(set-logic QF_UF)");
                for (const std::string symbol : {"g", "h", "p"})
                    solver.write("(declare-fun " + symbol + " () Bool)");
                solver.write("(assert (=> g p))");
                solver.write("(assert (=> h (not p)))");
                const auto g = parseOne("g"), h = parseOne("h");
                need(solver.checkSatAssuming({g, h}) == SatResult::unsat, "Missing activation conflict");
                std::vector<std::string> core;
                if (name == "z3") core = solver.unsatCore();
                else for (const auto& literal : solver.unsatAssumptions()) core.push_back(emit(literal));
                std::sort(core.begin(), core.end());
                need(core == std::vector<std::string>{"g", "h"}, "Wrong assumption conflict core");
                need(solver.checkSatAssuming({g, parseOne("(not h)")}) == SatResult::sat,
                     "Previous full activation leaked into local query");
                need(solver.values({parseOne("p")}) == std::vector<Expr>{parseOne("true")}, "Wrong local model");
                need(solver.checkSatAssuming({parseOne("(not g)"), h}) == SatResult::sat,
                     "Previous positive activation was retained");
                need(solver.values({parseOne("p")}) == std::vector<Expr>{parseOne("false")}, "Wrong switched model");
                solver.write("(push 1)");
                solver.write("(assert (not p))");
                need(solver.checkSatAssuming({g}) == SatResult::unsat, "Temporary constraint was ignored");
                solver.write("(pop 1)");
                need(solver.checkSatAssuming({g}) == SatResult::sat, "Temporary constraint survived pop");
                solver.write("(push 1)");
                solver.write("(assert (not p))");
                need(solver.checkSatAssuming({}) == SatResult::sat, "Empty assumptions retained the previous activation");
                solver.write("(pop 1)");
                solver.finish(); cleaned(solver);
            });
        }
        for (const auto& item : std::vector<std::pair<std::string, FailureKind>>{
                {"truncate", FailureKind::io}, {"signal", FailureKind::io},
                {"error", FailureKind::protocol}, {"invalid", FailureKind::protocol},
                {"stall", FailureKind::timeout}}) {
            test("process response fault: " + item.first, [&] {
                SolverSession solver(peer(program, item.first));
                failure(item.second, [&] { (void)solver.checkSat(); });
                cleaned(solver);
            });
        }
        test("early exit and broken input", [&] {
            SolverSession solver(peer(program, "exit"));
            siginfo_t info {};
            need(::waitid(P_PID, solver.pid(), &info, WEXITED | WNOWAIT) == 0, "Cannot retain exited peer");
            failure(FailureKind::io, [&] { solver.write("(check-sat)"); });
            cleaned(solver);
        });
        test("mismatched value is a protocol error", [&] {
            SolverSession solver(peer(program, "wrong-value"));
            failure(FailureKind::protocol, [&] { (void)solver.values({parseOne("a")}); });
            cleaned(solver);
        });
        test("stderr backpressure cannot deadlock stdout", [&] {
            SolverSession solver(peer(program, "stderr"));
            need(solver.checkSat() == SatResult::unknown, "stderr corrupted the result");
            solver.finish(); cleaned(solver);
        });
        test("blocked input has a host deadline", [&] {
            SolverSession solver(peer(program, "no-read"));
            failure(FailureKind::timeout, [&] { solver.write(std::string(4 * 1024 * 1024, 'x')); });
            cleaned(solver);
        });
        test("cancel signal interrupts a real blocked query", [&] {
            struct sigaction action {}, previous {};
            action.sa_handler = cancel; sigemptyset(&action.sa_mask);
            need(::sigaction(SIGUSR1, &action, &previous) == 0, "Install test signal");
            auto options = peer(program, "stall");
            options.timeout = 2s;
            options.cancelled = [] { return cancelled != 0; };
            SolverSession solver(std::move(options));
            std::thread sender([] { std::this_thread::sleep_for(30ms); ::kill(::getpid(), SIGUSR1); });
            try { failure(FailureKind::cancelled, [&] { (void)solver.checkSat(); }); }
            catch (...) { sender.join(); ::sigaction(SIGUSR1, &previous, nullptr); throw; }
            sender.join();
            ::sigaction(SIGUSR1, &previous, nullptr);
            cleaned(solver);
        });
        test("cleanup reaches a stubborn child in a different group", [&] {
            SolverSession solver(peer(program, "descendant"));
            const auto response = solver.request("(spawn-child)");
            need(response.list && response.items.size() == 2, "Missing descendant PID");
            const auto descendant = static_cast<pid_t>(std::stoi(response.items[1].atom));
            need(::getpgid(descendant) == descendant && ::getsid(descendant) == solver.pid(),
                 "Fault peer did not change groups inside owned session");
            failure(FailureKind::timeout, [&] { (void)solver.checkSat(); });
            cleaned(solver);
#ifdef __APPLE__
            // Orphaned processes on Darwin are reaped by launchd.
            need(::getsid(descendant) < 0 && errno == ESRCH, "Descendant survived cleanup");
#else
            int status = 0;
            need(::waitpid(descendant, &status, WNOHANG) == descendant && WIFSIGNALED(status),
                 "Descendant survived cleanup");
#endif
            noChildren();
        });
        for (const auto& item : std::vector<std::pair<std::string, FailureKind>>{
                {"late-error", FailureKind::io}, {"exit-stall", FailureKind::timeout}}) {
            test("final solver status: " + item.first, [&] {
                SolverSession solver(peer(program, item.first));
                need(solver.checkSat() == SatResult::sat, "Missing preliminary status");
                failure(item.second, [&] { solver.finish(); });
                cleaned(solver);
            });
        }
        test("destructor handles exception unwinding", [&] {
            try {
                SolverSession solver(peer(program, "normal"));
                throw std::runtime_error("intentional unwind");
            } catch (const std::runtime_error&) {}
            noChildren();
        });
        test("closed standard descriptors do not alias internal pipes", [&] {
            const auto child = ::fork();
            need(child >= 0, "Fork descriptor test");
            if (!child) {
                ::close(0); ::close(1); ::close(2);
                try {
                    SolverSession solver(peer(program, "normal"));
                    if (solver.checkSat() != SatResult::sat) ::_exit(1);
                    solver.finish();
                    ::_exit(0);
                } catch (...) { ::_exit(2); }
            }
            int status = 0;
            need(::waitpid(child, &status, 0) == child && WIFEXITED(status) && WEXITSTATUS(status) == 0,
                 "Closed standard descriptor case failed");
        });
        noChildren();
        std::cout << "PASS: " << passed << " native syntax/session checks\n";
        return 0;
    } catch (const std::exception& error) {
        std::cerr << "FAIL: " << error.what() << '\n';
        return 1;
    }
}
