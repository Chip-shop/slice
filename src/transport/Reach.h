// Reach: which modules could a specification at this boundary ever touch?
//
// An upper bound, computed from the design alone and before any property is
// written. A property can only be carried into a child when the signals it
// names arrive there whole, so the set of instances reachable from a
// boundary's own signals by whole bindings and renames bounds what ANY
// specification stated at that boundary can reach. Nothing below that set is
// worth writing a property for; everything inside it is fair game.
//
// This exists because the alternative is to write forty properties and then
// discover they all stop two levels down. It also answers, without any
// specification at all, the question a reader will ask first: how much of a
// design is addressable from its top, and how much needs a second boundary?
//
// The bound is not tight. Reaching an instance means SOME signal of the
// boundary arrives there, not that any particular property will -- a
// property naming two signals travels only as far as both do. Treat it as
// "could not possibly go further", not as a promise.

#ifndef VEVAL_TRANSPORT_REACH_H
#define VEVAL_TRANSPORT_REACH_H

#include <iosfwd>
#include <map>
#include <string>
#include <vector>

#include "ConnectionMap.h"

namespace veval {
namespace transport {

struct Reached {
    // Boundary signals that arrive here, named as the BOUNDARY names them.
    // This is the list a specification author needs: a property built only
    // out of these travels this far, and one that mentions anything else
    // does not.
    std::vector<std::string> from;

    // Instance path, e.g. `plena.instr_mem_inst.tl_master_inst'.
    std::string instance;
    // The module the designer wrote.
    std::string module;
    // How deep below the boundary, 1 being a direct child.
    std::size_t depth = 1;
    // How many of the boundary's own signals arrive here whole. A single
    // signal is enough to be listed, and is rarely enough to carry a
    // property, so this is the column to sort by.
    std::size_t signals = 0;
};

struct ReachResult {
    // Signals of the boundary itself that the walk started from.
    std::size_t boundarySignals = 0;
    std::vector<Reached> reached;
};

// Walk out from the signals of `boundary', a hierarchical instance path.
//
// The top module is the usual boundary, and it has to be named rather than
// inferred: the design root is `$root' and the top sits one level below it.
// Any other instance works too, and that is the point -- a design has several
// architectural boundaries, and asking what each could reach costs one walk
// rather than one elaboration.
// `internal' widens the boundary from the module's ports to every signal
// declared in it.
//
// Not a convenience. A chip's ports are its pins, and the decoded
// instruction bundle a scheduler hands to its execution units is not a pin --
// it is one of the most important interfaces the design has, and an
// architect writes intent about it as readily as about the bus. Restricting
// a specification to pins says most of the design is unreachable; allowing
// the architectural interfaces inside a module says something quite
// different. Both are worth reporting, and which one a paper should claim is
// a question about what a specification is allowed to name, not about what
// transport can do.
ReachResult reach(const transition_systemt&, const std::string& boundary,
                  const std::vector<InstanceEdge>&,
                  const std::map<irep_idt, irep_idt>& aliases,
                  bool internal = false);

// The boundary signals that arrive at one instance, and nothing else.
void writeTo(const ReachResult&, const std::string& instance, std::ostream&);

void writeText(const ReachResult&, std::ostream&);
void writeJson(const ReachResult&, std::ostream&);

}  // namespace transport
}  // namespace veval

#endif  // VEVAL_TRANSPORT_REACH_H
