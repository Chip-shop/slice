#include "TaskRun.h"
#include "TaskIO.h"
#include "TaskProcess.h"
#include "SbyConfig.h"
#include "TaskBackend.h"
#include "TaskContext.h"
#include <fstream>
#include <iostream>
#include <sstream>
#include <utility>

namespace veval::fast_refute::task {

int worker(const fs::path& out) {
    const auto start = Clock::now();
    try {
        const auto token = env("VEVAL_TASK_UNIT");
        need(!token.empty() && read("/proc/self/cgroup").find(token) != std::string::npos,
             "Task worker requires the run command's resource cgroup");
        auto task = loadTask(out / "effective.json", out / "parse.log");
        fs::copy_file(task.source, out / "input.sby");
        // SBY sees the task without the consflow keys; the original file is
        // what gets fingerprinted and recorded. The keys themselves are read
        // below, once the task name is settled.
        const auto input = out / "input-for-sby.sby";
        save(input, withoutConsflow(read(task.source)));
        TaskRun run(out, start, task.seconds);
        if (task.action == "tasks") {
            need(run.stage("tasks", sbyArgs({"--dumptasks", input.string()}), false, task.directory) == 0,
                 "SBY could not list tasks; see tasks.log");
            save(out / "worker-result.json", "{\"status\":\"listed\",\"verdict\":null,\"exit_code\":0,\"reason\":\"SBY task list saved in tasks.log\"}\n");
            std::cout << read(out / "tasks.log"); return 0;
        }
        if (task.name.empty()) {
            need(run.stage("defaults", sbyArgs({"--dumpdefaults", input.string()}), false, task.directory) == 0,
                 "SBY could not expand default tasks; see defaults.log");
            std::istringstream names(read(out / "defaults.log")); std::vector<std::string> defaults; std::string name;
            while (std::getline(names, name)) if (!trim(name).empty()) defaults.push_back(trim(name));
            need(defaults.size() <= 1, "Several default tasks: select one after the .sby filename (use tasks to list them)");
            if (!defaults.empty()) task.name = defaults.front();
        }
        {
            // SBY's own task and tag expansion of the original file decides
            // which consflow lines apply to this task.
            auto expand = sbyArgs({"--dumpcfg", task.source.string()});
            if (!task.name.empty()) expand.push_back(task.name);
            need(run.stage("expand", expand, false, task.directory) == 0, "SBY could not expand the task configuration; see expand.log");
            consflowOptions(read(out / "expand.log"), task);
        }
        need(!(task.consflow && !task.context.empty()), "Use either `consflow on' in [options] or --context, not both");
        save(out / "effective.json", task.normalized());
        need(run.stage("input-hash", {"sha256sum", task.source.string()}) == 0, "Cannot fingerprint SBY input");
        fs::copy_file(out / "input-hash.log", out / "inputs.sha256");
        auto setup = sbyArgs({"--setup", "-d", (out / "sby").string(), input.string()});
        if (!task.name.empty()) setup.push_back(task.name);
        need(run.stage("setup", setup, false, task.directory) == 0, "SBY setup failed; see setup.log");
        const auto resolved = out / "sby/config.sby";
        fs::copy_file(resolved, out / "resolved.sby");
        need(run.stage("task-info", sbyArgs({"--dumptaskinfo", resolved.string()}), false, task.directory) == 0,
             "SBY could not inspect its resolved task; see task-info.log");
        const auto cfg = configuration(resolved, out / "task-info.log", out / "engines.log", task.consflow);
        if (!task.context.empty()) contextConfiguration(cfg);
        if (task.consflow) consflowConfiguration(cfg);
        const auto engineName = cfg.engines.front().substr(0, cfg.engines.front().find(' '));
        run.limitBudget(cfg.options.count("timeout")
            ? static_cast<unsigned>(number(cfg.options.at("timeout"), 1, 2147483647)) : task.seconds);
        auto args = cfg.native ? nativeArguments(cfg, out) : std::vector<std::string>{};
        const auto effective = query({"jq", "--arg", "mode", cfg.mode, "--argjson", "depth", std::to_string(cfg.depth),
            "--argjson", "engines", array(cfg.engines), "--argjson", "budget", std::to_string(run.budget()),
            ". + {mode:$mode,depth:$depth,engines:$engines,effective_time_limit_s:$budget}", (out / "effective.json").string()}, out / "effective.log");
        save(out / "effective.json", effective);
        save(out / "selection.json", "{\"scope\":\"sby-task\",\"task\":" + json(task.name) + ",\"source_verdict\":null}\n");
        std::cout << "TASK " << (task.name.empty() ? "default" : task.name) << " mode=" << cfg.mode << " depth=" << cfg.depth
                  << " engine=" << (cfg.native ? "native C++ fast_refute" : "SBY " + engineName)
                  << (task.consflow ? " consflow=on" : "") << '\n' << std::flush;
        // Fingerprint staged inputs, including [file] bodies and copied includes.
        std::vector<std::string> hashes{"sha256sum"};
        for (const auto& entry : fs::recursive_directory_iterator(out / "sby/src"))
            if (entry.is_regular_file()) hashes.push_back(entry.path().string());
        if (hashes.size() > 1) {
            need(run.stage("staged-hash", hashes) == 0, "Cannot fingerprint staged sources");
            std::ofstream manifest(out / "inputs.sha256", std::ios::app); manifest << read(out / "staged-hash.log");
            need(bool(manifest), "Cannot save staged-source hashes");
        }
        if (task.action == "check") {
            save(out / "worker-result.json", "{\"status\":\"checked\",\"verdict\":null,\"exit_code\":0,"
                "\"reason\":\"SBY configuration and source staging accepted; RTL and property checks run during verification\"}\n");
            phase(out, "checked", "done", elapsed(start)); return 0;
        }
        const auto outcome = cfg.native ? runNative(cfg, run, std::move(args))
            : task.consflow ? runConsflowContext(task, cfg, run)
            : !task.context.empty() ? runSmtContext(task, cfg, run)
            : runStock(cfg, run);
        const auto& [verdict, status, reason, exitCode] = outcome;
        need(run.stage("input-check", {"sha256sum", "-c", (out / "inputs.sha256").string()}) == 0,
             "Input files changed during the run; result withheld");
        save(out / "worker-result.json", "{\"status\":\"completed\",\"verdict\":" + json(verdict) +
            ",\"sby_status\":" + json(status) + ",\"exit_code\":" + std::to_string(exitCode) +
            ",\"backend\":" + json(cfg.native ? "native-fast-refute" : "sby-" + engineName) +
            ",\"method\":" + json(task.consflow ? "module-context-rtlil" :
                task.context.empty() ? (cfg.native ? "native-bounded-context" : "direct") : "module-context") +
            ",\"assumption_consistency\":" + json(cfg.native ? "unchecked" : "see SBY logs") +
            ",\"reason\":" + json(reason) + ",\"elapsed_s\":" + std::to_string(elapsed(start)) + "}\n");
        phase(out, "complete", "done", elapsed(start)); return 0;
    } catch (const TaskTimeout& error) {
        save(out / "worker-result.json", "{\"status\":\"timeout\",\"verdict\":null,\"reason\":" + json(error.what()) + "}\n");
        std::cerr << "TASK timeout: " << error.what() << '\n'; return 124;
    } catch (const std::exception& error) {
        save(out / "worker-result.json", "{\"status\":\"error\",\"verdict\":null,\"reason\":" + json(error.what()) + "}\n");
        std::cerr << "TASK error: " << error.what() << '\n'; return 1;
    }
}


} // namespace veval::fast_refute::task
