// vector_machine_spec: a gold-spec at the vector machine's boundary.
//
// Same discipline as plena_spec.sv, one level down: every property below is
// over a signal that crosses THIS module's edge, and nothing is written for
// any submodule. Whatever obligation a submodule ends up with was derived
// from here by transport.
//
// The vector machine elaborates to 599 properties, of which 592 are PLENA's
// own immediate `assert' statements -- parameter-width checks inside the
// arithmetic leaves, replicated sixteen times over by the generate loops.
// They are not a specification of behaviour and they are not what is being
// measured, so a run over this file wants `--property _spec.p_'. Plain `p_'
// is not enough: it matches `fp_' too.
//
// It exists because plena itself does not elaborate yet -- the systolic
// array drives element 0 of an unpacked array continuously and the rest from
// an always_ff, which our synthesis refuses (see patch 0021) -- and the
// measurement should not wait for that. The vector machine is the largest
// subtree that does elaborate: 32 files, 31 submodules.
//
// The properties are read off the RTL's own reset and write-enable
// behaviour, not invented. Some are expected to fail, and those are the
// interesting ones: the reset block at vector_machine.sv:401 clears the data
// path but does NOT clear `v_wreq' or `v_waddr', so a write request that was
// in flight when reset asserted survives it. `p_reset_wreq' below states the
// property a reader would assume; `p_reset_holds_wreq' states what the RTL
// actually does. They cannot both hold.

`include "precision.svh"
`include "configuration.svh"
`include "operation.svh"

module vector_machine_spec
  import precision_pkg::*; import configuration_pkg::*; import instruction_pkg::*;
(
    input   logic clk,
    input   logic rst,

    input   logic           broadcast_fp2,
    input   V_ELEMENT_OP    element_v_control,
    input   V_REDUCT_OP     reduct_v_control,

    input   logic [VLEN-1:0] [(V_FP_MANT_WIDTH + V_FP_EXP_WIDTH):0] v_a_in,
    input   logic                                                   v_a_valid,
    input   logic [VLEN-1:0] [(V_FP_MANT_WIDTH + V_FP_EXP_WIDTH):0] v_b_in,
    input   logic                                                   v_b_valid,

    input   logic [V_FP_EXP_WIDTH + V_FP_MANT_WIDTH : 0] s_in,
    input   logic                                        s_in_valid,
    input   logic [FP_OPERAND_WIDTH - 1 : 0]             s_wtarget,

    input   logic [ON_CHIP_ADDR_WIDTH - 1 : 0] result_waddr,
    input   logic                              result_waddr_update,

    output  logic [VLEN-1:0] [(V_FP_MANT_WIDTH + V_FP_EXP_WIDTH):0] v_out,
    output  logic [ON_CHIP_ADDR_WIDTH - 1: 0]                       v_waddr,
    output  logic                                                   v_wreq,
    output  logic [V_FP_EXP_WIDTH + V_FP_MANT_WIDTH : 0]            s_out,
    output  logic                                                   s_out_valid,
    output  logic [FP_OPERAND_WIDTH - 1 : 0]                        s_out_rd
);

  vector_machine u_vm(
      .clk(clk),
      .rst(rst),
      .broadcast_fp2(broadcast_fp2),
      .element_v_control(element_v_control),
      .reduct_v_control(reduct_v_control),
      .v_a_in(v_a_in),
      .v_a_valid(v_a_valid),
      .v_b_in(v_b_in),
      .v_b_valid(v_b_valid),
      .s_in(s_in),
      .s_in_valid(s_in_valid),
      .s_wtarget(s_wtarget),
      .result_waddr(result_waddr),
      .result_waddr_update(result_waddr_update),
      .v_out(v_out),
      .v_waddr(v_waddr),
      .v_wreq(v_wreq),
      .s_out(s_out),
      .s_out_valid(s_out_valid),
      .s_out_rd(s_out_rd)
  );

  // ---- reset ----------------------------------------------------------
  // The data path is cleared under reset.
  p_reset_vout:  assert property (@(posedge clk) rst |=> v_out == '0);

  // What a reader would assume, and what the RTL does instead. Exactly one
  // of these can hold; stating both is the point.
  p_reset_wreq:       assert property (@(posedge clk) rst |=> !v_wreq);
  p_reset_holds_wreq: assert property (@(posedge clk) rst |=> $stable(v_wreq));

  // ---- write-request discipline ---------------------------------------
  // Out of reset, the write address and the write request are driven from
  // the same condition, so an address may only be non-zero alongside a
  // request.
  p_addr_with_req: assert property (@(posedge clk) !rst |=> (!v_wreq |-> v_waddr == '0));

  // The write address is left alone under reset for the same reason the
  // request is.
  p_reset_holds_waddr: assert property (@(posedge clk) rst |=> $stable(v_waddr));

  // ---- reset held ------------------------------------------------------
  // Reset held across three cycles leaves the data path zeroed at the end of
  // them, not merely one cycle after it was first seen.
  p_reset_held: assert property (@(posedge clk)
      rst throughout (1'b1 ##1 1'b1 ##1 1'b1) |=> v_out == '0);

  // ---- scalar output ---------------------------------------------------
  // These three are the ones that travel. `s_out_valid' is not computed in
  // the vector machine: it is `valid[LEVELS]' of the reduction unit, which
  // is in turn the `data_out_valid' of that unit's last register slice. So a
  // property about it keeps its meaning two and three levels down, and the
  // module that has to satisfy it is a register slice rather than a 16-lane
  // floating-point datapath.
  //
  // The properties above cannot travel, and that is a fact about the design
  // rather than a shortcoming of transport: `v_out', `v_wreq' and `v_waddr'
  // are registers of the vector machine itself, computed there and passed to
  // nobody.
  p_sout_reset:      assert property (@(posedge clk) rst |=> !s_out_valid);
  p_sout_reset_two:  assert property (@(posedge clk) rst ##1 rst |=> !s_out_valid);
  p_sout_reset_held: assert property (@(posedge clk)
      rst throughout (1'b1 ##1 1'b1 ##1 1'b1) |=> !s_out_valid);
endmodule
