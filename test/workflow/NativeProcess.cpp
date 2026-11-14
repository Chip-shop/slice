// Native supervisor tests exercise ownership, not hardware/proof conclusions.
#include "../../src/util/task/TaskInputAndExecution.h"
#include "../../src/util/task/RunProgressLog.h"
#include "../../src/util/process/RunExternalCommand.h"
#include <csignal>
#include <cstdlib>
#include <iostream>
#include <sys/stat.h>
#include <unistd.h>

using namespace veval::workflow;
int main(int argc, char **argv) {
    try {
        require(argc == 2, "usage: test_native_check_process OUT");
        const auto out = fs::absolute(argv[1]); fs::create_directories(out);
        veval::util::command_runner::installCancellationHandlers();
        const auto python = executable("python3");
        const auto bin = out / "forbidden-tools"; fs::create_directories(bin);
        for (const auto *name : {"systemd-run", "systemctl"}) {
            writeText(bin / name, "#!/bin/sh\necho unexpected-systemd >&2\nexit 99\n");
            ::chmod((bin / name).c_str(), 0700);
        }
        const auto path = bin.string() + ":" + (std::getenv("PATH") ? std::getenv("PATH") : "");
        ::setenv("PATH", path.c_str(), 1);
        ::setenv("DBUS_SESSION_BUS_ADDRESS", "unix:path=/nonexistent-veval-test-bus", 1);
        ::setenv("VEVAL_TEST_INHERITED", "spaces = literal $value", 1);
        Process p; p.root = out; p.out = out / "environment";
        auto r = p.run("inherit", {"/bin/sh", "-c", "printf '%s\\n' \"$VEVAL_TEST_INHERITED\"; pwd"});
        require(text(r["status"]) == "completed" && r["cleanup_confirmed"].is_true(), "native environment command failed");
        require(readText(fs::path(text(r["directory"])) / "stdout.log") == "spaces = literal $value\n" + out.string() + "\n", "environment or cwd lost");
        require(r["memory_max_bytes"].is_null() && text(r["supervision_scope"]) == "process-tree", "native default acquired a budget or lost tree ownership");
        p.reconcile();
        p.out = out / "missing-executable";
        r = p.run("missing", {"/nonexistent-veval-native-command"});
        require(text(r["status"]) == "failed" && numeric(r["exit_code"]) == 127 && r["cleanup_confirmed"].is_true(), "exec failure lost exit status or cleanup");
        const auto helper = out / "descendants.py";
        writeText(helper, R"PY(import os, sys, time
mode, dest = sys.argv[1:]
def remember():
    with open(dest, 'a') as f:
        f.write(str(os.getpid()) + '\n')
remember()
reader, writer = os.pipe()
for _ in range(2):
    if os.fork() == 0:
        os.close(reader)
        os.setsid()
        remember()
        if mode == 'memory':
            data = bytearray(40 * 1024 * 1024)
        os.write(writer, b'R')
        while True: time.sleep(.05)
os.close(writer)
for _ in range(2): os.read(reader, 1)
if mode == 'exit': sys.exit(0)
while True: time.sleep(.05)
)PY");
        for (const auto &mode : {"exit", "timeout", "memory"}) {
            p.out = out / mode; fs::create_directories(p.out);
            const auto pids = p.out / "pids";
            writeText(pids, "");
            p.deadline = monotonic() + (std::string(mode) == "timeout" ? 1 : 10);
            p.memoryBytes = std::string(mode) == "memory" ? 96ull * 1024 * 1024 : 0;
            r = p.run(mode, {python, helper.string(), mode, pids.string()});
            const auto expected = std::string(mode) == "exit" ? "success" : std::string(mode) == "memory" ? "memory-limit" : "timeout";
            require(text(r["result"]) == expected && r["cleanup_confirmed"].is_true(), std::string("wrong process-tree result: ") + mode);
            for (const auto &pid : words(readText(pids)))
                require(::kill(std::stoi(pid), 0) < 0 && errno == ESRCH, "owned descendant survived: " + pid);
            if (p.memoryBytes) {
                require(std::stoull(text(r["memory_peak_bytes"])) > p.memoryBytes, "aggregate working set was not counted");
                require(text(r["memory_limit_mode"]) == "sampled", "sampled limit misrepresented as a kernel hard cap");
            }
            p.reconcile();
        }
        std::cout << "native process tree: environment/cwd, unavailable systemd, exec failure, timeout, escaped descendants, aggregate memory and reconcile PASS\n";
        return 0;
    } catch (const std::exception &e) { std::cerr << e.what() << '\n'; return 1; }
}
