#pragma once

#include "TaskSpec.h"

namespace veval::bmc::task {
// SBY has already expanded tasks/tags and validated/staged this configuration.
// Inspect only its resolved options; scripts, file lists and embedded files are
// never interpreted or regenerated here. SBY remains the input parser.
struct GenerationConfig {
    std::map<std::string, std::string> options;
    std::vector<std::string> engines;
    std::string mode;
    unsigned depth = 20;
    bool native = false;
};
GenerationConfig configuration(const fs::path& path, const fs::path& info, const fs::path& log, bool consflow = false);
std::vector<std::string> nativeArguments(const GenerationConfig&, const fs::path& out);
std::string preparationConfig(const std::string& resolved);
void contextConfiguration(const GenerationConfig&);
void consflowOptions(const std::string& expanded, Task&);
std::string withoutConsflow(const std::string&);
std::string contextScript(const std::string& resolved, const std::string& plugin,
                          const std::string& keep, const std::string& report);
void consflowConfiguration(const GenerationConfig&);
} // namespace veval::bmc::task
