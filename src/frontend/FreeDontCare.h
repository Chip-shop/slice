// FreeDontCare: give a netlist's don't-cares the semantics they were meant
// to have.
//
// Synthesis fills unspecified branches with `x' -- "anything will do here" --
// and Yosys writes that literally:
//
//     assign _0823_ = _0824_ ? 1'hx : _0821_;
//
// Our frontend reads `1'hx' as a hard zero. That was measured rather than
// assumed: on `o = c ? 1'hx : 1'b0', the property `c |-> o == 1'b0' is proved
// and `c |-> o == 1'b1' is refuted, so the value is not free, it is 0. The
// frozen PLENA netlist carries 109,519 such literals, coral 21,413, tiny-tpu
// 308 -- and hardly any were written by the designs' authors: PLENA's sources
// contain two X literals, both outside the instantiation closure. They are
// ours, introduced by the path we chose to get a netlist.
//
// Reading a don't-care as zero is unsound in the direction that matters. A
// property that holds only because the tool picked 0 is reported as proved,
// while a synthesiser that picked 1 would break it. Hence the two-sided
// verdict protocol: PROVED must come from a model where the don't-cares are
// FREE, REFUTED from a concrete completion. This builds the first model.
//
// The mechanism is a rewrite rather than a frontend patch because hw-cbmc
// already gives undriven wires exactly the wanted semantics, which was
// checked and not hoped for: with an undriven wire feeding a mux, `o == 0' is
// refuted, `o == 1' is refuted, and `o == $past(o)' is refuted as well -- so
// the value is free, and free every cycle. A fresh undriven wire per
// occurrence therefore reproduces free-x with no new code on the proof path
// and no risk of perturbing the certified landings.
//
// One wire per OCCURRENCE and per BIT, never one shared wire: two don't-cares
// may take different values, and two bits of one don't-care may differ.
// Sharing would silently forbid that.

#ifndef VEVAL_FRONTEND_FREEDONTCARE_H
#define VEVAL_FRONTEND_FREEDONTCARE_H

#include <cstddef>
#include <iosfwd>
#include <string>
#include <vector>

namespace veval {
namespace frontend {

struct FreeDontCareResult {
    // Literals rewritten.
    std::size_t literals = 0;
    // Wires introduced: one per bit, so a 32-bit don't-care contributes 32.
    std::size_t wires = 0;
    // Modules that gained a declaration block.
    std::size_t modules = 0;
    // The wires introduced, by name. These are exactly the signals a
    // completion-cone check must treat as tainted: on the rewritten netlist
    // they ARE the don't-cares.
    std::vector<std::string> names;
};

// Rewrite `in' into `out'. Pure text over a Yosys-emitted netlist: the input
// is machine-written, so the shapes are regular, and a full parse would buy
// nothing but a dependency.
//
// Declarations are inserted after the module header's closing `);' rather
// than after the `module' line: a Yosys header spans as many lines as the
// port list needs, and inserting after the first line lands inside it. That
// was a real bug in the first version of this and is why the header end is
// found by scanning rather than assumed.
FreeDontCareResult freeDontCares(std::istream& in, std::ostream& out,
                                 const std::string& prefix = "veval_dc");

}  // namespace frontend
}  // namespace veval

#endif  // VEVAL_FRONTEND_FREEDONTCARE_H
