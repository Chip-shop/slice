// ModuleSpec: the tool's product, one specification file per module.
//
// Everything else `veval transport' prints is a log. THIS is what the tool is
// for: a module that received obligations gets a `<module>_spec.sv' it can be
// verified against on its own, in the same shape a hand-written boundary
// specification takes -- a wrapper module that instantiates the DUT and
// states properties over its ports. The properties were written at an
// ancestor's boundary and carried here; none was authored for this module,
// and the file says so.
//
// One file per netlist module. The netlists are fully specialised -- each
// module name carries its instance path -- so a module has exactly one
// instance and "per module" and "per instance" are the same partition.
//
// CLAIM DISCIPLINE. Every entry states what it claims, because the file mixes
// four strengths and a reader must never have to guess (TODO.md 1):
//
//   design-stated a constant input binding from sigma. Entailed by the
//                instance construction, not broadcast intent and not Tier-1.
//   equivalent   Tier-1. Full transport, round-trip checked. Proving this
//                property of the module alone proves the boundary property on
//                this edge.
//   partial      the monitor over the carried bits was certified, but a
//                monitor is not printable as SVA; recorded as a comment, not
//                as a property.
//   notice       Tier-2. NOT carried; nothing is asserted or assumed. The
//                comment says which signal stopped it and why.
//
// Assertion vs assumption is decided by arrival direction (isAssumptionHere),
// not by the keyword the boundary author wrote: a boundary assertion whose
// signals all arrive through this module's inputs is an environment
// constraint here, and it is emitted as `assume'.

#ifndef VEVAL_TRANSPORT_MODULESPEC_H
#define VEVAL_TRANSPORT_MODULESPEC_H

#include "PropertyTransport.h"

#include <iosfwd>
#include <string>

class namespacet;

namespace veval {
namespace transport {

struct ModuleSpecStats {
    std::size_t files = 0;
    std::size_t tier1 = 0;          // emitted properties (claim: equivalent)
    std::size_t designStated = 0;   // sigma tie-offs; separate denominator
    std::size_t partial = 0;        // certified but comment-only
    std::size_t notices = 0;        // Tier-2 comment blocks
};

// Write one `<module>_spec.sv' per module that received anything, under
// `outDir' (created if absent). `boundary' names the specification the
// obligations came from, for the provenance header. Returns what was written;
// failures to open a file throw.
ModuleSpecStats writeModuleSpecs(const std::vector<Transport>& transports,
                                 const std::map<irep_idt, irep_idt>& aliases,
                                 const namespacet& ns,
                                 const std::string& outDir,
                                 const std::string& boundary);

}  // namespace transport
}  // namespace veval

#endif  // VEVAL_TRANSPORT_MODULESPEC_H
