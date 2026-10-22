#pragma once

#include <chrono>
#include <filesystem>
#include <map>
#include <stdexcept>
#include <string>
#include <vector>

namespace veval::fast_refute::task {
namespace fs = std::filesystem;
using Clock = std::chrono::steady_clock;

// The public input is an SBY file. This is the internal supervised request.
struct Task {
    fs::path source, directory;
    std::string name, action = "run";
    unsigned seconds = 1190;
    unsigned long long memory = 64000000000ULL;
    std::string context;
    // The ConsFlow scheme, read from the .sby [options] section: `consflow on',
    // `consflow_context INSTANCE/PATH' and an optional `consflow_plugin FILE'.
    bool consflow = false;
    std::string consflowContext, consflowPlugin;
    std::string normalized() const;
};
struct TaskTimeout : std::runtime_error { using std::runtime_error::runtime_error; };
Task loadTask(const fs::path& source, const fs::path& log);
} // namespace veval::fast_refute::task
