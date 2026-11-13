#pragma once

#include "Invocation.h"
#include "sva/BuechiMonitor.h"
#include "transport/EnvironmentProfile.h"

namespace veval::cli {
transport::EnvironmentProfile environmentProfile(const Invocation&);
void reportRefusals(const sva::MonitorSet&);
std::size_t reportReservedLabels(const sva::MonitorSet&);
std::string boundarySpecPath(const frontend::ElaborateOptions&);
} // namespace veval::cli
