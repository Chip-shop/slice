#pragma once

#include "TaskBackend.h"

namespace veval::bmc::task {
Outcome runConsflowContext(const Task&, const GenerationConfig&, const TaskRun&);
Outcome runSmtContext(const Task&, const GenerationConfig&, const TaskRun&);
} // namespace veval::bmc::task
