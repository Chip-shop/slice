#pragma once
#include "sva/PropertyMonitor.h"
#include "symbolic/SymbolicEvaluator.h"
#include "lowering/AssumptionDependencies.h"
#include "lowering/HierarchyGraph.h"
#include <filesystem>

namespace veval::result_validation {
void checkDatabaseDestination(const std::filesystem::path &log);
void writeDatabase(const std::filesystem::path &log, const lowering::DesignGraph &graph,
                   const std::vector<lowering::PropertyLanding> &transports,
                   const lowering::AssumptionDependencyReport &discharge,
                   const std::vector<lowering::InstanceEdge> &edges,
                   const std::vector<symbolic::Record> &relations,
                   const sva::MonitorSet &sources);
} // namespace veval::result_validation
