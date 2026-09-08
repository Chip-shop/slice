// TEST DATA -- GENERATED, do not edit. The propagation test version
// of test/tools/sva/types.sv.
//
// The same properties, written one level up, so that stage 3 of the
// support table has a real cross-level landing to measure: source
// entry `top.<label>', source instance `top', target instance
// `top.u_types', one binding hop between them. A property written in
// the module it is about lands on itself, and a self-landing is not
// propagation.
//
// command: python3 scripts/sva_xfer.py --family test/tools/sva/types.sv --out test/tools/sva/xfer
// source:  test/tools/sva/types.sv
// sha256:  7dfbae8b5b395e009e45b1d44191102b098f28b64581a75cb2e2a0e57b5a9208
// carried: no declarations to carry

// Everything the source file declared above the module -- a
// package, a typedef, an import -- travels with it: the asserts
// name it, and a file that dropped it would not elaborate.
// Types, widths and constant selects: the shapes a boundary specification
// actually uses when it names a FIELD rather than a whole signal.
//
// Every property here is one shape, and each carries the file and line of a
// real boundary specification it was copied from. The shape is what is
// borrowed -- the widths are cut down and the names are local. These are
// not hardware cases and no verdict is claimed for them; the question is
// only whether the shape survives the five stages.
//
// Nothing drives the signals. As in the other families, converting is the
// measurement, not holding.

package types_ref_pkg;
  // SHAPE PROVENANCE: test/tools/package_ref_pkg.sv:19-26, which is itself
  // the package half of PLENA_full's `tl_pkg::Get'.
  typedef enum logic [2:0] {
    PutFullData = 3'h0,
    Get         = 3'h4
  } op_e;
endpackage


// The family module, with its assertions removed and nothing else
// changed. It is what `top' instantiates.
module types(input clk, input rst_n,
             input logic a, b,
             input logic [7:0] w,
             input logic [15:0] op,
             input logic signed [7:0] s,
             input logic [3:0] mode);

  // SHAPE PROVENANCE: benchmark/PLENA_full/spec/plena_spec.sv:704 --
  // `u_plena.decode_stage_op[113:110] == 4'h5'. A constant part-select of a
  // wide field, compared to a constant.

  // The same shape at one bit. plena_spec.sv:706-708 use the same form at
  // several widths; this is its floor.

  // SHAPE PROVENANCE: benchmark/PLENA_full/spec/plena_spec.sv:406 --
  // `instr_mem_tl_a_o[$bits(instr_mem_tl_a_o)-1 -: 3] == tl_pkg::Get'.
  // `$bits' of the signal, an indexed part-select down from the top, and a
  // package constant on the right.

  // The ascending form of the same select. plena_spec.sv:413 uses `-:';
  // `+:' is its counterpart and the two are the pair a boundary picks
  // between, so both are measured.

  // SHAPE PROVENANCE: benchmark/PLENA_full/spec/plena_spec.sv:413 --
  // the whole `[$bits(x)-1 -: 3] == tl_pkg::Get' clause, kept with its
  // package reference, since the package lookup is the part under test.

  // SHAPE PROVENANCE: benchmark/tiny-tpu/spec/tpu_spec.sv:252 --
  // `vpu_data_pathway inside {4'b0000, 4'b1100, 4'b1111, 4'b0001}'.

  // A signed comparison. coral-npu's rvvcore_spec.sv:1031 records that no
  // `$signed' appears in that specification; the shape is here so the table
  // says whether it would survive if one did.

  // SHAPE PROVENANCE: benchmark/coral-npu/spec/rvvcore_spec.sv:467 --
  // `vcsr_valid && !vcsr_ready |=> $stable(vector_csr)'. `$stable' over a
  // vector, which is the sampled-value function a width question rides on.

  // `$bits' on its own, as a width the property compares against.

endmodule

module top(input clk, input rst_n,
             input logic a, b,
             input logic [7:0] w,
             input logic [15:0] op,
             input logic signed [7:0] s,
             input logic [3:0] mode);
  t_part_const:  assert property (@(posedge clk) op[15:12] == 4'h5);
  t_bit_const:   assert property (@(posedge clk) op[0]);
  t_bits_minus:  assert property (@(posedge clk)
                   op[$bits(op)-1 -: 3] == types_ref_pkg::Get);
  t_plus_select: assert property (@(posedge clk) op[0 +: 4] == 4'h5);
  t_package:     assert property (@(posedge clk)
                   op[$bits(op)-1 -: 3] == types_ref_pkg::PutFullData);
  t_inside:      assert property (@(posedge clk)
                   mode inside {4'b0000, 4'b1100, 4'b1111, 4'b0001});
  t_signed:      assert property (@(posedge clk) s < 8'sd16);
  t_stable:      assert property (@(posedge clk) a && !b |=> $stable(w));
  t_bits_width:  assert property (@(posedge clk) $bits(w) == 8);

  types u_types(.clk(clk), .rst_n(rst_n), .a(a), .b(b), .w(w), .op(op), .s(s), .mode(mode));
endmodule
