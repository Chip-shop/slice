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
#include <set>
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

// Why an observation did not carry.
//
// One code per PREMISE of the transport judgment, so that "is the list of
// reasons complete?" has a constructive answer rather than a promise: there
// is a code for every way the judgment can fail and no other way to fail.
//
// Every premise is evaluated -- there is no early exit. An earlier design
// reported only the first failure, and its own worked example killed it: a
// port bound to `f(a[3:0], b)' fails BOTH the aggregate side-condition and
// the binding classification, and with the fallback tested first the
// aggregate code could never be reported by any input at all. Reporting the
// first failure also makes the published distribution a function of the
// order the tests happen to be written in. So: collect them all, and let a
// frozen precedence table pick the label.
enum class ReasonCode {
    // The property reads INTERNALS of a module with no body. A landing on
    // such a module's PORTS is an ordinary landing and may be certified --
    // the interface contract survives even when the body is abstracted.
    BlackboxInterface,
    // The `disable iff' guard itself cannot be carried, so the transported
    // property would abort on a condition the child does not have.
    DisableIffIncompatible,
    // The port is tied to a literal: no parent signal to invert.
    Constant,
    // No evidence that the observation's bits ARE the port's bits in the
    // same cycle.
    //
    // The base timing code, and the phrasing matters. The failure is never
    // "a register was seen": a port bound to a register's OUTPUT is a
    // perfectly good same-cycle landing on that output. What cannot be done
    // is to treat a register's INPUT as a same-cycle rename of its output.
    NoSameCycleWitness,
    // NoSameCycleWitness, upgraded: a sequential path from the observation
    // to a port was found in the transition relation, with the hop list as
    // evidence. Never claims the two correspond k cycles later -- a mux,
    // stall, flush or reset in between breaks that reading and this has not
    // checked for one.
    Registered,
    // NoSameCycleWitness, upgraded: the path crosses clock domains. Emitted
    // only once a validated positive case exists; a detector with no
    // positive case is as unauditable as a name heuristic.
    CrossClock,
    // A non-constant index, so which bits are carried is not decidable
    // statically.
    DynamicSelect,
    // The binding tiles bits from several signals, or pads with constants.
    // A limit of the admitted fragment rather than a semantic impossibility:
    // with per-bit source certificates such a binding could carry.
    MultiSignalAggregate,
    // Zero width, a non-symbol source, or an implicit extension.
    WidthType,
    // The port carries some bits of the signal exactly, but this property
    // reads outside them.
    //
    // A distinct failure from WidthType and the reason it is worth its own
    // code: the binding is entirely legal and the bits are carried cleanly;
    // it is THIS property that reads out of range, and a different property
    // over the same edge would carry. The notice can therefore say which
    // bits the module does have, which is actionable, instead of "the tool
    // does not support this". Pending adjudication of the closed-set
    // extension (讨论.md, 2026-08-01) this renders as `WIDTH-TYPE/read-outside'.
    ReadOutsideSlice,
    // The WHOLE and SLICE rules do not apply to this binding at all.
    //
    // The global fallback, and it is tested strictly LAST so that it cannot
    // mask a more specific premise. The bucket that has to shrink as the
    // other codes are implemented.
    ComputedComb,
};

std::string toString(ReasonCode);

// What happened to one signal the property mentions.
struct SignalFate {
    // The parent's name for it.
    std::string parentSignal;
    // The child port it became, empty when it did not transport.
    std::string childPort;
    // Whole, Partial, Constant or Computed, as sigma classified the binding
    // it went through. Absent from `reached' means it never reached the
    // child.
    BindingKind through = BindingKind::Computed;
    bool reached = false;
    // Why not, when it did not: the prose, kept for the human reader.
    std::string blockedBy;
    // Every premise that failed, in precedence order. Empty when reached.
    std::vector<ReasonCode> reasons;
    // What can be shown to somebody reading a notice: the computed term, the
    // hop list of a sequential path, or which bits the port does carry.
    std::string witness;
    // Which of the three witness shapes, or empty. See ATTRIBUTION.md 2.
    std::string witnessKind;
};

// The highest-precedence code of a set: the label, where `reasons' is the
// record. Revising the table relabels; it never moves the record.
ReasonCode primaryReason(const std::vector<ReasonCode>&);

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
// Which signals reach a register's input, read from the transition relation.
//
// Sigma comes from invar(), and a register is not there: `always_ff q <= d'
// appears in trans() as `next(q) == d' and nowhere in invar(). So an
// observation naming d, carried towards a child whose port is bound to q,
// finds no entry and is reported as unrelated to that child -- which is
// false. It does reach it; it arrives a cycle later. The drift experiment's
// 25 lost landings are exactly this, and reporting them as unrelated is
// worse than saying nothing, because it denies a real intent in writing.
//
// This map exists ONLY to say that in a refusal. It is an optional argument,
// defaulted to empty, and the code that builds substitutions never receives
// it -- the blindness is structural rather than remembered. A property about
// this cycle must never be rewritten onto a signal holding the value one
// cycle later.
using DelayedDrives = std::map<irep_idt, std::set<irep_idt>>;

DelayedDrives delayedDrives(const transition_systemt&);

// Which net drives each instance's clock, read from sigma.
//
// Needed because CROSS-CLOCK cannot come from the transition relation: probed
// on benchmark/crossclock_unit.sv, trans() contains zero occurrences of
// either clock, since hw-cbmc's word-level flow models one global step. The
// clocks are ordinary port bindings in invar() instead.
std::map<std::string, std::string> clockNets(const std::vector<InstanceEdge>&);

Transport transportDown(const automaton::Monitor&, const InstanceEdge&,
                        const std::map<irep_idt, irep_idt>& aliases,
                        const DelayedDrives& delayed = {},
                        const std::map<std::string, std::string>& clocks = {});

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
                                    const std::map<irep_idt, irep_idt>& aliases,
                                    const DelayedDrives& delayed = {},
                                    const std::map<std::string, std::string>&
                                        clocks = {});

void writeText(const std::vector<Transport>&, std::ostream&);
void writeJson(const std::vector<Transport>&, std::ostream&);

}  // namespace transport
}  // namespace veval

#endif  // VEVAL_TRANSPORT_PROPERTYTRANSPORT_H
