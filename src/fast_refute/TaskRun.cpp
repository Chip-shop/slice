#include "TaskRun.h"
#include "TaskIO.h"
#include "TaskProcess.h"
#include <algorithm>
#include <fstream>
#include <iostream>
#include <utility>

namespace veval::fast_refute::task {

void phase(const fs::path& out, const std::string& name, const std::string& state, double seconds) {
    const auto record = "{\"phase\":" + json(name) + ",\"state\":" + json(state) +
        ",\"elapsed_s\":" + std::to_string(seconds) + "}\n";
    save(out / "progress.json", record);
    std::ofstream events(out / "events.jsonl", std::ios::app); events << record;
    need(bool(events), "Cannot write task progress");
    std::cout << "TASK " << name << ' ' << state;
    if (state == "done") std::cout << " (" << seconds << " s)";
    std::cout << '\n' << std::flush;
}

std::vector<std::string> sbyArgs(std::vector<std::string> tail) {
    std::vector<std::string> args{"bash", (repositoryRoot() / "scripts/sby_dev.sh").string()};
    args.insert(args.end(), tail.begin(), tail.end());
    return args;
}

TaskRun::TaskRun(fs::path out, Clock::time_point start, unsigned seconds)
    : out_(std::move(out)), start_(start), budget_(seconds) {}

void TaskRun::limitBudget(unsigned seconds) {
    budget_ = std::min(budget_, static_cast<double>(seconds));
    if (elapsed(start_) >= budget_)
        throw TaskTimeout("SBY task timeout was exhausted during setup");
}

int TaskRun::stage(const std::string& name, const std::vector<std::string>& args,
                   bool forward, const fs::path& directory) const {
    // A spent budget is a timeout now: passed on as 0 it read as "no
    // deadline" and the stage ran unbounded.
    const auto remaining = budget_ - elapsed(start_);
    if (remaining <= 0) throw TaskTimeout("Task budget exhausted before " + name);
    phase(out_, name, "start");
    const auto begin = Clock::now();
    const auto code = command(args, out_ / (name + ".log"), remaining, forward, true, directory);
    phase(out_, name, "done", elapsed(begin));
    if (code == 124) throw TaskTimeout("Task budget exhausted during " + name);
    return code;
}

} // namespace veval::fast_refute::task
