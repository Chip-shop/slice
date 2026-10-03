// Sourced observation mechanism, not additional architecture requirements.
// Original specialized Coral decoder closure and port ties are recorded in
// source-preparation-v3/case-card.json. No original module is modified.
module coral_path_adapter_spec(input clk, input [177:0] inst,
    input [1:0] inst_valid, output [273:0] lcmd, output [1:0] lcmd_valid);
  coral_path_adapter_unit u_dut(.*);
  // Authored test-only scenario; both branches remain legal.
  a_not_both_valid: assume property (@(posedge clk) inst_valid != 2'b11);
  p_branch0_bit: assert property (@(posedge clk)
    u_dut.u_decode.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[80] == inst[80]);
  p_branch1_part: assert property (@(posedge clk)
    u_dut.u_decode.\DECODE_UNIT[1].u_decode_unit .u_ari_decode.inst[88:87] == inst[177:176]);
  // Wrong sibling witness: root bit80=1 and bit169=0 is legal.
  p_wrong_sibling: assert property (@(posedge clk)
    u_dut.u_decode.\DECODE_UNIT[1].u_decode_unit .u_ari_decode.inst[80] == inst[80]);
endmodule
