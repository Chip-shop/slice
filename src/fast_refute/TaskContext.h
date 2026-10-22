#pragma once

#include "TaskBackend.h"

namespace veval::fast_refute::task {
Outcome runConsflowContext(const Task&, const Config&, const TaskRun&);
Outcome runSmtContext(const Task&, const Config&, const TaskRun&);
} // namespace veval::fast_refute::task
