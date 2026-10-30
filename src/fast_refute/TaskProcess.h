#pragma once

#include "TaskSpec.h"

namespace veval::fast_refute::task {
void installCancellationHandlers();
int cancellationSignal();
int command(const std::vector<std::string>&, const fs::path& log,
            double seconds = 10, bool progress = false, bool cancellable = false,
            const fs::path& directory = {});
std::string query(const std::vector<std::string>&, const fs::path& log,
                  double seconds = 10, bool cancellable = false);
std::string jq(const std::string& expression, const fs::path& source,
               const fs::path& log, const std::vector<std::string>& extra = {});
} // namespace veval::fast_refute::task
