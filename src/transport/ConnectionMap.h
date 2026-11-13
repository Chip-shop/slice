// ConnectionMap: sigma, the map from a child's ports to the parent's side of
// each instantiation edge.
//
// This is the object property transport is built on. To move an property
// stated over a parent's signals down to a child, every signal it mentions
// has to be re-expressed in the child's namespace; sigma is what makes that
// mechanical.
//
// It does not have to be reconstructed: elaboration already emits one
// equality per port binding among the transition system's state constraints,
// because synthesis turns `.p(value)` into `port := value` for an input and
// `value := port` for an output, and both land there. Reading them back is
// the whole implementation.
//
// The classification matters more than it looks. A port bound to a whole
// signal carries an property across unchanged. A port bound to a slice or a
// concatenation carries it only over the bits named, which is a real but
// partial transport and should be recorded as such rather than rounded up or
// down. A port bound to something the parent computes does not carry it at
// all. Post-elaboration every binding falls into one of these — there is no
// "opaque" case, which is exactly what a text-level analysis cannot say.

#ifndef VEVAL_TRANSPORT_CONNECTIONMAP_H
#define VEVAL_TRANSPORT_CONNECTIONMAP_H

#include <util/std_expr.h>

#include <iosfwd>
#include <map>
#include <optional>
#include <string>
#include <utility>
#include <set>
#include <vector>

class transition_systemt;

namespace veval {
namespace transport {

// How much of the parent's side a child port sees.
enum class BindingKind {
    Whole,     // `.p(sig)` — transports unchanged
    Partial,   // `.p(sig[3:0])`, a concatenation — transports over those bits
    Constant,  // `.p(1'b0)` — the property simplifies
    Computed,  // `.p(a & b)` — not invertible, does not transport
};

std::string toString(BindingKind);

struct PortBinding {
    PortBinding(symbol_exprt _port, exprt _parentExpr, bool _isOutput,
                BindingKind _kind)
        : port(std::move(_port)),
          parentExpr(std::move(_parentExpr)),
          isOutput(_isOutput),
          kind(_kind) {}

    // Hierarchical name of the child's port, e.g. `top.u_c0.valid`.
    symbol_exprt port;
    // What the parent binds it to.
    exprt parentExpr;
    // True when the port drives the parent, false when the parent drives it.
    bool isOutput;
    BindingKind kind;

    // The parent-side symbols this binding mentions.
    std::vector<symbol_exprt> parentSymbols() const;

    // Distinct identifiers in first-occurrence order. For set-valued
    // dependency queries only: layouts and clock matching need the original
    // occurrence multiplicity returned by parentSymbols().
    std::vector<irep_idt> parentSymbolNames() const;
};

// A whole constant input or a contiguous constant bit range of an input.
// Ranges use zero-based packed bit positions, as do generated product ports.
struct ConstantBinding {
    symbol_exprt port;
    exprt value;
    std::optional<std::pair<std::size_t, std::size_t>> slice; // low bit, width
    exprt subject() const;
    exprt relation() const;
    std::string localName() const;
};

// Syntactic constants in a typed connection, after its width/sign conversion.
// Does not infer facts about signal values or module behaviour.
std::vector<ConstantBinding> constantBindingParts(const PortBinding&);

struct InstanceEdge {
    // Hierarchical name of the instance, e.g. `top.u_c0`.
    std::string instance;
    // Actual enclosing module instance (empty for a child of the design top).
    // An escaped local identifier may itself contain dots; spelling alone
    // cannot recover the parent or the number of module boundaries.
    std::string parentInstance;
    std::string scope;
    std::size_t depth = 1;
    // The module the designer wrote, not the per-instance copy elaboration
    // makes of it.
    std::string module;
    std::vector<PortBinding> bindings;

    // The parameters this instance was elaborated with, as name and decimal
    // value. Needed to elaborate the module on its own and get the SAME
    // module: on its own it takes its defaults, and PLENA's reduction unit
    // is four levels deep that way against five as instantiated.
    //
    // Overridable parameters only: the vendored elaborator marks localparams
    // (patch 0034), and a localparam may not appear in a #(...) override.
    std::vector<std::pair<std::string, std::string>> parameters;

    // The module's declared port names. `bindings' also holds the child's
    // own internal assigns, so it alone cannot say what is a port.
    std::set<std::string> ports;
};

// Does a standalone elaboration of the child agree with the instance?
//
// Elaborated on its own a module takes its DEFAULT parameters, and PLENA's
// reduction unit is four levels deep that way against five as it is actually
// instantiated. A proof about the first says nothing about the second, and
// nothing in the ports or the property gives it away -- a `valid' bit is one
// bit either way. So the two elaborations are compared signal by signal,
// name and type.
//
// Both transition systems are needed because the answer lives in neither
// alone. `childTop' is where the child's signals sit in its own elaboration.
// Returns an empty string when they agree, and otherwise a description of
// the first difference.
//
// Computed on demand rather than cached per edge. Caching it looked
// harmless and was not: a real design has tens of thousands of instances and
// each one's subtree would be walked and copied whether or not any
// property ever reached it. PLENA's connection map went from seconds to
// not finishing.
std::string elaborationMismatch(const transition_systemt& parent,
                                const InstanceEdge&,
                                const transition_systemt& child,
                                const std::string& childTop);

// One edge per module instance directly below the top module.
std::vector<InstanceEdge> connectionMap(const transition_systemt&);

// Signals that are the same net under different names, as symbol -> the
// representative of its class.
//
// Sigma sees port bindings and nothing else, and a designer almost never
// hands a child's port straight to the boundary. PLENA writes
//
//     instr_mem_inst   .instr_tl_a_valid_o (instr_tl_a_valid),
//     assign instr_mem_tl_a_valid_o = instr_tl_a_valid;
//
// so the chip's output IS the child's output port, one rename away. Without
// following the rename, transport reports "does not reach this instance" --
// truthfully in its own terms and quite wrongly about the design. On PLENA
// that was 44 of 46 properties.
//
// The classes are the connected components of the symbol-to-symbol
// equalities among the state constraints. Those hold at every step, so a
// name in a class denotes the same value as any other.
std::map<irep_idt, irep_idt> signalAliases(const transition_systemt&);

void writeJson(const std::vector<InstanceEdge>&, std::ostream&);
void writeText(const std::vector<InstanceEdge>&, std::ostream&);

}  // namespace transport
}  // namespace veval

#endif  // VEVAL_TRANSPORT_CONNECTIONMAP_H
