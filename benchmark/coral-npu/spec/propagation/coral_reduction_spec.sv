// Independently rooted actual reduction module; see experiment/propagation-expansion-20261103/coral/README.md.
module coral_reduction_spec(input logic clk, input logic rstn, input logic [31:0] src1, input logic [31:0] src2, input logic [17:0] ctrl, output logic [31:0] dst);
  \rvv_backend_pmtrdt_unit_reduction_alu$RvvCore.backend.u_pmtrdt.gen_pmtrdt_unit[0].u_pmtrdt_unit0.genblk1.u_rdt.gen_alu_t0[0].u_alu_t0  u_dut (
    .src1(src1),
    .src2(src2),
    .ctrl(ctrl),
    .dst(dst));
  // Original rvvcore_spec.sv:15786; re-rooted source identity.
  rvv_rules_reduction_step_vredsum_e8: assert property (@(posedge clk) disable iff (!rstn) ctrl[13:8]==6'd0 && ctrl[4:2]==3'd2 |-> dst[0 +: 8]==(src2[0 +: 8]+src1[0 +: 8]) && dst[8 +: 8]==(src2[8 +: 8]+src1[8 +: 8]) && dst[16 +: 8]==(src2[16 +: 8]+src1[16 +: 8]) && dst[24 +: 8]==(src2[24 +: 8]+src1[24 +: 8]));
  // Original rvvcore_spec.sv:15796; re-rooted source identity.
  rvv_rules_reduction_step_vredand_e8: assert property (@(posedge clk) disable iff (!rstn) ctrl[13:8]==6'd1 && ctrl[4:2]==3'd2 |-> dst[0 +: 8]==(src2[0 +: 8]&src1[0 +: 8]) && dst[8 +: 8]==(src2[8 +: 8]&src1[8 +: 8]) && dst[16 +: 8]==(src2[16 +: 8]&src1[16 +: 8]) && dst[24 +: 8]==(src2[24 +: 8]&src1[24 +: 8]));
  // Original rvvcore_spec.sv:15806; re-rooted source identity.
  rvv_rules_reduction_step_vredor_e8: assert property (@(posedge clk) disable iff (!rstn) ctrl[13:8]==6'd2 && ctrl[4:2]==3'd2 |-> dst[0 +: 8]==(src2[0 +: 8]|src1[0 +: 8]) && dst[8 +: 8]==(src2[8 +: 8]|src1[8 +: 8]) && dst[16 +: 8]==(src2[16 +: 8]|src1[16 +: 8]) && dst[24 +: 8]==(src2[24 +: 8]|src1[24 +: 8]));
  // Original rvvcore_spec.sv:15816; re-rooted source identity.
  rvv_rules_reduction_step_vredxor_e8: assert property (@(posedge clk) disable iff (!rstn) ctrl[13:8]==6'd3 && ctrl[4:2]==3'd2 |-> dst[0 +: 8]==(src2[0 +: 8]^src1[0 +: 8]) && dst[8 +: 8]==(src2[8 +: 8]^src1[8 +: 8]) && dst[16 +: 8]==(src2[16 +: 8]^src1[16 +: 8]) && dst[24 +: 8]==(src2[24 +: 8]^src1[24 +: 8]));
  // Original rvvcore_spec.sv:15826; re-rooted source identity.
  rvv_rules_reduction_step_vredminu_e8: assert property (@(posedge clk) disable iff (!rstn) ctrl[13:8]==6'd4 && ctrl[4:2]==3'd2 |-> dst[0 +: 8]==(src2[0 +: 8]<src1[0 +: 8] ? src2[0 +: 8] : src1[0 +: 8]) && dst[8 +: 8]==(src2[8 +: 8]<src1[8 +: 8] ? src2[8 +: 8] : src1[8 +: 8]) && dst[16 +: 8]==(src2[16 +: 8]<src1[16 +: 8] ? src2[16 +: 8] : src1[16 +: 8]) && dst[24 +: 8]==(src2[24 +: 8]<src1[24 +: 8] ? src2[24 +: 8] : src1[24 +: 8]));
  // Original rvvcore_spec.sv:15836; re-rooted source identity.
  rvv_rules_reduction_step_vredmin_e8: assert property (@(posedge clk) disable iff (!rstn) ctrl[13:8]==6'd5 && ctrl[4:2]==3'd2 |-> dst[0 +: 8]==($signed(src2[0 +: 8])<$signed(src1[0 +: 8]) ? src2[0 +: 8] : src1[0 +: 8]) && dst[8 +: 8]==($signed(src2[8 +: 8])<$signed(src1[8 +: 8]) ? src2[8 +: 8] : src1[8 +: 8]) && dst[16 +: 8]==($signed(src2[16 +: 8])<$signed(src1[16 +: 8]) ? src2[16 +: 8] : src1[16 +: 8]) && dst[24 +: 8]==($signed(src2[24 +: 8])<$signed(src1[24 +: 8]) ? src2[24 +: 8] : src1[24 +: 8]));
  // Original rvvcore_spec.sv:15846; re-rooted source identity.
  rvv_rules_reduction_step_vredmaxu_e8: assert property (@(posedge clk) disable iff (!rstn) ctrl[13:8]==6'd6 && ctrl[4:2]==3'd2 |-> dst[0 +: 8]==(src2[0 +: 8]>src1[0 +: 8] ? src2[0 +: 8] : src1[0 +: 8]) && dst[8 +: 8]==(src2[8 +: 8]>src1[8 +: 8] ? src2[8 +: 8] : src1[8 +: 8]) && dst[16 +: 8]==(src2[16 +: 8]>src1[16 +: 8] ? src2[16 +: 8] : src1[16 +: 8]) && dst[24 +: 8]==(src2[24 +: 8]>src1[24 +: 8] ? src2[24 +: 8] : src1[24 +: 8]));
  // Original rvvcore_spec.sv:15856; re-rooted source identity.
  rvv_rules_reduction_step_vredmax_e8: assert property (@(posedge clk) disable iff (!rstn) ctrl[13:8]==6'd7 && ctrl[4:2]==3'd2 |-> dst[0 +: 8]==($signed(src2[0 +: 8])>$signed(src1[0 +: 8]) ? src2[0 +: 8] : src1[0 +: 8]) && dst[8 +: 8]==($signed(src2[8 +: 8])>$signed(src1[8 +: 8]) ? src2[8 +: 8] : src1[8 +: 8]) && dst[16 +: 8]==($signed(src2[16 +: 8])>$signed(src1[16 +: 8]) ? src2[16 +: 8] : src1[16 +: 8]) && dst[24 +: 8]==($signed(src2[24 +: 8])>$signed(src1[24 +: 8]) ? src2[24 +: 8] : src1[24 +: 8]));
  // Original rvvcore_spec.sv:15866; re-rooted source identity.
  rvv_rules_reduction_step_vredsum_e16: assert property (@(posedge clk) disable iff (!rstn) ctrl[13:8]==6'd0 && ctrl[4:2]==3'd3 |-> dst[0 +: 16]==(src2[0 +: 16]+src1[0 +: 16]) && dst[16 +: 16]==(src2[16 +: 16]+src1[16 +: 16]));
  // Original rvvcore_spec.sv:15876; re-rooted source identity.
  rvv_rules_reduction_step_vredand_e16: assert property (@(posedge clk) disable iff (!rstn) ctrl[13:8]==6'd1 && ctrl[4:2]==3'd3 |-> dst[0 +: 16]==(src2[0 +: 16]&src1[0 +: 16]) && dst[16 +: 16]==(src2[16 +: 16]&src1[16 +: 16]));
  // Original rvvcore_spec.sv:15886; re-rooted source identity.
  rvv_rules_reduction_step_vredor_e16: assert property (@(posedge clk) disable iff (!rstn) ctrl[13:8]==6'd2 && ctrl[4:2]==3'd3 |-> dst[0 +: 16]==(src2[0 +: 16]|src1[0 +: 16]) && dst[16 +: 16]==(src2[16 +: 16]|src1[16 +: 16]));
  // Original rvvcore_spec.sv:15896; re-rooted source identity.
  rvv_rules_reduction_step_vredxor_e16: assert property (@(posedge clk) disable iff (!rstn) ctrl[13:8]==6'd3 && ctrl[4:2]==3'd3 |-> dst[0 +: 16]==(src2[0 +: 16]^src1[0 +: 16]) && dst[16 +: 16]==(src2[16 +: 16]^src1[16 +: 16]));
  // Original rvvcore_spec.sv:15906; re-rooted source identity.
  rvv_rules_reduction_step_vredminu_e16: assert property (@(posedge clk) disable iff (!rstn) ctrl[13:8]==6'd4 && ctrl[4:2]==3'd3 |-> dst[0 +: 16]==(src2[0 +: 16]<src1[0 +: 16] ? src2[0 +: 16] : src1[0 +: 16]) && dst[16 +: 16]==(src2[16 +: 16]<src1[16 +: 16] ? src2[16 +: 16] : src1[16 +: 16]));
  // Original rvvcore_spec.sv:15916; re-rooted source identity.
  rvv_rules_reduction_step_vredmin_e16: assert property (@(posedge clk) disable iff (!rstn) ctrl[13:8]==6'd5 && ctrl[4:2]==3'd3 |-> dst[0 +: 16]==($signed(src2[0 +: 16])<$signed(src1[0 +: 16]) ? src2[0 +: 16] : src1[0 +: 16]) && dst[16 +: 16]==($signed(src2[16 +: 16])<$signed(src1[16 +: 16]) ? src2[16 +: 16] : src1[16 +: 16]));
  // Original rvvcore_spec.sv:15926; re-rooted source identity.
  rvv_rules_reduction_step_vredmaxu_e16: assert property (@(posedge clk) disable iff (!rstn) ctrl[13:8]==6'd6 && ctrl[4:2]==3'd3 |-> dst[0 +: 16]==(src2[0 +: 16]>src1[0 +: 16] ? src2[0 +: 16] : src1[0 +: 16]) && dst[16 +: 16]==(src2[16 +: 16]>src1[16 +: 16] ? src2[16 +: 16] : src1[16 +: 16]));
  // Original rvvcore_spec.sv:15936; re-rooted source identity.
  rvv_rules_reduction_step_vredmax_e16: assert property (@(posedge clk) disable iff (!rstn) ctrl[13:8]==6'd7 && ctrl[4:2]==3'd3 |-> dst[0 +: 16]==($signed(src2[0 +: 16])>$signed(src1[0 +: 16]) ? src2[0 +: 16] : src1[0 +: 16]) && dst[16 +: 16]==($signed(src2[16 +: 16])>$signed(src1[16 +: 16]) ? src2[16 +: 16] : src1[16 +: 16]));
  // Original rvvcore_spec.sv:15946; re-rooted source identity.
  rvv_rules_reduction_step_vredsum_e32: assert property (@(posedge clk) disable iff (!rstn) ctrl[13:8]==6'd0 && ctrl[4:2]==3'd4 |-> dst[0 +: 32]==(src2[0 +: 32]+src1[0 +: 32]));
  // Original rvvcore_spec.sv:15956; re-rooted source identity.
  rvv_rules_reduction_step_vredand_e32: assert property (@(posedge clk) disable iff (!rstn) ctrl[13:8]==6'd1 && ctrl[4:2]==3'd4 |-> dst[0 +: 32]==(src2[0 +: 32]&src1[0 +: 32]));
  // Original rvvcore_spec.sv:15966; re-rooted source identity.
  rvv_rules_reduction_step_vredor_e32: assert property (@(posedge clk) disable iff (!rstn) ctrl[13:8]==6'd2 && ctrl[4:2]==3'd4 |-> dst[0 +: 32]==(src2[0 +: 32]|src1[0 +: 32]));
  // Original rvvcore_spec.sv:15976; re-rooted source identity.
  rvv_rules_reduction_step_vredxor_e32: assert property (@(posedge clk) disable iff (!rstn) ctrl[13:8]==6'd3 && ctrl[4:2]==3'd4 |-> dst[0 +: 32]==(src2[0 +: 32]^src1[0 +: 32]));
  // Original rvvcore_spec.sv:15986; re-rooted source identity.
  rvv_rules_reduction_step_vredminu_e32: assert property (@(posedge clk) disable iff (!rstn) ctrl[13:8]==6'd4 && ctrl[4:2]==3'd4 |-> dst[0 +: 32]==(src2[0 +: 32]<src1[0 +: 32] ? src2[0 +: 32] : src1[0 +: 32]));
  // Original rvvcore_spec.sv:15996; re-rooted source identity.
  rvv_rules_reduction_step_vredmin_e32: assert property (@(posedge clk) disable iff (!rstn) ctrl[13:8]==6'd5 && ctrl[4:2]==3'd4 |-> dst[0 +: 32]==($signed(src2[0 +: 32])<$signed(src1[0 +: 32]) ? src2[0 +: 32] : src1[0 +: 32]));
  // Original rvvcore_spec.sv:16006; re-rooted source identity.
  rvv_rules_reduction_step_vredmaxu_e32: assert property (@(posedge clk) disable iff (!rstn) ctrl[13:8]==6'd6 && ctrl[4:2]==3'd4 |-> dst[0 +: 32]==(src2[0 +: 32]>src1[0 +: 32] ? src2[0 +: 32] : src1[0 +: 32]));
  // Original rvvcore_spec.sv:16016; re-rooted source identity.
  rvv_rules_reduction_step_vredmax_e32: assert property (@(posedge clk) disable iff (!rstn) ctrl[13:8]==6'd7 && ctrl[4:2]==3'd4 |-> dst[0 +: 32]==($signed(src2[0 +: 32])>$signed(src1[0 +: 32]) ? src2[0 +: 32] : src1[0 +: 32]));
endmodule
