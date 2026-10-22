#pragma once

#include "Invocation.h"
#include "automaton/BuechiMonitor.h"
#include "transport/EnvironmentProfile.h"
#include "prove/SbyEngine.h"

namespace veval::cli {
transport::EnvironmentProfile environmentProfile(const Invocation&);
void reportRefusals(const automaton::MonitorSet&);
std::size_t reportReservedLabels(const automaton::MonitorSet&);
std::string boundarySpecPath(const frontend::ElaborateOptions&);
prove::SbyOptions sbyOptions(const Invocation&);
} // namespace veval::cli
