#pragma once
#include "automaton/BuechiMonitor.h"
#include "symbolic/SymbolicEvaluator.h"
#include "transport/Discharge.h"
#include "transport/GraphExport.h"
#include <filesystem>

namespace veval::qualify {
void checkDatabaseDestination(const std::filesystem::path &log);
void writeDatabase(const std::filesystem::path &log, const transport::DesignGraph &graph,
                   const std::vector<transport::Transport> &transports,
                   const transport::DischargeReport &discharge,
                   const std::vector<transport::InstanceEdge> &edges,
                   const std::vector<symbolic::Record> &relations,
                   const automaton::MonitorSet &sources);
} // namespace veval::qualify
