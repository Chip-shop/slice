// PropertyTransport: move a property stated at a parent's boundary down an
// instantiation edge, so the child can be proved on its own.
//
// The two halves this joins are sigma (ConnectionMap) and the monitor
// automaton (BuechiMonitor). The monitor's atoms are expressions over the
// parent's signals; sigma says what each of the child's ports is bound to on
// the parent's side. Rewriting the atoms through sigma gives a monitor over
// the child's ports, with the automaton itself untouched.
//
// Direction is the thing to keep straight. Sigma maps child port -> parent
// expression, and transporting downwards needs the inverse. That inverse
// exists when a port is bound to a whole signal: the parent's `sig` is the
// child's `port`, so an atom mentioning `sig` becomes one mentioning `port`.
// It does not exist when the parent computes what it drives -- `.p(a & b)`
// cannot tell you what `a` is from inside the child -- and it exists only
// over some bits when the binding is a slice.
//
// So a transport is not a yes or no. It is:
//
//   Full     every signal the property mentions reaches the child whole. The
//            transported monitor is equivalent on this edge.
//   Partial  some signals reach it only through a slice or concatenation.
//            The transported monitor is about those bits; the rest of the
//            original property is not carried, and `unreachable` says which.
//   Blocked  a signal the property depends on is computed by the parent, or
//            is local to the parent and never reaches this child at all.
//
// Blocked is a normal outcome, not an error. Most properties of a parent have
// nothing to do with most of its children, and saying so precisely is more
// useful than a monitor that quietly refers to signals the child does not
// have.

#ifndef VEVAL_TRANSPORT_PROPERTYTRANSPORT_H
#define VEVAL_TRANSPORT_PROPERTYTRANSPORT_H

#include "../automaton/BuechiMonitor.h"
#include "ConnectionMap.h"

#include <iosfwd>
#include <map>
#include <string>
#include <vector>

namespace veval {
namespace transport {

enum class TransportResult {
    Full,
    Partial,
    Blocked,
};

std::string toString(TransportResult);

// What happened to one signal the property mentions.
struct SignalFate {
    // The parent's name for it.
    std::string parentSignal;
    // The child port it became, empty when it did not transport.
    std::string childPort;
    // Whole, Partial, Constant or Computed, as sigma classified the binding
    // it went through. Absent from `reached` means it never reached the
    // child.
    BindingKind through = BindingKind::Computed;
    bool reached = false;
    // Why not, when it did not.
    std::string blockedBy;
};

struct Transport {
    std::string property;
    // Carried from the monitor: what the specification author wrote.
    bool isAssumption = false;

    // Every signal this property mentions arrives through an INPUT of the
    // child, so the child cannot violate it: it is a constraint on the
    // child's environment, not an property on the child.
    //
    // Direction decides this, not the keyword the author used. A property
    // asserting that the decoder never issues an undefined opcode is an
    // assertion about PLENA; carried into the matrix machine, which only
    // reads the decoded bundle, it is something that machine may RELY on.
    // Hand-writing such an environment model is where most of the work in
    // modular verification goes, and here it falls out of the same
    // specification as the properties.
    bool isAssumptionHere = false;

    // The property mentions at least one signal that ARRIVES at the child.
    //
    // This is what separates a property somebody could have written for the
    // module in isolation from one they could not. A property over the
    // module's own outputs is visible in its source; a property that
    // constrains what is fed to it is about how the module is USED, and
    // nothing in the module says who uses it or how.
    bool mentionsInput = false;
    // How deep in the hierarchy the property landed. 1 is an immediate
    // child of the top.
    //
    // Depth above 1 is the whole point and it does not come for free. Two
    // things had to be right. A property stated at the top is named in the
    // top's signals, so it matches only the edges leaving the top; reaching a
    // grandchild means transporting the ALREADY TRANSPORTED monitor again,
    // from the child's naming. And a design almost never hands a child's port
    // straight to the boundary, so the renames in between have to be followed
    // too -- see signalAliases. Without either, every deep edge reports "does
    // not reach this instance", truthfully and uselessly.
    std::size_t depth = 1;
    // The edge this went down, e.g. "top.u_c0 : child".
    std::string instance;
    std::string module;

    TransportResult result = TransportResult::Blocked;

    // Does substituting sigma back into the property recover the property
    // it came from?
    //
    // This is the only check there is that an property says what it should.
    // Everything else counts properties, and a count is indifferent to
    // whether a bit index was rebased onto the wrong half of a port -- that
    // failure produces an property about the child that is perfectly
    // provable and about the wrong thing.
    //
    // False on a Blocked transport, where there is nothing to check.
    bool roundTrips = false;
    // The monitor over the child's ports. Only meaningful when the result is
    // Full or Partial.
    automaton::Monitor monitor;

    std::vector<SignalFate> fates;

    // The edge this came down, kept so a caller can check that a standalone
    // elaboration of `module' is the same module the instance is. See
    // elaborationMismatch: without that check a proof can be about a
    // differently-parameterised copy and say so nowhere.
    InstanceEdge edge;

    // The signals that stopped the transport, for a one-line explanation.
    std::vector<std::string> unreachable() const;
};

// Push one property down one edge.
//
// `aliases' maps a signal to the representative of the names that denote the
// same net -- see ConnectionMap::signalAliases. A property is written in the
// names the boundary uses, and a design almost never hands a child's port
// straight to the boundary; without following the renames, a property about
// a chip output does not reach the child that drives it. Pass an empty map to
// consider only direct port bindings.
Transport transportDown(const automaton::Monitor&, const InstanceEdge&,
                        const std::map<irep_idt, irep_idt>& aliases);

// Re-root a transported monitor onto a standalone elaboration of the child.
//
// Transport leaves the monitor's atoms named the way the PARENT's elaboration
// named them, `top.u_c1.v_o'. Elaborated on its own the child calls the same
// signal `child.v_o'. Proving the transported property against the child
// alone -- which is the entire point -- therefore needs one more rename, from
// the instance path to the child's own top scope.
//
// `childTop' is the child design's top identifier, as ElaboratedDesign::top()
// gives it. Atoms outside the instance are left alone; a Full transport has
// none, and a Partial one is not provable against the child regardless.
automaton::Monitor rerootToChild(const Transport&, const std::string& childTop);

// Push every property as deep as it will go.
//
// This is a search, not a single pass. From the top, each edge is tried; a
// transport that arrives is then tried again against the edges below it, and
// so on until nothing new arrives. A property about a signal that passes
// through three levels of wrapper reaches the fourth, which is exactly the
// case a decomposition has to handle to be worth anything -- the module that
// is small enough to verify quickly is rarely a direct child of the module
// whose boundary the specification talks about.
//
// Blocked results are kept for the edges that were tried and failed, because
// knowing a property does not reach a child is part of the answer. They are
// not kept for the whole subtree below a blocked edge: once a property does
// not reach a child it cannot reach that child's children either, and
// listing them would bury the result.
std::vector<Transport> transportAll(const automaton::MonitorSet&,
                                    const std::vector<InstanceEdge>&,
                                    const std::map<irep_idt, irep_idt>& aliases);

void writeText(const std::vector<Transport>&, std::ostream&);
void writeJson(const std::vector<Transport>&, std::ostream&);

}  // namespace transport
}  // namespace veval

#endif  // VEVAL_TRANSPORT_PROPERTYTRANSPORT_H
