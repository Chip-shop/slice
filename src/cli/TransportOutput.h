#pragma once

#include "Invocation.h"
#include "transport/Discharge.h"
#include "transport/SymbolicEval.h"

namespace veval::cli {

// Shared input/provenance/environment for engine staging and final export.
transport::ModuleSpecOptions makeProductOptions(
    const Invocation&, const automaton::MonitorSet&,
    const std::map<std::string, std::string>& environmentFingerprint,
    const std::map<std::string, std::vector<std::string>>& environmentShown,
    const transport::EnvironmentProfile& profile);

std::vector<transport::FieldProductOmission> writeTransportProducts(
    const Invocation&, const std::vector<transport::Transport>&,
    const std::map<irep_idt, irep_idt>& aliases, const namespacet&,
    transport::ModuleSpecOptions, const transport::SymEvalSummary&);

// Borrowed final records. Rendering cannot change transport or proof decisions.
struct TransportLogView {
    const std::vector<transport::Transport>& transports;
    const std::vector<transport::InstanceEdge>& edges;
    const automaton::MonitorSet& monitors;
    const std::vector<transport::AuthoredAssumeOverDriven>& authoredOverDriven;
    const std::vector<transport::StoppedAbove>& stoppedAbove;
    const transport::SymEvalSummary& symEval;
    const transport::DischargeReport& discharge;
};
void writeTransportLogs(const Invocation&, const TransportLogView&,
                        const std::vector<transport::FieldProductOmission>&);
} // namespace veval::cli
