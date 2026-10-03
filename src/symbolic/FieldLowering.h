#ifndef VEVAL_SYMBOLIC_FIELDLOWERING_H
#define VEVAL_SYMBOLIC_FIELDLOWERING_H

#include "SymbolicEvaluator.h"
#include "../transport/PropertyTransport.h"
#include "../transport/ModuleSpec.h"

namespace veval {
namespace symbolic {
// Indexed original combinational relations; never consumes trans().
std::vector<Record> lowerFields(
    const transition_systemt&, const automaton::MonitorSet&,
    std::vector<transport::Transport>&,
    const std::vector<transport::InstanceEdge>&, const Options&);
void writeFieldProductManifest(const std::vector<Record>&,
                              const std::filesystem::path& products,
                              const std::filesystem::path& log,
                              const std::vector<transport::FieldProductOmission>& omissions = {});
// Diagnostic semantic query: re-elaborated original R and actual printed APs.
// The caller supplies relation indices, never candidate layout equations.
std::string checkPrintedField(const transition_systemt&,
    const automaton::Monitor&, const transport::InstanceEdge&,
    const std::vector<std::size_t>& relationIndices,
    const std::string& printedBody, const Options&, bool activeContext = false);
}
}
#endif
