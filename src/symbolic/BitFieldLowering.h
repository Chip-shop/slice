#ifndef VEVAL_SYMBOLIC_FIELDLOWERING_H
#define VEVAL_SYMBOLIC_FIELDLOWERING_H

#include "SymbolicEvaluator.h"
#include "../lowering/PropertyLowering.h"
#include "../lowering/GeneratedSpecs.h"

namespace veval {
namespace symbolic {
// Indexed original combinational relations; never consumes trans().
std::vector<Record> lowerFields(
    const transition_systemt&, const sva::MonitorSet&,
    std::vector<lowering::PropertyLanding>&,
    const std::vector<lowering::InstanceEdge>&, const Options&);
void writeFieldProductManifest(const std::vector<Record>&,
                              const std::filesystem::path& products,
                              const std::filesystem::path& log,
                              const std::vector<lowering::FieldProductOmission>& omissions = {});
// Diagnostic semantic query: re-elaborated original R and actual printed APs.
// The caller supplies relation indices, never candidate layout equations.
std::string checkPrintedField(const transition_systemt&,
    const sva::Monitor&, const lowering::InstanceEdge&,
    const std::vector<std::size_t>& relationIndices,
    const std::string& printedBody, const Options&, bool activeContext = false);
}
}
#endif
