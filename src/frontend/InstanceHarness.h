// InstanceHarness: elaborate a module the way the design instantiates it.
//
// A module elaborated on its own takes its DEFAULT parameters, and that is
// almost never the module the design contains. PLENA's reduction unit is
// declared with VLEN = 8 and instantiated with VLEN = 16; standing alone it
// has four reduction levels and as instantiated it has five. A proof about
// the first says nothing whatever about the second, and nothing in the ports
// or in the property gives it away -- a `valid' bit is one bit either way.
//
// So the child is not elaborated directly. A one-line wrapper is generated:
//
//     module veval_dut;
//       fp_reduction_compute_unit #(.EXP_WIDTH(6), .MANT_WIDTH(5), ...) u_dut ();
//     endmodule
//
// and THAT is elaborated as the top. Two things make this work and both were
// checked rather than assumed. The parameter overrides are applied, so the
// module is the one the design has. And the instance's ports are left
// unconnected, which leaves them unconstrained -- free inputs, which is the
// sound thing for a module being verified out of its context, and exactly
// what a hand-written testbench would have to arrange.
//
// The obligation's atoms then live at `veval_dut.u_dut.<signal>', which is
// what `instancePath' is for.

#ifndef VEVAL_FRONTEND_INSTANCEHARNESS_H
#define VEVAL_FRONTEND_INSTANCEHARNESS_H

#include <string>
#include <utility>
#include <vector>

#include "ElaboratedDesign.h"

namespace veval {
namespace frontend {

struct Harness {
    // Elaborates the generated wrapper. `top' is the wrapper module.
    ElaborateOptions options;
    // Where the child's signals live in that elaboration, as a display name:
    // `veval_dut.u_dut'. Prefix a signal name to it to get the atom.
    std::string instancePath;
    // The generated file, so a caller can show or remove it.
    std::string file;
};

// Build a harness for `module' with `parameters', on top of `base' -- which
// supplies the design files, include paths and defines. The generated
// wrapper is written next to nothing in particular: `directory' decides
// where, and the caller owns the file afterwards.
//
// A parameter whose value is not an integer is not passed. That is a real
// limitation -- a type parameter or a string parameter changes the module
// just as much -- and it is why the caller must still compare the resulting
// elaboration against the instance rather than trusting this to have got it
// right. See transport::elaborationMismatch.
Harness harness(const ElaborateOptions& base, const std::string& module,
                const std::vector<std::pair<std::string, std::string>>& parameters,
                const std::string& directory);

}  // namespace frontend
}  // namespace veval

#endif  // VEVAL_FRONTEND_INSTANCEHARNESS_H
