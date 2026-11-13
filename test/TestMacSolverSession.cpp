#include "fast_refute/SolverSession.h"
#include "prove/SbyAdapterProcess.h"
#include "runtime/Process.h"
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
static bool externalCancellation() { return runtime::monotonic() >= cancellationDeadline; }
int main(int argc, char** argv) {
    if (argc == 4 && std::string(argv[1]) == "--adapter-worker") {
        // The child and its grandchild stay in this adapter's session, but
        // the grandchild changes process group. The outer supervisor must
        // still find it if the adapter times out or is killed unexpectedly.
        const std::string script = "import os,sys,time\n"
            "p=os.fork()\n"
            "if p==0:\n os.setpgrp()\n open(sys.argv[1], 'w').write(str(os.getpid()))\n time.sleep(30)\n os._exit(0)\n"
            "while not os.path.exists(sys.argv[1]): time.sleep(.01)\n"
            "if sys.argv[2]=='crash': os.kill(os.getppid(), 9)\n"
            "time.sleep(30)\n";
        try {
            (void)runtime::execute({"/usr/bin/python3", "-c", script, argv[2], argv[3]},
                std::filesystem::path(argv[2]).string()+".log", std::filesystem::temp_directory_path(),
                runtime::monotonic()+20, 0, 2, true);
        } catch (...) { return 3; }
        return 0;
    }
    auto pattern=(std::filesystem::temp_directory_path()/"veval-mac-solver-XXXXXX").string();
    auto directory=mkdtemp(pattern.data()); if (!directory) return 1;
    struct Cleanup { std::filesystem::path p; ~Cleanup(){std::error_code ec; std::filesystem::remove_all(p,ec);} } cleanup{directory};
    try {
        try { (void)runtime::program("z3"); }
        catch (const std::exception&) { std::cout << "Z3 is required for this test\n"; return 77; }
        fast_refute::SolverOptions options; options.command={"z3","-in"};
        fast_refute::SolverSession solver(options);
        solver.write("(set-logic QF_LIA)");
        solver.write("(declare-const x Int)");
        solver.write("(assert (> x 1))");
        solver.write("(assert (< x 0))");
        need(solver.checkSat()==fast_refute::SatResult::unsat, "Z3 returned an incorrect result");
        solver.finish();
        const auto done=runtime::execute({"/usr/bin/true"},cleanup.p/"normal.log",cleanup.p);
        need(done.exitCode==0 && done.cleanupComplete && !done.timedOut, "ordinary process did not cleanly finish: "+done.error);
        const auto split=runtime::execute({"/bin/sh","-c","printf 'out'; printf 'err' >&2"},
            cleanup.p/"out.log", cleanup.p, runtime::monotonic()+3, 0, 2, false, cleanup.p/"err.log");
        need(split.exitCode == 0 && split.cleanupComplete, "separate output logs failed");
        std::ifstream out(cleanup.p/"out.log"), err(cleanup.p/"err.log");
        std::string output, errorOutput; out >> output; err >> errorOutput;
        need(output == "out" && errorOutput == "err", "stdout and stderr were mixed");
        const auto timed=runtime::execute({"/bin/sh","-c","/bin/sleep 30 & wait"},cleanup.p/"timeout.log",cleanup.p,runtime::monotonic()+0.2);
        need(timed.timedOut && timed.cleanupComplete, "timeout did not clean its session: "+timed.error);
        cancellationDeadline = runtime::monotonic() + 0.2;
        const auto cancelled = runtime::execute({"/bin/sh", "-c", "/bin/sleep 30 & wait"},
            cleanup.p/"cancel.log", cleanup.p, runtime::monotonic()+10, 0, 2, false, {}, externalCancellation);
        need(cancelled.stopped && cancelled.cleanupComplete, "external cancellation failed: "+cancelled.error);
        try {
            (void)runtime::execute({"/usr/bin/true"},cleanup.p/"limit.log",cleanup.p,
                                   runtime::monotonic()+3,1024*1024);
            throw std::runtime_error("unsupported memory limit was accepted");
        } catch (const std::runtime_error& error) {
            need(std::string(error.what()).find("memory limits are not supported")!=std::string::npos,
                 "memory-limit refusal missing");
        }
        for (const auto mode : {"timeout", "crash"}) {
            const auto marker=cleanup.p / (std::string(mode)+".pid");
            const auto stopped=prove::detail::runAdapter({argv[0],"--adapter-worker",marker.string(),mode},
                                                         std::string(mode)=="timeout" ? 0.8 : 5);
            need(!stopped.failure.empty(), "killed adapter must not produce a successful verdict");
            std::ifstream file(marker); pid_t descendant = 0; file >> descendant;
            need(descendant > 0, "nested process was never launched");
            errno = 0;
            need(::getsid(descendant) < 0 && errno == ESRCH,
                 "outer supervisor did not clean the nested process after " + std::string(mode));
        }
        const auto adapter=prove::detail::runAdapter({"/usr/bin/printf","sby_verdict\\tproved\\n"},5);
        need(adapter.ran && adapter.exitStatus==0 && adapter.failure.empty() && adapter.fields.at("sby_verdict")=="proved",
             "adapter session failed: "+adapter.failure);
        std::cout << "Z3 session, process timeout/cleanup, adapter and memory-limit refusal passed\n";
        return 0;
    } catch(const std::exception& error) { std::cerr << error.what() << '\n'; return 1; }
}
