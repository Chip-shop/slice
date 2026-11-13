#include "util/Executable.h"
#include "Support.h"
#include "Check.h"
#include "Journal.h"
#include "fast_refute/TaskIO.h"
#include "fast_refute/TaskProcess.h"
#include <algorithm>
#include <cmath>
#include <iostream>
#include <fstream>
#include <regex>
#include <sstream>
#include <thread>
#include <cerrno>
#include <csignal>
#include <sys/resource.h>
#include <sys/wait.h>
#include <unistd.h>

#ifdef __APPLE__
#include "runtime/Process.h"
namespace veval::check {
namespace {
// The supervisor keeps running when its caller is killed. On macOS an
// orphan is reparented, so this comparison cannot accept a recycled PID.
pid_t stageOwner = 0;
bool stageCancelled() {
    return interrupted() || ::getppid() != stageOwner;
}
}
int executeOwned(int, char **) { throw std::runtime_error("Linux stage launcher unavailable on macOS"); }
int superviseCommand(int, char **) { throw std::runtime_error("nested check supervision unavailable on macOS"); }
void Process::reconcile() {
    for (const auto &path : filesUnder(out / "commands")) {
        if (path.filename() != "command.json") continue;
        const auto record = jsonFile(path);
        if (text(record["schema"]) == "veval-check-command/1" && !record["cleanup_confirmed"].is_true())
            throw std::runtime_error("cannot confirm cleanup of an interrupted macOS stage: " + path.string());
    }
}
J Process::run(const std::string &stage, const std::vector<std::string> &argv, const fs::path &cwd) {
    require(!argv.empty(), "empty stage command");
    const auto ownerExited = [&] { return parentToMonitor > 0 && ::getppid() != parentToMonitor; };
    require(!interrupted() && !ownerExited(), "verification interrupted");
    require(memoryBytes == 0, "process-tree memory limits are unavailable on macOS");
    if (deadline <= monotonic()) throw Expired("task wall deadline exhausted");
    const auto started = monotonic();
    const auto serial = std::to_string(::getpid()) + "-" + std::to_string(
        std::chrono::steady_clock::now().time_since_epoch().count());
    const auto directory = out / "commands" / serial;
    fs::create_directories(directory);
    const auto working = cwd.empty() ? root : cwd;
    const bool limited = std::isfinite(deadline);
    J record = object({{"schema", str("veval-check-command/1")}, {"stage", str(stage)},
                       {"argv", stringArray(argv)}, {"directory", str(directory.string())},
                       {"cwd", str(working.string())}, {"started_monotonic", num(started)},
                       {"timeout_s", limited ? num(deadline - started) : J()},
                       {"task_deadline_monotonic", limited ? num(deadline) : J()},
                       {"timeout_scope", str(limited ? "task" : "none")},
                       {"memory_max_bytes", J()}, {"supervision_scope", str("session")},
                       {"status", str("starting")},
                       {"cleanup_confirmed", boolean(false)}});
    save(directory / "command.json", record);
    const auto owner = ::getpid();
    const auto supervisor = ::fork();
    if (supervisor == 0) {
        stageOwner = owner;
        try {
            const auto result = runtime::execute(argv, directory / "stdout.log", working,
                deadline, 0, 5, false, directory / "stderr.log", stageCancelled);
            put(record, "cleanup_confirmed", boolean(result.cleanupComplete));
            put(record, "wall_s", num(result.elapsed));
            put(record, "exit_code", num(result.exitCode));
            put(record, "memory_peak_bytes", J());
            put(record, "single_process_peak_kb", num(result.maxRssKb));
            const char *status = "failed";
            if (result.cleanupComplete) {
                if (result.stopped || stageCancelled()) status = "interrupted";
                else if (result.timedOut) status = "timeout";
                else if (result.exitCode == 0) status = "completed";
            }
            put(record, "status", str(status));
            if (!result.error.empty()) put(record, "reason", str(result.error));
            save(directory / "command.json", record);
            ::_exit(result.cleanupComplete ? 0 : 2);
        } catch (const std::exception &e) {
            put(record, "status", str("failed"));
            put(record, "reason", str(e.what()));
            try { save(directory / "command.json", record); } catch (...) {}
            ::_exit(2);
        }
    }
    require(supervisor > 0, "cannot fork stage supervisor");
    bool forwarded = false;
    int status = 0;
    for (;;) {
        const auto waited = ::waitpid(supervisor, &status, WNOHANG);
        if (waited == supervisor) break;
        if (waited < 0 && errno == EINTR) continue;
        require(waited == 0, "cannot wait for stage supervisor");
        if ((interrupted() || ownerExited()) && !forwarded) {
            ::kill(supervisor, SIGTERM);
            forwarded = true;
        }
        std::this_thread::sleep_for(std::chrono::milliseconds(20));
    }
    record = jsonFile(directory / "command.json");
    require(WIFEXITED(status) && WEXITSTATUS(status) == 0 && record["cleanup_confirmed"].is_true(),
        "cannot confirm cleanup of " + stage + "; see " + directory.string());
    return record;
}
}
#else
// Linux stages own a cgroup, including descendants with new sessions.
extern char **environ;
namespace veval::check {
namespace task = veval::fast_refute::task;
static std::string birth(const std::string &pid) {
    if (!std::regex_match(pid, std::regex("[0-9]+"))) return {};
    std::ifstream stream("/proc/" + pid + "/stat"); std::string value;
    if (!std::getline(stream, value)) return {};
    const auto end = value.rfind(')'); if (end == value.npos) return {};
    auto fields = words(value.substr(end + 1));
    // An exited owner can remain in /proc until its parent reaps it.
    return fields.size() > 19 && fields[0] != "Z" && fields[0] != "X" && fields[0] != "x" ? fields[19] : "";
}
static pid_t requestStop(const std::vector<std::string> &argv) {
    std::vector<char *> pointers;
    for (const auto &a : argv) pointers.push_back(const_cast<char *>(a.c_str()));
    pointers.push_back(nullptr);
    const pid_t pid = ::fork();
    if (pid == 0) { ::execvp(pointers[0], pointers.data()); _exit(127); }
    return pid;
}
// The stage's command runs as a child of this process, which stays the
// unit's main process so that systemd's receipt still describes the command:
// its exit status is handed on unchanged. Meanwhile the owner (the `veval
// check` that launched the stage) is checked once a second. If it is gone --
// killed hard, so it could not stop its stages itself -- the whole unit is
// stopped the way the owner would have stopped it: SIGTERM to every process
// in the cgroup, SIGKILL after TimeoutStopSec. Without this a solver whose
// owner died ran on to its own time limit until the next --resume.
int executeOwned(int argc, char **argv) {
    require(argc >= 7 && std::string(argv[5]) == "--", "invalid internal stage invocation");
    const std::string owner = argv[2], ownerBirth = argv[3], unit = argv[4];
    // A launcher whose owner died before service activation must not start a
    // late solver after resume has reconciled the old command receipt.
    require(!ownerBirth.empty() && birth(owner) == ownerBirth, "stage owner exited before activation");
    const pid_t child = ::fork();
    require(child >= 0, "cannot fork owned stage");
    if (child == 0) {
        ::execvp(argv[6], argv + 6);
        std::cerr << "veval: cannot execute owned stage: " << argv[6] << '\n';
        _exit(127);
    }
    auto ownerChecked = monotonic();
    while (true) {
        int status = 0;
        const pid_t waited = ::waitpid(child, &status, WNOHANG);
        if (waited == child) {
            if (WIFEXITED(status)) return WEXITSTATUS(status);
            return WIFSIGNALED(status) ? 128 + WTERMSIG(status) : 125;
        }
        require(waited == 0 || errno == EINTR, "cannot wait for owned stage");
        if (monotonic() - ownerChecked >= 1) {
            ownerChecked = monotonic();
            if (birth(owner) != ownerBirth) {
                std::cerr << "veval: stage owner " << owner << " exited; stopping " << unit << std::endl;
                // Do not wait for D-Bus before the direct cleanup fallback.
                const auto stopper = requestStop({"systemctl", "--user", "stop", "--no-block", unit});
                // If the stop job has not reached us, end the command directly.
                ::kill(child, SIGTERM);
                const auto grace = monotonic() + 5;
                bool alive = true;
                while (monotonic() < grace) {
                    const auto reaped = ::waitpid(child, &status, WNOHANG);
                    if (reaped == child || (reaped < 0 && errno == ECHILD)) { alive = false; break; }
                    std::this_thread::sleep_for(std::chrono::milliseconds(100));
                }
                // A reaped PID may already belong to somebody else.
                if (alive) {
                    ::kill(child, SIGKILL);
                    while (::waitpid(child, &status, 0) < 0 && errno == EINTR) {}
                }
                if (stopper > 0) {
                    while (monotonic() < grace && ::waitpid(stopper, &status, WNOHANG) == 0)
                        std::this_thread::sleep_for(std::chrono::milliseconds(100));
                    if (::waitpid(stopper, &status, WNOHANG) == 0) {
                        ::kill(stopper, SIGKILL);
                        while (::waitpid(stopper, &status, 0) < 0 && errno == EINTR) {}
                    }
                }
                return 143;
            }
        }
        std::this_thread::sleep_for(std::chrono::milliseconds(100));
    }
}
static std::vector<std::string> show(const std::string &unit) {
    return {"systemctl", "--user", "show", unit, "-p", "SubState", "-p", "Result",
            "-p", "ExecMainStatus", "-p", "MemoryPeak", "-p", "MemoryMax",
            "-p", "MemorySwapMax", "-p", "RuntimeMaxUSec", "-p", "ControlGroup", "-p", "LoadState"};
}
static void stop(const std::string &unit, const fs::path &directory, const std::string &group) {
    const auto state = task::fields(task::query(show(unit), directory / "before-stop.log"));
    auto load = state.find("LoadState");
    if (load == state.end() || load->second != "not-found")
        require(task::command({"systemctl", "--user", "stop", unit}, directory / "stop.log", 10, false, false) == 0,
                "cannot stop owned resource unit: " + unit);
    if (!group.empty()) {
        const fs::path events = fs::path("/sys/fs/cgroup" + group) / "cgroup.events";
        require(!fs::exists(events) || readText(events).find("populated 0") != std::string::npos,
                "resource unit cleanup incomplete: " + unit);
    }
}
void Process::reconcile() {
    // Replay's native qualification supervisor owns nested units as well.
    auto paths = filesUnder(out / "commands");
    const auto nested = filesUnder(out / "replay");
    paths.insert(paths.end(), nested.begin(), nested.end());
    for (const auto &path : paths) {
        if (path.filename() != "command.json") continue;
        auto record = jsonFile(path);
        if (text(record["schema"]) != "veval-check-command/1") continue;
        if (record["cleanup_confirmed"].is_true()) continue;
        auto unit = text(record["unit"]);
        require(std::regex_match(unit, std::regex("veval-check-[0-9-]+\\.service")), "invalid owned unit receipt");
        const auto props = task::fields(task::query(show(unit), path.parent_path() / "recover.log"));
        const auto f = props.find("ControlGroup");
        stop(unit, path.parent_path(), f == props.end() ? "" : f->second);
        put(record, "status", str("interrupted"));
        put(record, "cleanup_confirmed", boolean(true));
        put(record, "timing_incomplete", boolean(true));
        save(path, record);
    }
}
int superviseCommand(int argc, char **argv) {
    require(argc >= 6 && std::string(argv[4]) == "--", "invalid native supervision request");
    task::installCancellationHandlers();
    Process process; process.out = fs::absolute(argv[2]); process.root = fs::canonical(argv[3]);
    require(!fs::exists(process.out), "native supervision directory already exists");
    fs::create_directories(process.out);
    std::vector<std::string> command(argv + 5, argv + argc);
    // The containing check stage owns the global deadline. This nested unit
    // inherits its slice and lifetime, but adds no compute or memory budget.
    auto receipt = process.run("replay-qualification", command);
    const bool success = text(receipt["status"]) == "completed";
    if (success) put(receipt, "status", str("success"));
    save(process.out / "command.json", receipt);
    return success ? 0 : 2;
}
J Process::run(const std::string &stage, const std::vector<std::string> &argv, const fs::path &cwd) {
    require(!argv.empty(), "empty stage command");
    require(!interrupted(), "verification interrupted");
    const auto seconds = deadline - monotonic();
    const bool taskLimited = std::isfinite(deadline);
    if (seconds < .000001) throw Expired("task wall deadline exhausted");
    const auto started = monotonic();
    const auto serial = std::to_string(::getpid()) + "-" + std::to_string(
        std::chrono::steady_clock::now().time_since_epoch().count());
    auto directory = out / "commands" / serial;
    fs::create_directories(directory);
    const auto unit = "veval-check-" + serial + ".service";
    J record = object({{"schema", str("veval-check-command/1")}, {"stage", str(stage)}, {"unit", str(unit)}, {"argv", stringArray(argv)},
                       {"directory", str(directory.string())}, {"cwd", str((cwd.empty() ? root : cwd).string())},
                       {"started_monotonic", num(started)}, {"timeout_s", taskLimited ? num(seconds) : J()},
                       {"task_deadline_monotonic", taskLimited ? num(deadline) : J()},
                       {"timeout_scope", str(taskLimited ? "task" : "none")},
                       {"memory_max_bytes", memoryBytes?num(memoryBytes):J()}, {"status", str("starting")},
                       {"cleanup_confirmed", boolean(false)}});
    save(directory / "command.json", record);
    std::string group;
    try {
        // Respect externally selected slice limits across sibling stage units.
        // A service's BindsTo relationship alone does not inherit its memory cap.
        std::vector<std::string> launch{"systemd-run", "--user", "--slice-inherit", "--unit=" + unit,
            "--property=Type=exec", "--property=RemainAfterExit=yes",
            "--property=TimeoutStopSec=5s",
            "--property=KillMode=control-group", "--property=OOMPolicy=kill", "--property=LimitCORE=0",
            "--property=WorkingDirectory=" + (cwd.empty() ? root : cwd).string(),
            "--property=StandardOutput=append:" + (directory / "stdout.log").string(),
            "--property=StandardError=append:" + (directory / "stderr.log").string()};
        if (taskLimited) launch.push_back("--property=RuntimeMaxSec=" + std::to_string(seconds) + "s");
        if(memoryBytes) {
            launch.push_back("--property=MemoryMax="+std::to_string(memoryBytes));
            launch.push_back("--property=MemorySwapMax=0");
        }
        // Services are forked by the user manager, so shell ulimits would
        // otherwise be lost. Forward existing caller limits without inventing
        // a limit or relaxing one imposed by the caller.
        J inherited = object();
        for (const auto &limit : {std::make_pair(RLIMIT_AS, "LimitAS"), std::make_pair(RLIMIT_DATA, "LimitDATA")}) {
            struct rlimit value {};
            require(::getrlimit(limit.first, &value) == 0, "cannot read caller memory limits");
            if (value.rlim_cur == RLIM_INFINITY && value.rlim_max == RLIM_INFINITY) continue;
            auto bound = [](rlim_t n) { return n == RLIM_INFINITY ? std::string("infinity") : std::to_string(n); };
            const auto setting = bound(value.rlim_cur) + ":" + bound(value.rlim_max);
            launch.push_back(std::string("--property=") + limit.second + "=" + setting);
            put(inherited, limit.second, str(setting));
        }
        put(record, "inherited_memory_limits", inherited);
        // A bounded experiment's service owns the lifetime of these child
        // services even if its driver is killed before it can run cleanup.
        std::istringstream groups(readText("/proc/self/cgroup")); std::string row;
        while (std::getline(groups, row)) {
            auto owner = fs::path(row.substr(row.find_last_of(':') + 1)).filename().string();
            if (std::regex_match(owner, std::regex("veval-(fr-fm|check)-[0-9-]+\\.service"))) {
                launch.push_back("--property=BindsTo=" + owner);
                launch.push_back("--property=After=" + owner);
                put(record, "lifetime_owner", str(owner));
            }
        }
        for (char **p = environ; *p; ++p) {
            std::string key(*p); key.resize(key.find('='));
            if (std::regex_match(key, std::regex("[A-Za-z_][A-Za-z0-9_]*"))) launch.push_back("--setenv=" + key);
        }
        const auto owner = std::to_string(::getpid());
        const auto ownerBirth = birth(owner); require(!ownerBirth.empty(), "cannot identify stage owner");
        put(record, "owner_pid", str(owner)); put(record, "owner_birth", str(ownerBirth));
        save(directory / "command.json", record);
        launch.insert(launch.end(), {veval::util::currentExecutable().string(), "__check-exec", owner, ownerBirth, unit, "--"});
        launch.insert(launch.end(), argv.begin(), argv.end());
        auto remaining = [&] { return taskLimited ? std::max(.000001, deadline - monotonic()) : 0; };
        require(task::command(launch, directory / "launch.log", remaining(), false, true) == 0,
                "resource unit launch failed: " + directory.string());
        std::map<std::string, std::string> props;
        while (true) {
            props = task::fields(task::query(show(unit), directory / "resources.txt", remaining(), true));
            if (!props["ControlGroup"].empty()) group = props["ControlGroup"];
            auto state = props["SubState"];
            require(!state.empty(), "resource unit disappeared before collection");
            if (state == "exited" || state == "failed" || state == "dead" || interrupted() || monotonic() >= started + seconds) break;
            std::this_thread::sleep_for(std::chrono::milliseconds(50));
        }
        const bool exited = props["SubState"] == "exited" || props["SubState"] == "failed" || props["SubState"] == "dead";
        const bool timedOut = props["Result"] == "timeout" || (!exited && monotonic() >= started + seconds);
        stop(unit, directory, group);
        put(record, "cleanup_confirmed", boolean(true));
        put(record, "wall_s", num(monotonic() - started));
        put(record, "exit_code", num(props["ExecMainStatus"].empty() ? 125 : std::stoi(props["ExecMainStatus"])));
        put(record, "result", str(props["Result"]));
        put(record, "memory_peak_bytes", str(props["MemoryPeak"]));
        put(record, "control_group", str(group));
        put(record, "status", str(interrupted() ? "interrupted" : timedOut ? "timeout" :
            props["Result"] == "success" && props["ExecMainStatus"] == "0" ? "completed" : "failed"));
        save(directory / "command.json", record);
        return record;
    } catch (const std::exception &e) {
        const bool taskExpired = taskLimited && monotonic() >= deadline && !interrupted();
        put(record, "status", str(interrupted() ? "interrupted" : taskExpired ? "timeout" : "failed"));
        put(record, "reason", str(e.what()));
        try { stop(unit, directory, group); put(record, "cleanup_confirmed", boolean(true)); }
        catch (const std::exception &cleanup) { put(record, "cleanup_error", str(cleanup.what())); }
        put(record, "wall_s", num(monotonic() - started));
        save(directory / "command.json", record);
        if ((taskExpired || interrupted()) && record["cleanup_confirmed"].is_true()) return record;
        throw;
    }
}
}

#endif
