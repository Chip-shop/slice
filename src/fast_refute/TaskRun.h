#pragma once

#include "TaskSpec.h"

namespace veval::fast_refute::task {
void phase(const fs::path& out, const std::string& name, const std::string& state, double seconds = 0);
std::vector<std::string> sbyArgs(std::vector<std::string> tail);

// Every setup, backend and confirmation stage consumes one shared deadline.
// The outer supervisor owns the cgroup and enforces aggregate resource limits.
class TaskRun {
public:
    TaskRun(fs::path out, Clock::time_point start, unsigned seconds);
    const fs::path& out() const { return out_; }
    double budget() const { return budget_; }
    void limitBudget(unsigned seconds);
    int stage(const std::string& name, const std::vector<std::string>& args,
              bool forward = false, const fs::path& directory = {}) const;
private:
    fs::path out_;
    Clock::time_point start_;
    double budget_;
};
int worker(const fs::path& out);
int supervise(const Task&, const fs::path& out);
} // namespace veval::fast_refute::task
