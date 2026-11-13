#pragma once

#include "TaskSpec.h"

namespace veval::bmc::task {
int render(const fs::path& out);
// Combine final worker/resource receipts, publish the report, return its exit code.
int publishResult(const fs::path& out);
} // namespace veval::bmc::task
