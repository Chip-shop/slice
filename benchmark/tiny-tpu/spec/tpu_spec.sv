// Boundary specification for tiny-tpu's `tpu' top.
//
// Written 2026-08-01 (B5 coverage audit), from zero: tiny-tpu had no
// boundary specification before this file. The boundary inventory and the
// twelve-kind coverage table live in docs/benchmark-coverage.md; every
// property below carries its own provenance.
//
// WHAT THIS BOUNDARY IS. The `tpu' module has NO output ports at all: it is
// a self-contained training datapath whose results stay in the unified
// buffer, and the upstream project reads them hierarchically in simulation.
// So every property constraining an input is an ASSUMPTION about the host,
// and every assertion about the design must name an internal net by
// hierarchical reference -- the same precedent plena_spec.sv sets for the
// decoded bundle ("not a pin of the chip, but unarguably an interface").
// The nets referenced below are the two internal interfaces of the design:
// the UB-to-systolic operand streams and the VPU-to-UB write-back lanes,
// and each keeps its RTL name in the netlist.
//
// THE PROPERTIES ARE GROUPED BY KIND, one section per kind, and each
// section's banner carries the kind's provenance as `// field: value'
// lines, exactly as in the PLENA specs. A line of the same shape above one
// property overrides the section's value for that property.
//
// The read-command group (`ub_rd_start_in' + ptr/addr/sizes/transpose) is
// sampled only on the start pulse (unified_buffer.sv:488), which is why the
// two command assumptions below are qualified by `ub_rd_start_in' and no
// payload-stability kind exists at this boundary.

module tpu_spec(
    input logic clk,
    input logic rst,
    input logic [31:0] ub_wr_host_data_in,
    input logic [1:0] ub_wr_host_valid_in,
    input logic ub_rd_start_in,
    input logic ub_rd_transpose,
    input logic [8:0] ub_ptr_select,
    input logic [15:0] ub_rd_addr_in,
    input logic [15:0] ub_rd_row_size,
    input logic [15:0] ub_rd_col_size,
    input logic [15:0] learning_rate_in,
    input logic [3:0] vpu_data_pathway,
    input logic sys_switch_in,
    input logic [15:0] vpu_leak_factor_in,
    input logic [15:0] inv_batch_size_times_two_in
);

  tpu u_dut(
      .clk(clk),
      .rst(rst),
      .ub_wr_host_data_in(ub_wr_host_data_in),
      .ub_wr_host_valid_in(ub_wr_host_valid_in),
      .ub_rd_start_in(ub_rd_start_in),
      .ub_rd_transpose(ub_rd_transpose),
      .ub_ptr_select(ub_ptr_select),
      .ub_rd_addr_in(ub_rd_addr_in),
      .ub_rd_row_size(ub_rd_row_size),
      .ub_rd_col_size(ub_rd_col_size),
      .learning_rate_in(learning_rate_in),
      .vpu_data_pathway(vpu_data_pathway),
      .sys_switch_in(sys_switch_in),
      .vpu_leak_factor_in(vpu_leak_factor_in),
      .inv_batch_size_times_two_in(inv_batch_size_times_two_in)
  );

  // =====================================================================
  // reset-behaviour
  //
  // In reset the host feeds nothing and the machine's two internal
  // interfaces announce nothing. The two assumptions are the classic
  // delivery convention (the same shape as PLENA's `sys_no_input_in_reset'
  // family); the two assertions are what the design's own reset arms
  // promise -- the unified buffer clears every stream valid and the VPU
  // clears its registered write-back valids. None carries
  // `disable iff (rst)': a property about reset cannot abort on reset.
  // The design's resets are asynchronous (`posedge rst' in the sensitivity
  // lists), so the registers are already clear at the first clocked sample.
  //
  // semantic_class:        reset-behaviour
  // semantic_domain:       interface
  // evidence_origin:       rtl-inferred
  // evidence_locator:      no document supplied
  // evidence_independence: false
  // reference_type:        T-reset
  // =====================================================================

  tpu_no_host_write_in_reset: assume property (@(posedge clk)
      rst |-> ub_wr_host_valid_in == 2'b00);

  tpu_no_read_cmd_in_reset: assume property (@(posedge clk)
      rst |-> !ub_rd_start_in);

  // Switching shadow weights is an architectural event just like issuing a
  // read command, and has no defined meaning while the array is in reset.
  tpu_no_weight_switch_in_reset: assume property (@(posedge clk)
      rst |-> !sys_switch_in);

  // The UB-to-systolic operand streams: all four valids are registers the
  // unified buffer clears under reset.
  // evidence_locator:      rtl/src/src/unified_buffer.sv:206-240
  tpu_reset_no_streams: assert property (@(posedge clk)
      rst |=> !u_dut.ub_rd_input_valid_out_0 && !u_dut.ub_rd_input_valid_out_1
           && !u_dut.ub_rd_weight_valid_out_0 && !u_dut.ub_rd_weight_valid_out_1);

  // The VPU-to-UB write-back lanes: registered outputs, cleared under reset.
  // evidence_locator:      rtl/src/src/vpu.sv:369-381
  tpu_reset_no_writeback: assert property (@(posedge clk)
      rst |=> !u_dut.vpu_valid_out_1 && !u_dut.vpu_valid_out_2);

  // The array result interface is distinct from VPU write-back and must be
  // quiet as well. Both valids come from resettable PE pipeline registers.
  // evidence_locator:      rtl/src/src/pe.sv:61-77; rtl/src/src/systolic.sv:101-139
  tpu_reset_no_array_result: assert property (@(posedge clk)
      rst |=> !u_dut.sys_valid_out_21 && !u_dut.sys_valid_out_22);

  // =====================================================================
  // encoding-legality
  //
  // A read command names one of the seven defined read channels: the
  // unified buffer's command case has arms 0 through 6 (input, weight,
  // bias, Y, H, grad-bias, grad-weight) and NO default, while the field is
  // nine bits wide -- 505 representable values fall through the case and
  // are silently ignored, which is precisely why saying they cannot arrive
  // is worth a property. An assumption: the field is this design's input.
  //
  // semantic_class:        encoding-legality
  // semantic_domain:       ISA
  // evidence_origin:       rtl-inferred
  // evidence_locator:      rtl/src/src/unified_buffer.sv:489-549 (case arms 0..6, no default)
  // evidence_independence: false
  // reference_type:        R1
  // =====================================================================

  tpu_ptr_select_defined: assume property (@(posedge clk) disable iff (rst)
      ub_rd_start_in |-> ub_ptr_select <= 9'd6);

  // =====================================================================
  // operand-addressability
  //
  // The unified buffer is 128 entries deep and the read command's base
  // address is sixteen bits, so an out-of-range address is representable
  // and is a real thing to rule out -- not the field-width tautology the
  // chip-level R3 audit removed. Only the base address is bounded here;
  // that a row_size-by-col_size read stays in range from that base is a
  // stronger claim this file does not make.
  //
  // semantic_class:        operand-addressability
  // semantic_domain:       configuration
  // evidence_origin:       design-header-constant
  // evidence_locator:      rtl/src/src/unified_buffer.sv:4 (UNIFIED_BUFFER_WIDTH=128), :59 (ub_memory)
  // evidence_independence: false
  // reference_type:        R3
  // =====================================================================

  tpu_rd_addr_in_range: assume property (@(posedge clk) disable iff (rst)
      ub_rd_start_in |-> ub_rd_addr_in < 16'd128);

  // Commands feeding the 2-wide array may be arbitrarily long in the time
  // dimension, but their spatial dimension must fit its two lanes. The
  // transpose bit selects which input dimension becomes spatial.
  // evidence_origin:       design-header-constant
  // evidence_locator:      rtl/src/src/tpu.sv:5 (SYSTOLIC_ARRAY_WIDTH=2); rtl/src/src/unified_buffer.sv:301-381
  tpu_systolic_shape_fits: assume property (@(posedge clk) disable iff (rst)
      ub_rd_start_in && (ub_ptr_select == 9'd0 || ub_ptr_select == 9'd1)
          |-> (ub_rd_transpose && ub_rd_row_size <= 16'd2) ||
              (!ub_rd_transpose && ub_rd_col_size <= 16'd2));

  // The host and the two VPU lanes share a monotonically advancing write
  // pointer. At address 127 only one lane can be accepted; two simultaneous
  // writes would make the second access fall beyond the 128-entry memory.
  // evidence_origin:       rtl-inferred
  // evidence_locator:      rtl/src/src/unified_buffer.sv:59,69,266-280
  tpu_host_write_in_range: assert property (@(posedge clk) disable iff (rst)
      ub_wr_host_valid_in != 2'b00
          |-> u_dut.ub_inst.wr_ptr < 16'd127 ||
              (u_dut.ub_inst.wr_ptr == 16'd127 &&
               ub_wr_host_valid_in != 2'b11));

  // =====================================================================
  // illegal-encoding-inertness
  //
  // A zero-sized weight-read command names no elements and therefore must
  // not start an array transaction. `ub_rd_col_size_valid_out' is the
  // command-specific launch pulse, so this assertion does not confuse an
  // unrelated read channel already in flight with the empty command.
  //
  // semantic_class:        illegal-encoding-inertness
  // semantic_domain:       interface
  // evidence_origin:       rtl-inferred
  // evidence_locator:      rtl/src/src/unified_buffer.sv:177-188,486-515
  // evidence_independence: false
  // reference_type:        R7
  // =====================================================================

  tpu_empty_weight_cmd_quiet: assert property (@(posedge clk) disable iff (rst)
      ub_rd_start_in && ub_ptr_select == 9'd1 &&
      (ub_rd_row_size == 16'd0 || ub_rd_col_size == 16'd0)
          |=> !u_dut.ub_rd_col_size_valid_out);

endmodule
