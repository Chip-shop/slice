// Lowering: checked through-logic edges for transport.

#ifndef VEVAL_TRANSPORT_LOWERING_H
#define VEVAL_TRANSPORT_LOWERING_H

#include "PropertyTransport.h"

#include <cstddef>
#include <map>
#include <string>
#include <vector>

class transition_systemt;

namespace veval {
namespace transport {

struct LoweringOptions {
    bool enabled = false;
    std::size_t coneCap = 2000;
    double timeoutSeconds = 60;
    bool crosscheck = false;
    std::string evidenceDirectory;
};

struct LoweringSummary {
    std::size_t candidates = 0;
    std::size_t full = 0;
    std::size_t partial = 0;
    std::size_t failed = 0;
    std::size_t recovered = 0;
    std::map<std::string, std::size_t> reasons;
    std::string recordsJson = "[]\n";
};

// Add checked, identity-cone lowerings to the transport list. Normal binding
// transport is never changed: failed records leave blocked rows in place.
LoweringSummary fuseLowering(
    const transition_systemt&, const automaton::MonitorSet&, std::vector<Transport>&,
    const std::vector<InstanceEdge>&,
    const std::map<irep_idt, irep_idt>&, const Attribution&,
    const BlackboxSet&, const LoweringOptions&);

// Render a provenance chain for verdict records and the human-facing view.
std::string loweringRoute(const Transport&);

}  // namespace transport
}  // namespace veval

#endif  // VEVAL_TRANSPORT_LOWERING_H
