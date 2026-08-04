// The package half of the ruling-6 known answer, in a file of its own.
//
// A FILE OF ITS OWN ON PURPOSE, because that is the shape being pinned:
// PLENA_full's boundary specification names `tl_pkg::Get' and the package
// lives in `benchmark/PLENA_full/netlist/tl_pkg.sv', handed to the tool as
// the run's PRELUDE (`benchmark/PLENA_full/config.mk'). The product the tool
// then writes prints that same qualified name and cannot be read without this
// file -- so the file the product must NAME is a separate input of the run,
// and a corpus that declared the package inside the boundary would be
// pinning a different question.
//
// SHAPE PROVENANCE, per Agent.md rule 5: copied off
// `benchmark/PLENA_full/rtl/src/src/memory/HBM/TileLink_Lib/tl_pkg.svh'
// (copied to `.sv' beside the netlist by the benchmark's own config.mk),
// whose `tl_a_op_e' enumerates the TileLink A-channel opcodes. Two of the
// eight members are kept -- the two the chip boundary actually names -- and
// the values are the real ones.

package tl_ref_pkg;

typedef enum logic [2:0] {
  PutFullData    = 3'h0,
  Get            = 3'h4
} tl_a_op_e;

endpackage
