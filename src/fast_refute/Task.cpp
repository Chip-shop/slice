#include "Task.h"
#include "Context.h"
#include "TaskIO.h"
#include "TaskProcess.h"
#include "TaskRun.h"
#include "TaskReport.h"
#include "util/ChildProcess.h"
#include <fcntl.h>
#include <iostream>
#include <sys/file.h>
#include <unistd.h>

namespace veval::fast_refute {
using namespace task;

int taskMain(int argc, char** argv) {
    try {
        std::string error; need(util::ensureWaitableChildren(error), error);
        installCancellationHandlers();
        need(argc >= 3, "Usage: veval-fast-refute run|check|tasks DESIGN.sby [TASK], or show DIRECTORY");
        const std::string verb = argv[1];
        if (argc == 3 && std::string(argv[2]) == "--help") {
            std::cout << "veval-fast-refute run DESIGN.sby [TASK] [-d DIRECTORY]\n"
                         "veval-fast-refute check DESIGN.sby [TASK] [-d DIRECTORY]\n"
                         "veval-fast-refute tasks DESIGN.sby\n"
                         "veval-fast-refute show DIRECTORY\n\n"
                         "Use normal SBY [tasks], [options], [engines], [script], [files] and [file] sections.\n"
                         "Engine fast_refute: native C++ BMC; engine smtbmc: original SBY BMC or induction.\n"
                         "--context INSTANCE applies module-context checking with smtbmc in either bmc or prove mode.\n"
                         "[options] consflow on + consflow_context INSTANCE/PATH applies the ConsFlow scheme at the RTLIL level:\n"
                         "the design is cut around that module by the consflow_context Yosys pass and the selected engine\n"
                         "(smtbmc, or abc pdr/bmc3) checks the unchanged property; counterexamples are confirmed on the original.\n"
                         "Contexts grow on inconclusive results; proofs require checked inclusion, failures require an original witness.\n"
                         "Select one task per invocation; a single default is selected automatically.\n"
                         "Paths and environment follow SBY: relative [files] paths use the caller's cwd.\n"
                         "--out is an alias for -d; output must be new and under experiment/.\n"
                         "Optional --time-limit SECONDS (1..1190), --memory-limit BYTES (67108864..64000000000).\n"
                         "SBY timeout further limits the task. All stages share the aggregate cgroup limit,\n"
                         "with zero swap and 5 seconds for cleanup. expect controls the completed run's exit code.\n"
                         "Example: run test/fast_refute/tasks/accumulator.sby refute\n";
            return 0;
        }
        if (verb == "__task-worker") { need(argc == 3, "Invalid worker invocation"); return worker(fs::canonical(argv[2])); }
        if (verb == "show") { need(argc == 3, "show takes one result directory"); return render(fs::canonical(argv[2])); }
        need(verb == "run" || verb == "check" || verb == "tasks", "Unknown task command");
        Task task; task.source = fs::canonical(argv[2]); task.directory = fs::current_path(); task.action = verb;
        need(task.source.extension() == ".sby" && fs::is_regular_file(task.source), "Input must be an SBY .sby file");
        fs::path out;
        for (int i = 3; i < argc; ++i) {
            const std::string arg = argv[i];
            if (arg == "--out" || arg == "-d" || arg == "--time-limit" || arg == "--memory-limit" || arg == "--context") {
                need(i + 1 < argc, "Missing value for " + arg); const std::string value = argv[++i];
                if (arg == "--time-limit") task.seconds = static_cast<unsigned>(number(value, 1, 1190));
                else if (arg == "--memory-limit") task.memory = number(value, 67108864, 64000000000ULL);
                else if (arg == "--context") {
                    need(task.context.empty() && verb != "tasks", "Specify one context for run or check");
                    (void)contextPath(value); task.context = value;
                }
                else { need(out.empty(), "Specify one output directory"); out = fs::weakly_canonical(fs::absolute(value)); }
            } else {
                need(arg.rfind('-', 0) != 0 && task.name.empty() && verb != "tasks", "Unexpected argument: " + arg);
                task.name = arg;
            }
        }
        // The consflow keys are read in the worker, once the task name is settled.
        fs::create_directories(repositoryRoot() / "experiment/sby-interface");
        if (out.empty()) out = repositoryRoot() / "experiment/sby-interface" /
            ("run-" + std::to_string(::getpid()) + '-' + std::to_string(Clock::now().time_since_epoch().count()));
        const auto relative = out.lexically_relative(fs::canonical(repositoryRoot() / "experiment"));
        need(!relative.empty() && relative != "." && *relative.begin() != "..", "Output must be a new directory under experiment/");
        const int lock = ::open((repositoryRoot() / "experiment/.fast-refute-fm.lock").c_str(), O_WRONLY | O_CREAT | O_CLOEXEC, 0600);
        need(lock >= 0, "Cannot open experiment lock");
        struct Lock { int fd; ~Lock() { ::close(fd); } } owner{lock};
        need(::flock(lock, LOCK_EX | LOCK_NB) == 0, "Another bounded FM task is running");
        fs::create_directories(out.parent_path()); need(fs::create_directory(out), "Refusing to overwrite an existing task directory");
        save(out / "effective.json", task.normalized());
        std::cout << "Task: " << task.source << ' ' << task.name << '\n'
                  << "Budget: " << task.seconds << " s + 5 s cleanup, " << task.memory << " aggregate bytes, no swap\n"
                  << "Output: " << out << '\n' << std::flush;
        return supervise(task, out);
    } catch (const std::exception& error) { std::cerr << "Task error: " << error.what() << '\n'; return cancellationSignal() ? 128 + cancellationSignal() : 1; }
}
} // namespace veval::fast_refute
