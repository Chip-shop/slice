// Types, widths and constant selects: the shapes a boundary specification
// actually uses when it names a FIELD of a signal.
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

module types(input clk, input rst_n,
             input logic a, b,
             input logic [7:0] w,
             input logic [15:0] op,
             input logic signed [7:0] s,
             input logic [3:0] mode);

  // SHAPE PROVENANCE: benchmark/PLENA_full/spec/plena_spec.sv:704 --
  // `u_plena.decode_stage_op[113:110] == 4'h5'. A constant part-select of a
  // wide field, compared to a constant.
  t_part_const:  assert property (@(posedge clk) op[15:12] == 4'h5);

  // The same shape at one bit. plena_spec.sv:706-708 use the same form at
  // several widths; this is its floor.
  t_bit_const:   assert property (@(posedge clk) op[0]);

  // SHAPE PROVENANCE: benchmark/PLENA_full/spec/plena_spec.sv:406 --
  // `instr_mem_tl_a_o[$bits(instr_mem_tl_a_o)-1 -: 3] == tl_pkg::Get'.
  // `$bits' of the signal, an indexed part-select down from the top, and a
  // package constant on the right.
  t_bits_minus:  assert property (@(posedge clk)
                   op[$bits(op)-1 -: 3] == types_ref_pkg::Get);

  // The ascending form of the same select. plena_spec.sv:413 uses `-:';
  // `+:' is its counterpart and the two are the pair a boundary picks
  // between, so both are measured.
  t_plus_select: assert property (@(posedge clk) op[0 +: 4] == 4'h5);

  // SHAPE PROVENANCE: benchmark/PLENA_full/spec/plena_spec.sv:413 --
  // the whole `[$bits(x)-1 -: 3] == tl_pkg::Get' clause, kept with its
  // package reference, since the package lookup is the part under test.
  t_package:     assert property (@(posedge clk)
                   op[$bits(op)-1 -: 3] == types_ref_pkg::PutFullData);

  // SHAPE PROVENANCE: benchmark/tiny-tpu/spec/tpu_spec.sv:252 --
  // `vpu_data_pathway inside {4'b0000, 4'b1100, 4'b1111, 4'b0001}'.
  t_inside:      assert property (@(posedge clk)
                   mode inside {4'b0000, 4'b1100, 4'b1111, 4'b0001});

  // A signed comparison. coral-npu's rvvcore_spec.sv:1031 records that no
  // `$signed' appears in that specification; the shape is here so the table
  // says whether it would survive if one did.
  t_signed:      assert property (@(posedge clk) s < 8'sd16);

  // SHAPE PROVENANCE: benchmark/coral-npu/spec/rvvcore_spec.sv:467 --
  // `vcsr_valid && !vcsr_ready |=> $stable(vector_csr)'. `$stable' over a
  // vector, which is the sampled-value function a width question rides on.
  t_stable:      assert property (@(posedge clk) a && !b |=> $stable(w));

  // `$bits' on its own, as a width the property compares against.
  t_bits_width:  assert property (@(posedge clk) $bits(w) == 8);

endmodule
