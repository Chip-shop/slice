// Symbolic evaluation: checked through-logic edges for transport. "Lowering"
// is the paper's term for the phenomenon fused in here; the mechanism is the
// symbolic evaluator in src/symbolic/.

#ifndef VEVAL_LOWERING_SYMBOLICEVAL_H
#define VEVAL_LOWERING_SYMBOLICEVAL_H

#include "../symbolic/SymbolicEvaluator.h"
#include "PropertyLowering.h"

#include <cstddef>
#include <map>
#include <string>
#include <vector>

class transition_systemt;

namespace veval {
namespace lowering {

struct SymEvalOptions {
    std::vector<std::string> inputFiles;
    std::vector<std::string> includePaths, defines;
    std::string top;
    std::string clockPort;
    bool systemVerilog = true;
    bool enabled = false;
    std::size_t coneCap = 2000;
    double timeoutSeconds = 60;
    bool crosscheck = false;
    std::string evidenceDirectory;
};

struct SymEvalSummary {
    std::size_t candidates = 0;
    std::size_t full = 0;
    std::size_t partial = 0;
    std::size_t failed = 0;
    std::size_t recovered = 0;
    std::map<std::string, std::size_t> reasons;
    std::vector<symbolic::Record> records;
    std::string recordsJson = "[]\n";
};

// Add checked, identity-cone symbolic-evaluation edges to the transport
// list. Normal binding transport is never changed: failed records leave
// blocked rows in place.
SymEvalSummary propagateThroughLogic(
    const transition_systemt&, const sva::MonitorSet&, std::vector<PropertyLanding>&,
    const std::vector<InstanceEdge>&,
    const std::map<irep_idt, irep_idt>&, const Attribution&,
    const BlackboxSet&, const SymEvalOptions&);

// Render a provenance chain for verdict records and the human-facing view.
std::string symEvalRoute(const PropertyLanding&);

}  // namespace lowering
}  // namespace veval

#endif  // VEVAL_LOWERING_SYMBOLICEVAL_H
