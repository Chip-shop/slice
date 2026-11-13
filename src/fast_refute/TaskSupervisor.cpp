#include "util/Executable.h"
#include "TaskRun.h"
#include "TaskIO.h"
#include "TaskProcess.h"
#include "TaskReport.h"
#include <fstream>
#include <iostream>
#include <regex>
#include <thread>
#include <unistd.h>

extern char** environ;

namespace veval::fast_refute::task {

std::vector<std::string> showCommand(const std::string& unit) {
    return {"systemctl", "--user", "show", unit, "-p", "SubState", "-p", "Result", "-p", "ExecMainStatus",
        "-p", "MemoryCurrent", "-p", "MemoryPeak", "-p", "MemoryMax", "-p", "MemorySwapMax", "-p", "ControlGroup",
        "-p", "RuntimeMaxUSec", "-p", "TimeoutStopUSec"};
}
int supervise(const Task& task, const fs::path& out) {
    const auto start = Clock::now();
    const auto unit = "veval-task-" + std::to_string(::getpid()) + '-' +
        std::to_string(Clock::now().time_since_epoch().count()) + ".service";
    bool launched = false, cleaned = false;
    std::string group, failure, result = "error";
    std::map<std::string, std::string> receipt;
    auto cleanup = [&] {
        if (!launched) return;
        need(command({"systemctl", "--user", "stop", unit}, out / "stop.log", 8) == 0, "Could not stop task resource unit");
        if (!group.empty() && fs::exists(fs::path("/sys/fs/cgroup" + group) / "cgroup.events")) {
            need(read(fs::path("/sys/fs/cgroup" + group) / "cgroup.events").find("populated 0") != std::string::npos,
                 "Task descendants remain in resource cgroup");
        }
        cleaned = true;
    };
    try {
        std::vector<std::string> args{"systemd-run", "--user", "--unit=" + unit, "--property=Type=exec",
            "--property=RemainAfterExit=yes", "--property=MemoryMax=" + std::to_string(task.memory),
            "--property=MemorySwapMax=0", "--property=RuntimeMaxSec=" + std::to_string(task.seconds) + "s",
            "--property=TimeoutStopSec=5s", "--property=KillMode=control-group", "--property=OOMPolicy=kill", "--property=LimitCORE=0",
            "--property=WorkingDirectory=" + repositoryRoot().string(), "--property=StandardOutput=append:" + (out / "task.log").string(),
            "--property=StandardError=append:" + (out / "task.log").string(), "--setenv=VEVAL_TASK_UNIT=" + unit,
            "--setenv=PATH=" + env("OSS_CAD_BIN", env("HOME") + "/.local/oss-cad-suite/bin") + ':' + env("PATH"),
            "--setenv=PYTHONDONTWRITEBYTECODE=1"};
        // SBY expands environment variables in file paths and configuration.
        // Forward names only: systemd-run reads their values from its own
        // inherited environment, without placing secrets in the argv text.
        for (char** entry = environ; *entry; ++entry) {
            const std::string variable = *entry;
            const auto key = variable.substr(0, variable.find('='));
            if (std::regex_match(key, std::regex("[A-Za-z_][A-Za-z0-9_]*")) &&
                key != "PATH" && key != "VEVAL_TASK_UNIT" && key != "PYTHONDONTWRITEBYTECODE")
                args.push_back("--setenv=" + key);
        }
        args.insert(args.end(), {veval::util::currentExecutable().string(), "__task-worker", out.string()});
        // Remember the unit even on launcher timeout, so exception cleanup can
        // stop a job that systemd accepted before its client failed.
        launched = true;
        need(command(args, out / "launch.log") == 0, "Resource unit did not start; see launch.log");
        receipt = fields(query(showCommand(unit), out / "resource-start.txt"));
        group = receipt["ControlGroup"];
        need(receipt["MemoryMax"] == std::to_string(task.memory) && receipt["MemorySwapMax"] == "0",
             "Effective aggregate memory limits differ from the task");
        need(durationSeconds(receipt["RuntimeMaxUSec"]) == task.seconds && durationSeconds(receipt["TimeoutStopUSec"]) == 5,
             "Effective runtime limits differ from the task");
        save(out / "resource-unit.txt", unit + '\n');
        std::ifstream tail(out / "task.log"); double nextHeartbeat = 0;
        for (;;) {
            if (tail.is_open()) {
                tail.clear(); std::string line;
                while (std::getline(tail, line)) std::cout << line << '\n' << std::flush;
            } else tail.open(out / "task.log");
            receipt = fields(query(showCommand(unit), out / "resource-receipt.txt"));
            const auto state = receipt["SubState"];
            if (cancellationSignal() || elapsed(start) > task.seconds + 8) break;
            if (state == "exited" || state == "failed" || state == "dead") break;
            need(!state.empty(), "Resource unit disappeared before result collection");
            if (elapsed(start) >= nextHeartbeat) {
                std::cout << "TASK running elapsed=" << elapsed(start) << " s memory=" << receipt["MemoryCurrent"] << " bytes\n" << std::flush;
                nextHeartbeat = elapsed(start) + 5;
            }
            std::this_thread::sleep_for(std::chrono::milliseconds(200));
        }
        if (tail.is_open()) { tail.clear(); std::string line; while (std::getline(tail, line)) std::cout << line << '\n'; }
        result = cancellationSignal() ? "cancelled" : receipt["Result"];
        if (!cancellationSignal() && receipt["ExecMainStatus"] == "124") result = "timeout";
        if (elapsed(start) > task.seconds + 8 && result == "success") result = "timeout";
        cleanup();
    } catch (const std::exception& error) {
        failure = error.what(); result = "error";
        try { cleanup(); } catch (const std::exception& e) { failure += "; " + std::string(e.what()); }
    }
    const bool success = result == "success" && receipt["ExecMainStatus"] == "0" && cleaned;
    std::string payload;
    if (success && fs::exists(out / "worker-result.json")) payload = read(out / "worker-result.json");
    else {
        const auto state = result == "timeout" || result == "cancelled" || result == "oom-kill" ? result : "error";
        if (failure.empty() && fs::exists(out / "worker-result.json"))
            failure = trim(jq(".reason", out / "worker-result.json", out / "failure.log"));
        if (failure.empty()) failure = "Task stopped: " + result + "; see task.log and resource-receipt.txt";
        // The process exit code, decided here once and written into the
        // result so that the report shows what the caller will see.
        const int code = cancellationSignal() ? 128 + cancellationSignal() : result == "timeout" ? 124 : 1;
        payload = "{\"status\":" + json(state) + ",\"verdict\":null,\"exit_code\":" + std::to_string(code) +
            ",\"reason\":" + json(failure) + '}';
    }
    save(out / "execution.json", payload);
    const auto peak = receipt["MemoryPeak"];
    const auto numericPeak = !peak.empty() && peak.find_first_not_of("0123456789") == peak.npos ? peak : "null";
    save(out / "resources.json", "{\"unit\":" + json(unit) + ",\"result\":" + json(result) +
        ",\"elapsed_s\":" + std::to_string(elapsed(start)) + ",\"peak_bytes\":" + numericPeak +
        ",\"memory_max_bytes\":" + std::to_string(task.memory) + ",\"swap_max_bytes\":0,\"time_limit_s\":" +
        std::to_string(task.seconds) + ",\"cleanup_grace_s\":5,\"cleanup_confirmed\":" + (cleaned ? "true" : "false") + "}\n");
    return publishResult(out);
}

} // namespace veval::fast_refute::task
