#include "bmc/SolverSession.h"
#include "verification/ProcessRunner.h"
#include <chrono>
#include <filesystem>
#include <fstream>
#include <signal.h>
#include <sys/wait.h>
#include <iostream>
#include <stdexcept>
#include <unistd.h>
using namespace veval;
static void need(bool ok, const std::string& why) { if (!ok) throw std::runtime_error(why); }
static double cancellationDeadline = 0;
static bool externalCancellation() { return verification::monotonic() >= cancellationDeadline; }
int main(int argc, char** argv) {
    auto pattern=(std::filesystem::temp_directory_path()/"veval-mac-solver-XXXXXX").string();
    auto directory=mkdtemp(pattern.data()); if (!directory) return 1;
    struct Cleanup { std::filesystem::path p; ~Cleanup(){std::error_code ec; std::filesystem::remove_all(p,ec);} } cleanup{directory};
    try {
        try { (void)verification::program("z3"); }
        catch (const std::exception&) { std::cout << "Z3 is required for this test\n"; return 77; }
        bmc::SolverOptions options; options.command={"z3","-in"};
        bmc::SolverSession solver(options);
        solver.write("(set-logic QF_LIA)");
        solver.write("(declare-const x Int)");
        solver.write("(assert (> x 1))");
        solver.write("(assert (< x 0))");
        need(solver.checkSat()==bmc::SatResult::unsat, "Z3 returned an incorrect result");
        solver.finish();
        const auto done=verification::execute({"/usr/bin/true"},cleanup.p/"normal.log",cleanup.p);
        need(done.exitCode==0 && done.cleanupComplete && !done.timedOut, "ordinary process did not cleanly finish: "+done.error);
        const auto split=verification::execute({"/bin/sh","-c","printf 'out'; printf 'err' >&2"},
            cleanup.p/"out.log", cleanup.p, verification::monotonic()+3, 0, 2, false, cleanup.p/"err.log");
        need(split.exitCode == 0 && split.cleanupComplete, "separate output logs failed");
        std::ifstream out(cleanup.p/"out.log"), err(cleanup.p/"err.log");
        std::string output, errorOutput; out >> output; err >> errorOutput;
        need(output == "out" && errorOutput == "err", "stdout and stderr were mixed");
        const auto timed=verification::execute({"/bin/sh","-c","/bin/sleep 30 & wait"},cleanup.p/"timeout.log",cleanup.p,verification::monotonic()+0.2);
        need(timed.timedOut && timed.cleanupComplete, "timeout did not clean its session: "+timed.error);
        cancellationDeadline = verification::monotonic() + 0.2;
        const auto cancelled = verification::execute({"/bin/sh", "-c", "/bin/sleep 30 & wait"},
            cleanup.p/"cancel.log", cleanup.p, verification::monotonic()+10, 0, 2, false, {}, externalCancellation);
        need(cancelled.stopped && cancelled.cleanupComplete, "external cancellation failed: "+cancelled.error);
        try {
            (void)verification::execute({"/usr/bin/true"},cleanup.p/"limit.log",cleanup.p,
                                   verification::monotonic()+3,1024*1024);
            throw std::runtime_error("unsupported memory limit was accepted");
        } catch (const std::runtime_error& error) {
            need(std::string(error.what()).find("memory limits are not supported")!=std::string::npos,
                 "memory-limit refusal missing");
        }
        std::cout << "Z3 session, process timeout/cleanup and memory-limit refusal passed\n";
        return 0;
    } catch(const std::exception& error) { std::cerr << error.what() << '\n'; return 1; }
}
