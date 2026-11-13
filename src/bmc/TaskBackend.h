#pragma once

#include "SbyConfig.h"
#include "RunTask.h"

namespace veval::bmc::task {
// Backend receipts describe the checked model. Context methods decide whether
// that evidence transfers to the original task before publishing an Outcome.
struct Outcome { std::string verdict = "unknown", status, reason; int code = 0; };
Outcome stockOutcome(const GenerationConfig&, const fs::path& directory, int code);
int expectedExit(const GenerationConfig&, const std::string& status);
unsigned traceSteps(const fs::path& engine, const fs::path& log);
int executeSby(const TaskRun&, const std::string& stage, const fs::path& directory,
               std::vector<std::string> options = {});
enum class OriginalCheck { Refuted, BoundedClean, Unknown, Unavailable };
const char* toString(OriginalCheck);
// Refuted is returned only after a fresh original-model witness check.
// A required check throws when the native checker cannot run; otherwise its
// unavailability is evidence for the context method to interpret explicitly.
OriginalCheck confirmOriginal(const TaskRun&, const std::string& stage,
    const fs::path& model, const fs::path& result, unsigned depth, bool required);
Outcome runNative(const GenerationConfig&, const TaskRun&, std::vector<std::string> args);
Outcome runStock(const GenerationConfig&, const TaskRun&);
} // namespace veval::bmc::task
