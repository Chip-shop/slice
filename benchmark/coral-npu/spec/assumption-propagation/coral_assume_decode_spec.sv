// Authored by author.py. Source A/P use this DUT's own ports/shared buses only.
module coral_assume_decode_spec(input logic clk, input logic inst_valid, input logic [88:0] inst, output logic lcmd_valid, output logic [136:0] lcmd);
  \rvv_backend_decode_unit$RvvCore.backend.u_decode_de1.DECODE_UNIT[0].u_decode_unit  u_dut (
    .inst_valid(inst_valid),
    .inst(inst),
    .lcmd_valid(lcmd_valid),
    .lcmd(lcmd));
  // Workload profile on the parent dispatch interface: valid vtype (vill=0); idle packets unconstrained.
  coral_env_ari_valid_vtype: assume property (@(posedge clk) u_dut.valid_ari |-> !inst[29]);
  // Workload profile on the parent dispatch interface: single active element (VL=1); idle packets unconstrained.
  coral_env_ari_one_element: assume property (@(posedge clk) u_dut.valid_ari |-> inst[28:21] == 8'd1);
  // Workload profile on the parent dispatch interface: start at element zero (vstart=0); idle packets unconstrained.
  coral_env_ari_start_zero: assume property (@(posedge clk) u_dut.valid_ari |-> inst[20:14] == 7'd0);
  // Workload profile on the parent dispatch interface: architectural LMUL=1 and effective group=1; idle packets unconstrained.
  coral_env_ari_unit_groups: assume property (@(posedge clk) u_dut.valid_ari |-> inst[5:0] == 6'd0);
  // Workload profile on the parent dispatch interface: valid vtype (vill=0); idle packets unconstrained.
  coral_env_lsu_valid_vtype: assume property (@(posedge clk) u_dut.valid_lsu |-> !inst[29]);
  // Workload profile on the parent dispatch interface: single active element (VL=1); idle packets unconstrained.
  coral_env_lsu_one_element: assume property (@(posedge clk) u_dut.valid_lsu |-> inst[28:21] == 8'd1);
  // Workload profile on the parent dispatch interface: start at element zero (vstart=0); idle packets unconstrained.
  coral_env_lsu_start_zero: assume property (@(posedge clk) u_dut.valid_lsu |-> inst[20:14] == 7'd0);
  // Workload profile on the parent dispatch interface: architectural LMUL=1 and effective group=1; idle packets unconstrained.
  coral_env_lsu_unit_groups: assume property (@(posedge clk) u_dut.valid_lsu |-> inst[5:0] == 6'd0);
  // Existing acceptance requirement: rvv_rules_accept_vadd_0; four shared preconditions now above.
  coral_local_accept_vadd_0: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd0 && inst[86:81] == 6'd0 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_ari);
  // Existing acceptance requirement: rvv_rules_accept_vadd_4; four shared preconditions now above.
  coral_local_accept_vadd_4: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd4 && inst[86:81] == 6'd0 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_ari);
  // Existing acceptance requirement: rvv_rules_accept_vadd_3; four shared preconditions now above.
  coral_local_accept_vadd_3: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd3 && inst[86:81] == 6'd0 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd1 && inst[66:62] == 5'd24 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_ari);
  // Existing acceptance requirement: rvv_rules_accept_vredsum_2; four shared preconditions now above.
  coral_local_accept_vredsum_2: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd2 && inst[86:81] == 6'd0 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_ari);
  // Existing acceptance requirement: rvv_rules_accept_vredand_2; four shared preconditions now above.
  coral_local_accept_vredand_2: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd2 && inst[86:81] == 6'd1 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_ari);
  // Existing acceptance requirement: rvv_rules_accept_vsub_0; four shared preconditions now above.
  coral_local_accept_vsub_0: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd0 && inst[86:81] == 6'd2 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_ari);
  // Existing acceptance requirement: rvv_rules_accept_vsub_4; four shared preconditions now above.
  coral_local_accept_vsub_4: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd4 && inst[86:81] == 6'd2 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_ari);
  // Existing acceptance requirement: rvv_rules_accept_vredor_2; four shared preconditions now above.
  coral_local_accept_vredor_2: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd2 && inst[86:81] == 6'd2 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_ari);
  // Existing acceptance requirement: rvv_rules_accept_vrsub_4; four shared preconditions now above.
  coral_local_accept_vrsub_4: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd4 && inst[86:81] == 6'd3 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_ari);
  // Existing acceptance requirement: rvv_rules_accept_vrsub_3; four shared preconditions now above.
  coral_local_accept_vrsub_3: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd3 && inst[86:81] == 6'd3 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd1 && inst[66:62] == 5'd24 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_ari);
  // Existing acceptance requirement: rvv_rules_accept_vredxor_2; four shared preconditions now above.
  coral_local_accept_vredxor_2: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd2 && inst[86:81] == 6'd3 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_ari);
  // Existing acceptance requirement: rvv_rules_accept_vminu_0; four shared preconditions now above.
  coral_local_accept_vminu_0: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd0 && inst[86:81] == 6'd4 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_ari);
  // Existing acceptance requirement: rvv_rules_accept_vminu_4; four shared preconditions now above.
  coral_local_accept_vminu_4: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd4 && inst[86:81] == 6'd4 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_ari);
  // Existing acceptance requirement: rvv_rules_accept_vredminu_2; four shared preconditions now above.
  coral_local_accept_vredminu_2: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd2 && inst[86:81] == 6'd4 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_ari);
  // Existing acceptance requirement: rvv_rules_accept_vmin_0; four shared preconditions now above.
  coral_local_accept_vmin_0: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd0 && inst[86:81] == 6'd5 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_ari);
  // Existing acceptance requirement: rvv_rules_accept_vmin_4; four shared preconditions now above.
  coral_local_accept_vmin_4: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd4 && inst[86:81] == 6'd5 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_ari);
  // Existing acceptance requirement: rvv_rules_accept_vredmin_2; four shared preconditions now above.
  coral_local_accept_vredmin_2: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd2 && inst[86:81] == 6'd5 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_ari);
  // Existing acceptance requirement: rvv_rules_accept_vmaxu_0; four shared preconditions now above.
  coral_local_accept_vmaxu_0: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd0 && inst[86:81] == 6'd6 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_ari);
  // Existing acceptance requirement: rvv_rules_accept_vmaxu_4; four shared preconditions now above.
  coral_local_accept_vmaxu_4: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd4 && inst[86:81] == 6'd6 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_ari);
  // Existing acceptance requirement: rvv_rules_accept_vredmaxu_2; four shared preconditions now above.
  coral_local_accept_vredmaxu_2: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd2 && inst[86:81] == 6'd6 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_ari);
  // Existing acceptance requirement: rvv_rules_accept_vmax_0; four shared preconditions now above.
  coral_local_accept_vmax_0: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd0 && inst[86:81] == 6'd7 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_ari);
  // Existing acceptance requirement: rvv_rules_accept_vmax_4; four shared preconditions now above.
  coral_local_accept_vmax_4: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd4 && inst[86:81] == 6'd7 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_ari);
  // Existing acceptance requirement: rvv_rules_accept_vredmax_2; four shared preconditions now above.
  coral_local_accept_vredmax_2: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd2 && inst[86:81] == 6'd7 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_ari);
  // Existing acceptance requirement: rvv_rules_accept_vaaddu_2; four shared preconditions now above.
  coral_local_accept_vaaddu_2: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd2 && inst[86:81] == 6'd8 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_ari);
  // Existing acceptance requirement: rvv_rules_accept_vaaddu_6; four shared preconditions now above.
  coral_local_accept_vaaddu_6: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd6 && inst[86:81] == 6'd8 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_ari);
  // Existing acceptance requirement: rvv_rules_accept_vand_0; four shared preconditions now above.
  coral_local_accept_vand_0: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd0 && inst[86:81] == 6'd9 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_ari);
  // Existing acceptance requirement: rvv_rules_accept_vand_4; four shared preconditions now above.
  coral_local_accept_vand_4: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd4 && inst[86:81] == 6'd9 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_ari);
  // Existing acceptance requirement: rvv_rules_accept_vand_3; four shared preconditions now above.
  coral_local_accept_vand_3: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd3 && inst[86:81] == 6'd9 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd1 && inst[66:62] == 5'd24 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_ari);
  // Existing acceptance requirement: rvv_rules_accept_vaadd_2; four shared preconditions now above.
  coral_local_accept_vaadd_2: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd2 && inst[86:81] == 6'd9 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_ari);
  // Existing acceptance requirement: rvv_rules_accept_vaadd_6; four shared preconditions now above.
  coral_local_accept_vaadd_6: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd6 && inst[86:81] == 6'd9 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_ari);
  // Existing acceptance requirement: rvv_rules_accept_vor_0; four shared preconditions now above.
  coral_local_accept_vor_0: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd0 && inst[86:81] == 6'd10 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_ari);
  // Existing acceptance requirement: rvv_rules_accept_vor_4; four shared preconditions now above.
  coral_local_accept_vor_4: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd4 && inst[86:81] == 6'd10 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_ari);
  // Existing acceptance requirement: rvv_rules_accept_vor_3; four shared preconditions now above.
  coral_local_accept_vor_3: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd3 && inst[86:81] == 6'd10 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd1 && inst[66:62] == 5'd24 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_ari);
  // Existing acceptance requirement: rvv_rules_accept_vasubu_2; four shared preconditions now above.
  coral_local_accept_vasubu_2: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd2 && inst[86:81] == 6'd10 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_ari);
  // Existing acceptance requirement: rvv_rules_accept_vasubu_6; four shared preconditions now above.
  coral_local_accept_vasubu_6: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd6 && inst[86:81] == 6'd10 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_ari);
  // Existing acceptance requirement: rvv_rules_accept_vxor_0; four shared preconditions now above.
  coral_local_accept_vxor_0: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd0 && inst[86:81] == 6'd11 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_ari);
  // Existing acceptance requirement: rvv_rules_accept_vxor_4; four shared preconditions now above.
  coral_local_accept_vxor_4: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd4 && inst[86:81] == 6'd11 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_ari);
  // Existing acceptance requirement: rvv_rules_accept_vxor_3; four shared preconditions now above.
  coral_local_accept_vxor_3: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd3 && inst[86:81] == 6'd11 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd1 && inst[66:62] == 5'd24 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_ari);
  // Existing acceptance requirement: rvv_rules_accept_vasub_2; four shared preconditions now above.
  coral_local_accept_vasub_2: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd2 && inst[86:81] == 6'd11 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_ari);
  // Existing acceptance requirement: rvv_rules_accept_vasub_6; four shared preconditions now above.
  coral_local_accept_vasub_6: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd6 && inst[86:81] == 6'd11 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_ari);
  // Existing acceptance requirement: rvv_rules_accept_vrgather_0; four shared preconditions now above.
  coral_local_accept_vrgather_0: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd0 && inst[86:81] == 6'd12 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_ari);
  // Existing acceptance requirement: rvv_rules_accept_vrgather_4; four shared preconditions now above.
  coral_local_accept_vrgather_4: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd4 && inst[86:81] == 6'd12 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_ari);
  // Existing acceptance requirement: rvv_rules_accept_vrgather_3; four shared preconditions now above.
  coral_local_accept_vrgather_3: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd3 && inst[86:81] == 6'd12 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd1 && inst[66:62] == 5'd24 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_ari);
  // Existing acceptance requirement: rvv_rules_accept_vslideup_4; four shared preconditions now above.
  coral_local_accept_vslideup_4: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd4 && inst[86:81] == 6'd14 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_ari);
  // Existing acceptance requirement: rvv_rules_accept_vslideup_3; four shared preconditions now above.
  coral_local_accept_vslideup_3: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd3 && inst[86:81] == 6'd14 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd1 && inst[66:62] == 5'd24 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_ari);
  // Existing acceptance requirement: rvv_rules_accept_vslide1up_6; four shared preconditions now above.
  coral_local_accept_vslide1up_6: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd6 && inst[86:81] == 6'd14 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_ari);
  // Existing acceptance requirement: rvv_rules_accept_vrgatherei16_0; four shared preconditions now above.
  coral_local_accept_vrgatherei16_0: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd0 && inst[86:81] == 6'd14 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_ari);
  // Existing acceptance requirement: rvv_rules_accept_vslidedown_4; four shared preconditions now above.
  coral_local_accept_vslidedown_4: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd4 && inst[86:81] == 6'd15 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_ari);
  // Existing acceptance requirement: rvv_rules_accept_vslidedown_3; four shared preconditions now above.
  coral_local_accept_vslidedown_3: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd3 && inst[86:81] == 6'd15 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd1 && inst[66:62] == 5'd24 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_ari);
  // Existing acceptance requirement: rvv_rules_accept_vslide1down_6; four shared preconditions now above.
  coral_local_accept_vslide1down_6: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd6 && inst[86:81] == 6'd15 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_ari);
  // Existing acceptance requirement: rvv_rules_accept_vadc_0; four shared preconditions now above.
  coral_local_accept_vadc_0: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd0 && inst[86:81] == 6'd16 && inst[80] == 1'b0 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_ari);
  // Existing acceptance requirement: rvv_rules_accept_vadc_4; four shared preconditions now above.
  coral_local_accept_vadc_4: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd4 && inst[86:81] == 6'd16 && inst[80] == 1'b0 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_ari);
  // Existing acceptance requirement: rvv_rules_accept_vadc_3; four shared preconditions now above.
  coral_local_accept_vadc_3: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd3 && inst[86:81] == 6'd16 && inst[80] == 1'b0 && inst[79:75] == 5'd8 && inst[74:70] == 5'd1 && inst[66:62] == 5'd24 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_ari);
  // Existing acceptance requirement: rvv_rules_accept_vmv_x_s_2; four shared preconditions now above.
  coral_local_accept_vmv_x_s_2: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd2 && inst[86:81] == 6'd16 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd0 && inst[66:62] == 5'd24 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_ari);
  // Existing acceptance requirement: rvv_rules_accept_vcpop_2; four shared preconditions now above.
  coral_local_accept_vcpop_2: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd2 && inst[86:81] == 6'd16 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_ari);
  // Existing acceptance requirement: rvv_rules_accept_vfirst_2; four shared preconditions now above.
  coral_local_accept_vfirst_2: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd2 && inst[86:81] == 6'd16 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd17 && inst[66:62] == 5'd24 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_ari);
  // Existing acceptance requirement: rvv_rules_accept_vmv_s_x_6; four shared preconditions now above.
  coral_local_accept_vmv_s_x_6: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd6 && inst[86:81] == 6'd16 && inst[80] == 1'b1 && inst[79:75] == 5'd0 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_ari);
  // Existing acceptance requirement: rvv_rules_accept_vmadc_0; four shared preconditions now above.
  coral_local_accept_vmadc_0: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd0 && inst[86:81] == 6'd17 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_ari);
  // Existing acceptance requirement: rvv_rules_accept_vmadc_4; four shared preconditions now above.
  coral_local_accept_vmadc_4: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd4 && inst[86:81] == 6'd17 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_ari);
  // Existing acceptance requirement: rvv_rules_accept_vmadc_3; four shared preconditions now above.
  coral_local_accept_vmadc_3: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd3 && inst[86:81] == 6'd17 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd1 && inst[66:62] == 5'd24 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_ari);
  // Existing acceptance requirement: rvv_rules_accept_vsbc_0; four shared preconditions now above.
  coral_local_accept_vsbc_0: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd0 && inst[86:81] == 6'd18 && inst[80] == 1'b0 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_ari);
  // Existing acceptance requirement: rvv_rules_accept_vsbc_4; four shared preconditions now above.
  coral_local_accept_vsbc_4: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd4 && inst[86:81] == 6'd18 && inst[80] == 1'b0 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_ari);
  // Existing acceptance requirement: rvv_rules_accept_vzext_vf2_2; four shared preconditions now above.
  coral_local_accept_vzext_vf2_2: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd2 && inst[86:81] == 6'd18 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd6 && inst[66:62] == 5'd24 && inst[8:6] == 3'd1 |-> u_dut.lcmd_valid_ari);
  // Existing acceptance requirement: rvv_rules_accept_vsext_vf2_2; four shared preconditions now above.
  coral_local_accept_vsext_vf2_2: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd2 && inst[86:81] == 6'd18 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd7 && inst[66:62] == 5'd24 && inst[8:6] == 3'd1 |-> u_dut.lcmd_valid_ari);
  // Existing acceptance requirement: rvv_rules_accept_vzext_vf4_2; four shared preconditions now above.
  coral_local_accept_vzext_vf4_2: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd2 && inst[86:81] == 6'd18 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd4 && inst[66:62] == 5'd24 && inst[8:6] == 3'd2 |-> u_dut.lcmd_valid_ari);
  // Existing acceptance requirement: rvv_rules_accept_vsext_vf4_2; four shared preconditions now above.
  coral_local_accept_vsext_vf4_2: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd2 && inst[86:81] == 6'd18 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd5 && inst[66:62] == 5'd24 && inst[8:6] == 3'd2 |-> u_dut.lcmd_valid_ari);
  // Existing acceptance requirement: rvv_rules_accept_vmsbc_0; four shared preconditions now above.
  coral_local_accept_vmsbc_0: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd0 && inst[86:81] == 6'd19 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_ari);
  // Existing acceptance requirement: rvv_rules_accept_vmsbc_4; four shared preconditions now above.
  coral_local_accept_vmsbc_4: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd4 && inst[86:81] == 6'd19 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_ari);
  // Existing acceptance requirement: rvv_rules_accept_vmsbf_2; four shared preconditions now above.
  coral_local_accept_vmsbf_2: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd2 && inst[86:81] == 6'd20 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd1 && inst[66:62] == 5'd24 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_ari);
  // Existing acceptance requirement: rvv_rules_accept_vmsof_2; four shared preconditions now above.
  coral_local_accept_vmsof_2: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd2 && inst[86:81] == 6'd20 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd2 && inst[66:62] == 5'd24 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_ari);
  // Existing acceptance requirement: rvv_rules_accept_vmsif_2; four shared preconditions now above.
  coral_local_accept_vmsif_2: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd2 && inst[86:81] == 6'd20 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd3 && inst[66:62] == 5'd24 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_ari);
  // Existing acceptance requirement: rvv_rules_accept_viota_2; four shared preconditions now above.
  coral_local_accept_viota_2: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd2 && inst[86:81] == 6'd20 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_ari);
  // Existing acceptance requirement: rvv_rules_accept_vid_2; four shared preconditions now above.
  coral_local_accept_vid_2: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd2 && inst[86:81] == 6'd20 && inst[80] == 1'b1 && inst[79:75] == 5'd0 && inst[74:70] == 5'd17 && inst[66:62] == 5'd24 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_ari);
  // Existing acceptance requirement: rvv_rules_accept_vmerge_0; four shared preconditions now above.
  coral_local_accept_vmerge_0: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd0 && inst[86:81] == 6'd23 && inst[80] == 1'b0 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_ari);
  // Existing acceptance requirement: rvv_rules_accept_vmv_0; four shared preconditions now above.
  coral_local_accept_vmv_0: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd0 && inst[86:81] == 6'd23 && inst[80] == 1'b1 && inst[79:75] == 5'd0 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_ari);
  // Existing acceptance requirement: rvv_rules_accept_vmerge_4; four shared preconditions now above.
  coral_local_accept_vmerge_4: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd4 && inst[86:81] == 6'd23 && inst[80] == 1'b0 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_ari);
  // Existing acceptance requirement: rvv_rules_accept_vmv_4; four shared preconditions now above.
  coral_local_accept_vmv_4: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd4 && inst[86:81] == 6'd23 && inst[80] == 1'b1 && inst[79:75] == 5'd0 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_ari);
  // Existing acceptance requirement: rvv_rules_accept_vmerge_3; four shared preconditions now above.
  coral_local_accept_vmerge_3: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd3 && inst[86:81] == 6'd23 && inst[80] == 1'b0 && inst[79:75] == 5'd8 && inst[74:70] == 5'd1 && inst[66:62] == 5'd24 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_ari);
  // Existing acceptance requirement: rvv_rules_accept_vmv_3; four shared preconditions now above.
  coral_local_accept_vmv_3: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd3 && inst[86:81] == 6'd23 && inst[80] == 1'b1 && inst[79:75] == 5'd0 && inst[74:70] == 5'd1 && inst[66:62] == 5'd24 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_ari);
  // Existing acceptance requirement: rvv_rules_accept_vcompress_2; four shared preconditions now above.
  coral_local_accept_vcompress_2: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd2 && inst[86:81] == 6'd23 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_ari);
  // Existing acceptance requirement: rvv_rules_accept_vmseq_0; four shared preconditions now above.
  coral_local_accept_vmseq_0: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd0 && inst[86:81] == 6'd24 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_ari);
  // Existing acceptance requirement: rvv_rules_accept_vmseq_4; four shared preconditions now above.
  coral_local_accept_vmseq_4: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd4 && inst[86:81] == 6'd24 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_ari);
  // Existing acceptance requirement: rvv_rules_accept_vmseq_3; four shared preconditions now above.
  coral_local_accept_vmseq_3: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd3 && inst[86:81] == 6'd24 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd1 && inst[66:62] == 5'd24 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_ari);
  // Existing acceptance requirement: rvv_rules_accept_vmandnot_2; four shared preconditions now above.
  coral_local_accept_vmandnot_2: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd2 && inst[86:81] == 6'd24 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_ari);
  // Existing acceptance requirement: rvv_rules_accept_vmsne_0; four shared preconditions now above.
  coral_local_accept_vmsne_0: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd0 && inst[86:81] == 6'd25 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_ari);
  // Existing acceptance requirement: rvv_rules_accept_vmsne_4; four shared preconditions now above.
  coral_local_accept_vmsne_4: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd4 && inst[86:81] == 6'd25 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_ari);
  // Existing acceptance requirement: rvv_rules_accept_vmsne_3; four shared preconditions now above.
  coral_local_accept_vmsne_3: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd3 && inst[86:81] == 6'd25 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd1 && inst[66:62] == 5'd24 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_ari);
  // Existing acceptance requirement: rvv_rules_accept_vmand_2; four shared preconditions now above.
  coral_local_accept_vmand_2: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd2 && inst[86:81] == 6'd25 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_ari);
  // Existing acceptance requirement: rvv_rules_accept_vmsltu_0; four shared preconditions now above.
  coral_local_accept_vmsltu_0: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd0 && inst[86:81] == 6'd26 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_ari);
  // Existing acceptance requirement: rvv_rules_accept_vmsltu_4; four shared preconditions now above.
  coral_local_accept_vmsltu_4: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd4 && inst[86:81] == 6'd26 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_ari);
  // Existing acceptance requirement: rvv_rules_accept_vmor_2; four shared preconditions now above.
  coral_local_accept_vmor_2: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd2 && inst[86:81] == 6'd26 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_ari);
  // Existing acceptance requirement: rvv_rules_accept_vmslt_0; four shared preconditions now above.
  coral_local_accept_vmslt_0: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd0 && inst[86:81] == 6'd27 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_ari);
  // Existing acceptance requirement: rvv_rules_accept_vmslt_4; four shared preconditions now above.
  coral_local_accept_vmslt_4: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd4 && inst[86:81] == 6'd27 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_ari);
  // Existing acceptance requirement: rvv_rules_accept_vmxor_2; four shared preconditions now above.
  coral_local_accept_vmxor_2: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd2 && inst[86:81] == 6'd27 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_ari);
  // Existing acceptance requirement: rvv_rules_accept_vmsleu_0; four shared preconditions now above.
  coral_local_accept_vmsleu_0: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd0 && inst[86:81] == 6'd28 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_ari);
  // Existing acceptance requirement: rvv_rules_accept_vmsleu_4; four shared preconditions now above.
  coral_local_accept_vmsleu_4: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd4 && inst[86:81] == 6'd28 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_ari);
  // Existing acceptance requirement: rvv_rules_accept_vmsleu_3; four shared preconditions now above.
  coral_local_accept_vmsleu_3: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd3 && inst[86:81] == 6'd28 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd1 && inst[66:62] == 5'd24 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_ari);
  // Existing acceptance requirement: rvv_rules_accept_vmornot_2; four shared preconditions now above.
  coral_local_accept_vmornot_2: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd2 && inst[86:81] == 6'd28 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_ari);
  // Existing acceptance requirement: rvv_rules_accept_vmsle_0; four shared preconditions now above.
  coral_local_accept_vmsle_0: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd0 && inst[86:81] == 6'd29 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_ari);
  // Existing acceptance requirement: rvv_rules_accept_vmsle_4; four shared preconditions now above.
  coral_local_accept_vmsle_4: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd4 && inst[86:81] == 6'd29 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_ari);
  // Existing acceptance requirement: rvv_rules_accept_vmsle_3; four shared preconditions now above.
  coral_local_accept_vmsle_3: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd3 && inst[86:81] == 6'd29 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd1 && inst[66:62] == 5'd24 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_ari);
  // Existing acceptance requirement: rvv_rules_accept_vmnand_2; four shared preconditions now above.
  coral_local_accept_vmnand_2: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd2 && inst[86:81] == 6'd29 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_ari);
  // Existing acceptance requirement: rvv_rules_accept_vmsgtu_4; four shared preconditions now above.
  coral_local_accept_vmsgtu_4: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd4 && inst[86:81] == 6'd30 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_ari);
  // Existing acceptance requirement: rvv_rules_accept_vmsgtu_3; four shared preconditions now above.
  coral_local_accept_vmsgtu_3: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd3 && inst[86:81] == 6'd30 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd1 && inst[66:62] == 5'd24 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_ari);
  // Existing acceptance requirement: rvv_rules_accept_vmnor_2; four shared preconditions now above.
  coral_local_accept_vmnor_2: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd2 && inst[86:81] == 6'd30 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_ari);
  // Existing acceptance requirement: rvv_rules_accept_vmsgt_4; four shared preconditions now above.
  coral_local_accept_vmsgt_4: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd4 && inst[86:81] == 6'd31 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_ari);
  // Existing acceptance requirement: rvv_rules_accept_vmsgt_3; four shared preconditions now above.
  coral_local_accept_vmsgt_3: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd3 && inst[86:81] == 6'd31 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd1 && inst[66:62] == 5'd24 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_ari);
  // Existing acceptance requirement: rvv_rules_accept_vmxnor_2; four shared preconditions now above.
  coral_local_accept_vmxnor_2: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd2 && inst[86:81] == 6'd31 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_ari);
  // Existing acceptance requirement: rvv_rules_accept_vsaddu_0; four shared preconditions now above.
  coral_local_accept_vsaddu_0: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd0 && inst[86:81] == 6'd32 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_ari);
  // Existing acceptance requirement: rvv_rules_accept_vsaddu_4; four shared preconditions now above.
  coral_local_accept_vsaddu_4: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd4 && inst[86:81] == 6'd32 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_ari);
  // Existing acceptance requirement: rvv_rules_accept_vsaddu_3; four shared preconditions now above.
  coral_local_accept_vsaddu_3: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd3 && inst[86:81] == 6'd32 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd1 && inst[66:62] == 5'd24 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_ari);
  // Existing acceptance requirement: rvv_rules_accept_vdivu_2; four shared preconditions now above.
  coral_local_accept_vdivu_2: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd2 && inst[86:81] == 6'd32 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_ari);
  // Existing acceptance requirement: rvv_rules_accept_vdivu_6; four shared preconditions now above.
  coral_local_accept_vdivu_6: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd6 && inst[86:81] == 6'd32 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_ari);
  // Existing acceptance requirement: rvv_rules_accept_vsadd_0; four shared preconditions now above.
  coral_local_accept_vsadd_0: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd0 && inst[86:81] == 6'd33 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_ari);
  // Existing acceptance requirement: rvv_rules_accept_vsadd_4; four shared preconditions now above.
  coral_local_accept_vsadd_4: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd4 && inst[86:81] == 6'd33 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_ari);
  // Existing acceptance requirement: rvv_rules_accept_vsadd_3; four shared preconditions now above.
  coral_local_accept_vsadd_3: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd3 && inst[86:81] == 6'd33 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd1 && inst[66:62] == 5'd24 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_ari);
  // Existing acceptance requirement: rvv_rules_accept_vdiv_2; four shared preconditions now above.
  coral_local_accept_vdiv_2: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd2 && inst[86:81] == 6'd33 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_ari);
  // Existing acceptance requirement: rvv_rules_accept_vdiv_6; four shared preconditions now above.
  coral_local_accept_vdiv_6: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd6 && inst[86:81] == 6'd33 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_ari);
  // Existing acceptance requirement: rvv_rules_accept_vssubu_0; four shared preconditions now above.
  coral_local_accept_vssubu_0: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd0 && inst[86:81] == 6'd34 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_ari);
  // Existing acceptance requirement: rvv_rules_accept_vssubu_4; four shared preconditions now above.
  coral_local_accept_vssubu_4: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd4 && inst[86:81] == 6'd34 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_ari);
  // Existing acceptance requirement: rvv_rules_accept_vremu_2; four shared preconditions now above.
  coral_local_accept_vremu_2: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd2 && inst[86:81] == 6'd34 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_ari);
  // Existing acceptance requirement: rvv_rules_accept_vremu_6; four shared preconditions now above.
  coral_local_accept_vremu_6: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd6 && inst[86:81] == 6'd34 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_ari);
  // Existing acceptance requirement: rvv_rules_accept_vssub_0; four shared preconditions now above.
  coral_local_accept_vssub_0: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd0 && inst[86:81] == 6'd35 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_ari);
  // Existing acceptance requirement: rvv_rules_accept_vssub_4; four shared preconditions now above.
  coral_local_accept_vssub_4: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd4 && inst[86:81] == 6'd35 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_ari);
  // Existing acceptance requirement: rvv_rules_accept_vrem_2; four shared preconditions now above.
  coral_local_accept_vrem_2: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd2 && inst[86:81] == 6'd35 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_ari);
  // Existing acceptance requirement: rvv_rules_accept_vrem_6; four shared preconditions now above.
  coral_local_accept_vrem_6: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd6 && inst[86:81] == 6'd35 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_ari);
  // Existing acceptance requirement: rvv_rules_accept_vmulhu_2; four shared preconditions now above.
  coral_local_accept_vmulhu_2: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd2 && inst[86:81] == 6'd36 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_ari);
  // Existing acceptance requirement: rvv_rules_accept_vmulhu_6; four shared preconditions now above.
  coral_local_accept_vmulhu_6: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd6 && inst[86:81] == 6'd36 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_ari);
  // Existing acceptance requirement: rvv_rules_accept_vsll_0; four shared preconditions now above.
  coral_local_accept_vsll_0: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd0 && inst[86:81] == 6'd37 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_ari);
  // Existing acceptance requirement: rvv_rules_accept_vsll_4; four shared preconditions now above.
  coral_local_accept_vsll_4: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd4 && inst[86:81] == 6'd37 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_ari);
  // Existing acceptance requirement: rvv_rules_accept_vsll_3; four shared preconditions now above.
  coral_local_accept_vsll_3: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd3 && inst[86:81] == 6'd37 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd1 && inst[66:62] == 5'd24 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_ari);
  // Existing acceptance requirement: rvv_rules_accept_vmul_2; four shared preconditions now above.
  coral_local_accept_vmul_2: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd2 && inst[86:81] == 6'd37 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_ari);
  // Existing acceptance requirement: rvv_rules_accept_vmul_6; four shared preconditions now above.
  coral_local_accept_vmul_6: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd6 && inst[86:81] == 6'd37 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_ari);
  // Existing acceptance requirement: rvv_rules_accept_vmulhsu_2; four shared preconditions now above.
  coral_local_accept_vmulhsu_2: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd2 && inst[86:81] == 6'd38 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_ari);
  // Existing acceptance requirement: rvv_rules_accept_vmulhsu_6; four shared preconditions now above.
  coral_local_accept_vmulhsu_6: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd6 && inst[86:81] == 6'd38 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_ari);
  // Existing acceptance requirement: rvv_rules_accept_vsmul_0; four shared preconditions now above.
  coral_local_accept_vsmul_0: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd0 && inst[86:81] == 6'd39 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_ari);
  // Existing acceptance requirement: rvv_rules_accept_vsmul_4; four shared preconditions now above.
  coral_local_accept_vsmul_4: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd4 && inst[86:81] == 6'd39 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_ari);
  // Existing acceptance requirement: rvv_rules_accept_vmulh_2; four shared preconditions now above.
  coral_local_accept_vmulh_2: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd2 && inst[86:81] == 6'd39 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_ari);
  // Existing acceptance requirement: rvv_rules_accept_vmulh_6; four shared preconditions now above.
  coral_local_accept_vmulh_6: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd6 && inst[86:81] == 6'd39 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_ari);
  // Existing acceptance requirement: rvv_rules_accept_vsrl_0; four shared preconditions now above.
  coral_local_accept_vsrl_0: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd0 && inst[86:81] == 6'd40 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_ari);
  // Existing acceptance requirement: rvv_rules_accept_vsrl_4; four shared preconditions now above.
  coral_local_accept_vsrl_4: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd4 && inst[86:81] == 6'd40 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_ari);
  // Existing acceptance requirement: rvv_rules_accept_vsrl_3; four shared preconditions now above.
  coral_local_accept_vsrl_3: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd3 && inst[86:81] == 6'd40 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd1 && inst[66:62] == 5'd24 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_ari);
  // Existing acceptance requirement: rvv_rules_accept_vsra_0; four shared preconditions now above.
  coral_local_accept_vsra_0: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd0 && inst[86:81] == 6'd41 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_ari);
  // Existing acceptance requirement: rvv_rules_accept_vsra_4; four shared preconditions now above.
  coral_local_accept_vsra_4: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd4 && inst[86:81] == 6'd41 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_ari);
  // Existing acceptance requirement: rvv_rules_accept_vsra_3; four shared preconditions now above.
  coral_local_accept_vsra_3: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd3 && inst[86:81] == 6'd41 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd1 && inst[66:62] == 5'd24 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_ari);
  // Existing acceptance requirement: rvv_rules_accept_vmadd_2; four shared preconditions now above.
  coral_local_accept_vmadd_2: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd2 && inst[86:81] == 6'd41 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_ari);
  // Existing acceptance requirement: rvv_rules_accept_vmadd_6; four shared preconditions now above.
  coral_local_accept_vmadd_6: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd6 && inst[86:81] == 6'd41 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_ari);
  // Existing acceptance requirement: rvv_rules_accept_vssrl_0; four shared preconditions now above.
  coral_local_accept_vssrl_0: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd0 && inst[86:81] == 6'd42 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_ari);
  // Existing acceptance requirement: rvv_rules_accept_vssrl_4; four shared preconditions now above.
  coral_local_accept_vssrl_4: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd4 && inst[86:81] == 6'd42 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_ari);
  // Existing acceptance requirement: rvv_rules_accept_vssrl_3; four shared preconditions now above.
  coral_local_accept_vssrl_3: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd3 && inst[86:81] == 6'd42 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd1 && inst[66:62] == 5'd24 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_ari);
  // Existing acceptance requirement: rvv_rules_accept_vssra_0; four shared preconditions now above.
  coral_local_accept_vssra_0: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd0 && inst[86:81] == 6'd43 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_ari);
  // Existing acceptance requirement: rvv_rules_accept_vssra_4; four shared preconditions now above.
  coral_local_accept_vssra_4: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd4 && inst[86:81] == 6'd43 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_ari);
  // Existing acceptance requirement: rvv_rules_accept_vssra_3; four shared preconditions now above.
  coral_local_accept_vssra_3: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd3 && inst[86:81] == 6'd43 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd1 && inst[66:62] == 5'd24 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_ari);
  // Existing acceptance requirement: rvv_rules_accept_vnmsub_2; four shared preconditions now above.
  coral_local_accept_vnmsub_2: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd2 && inst[86:81] == 6'd43 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_ari);
  // Existing acceptance requirement: rvv_rules_accept_vnmsub_6; four shared preconditions now above.
  coral_local_accept_vnmsub_6: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd6 && inst[86:81] == 6'd43 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_ari);
  // Existing acceptance requirement: rvv_rules_accept_vnsrl_0; four shared preconditions now above.
  coral_local_accept_vnsrl_0: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd0 && inst[86:81] == 6'd44 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_ari);
  // Existing acceptance requirement: rvv_rules_accept_vnsrl_4; four shared preconditions now above.
  coral_local_accept_vnsrl_4: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd4 && inst[86:81] == 6'd44 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_ari);
  // Existing acceptance requirement: rvv_rules_accept_vnsrl_3; four shared preconditions now above.
  coral_local_accept_vnsrl_3: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd3 && inst[86:81] == 6'd44 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd1 && inst[66:62] == 5'd24 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_ari);
  // Existing acceptance requirement: rvv_rules_accept_vnsra_0; four shared preconditions now above.
  coral_local_accept_vnsra_0: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd0 && inst[86:81] == 6'd45 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_ari);
  // Existing acceptance requirement: rvv_rules_accept_vnsra_4; four shared preconditions now above.
  coral_local_accept_vnsra_4: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd4 && inst[86:81] == 6'd45 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_ari);
  // Existing acceptance requirement: rvv_rules_accept_vnsra_3; four shared preconditions now above.
  coral_local_accept_vnsra_3: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd3 && inst[86:81] == 6'd45 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd1 && inst[66:62] == 5'd24 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_ari);
  // Existing acceptance requirement: rvv_rules_accept_vmacc_2; four shared preconditions now above.
  coral_local_accept_vmacc_2: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd2 && inst[86:81] == 6'd45 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_ari);
  // Existing acceptance requirement: rvv_rules_accept_vmacc_6; four shared preconditions now above.
  coral_local_accept_vmacc_6: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd6 && inst[86:81] == 6'd45 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_ari);
  // Existing acceptance requirement: rvv_rules_accept_vnclipu_0; four shared preconditions now above.
  coral_local_accept_vnclipu_0: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd0 && inst[86:81] == 6'd46 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_ari);
  // Existing acceptance requirement: rvv_rules_accept_vnclipu_4; four shared preconditions now above.
  coral_local_accept_vnclipu_4: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd4 && inst[86:81] == 6'd46 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_ari);
  // Existing acceptance requirement: rvv_rules_accept_vnclipu_3; four shared preconditions now above.
  coral_local_accept_vnclipu_3: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd3 && inst[86:81] == 6'd46 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd1 && inst[66:62] == 5'd24 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_ari);
  // Existing acceptance requirement: rvv_rules_accept_vnclip_0; four shared preconditions now above.
  coral_local_accept_vnclip_0: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd0 && inst[86:81] == 6'd47 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_ari);
  // Existing acceptance requirement: rvv_rules_accept_vnclip_4; four shared preconditions now above.
  coral_local_accept_vnclip_4: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd4 && inst[86:81] == 6'd47 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_ari);
  // Existing acceptance requirement: rvv_rules_accept_vnclip_3; four shared preconditions now above.
  coral_local_accept_vnclip_3: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd3 && inst[86:81] == 6'd47 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd1 && inst[66:62] == 5'd24 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_ari);
  // Existing acceptance requirement: rvv_rules_accept_vnmsac_2; four shared preconditions now above.
  coral_local_accept_vnmsac_2: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd2 && inst[86:81] == 6'd47 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_ari);
  // Existing acceptance requirement: rvv_rules_accept_vnmsac_6; four shared preconditions now above.
  coral_local_accept_vnmsac_6: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd6 && inst[86:81] == 6'd47 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_ari);
  // Existing acceptance requirement: rvv_rules_accept_vwredsumu_0; four shared preconditions now above.
  coral_local_accept_vwredsumu_0: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd0 && inst[86:81] == 6'd48 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_ari);
  // Existing acceptance requirement: rvv_rules_accept_vwaddu_2; four shared preconditions now above.
  coral_local_accept_vwaddu_2: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd2 && inst[86:81] == 6'd48 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_ari);
  // Existing acceptance requirement: rvv_rules_accept_vwaddu_6; four shared preconditions now above.
  coral_local_accept_vwaddu_6: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd6 && inst[86:81] == 6'd48 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_ari);
  // Existing acceptance requirement: rvv_rules_accept_vwredsum_0; four shared preconditions now above.
  coral_local_accept_vwredsum_0: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd0 && inst[86:81] == 6'd49 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_ari);
  // Existing acceptance requirement: rvv_rules_accept_vwadd_2; four shared preconditions now above.
  coral_local_accept_vwadd_2: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd2 && inst[86:81] == 6'd49 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_ari);
  // Existing acceptance requirement: rvv_rules_accept_vwadd_6; four shared preconditions now above.
  coral_local_accept_vwadd_6: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd6 && inst[86:81] == 6'd49 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_ari);
  // Existing acceptance requirement: rvv_rules_accept_vwsubu_2; four shared preconditions now above.
  coral_local_accept_vwsubu_2: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd2 && inst[86:81] == 6'd50 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_ari);
  // Existing acceptance requirement: rvv_rules_accept_vwsubu_6; four shared preconditions now above.
  coral_local_accept_vwsubu_6: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd6 && inst[86:81] == 6'd50 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_ari);
  // Existing acceptance requirement: rvv_rules_accept_vwsub_2; four shared preconditions now above.
  coral_local_accept_vwsub_2: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd2 && inst[86:81] == 6'd51 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_ari);
  // Existing acceptance requirement: rvv_rules_accept_vwsub_6; four shared preconditions now above.
  coral_local_accept_vwsub_6: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd6 && inst[86:81] == 6'd51 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_ari);
  // Existing acceptance requirement: rvv_rules_accept_vwaddu_w_2; four shared preconditions now above.
  coral_local_accept_vwaddu_w_2: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd2 && inst[86:81] == 6'd52 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_ari);
  // Existing acceptance requirement: rvv_rules_accept_vwaddu_w_6; four shared preconditions now above.
  coral_local_accept_vwaddu_w_6: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd6 && inst[86:81] == 6'd52 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_ari);
  // Existing acceptance requirement: rvv_rules_accept_vwadd_w_2; four shared preconditions now above.
  coral_local_accept_vwadd_w_2: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd2 && inst[86:81] == 6'd53 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_ari);
  // Existing acceptance requirement: rvv_rules_accept_vwadd_w_6; four shared preconditions now above.
  coral_local_accept_vwadd_w_6: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd6 && inst[86:81] == 6'd53 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_ari);
  // Existing acceptance requirement: rvv_rules_accept_vwsubu_w_2; four shared preconditions now above.
  coral_local_accept_vwsubu_w_2: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd2 && inst[86:81] == 6'd54 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_ari);
  // Existing acceptance requirement: rvv_rules_accept_vwsubu_w_6; four shared preconditions now above.
  coral_local_accept_vwsubu_w_6: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd6 && inst[86:81] == 6'd54 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_ari);
  // Existing acceptance requirement: rvv_rules_accept_vwsub_w_2; four shared preconditions now above.
  coral_local_accept_vwsub_w_2: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd2 && inst[86:81] == 6'd55 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_ari);
  // Existing acceptance requirement: rvv_rules_accept_vwsub_w_6; four shared preconditions now above.
  coral_local_accept_vwsub_w_6: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd6 && inst[86:81] == 6'd55 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_ari);
  // Existing acceptance requirement: rvv_rules_accept_vwmulu_2; four shared preconditions now above.
  coral_local_accept_vwmulu_2: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd2 && inst[86:81] == 6'd56 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_ari);
  // Existing acceptance requirement: rvv_rules_accept_vwmulu_6; four shared preconditions now above.
  coral_local_accept_vwmulu_6: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd6 && inst[86:81] == 6'd56 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_ari);
  // Existing acceptance requirement: rvv_rules_accept_vwmulsu_2; four shared preconditions now above.
  coral_local_accept_vwmulsu_2: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd2 && inst[86:81] == 6'd58 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_ari);
  // Existing acceptance requirement: rvv_rules_accept_vwmulsu_6; four shared preconditions now above.
  coral_local_accept_vwmulsu_6: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd6 && inst[86:81] == 6'd58 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_ari);
  // Existing acceptance requirement: rvv_rules_accept_vwmul_2; four shared preconditions now above.
  coral_local_accept_vwmul_2: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd2 && inst[86:81] == 6'd59 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_ari);
  // Existing acceptance requirement: rvv_rules_accept_vwmul_6; four shared preconditions now above.
  coral_local_accept_vwmul_6: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd6 && inst[86:81] == 6'd59 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_ari);
  // Existing acceptance requirement: rvv_rules_accept_vwmaccu_2; four shared preconditions now above.
  coral_local_accept_vwmaccu_2: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd2 && inst[86:81] == 6'd60 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_ari);
  // Existing acceptance requirement: rvv_rules_accept_vwmaccu_6; four shared preconditions now above.
  coral_local_accept_vwmaccu_6: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd6 && inst[86:81] == 6'd60 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_ari);
  // Existing acceptance requirement: rvv_rules_accept_vwmacc_2; four shared preconditions now above.
  coral_local_accept_vwmacc_2: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd2 && inst[86:81] == 6'd61 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_ari);
  // Existing acceptance requirement: rvv_rules_accept_vwmacc_6; four shared preconditions now above.
  coral_local_accept_vwmacc_6: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd6 && inst[86:81] == 6'd61 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_ari);
  // Existing acceptance requirement: rvv_rules_accept_vwmaccus_6; four shared preconditions now above.
  coral_local_accept_vwmaccus_6: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd6 && inst[86:81] == 6'd62 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_ari);
  // Existing acceptance requirement: rvv_rules_accept_vwmaccsu_2; four shared preconditions now above.
  coral_local_accept_vwmaccsu_2: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd2 && inst[86:81] == 6'd63 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_ari);
  // Existing acceptance requirement: rvv_rules_accept_vwmaccsu_6; four shared preconditions now above.
  coral_local_accept_vwmaccsu_6: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd6 && inst[86:81] == 6'd63 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_ari);
  // Existing acceptance requirement: rvv_rules_accept_load_unit_e8_nf1; four shared preconditions now above.
  coral_local_accept_load_unit_e8_nf1: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd0 && inst[86:84] == 3'd0 && !inst[83] && inst[82:81] == 2'd0 && inst[80] && inst[79:75] == 5'd0 && inst[69:67] == 3'd0 && inst[66:62] == 5'd16 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_load_unit_e8_nf2; four shared preconditions now above.
  coral_local_accept_load_unit_e8_nf2: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd0 && inst[86:84] == 3'd1 && !inst[83] && inst[82:81] == 2'd0 && inst[80] && inst[79:75] == 5'd0 && inst[69:67] == 3'd0 && inst[66:62] == 5'd16 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_load_unit_e8_nf3; four shared preconditions now above.
  coral_local_accept_load_unit_e8_nf3: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd0 && inst[86:84] == 3'd2 && !inst[83] && inst[82:81] == 2'd0 && inst[80] && inst[79:75] == 5'd0 && inst[69:67] == 3'd0 && inst[66:62] == 5'd16 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_load_unit_e8_nf4; four shared preconditions now above.
  coral_local_accept_load_unit_e8_nf4: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd0 && inst[86:84] == 3'd3 && !inst[83] && inst[82:81] == 2'd0 && inst[80] && inst[79:75] == 5'd0 && inst[69:67] == 3'd0 && inst[66:62] == 5'd16 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_load_unit_e8_nf5; four shared preconditions now above.
  coral_local_accept_load_unit_e8_nf5: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd0 && inst[86:84] == 3'd4 && !inst[83] && inst[82:81] == 2'd0 && inst[80] && inst[79:75] == 5'd0 && inst[69:67] == 3'd0 && inst[66:62] == 5'd16 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_load_unit_e8_nf6; four shared preconditions now above.
  coral_local_accept_load_unit_e8_nf6: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd0 && inst[86:84] == 3'd5 && !inst[83] && inst[82:81] == 2'd0 && inst[80] && inst[79:75] == 5'd0 && inst[69:67] == 3'd0 && inst[66:62] == 5'd16 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_load_unit_e8_nf7; four shared preconditions now above.
  coral_local_accept_load_unit_e8_nf7: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd0 && inst[86:84] == 3'd6 && !inst[83] && inst[82:81] == 2'd0 && inst[80] && inst[79:75] == 5'd0 && inst[69:67] == 3'd0 && inst[66:62] == 5'd16 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_load_unit_e8_nf8; four shared preconditions now above.
  coral_local_accept_load_unit_e8_nf8: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd0 && inst[86:84] == 3'd7 && !inst[83] && inst[82:81] == 2'd0 && inst[80] && inst[79:75] == 5'd0 && inst[69:67] == 3'd0 && inst[66:62] == 5'd16 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_load_unit_e16_nf1; four shared preconditions now above.
  coral_local_accept_load_unit_e16_nf1: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd0 && inst[86:84] == 3'd0 && !inst[83] && inst[82:81] == 2'd0 && inst[80] && inst[79:75] == 5'd0 && inst[69:67] == 3'd5 && inst[66:62] == 5'd16 && inst[8:6] == 3'd1 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_load_unit_e16_nf2; four shared preconditions now above.
  coral_local_accept_load_unit_e16_nf2: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd0 && inst[86:84] == 3'd1 && !inst[83] && inst[82:81] == 2'd0 && inst[80] && inst[79:75] == 5'd0 && inst[69:67] == 3'd5 && inst[66:62] == 5'd16 && inst[8:6] == 3'd1 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_load_unit_e16_nf3; four shared preconditions now above.
  coral_local_accept_load_unit_e16_nf3: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd0 && inst[86:84] == 3'd2 && !inst[83] && inst[82:81] == 2'd0 && inst[80] && inst[79:75] == 5'd0 && inst[69:67] == 3'd5 && inst[66:62] == 5'd16 && inst[8:6] == 3'd1 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_load_unit_e16_nf4; four shared preconditions now above.
  coral_local_accept_load_unit_e16_nf4: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd0 && inst[86:84] == 3'd3 && !inst[83] && inst[82:81] == 2'd0 && inst[80] && inst[79:75] == 5'd0 && inst[69:67] == 3'd5 && inst[66:62] == 5'd16 && inst[8:6] == 3'd1 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_load_unit_e16_nf5; four shared preconditions now above.
  coral_local_accept_load_unit_e16_nf5: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd0 && inst[86:84] == 3'd4 && !inst[83] && inst[82:81] == 2'd0 && inst[80] && inst[79:75] == 5'd0 && inst[69:67] == 3'd5 && inst[66:62] == 5'd16 && inst[8:6] == 3'd1 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_load_unit_e16_nf6; four shared preconditions now above.
  coral_local_accept_load_unit_e16_nf6: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd0 && inst[86:84] == 3'd5 && !inst[83] && inst[82:81] == 2'd0 && inst[80] && inst[79:75] == 5'd0 && inst[69:67] == 3'd5 && inst[66:62] == 5'd16 && inst[8:6] == 3'd1 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_load_unit_e16_nf7; four shared preconditions now above.
  coral_local_accept_load_unit_e16_nf7: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd0 && inst[86:84] == 3'd6 && !inst[83] && inst[82:81] == 2'd0 && inst[80] && inst[79:75] == 5'd0 && inst[69:67] == 3'd5 && inst[66:62] == 5'd16 && inst[8:6] == 3'd1 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_load_unit_e16_nf8; four shared preconditions now above.
  coral_local_accept_load_unit_e16_nf8: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd0 && inst[86:84] == 3'd7 && !inst[83] && inst[82:81] == 2'd0 && inst[80] && inst[79:75] == 5'd0 && inst[69:67] == 3'd5 && inst[66:62] == 5'd16 && inst[8:6] == 3'd1 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_load_unit_e32_nf1; four shared preconditions now above.
  coral_local_accept_load_unit_e32_nf1: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd0 && inst[86:84] == 3'd0 && !inst[83] && inst[82:81] == 2'd0 && inst[80] && inst[79:75] == 5'd0 && inst[69:67] == 3'd6 && inst[66:62] == 5'd16 && inst[8:6] == 3'd2 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_load_unit_e32_nf2; four shared preconditions now above.
  coral_local_accept_load_unit_e32_nf2: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd0 && inst[86:84] == 3'd1 && !inst[83] && inst[82:81] == 2'd0 && inst[80] && inst[79:75] == 5'd0 && inst[69:67] == 3'd6 && inst[66:62] == 5'd16 && inst[8:6] == 3'd2 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_load_unit_e32_nf3; four shared preconditions now above.
  coral_local_accept_load_unit_e32_nf3: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd0 && inst[86:84] == 3'd2 && !inst[83] && inst[82:81] == 2'd0 && inst[80] && inst[79:75] == 5'd0 && inst[69:67] == 3'd6 && inst[66:62] == 5'd16 && inst[8:6] == 3'd2 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_load_unit_e32_nf4; four shared preconditions now above.
  coral_local_accept_load_unit_e32_nf4: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd0 && inst[86:84] == 3'd3 && !inst[83] && inst[82:81] == 2'd0 && inst[80] && inst[79:75] == 5'd0 && inst[69:67] == 3'd6 && inst[66:62] == 5'd16 && inst[8:6] == 3'd2 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_load_unit_e32_nf5; four shared preconditions now above.
  coral_local_accept_load_unit_e32_nf5: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd0 && inst[86:84] == 3'd4 && !inst[83] && inst[82:81] == 2'd0 && inst[80] && inst[79:75] == 5'd0 && inst[69:67] == 3'd6 && inst[66:62] == 5'd16 && inst[8:6] == 3'd2 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_load_unit_e32_nf6; four shared preconditions now above.
  coral_local_accept_load_unit_e32_nf6: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd0 && inst[86:84] == 3'd5 && !inst[83] && inst[82:81] == 2'd0 && inst[80] && inst[79:75] == 5'd0 && inst[69:67] == 3'd6 && inst[66:62] == 5'd16 && inst[8:6] == 3'd2 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_load_unit_e32_nf7; four shared preconditions now above.
  coral_local_accept_load_unit_e32_nf7: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd0 && inst[86:84] == 3'd6 && !inst[83] && inst[82:81] == 2'd0 && inst[80] && inst[79:75] == 5'd0 && inst[69:67] == 3'd6 && inst[66:62] == 5'd16 && inst[8:6] == 3'd2 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_load_unit_e32_nf8; four shared preconditions now above.
  coral_local_accept_load_unit_e32_nf8: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd0 && inst[86:84] == 3'd7 && !inst[83] && inst[82:81] == 2'd0 && inst[80] && inst[79:75] == 5'd0 && inst[69:67] == 3'd6 && inst[66:62] == 5'd16 && inst[8:6] == 3'd2 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_load_strided_e8_nf1; four shared preconditions now above.
  coral_local_accept_load_strided_e8_nf1: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd0 && inst[86:84] == 3'd0 && !inst[83] && inst[82:81] == 2'd2 && inst[80] && inst[79:75] == 5'd8 && inst[69:67] == 3'd0 && inst[66:62] == 5'd16 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_load_strided_e8_nf2; four shared preconditions now above.
  coral_local_accept_load_strided_e8_nf2: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd0 && inst[86:84] == 3'd1 && !inst[83] && inst[82:81] == 2'd2 && inst[80] && inst[79:75] == 5'd8 && inst[69:67] == 3'd0 && inst[66:62] == 5'd16 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_load_strided_e8_nf3; four shared preconditions now above.
  coral_local_accept_load_strided_e8_nf3: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd0 && inst[86:84] == 3'd2 && !inst[83] && inst[82:81] == 2'd2 && inst[80] && inst[79:75] == 5'd8 && inst[69:67] == 3'd0 && inst[66:62] == 5'd16 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_load_strided_e8_nf4; four shared preconditions now above.
  coral_local_accept_load_strided_e8_nf4: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd0 && inst[86:84] == 3'd3 && !inst[83] && inst[82:81] == 2'd2 && inst[80] && inst[79:75] == 5'd8 && inst[69:67] == 3'd0 && inst[66:62] == 5'd16 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_load_strided_e8_nf5; four shared preconditions now above.
  coral_local_accept_load_strided_e8_nf5: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd0 && inst[86:84] == 3'd4 && !inst[83] && inst[82:81] == 2'd2 && inst[80] && inst[79:75] == 5'd8 && inst[69:67] == 3'd0 && inst[66:62] == 5'd16 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_load_strided_e8_nf6; four shared preconditions now above.
  coral_local_accept_load_strided_e8_nf6: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd0 && inst[86:84] == 3'd5 && !inst[83] && inst[82:81] == 2'd2 && inst[80] && inst[79:75] == 5'd8 && inst[69:67] == 3'd0 && inst[66:62] == 5'd16 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_load_strided_e8_nf7; four shared preconditions now above.
  coral_local_accept_load_strided_e8_nf7: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd0 && inst[86:84] == 3'd6 && !inst[83] && inst[82:81] == 2'd2 && inst[80] && inst[79:75] == 5'd8 && inst[69:67] == 3'd0 && inst[66:62] == 5'd16 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_load_strided_e8_nf8; four shared preconditions now above.
  coral_local_accept_load_strided_e8_nf8: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd0 && inst[86:84] == 3'd7 && !inst[83] && inst[82:81] == 2'd2 && inst[80] && inst[79:75] == 5'd8 && inst[69:67] == 3'd0 && inst[66:62] == 5'd16 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_load_strided_e16_nf1; four shared preconditions now above.
  coral_local_accept_load_strided_e16_nf1: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd0 && inst[86:84] == 3'd0 && !inst[83] && inst[82:81] == 2'd2 && inst[80] && inst[79:75] == 5'd8 && inst[69:67] == 3'd5 && inst[66:62] == 5'd16 && inst[8:6] == 3'd1 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_load_strided_e16_nf2; four shared preconditions now above.
  coral_local_accept_load_strided_e16_nf2: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd0 && inst[86:84] == 3'd1 && !inst[83] && inst[82:81] == 2'd2 && inst[80] && inst[79:75] == 5'd8 && inst[69:67] == 3'd5 && inst[66:62] == 5'd16 && inst[8:6] == 3'd1 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_load_strided_e16_nf3; four shared preconditions now above.
  coral_local_accept_load_strided_e16_nf3: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd0 && inst[86:84] == 3'd2 && !inst[83] && inst[82:81] == 2'd2 && inst[80] && inst[79:75] == 5'd8 && inst[69:67] == 3'd5 && inst[66:62] == 5'd16 && inst[8:6] == 3'd1 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_load_strided_e16_nf4; four shared preconditions now above.
  coral_local_accept_load_strided_e16_nf4: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd0 && inst[86:84] == 3'd3 && !inst[83] && inst[82:81] == 2'd2 && inst[80] && inst[79:75] == 5'd8 && inst[69:67] == 3'd5 && inst[66:62] == 5'd16 && inst[8:6] == 3'd1 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_load_strided_e16_nf5; four shared preconditions now above.
  coral_local_accept_load_strided_e16_nf5: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd0 && inst[86:84] == 3'd4 && !inst[83] && inst[82:81] == 2'd2 && inst[80] && inst[79:75] == 5'd8 && inst[69:67] == 3'd5 && inst[66:62] == 5'd16 && inst[8:6] == 3'd1 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_load_strided_e16_nf6; four shared preconditions now above.
  coral_local_accept_load_strided_e16_nf6: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd0 && inst[86:84] == 3'd5 && !inst[83] && inst[82:81] == 2'd2 && inst[80] && inst[79:75] == 5'd8 && inst[69:67] == 3'd5 && inst[66:62] == 5'd16 && inst[8:6] == 3'd1 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_load_strided_e16_nf7; four shared preconditions now above.
  coral_local_accept_load_strided_e16_nf7: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd0 && inst[86:84] == 3'd6 && !inst[83] && inst[82:81] == 2'd2 && inst[80] && inst[79:75] == 5'd8 && inst[69:67] == 3'd5 && inst[66:62] == 5'd16 && inst[8:6] == 3'd1 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_load_strided_e16_nf8; four shared preconditions now above.
  coral_local_accept_load_strided_e16_nf8: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd0 && inst[86:84] == 3'd7 && !inst[83] && inst[82:81] == 2'd2 && inst[80] && inst[79:75] == 5'd8 && inst[69:67] == 3'd5 && inst[66:62] == 5'd16 && inst[8:6] == 3'd1 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_load_strided_e32_nf1; four shared preconditions now above.
  coral_local_accept_load_strided_e32_nf1: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd0 && inst[86:84] == 3'd0 && !inst[83] && inst[82:81] == 2'd2 && inst[80] && inst[79:75] == 5'd8 && inst[69:67] == 3'd6 && inst[66:62] == 5'd16 && inst[8:6] == 3'd2 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_load_strided_e32_nf2; four shared preconditions now above.
  coral_local_accept_load_strided_e32_nf2: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd0 && inst[86:84] == 3'd1 && !inst[83] && inst[82:81] == 2'd2 && inst[80] && inst[79:75] == 5'd8 && inst[69:67] == 3'd6 && inst[66:62] == 5'd16 && inst[8:6] == 3'd2 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_load_strided_e32_nf3; four shared preconditions now above.
  coral_local_accept_load_strided_e32_nf3: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd0 && inst[86:84] == 3'd2 && !inst[83] && inst[82:81] == 2'd2 && inst[80] && inst[79:75] == 5'd8 && inst[69:67] == 3'd6 && inst[66:62] == 5'd16 && inst[8:6] == 3'd2 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_load_strided_e32_nf4; four shared preconditions now above.
  coral_local_accept_load_strided_e32_nf4: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd0 && inst[86:84] == 3'd3 && !inst[83] && inst[82:81] == 2'd2 && inst[80] && inst[79:75] == 5'd8 && inst[69:67] == 3'd6 && inst[66:62] == 5'd16 && inst[8:6] == 3'd2 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_load_strided_e32_nf5; four shared preconditions now above.
  coral_local_accept_load_strided_e32_nf5: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd0 && inst[86:84] == 3'd4 && !inst[83] && inst[82:81] == 2'd2 && inst[80] && inst[79:75] == 5'd8 && inst[69:67] == 3'd6 && inst[66:62] == 5'd16 && inst[8:6] == 3'd2 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_load_strided_e32_nf6; four shared preconditions now above.
  coral_local_accept_load_strided_e32_nf6: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd0 && inst[86:84] == 3'd5 && !inst[83] && inst[82:81] == 2'd2 && inst[80] && inst[79:75] == 5'd8 && inst[69:67] == 3'd6 && inst[66:62] == 5'd16 && inst[8:6] == 3'd2 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_load_strided_e32_nf7; four shared preconditions now above.
  coral_local_accept_load_strided_e32_nf7: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd0 && inst[86:84] == 3'd6 && !inst[83] && inst[82:81] == 2'd2 && inst[80] && inst[79:75] == 5'd8 && inst[69:67] == 3'd6 && inst[66:62] == 5'd16 && inst[8:6] == 3'd2 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_load_strided_e32_nf8; four shared preconditions now above.
  coral_local_accept_load_strided_e32_nf8: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd0 && inst[86:84] == 3'd7 && !inst[83] && inst[82:81] == 2'd2 && inst[80] && inst[79:75] == 5'd8 && inst[69:67] == 3'd6 && inst[66:62] == 5'd16 && inst[8:6] == 3'd2 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_load_unordered_index_e8_nf1; four shared preconditions now above.
  coral_local_accept_load_unordered_index_e8_nf1: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd0 && inst[86:84] == 3'd0 && !inst[83] && inst[82:81] == 2'd1 && inst[80] && inst[79:75] == 5'd8 && inst[69:67] == 3'd0 && inst[66:62] == 5'd16 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_load_unordered_index_e8_nf2; four shared preconditions now above.
  coral_local_accept_load_unordered_index_e8_nf2: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd0 && inst[86:84] == 3'd1 && !inst[83] && inst[82:81] == 2'd1 && inst[80] && inst[79:75] == 5'd8 && inst[69:67] == 3'd0 && inst[66:62] == 5'd16 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_load_unordered_index_e8_nf3; four shared preconditions now above.
  coral_local_accept_load_unordered_index_e8_nf3: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd0 && inst[86:84] == 3'd2 && !inst[83] && inst[82:81] == 2'd1 && inst[80] && inst[79:75] == 5'd8 && inst[69:67] == 3'd0 && inst[66:62] == 5'd16 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_load_unordered_index_e8_nf4; four shared preconditions now above.
  coral_local_accept_load_unordered_index_e8_nf4: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd0 && inst[86:84] == 3'd3 && !inst[83] && inst[82:81] == 2'd1 && inst[80] && inst[79:75] == 5'd8 && inst[69:67] == 3'd0 && inst[66:62] == 5'd16 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_load_unordered_index_e8_nf5; four shared preconditions now above.
  coral_local_accept_load_unordered_index_e8_nf5: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd0 && inst[86:84] == 3'd4 && !inst[83] && inst[82:81] == 2'd1 && inst[80] && inst[79:75] == 5'd8 && inst[69:67] == 3'd0 && inst[66:62] == 5'd16 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_load_unordered_index_e8_nf6; four shared preconditions now above.
  coral_local_accept_load_unordered_index_e8_nf6: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd0 && inst[86:84] == 3'd5 && !inst[83] && inst[82:81] == 2'd1 && inst[80] && inst[79:75] == 5'd8 && inst[69:67] == 3'd0 && inst[66:62] == 5'd16 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_load_unordered_index_e8_nf7; four shared preconditions now above.
  coral_local_accept_load_unordered_index_e8_nf7: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd0 && inst[86:84] == 3'd6 && !inst[83] && inst[82:81] == 2'd1 && inst[80] && inst[79:75] == 5'd8 && inst[69:67] == 3'd0 && inst[66:62] == 5'd16 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_load_unordered_index_e8_nf8; four shared preconditions now above.
  coral_local_accept_load_unordered_index_e8_nf8: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd0 && inst[86:84] == 3'd7 && !inst[83] && inst[82:81] == 2'd1 && inst[80] && inst[79:75] == 5'd8 && inst[69:67] == 3'd0 && inst[66:62] == 5'd16 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_load_unordered_index_e16_nf1; four shared preconditions now above.
  coral_local_accept_load_unordered_index_e16_nf1: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd0 && inst[86:84] == 3'd0 && !inst[83] && inst[82:81] == 2'd1 && inst[80] && inst[79:75] == 5'd8 && inst[69:67] == 3'd5 && inst[66:62] == 5'd16 && inst[8:6] == 3'd1 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_load_unordered_index_e16_nf2; four shared preconditions now above.
  coral_local_accept_load_unordered_index_e16_nf2: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd0 && inst[86:84] == 3'd1 && !inst[83] && inst[82:81] == 2'd1 && inst[80] && inst[79:75] == 5'd8 && inst[69:67] == 3'd5 && inst[66:62] == 5'd16 && inst[8:6] == 3'd1 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_load_unordered_index_e16_nf3; four shared preconditions now above.
  coral_local_accept_load_unordered_index_e16_nf3: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd0 && inst[86:84] == 3'd2 && !inst[83] && inst[82:81] == 2'd1 && inst[80] && inst[79:75] == 5'd8 && inst[69:67] == 3'd5 && inst[66:62] == 5'd16 && inst[8:6] == 3'd1 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_load_unordered_index_e16_nf4; four shared preconditions now above.
  coral_local_accept_load_unordered_index_e16_nf4: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd0 && inst[86:84] == 3'd3 && !inst[83] && inst[82:81] == 2'd1 && inst[80] && inst[79:75] == 5'd8 && inst[69:67] == 3'd5 && inst[66:62] == 5'd16 && inst[8:6] == 3'd1 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_load_unordered_index_e16_nf5; four shared preconditions now above.
  coral_local_accept_load_unordered_index_e16_nf5: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd0 && inst[86:84] == 3'd4 && !inst[83] && inst[82:81] == 2'd1 && inst[80] && inst[79:75] == 5'd8 && inst[69:67] == 3'd5 && inst[66:62] == 5'd16 && inst[8:6] == 3'd1 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_load_unordered_index_e16_nf6; four shared preconditions now above.
  coral_local_accept_load_unordered_index_e16_nf6: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd0 && inst[86:84] == 3'd5 && !inst[83] && inst[82:81] == 2'd1 && inst[80] && inst[79:75] == 5'd8 && inst[69:67] == 3'd5 && inst[66:62] == 5'd16 && inst[8:6] == 3'd1 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_load_unordered_index_e16_nf7; four shared preconditions now above.
  coral_local_accept_load_unordered_index_e16_nf7: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd0 && inst[86:84] == 3'd6 && !inst[83] && inst[82:81] == 2'd1 && inst[80] && inst[79:75] == 5'd8 && inst[69:67] == 3'd5 && inst[66:62] == 5'd16 && inst[8:6] == 3'd1 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_load_unordered_index_e16_nf8; four shared preconditions now above.
  coral_local_accept_load_unordered_index_e16_nf8: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd0 && inst[86:84] == 3'd7 && !inst[83] && inst[82:81] == 2'd1 && inst[80] && inst[79:75] == 5'd8 && inst[69:67] == 3'd5 && inst[66:62] == 5'd16 && inst[8:6] == 3'd1 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_load_unordered_index_e32_nf1; four shared preconditions now above.
  coral_local_accept_load_unordered_index_e32_nf1: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd0 && inst[86:84] == 3'd0 && !inst[83] && inst[82:81] == 2'd1 && inst[80] && inst[79:75] == 5'd8 && inst[69:67] == 3'd6 && inst[66:62] == 5'd16 && inst[8:6] == 3'd2 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_load_unordered_index_e32_nf2; four shared preconditions now above.
  coral_local_accept_load_unordered_index_e32_nf2: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd0 && inst[86:84] == 3'd1 && !inst[83] && inst[82:81] == 2'd1 && inst[80] && inst[79:75] == 5'd8 && inst[69:67] == 3'd6 && inst[66:62] == 5'd16 && inst[8:6] == 3'd2 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_load_unordered_index_e32_nf3; four shared preconditions now above.
  coral_local_accept_load_unordered_index_e32_nf3: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd0 && inst[86:84] == 3'd2 && !inst[83] && inst[82:81] == 2'd1 && inst[80] && inst[79:75] == 5'd8 && inst[69:67] == 3'd6 && inst[66:62] == 5'd16 && inst[8:6] == 3'd2 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_load_unordered_index_e32_nf4; four shared preconditions now above.
  coral_local_accept_load_unordered_index_e32_nf4: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd0 && inst[86:84] == 3'd3 && !inst[83] && inst[82:81] == 2'd1 && inst[80] && inst[79:75] == 5'd8 && inst[69:67] == 3'd6 && inst[66:62] == 5'd16 && inst[8:6] == 3'd2 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_load_unordered_index_e32_nf5; four shared preconditions now above.
  coral_local_accept_load_unordered_index_e32_nf5: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd0 && inst[86:84] == 3'd4 && !inst[83] && inst[82:81] == 2'd1 && inst[80] && inst[79:75] == 5'd8 && inst[69:67] == 3'd6 && inst[66:62] == 5'd16 && inst[8:6] == 3'd2 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_load_unordered_index_e32_nf6; four shared preconditions now above.
  coral_local_accept_load_unordered_index_e32_nf6: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd0 && inst[86:84] == 3'd5 && !inst[83] && inst[82:81] == 2'd1 && inst[80] && inst[79:75] == 5'd8 && inst[69:67] == 3'd6 && inst[66:62] == 5'd16 && inst[8:6] == 3'd2 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_load_unordered_index_e32_nf7; four shared preconditions now above.
  coral_local_accept_load_unordered_index_e32_nf7: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd0 && inst[86:84] == 3'd6 && !inst[83] && inst[82:81] == 2'd1 && inst[80] && inst[79:75] == 5'd8 && inst[69:67] == 3'd6 && inst[66:62] == 5'd16 && inst[8:6] == 3'd2 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_load_unordered_index_e32_nf8; four shared preconditions now above.
  coral_local_accept_load_unordered_index_e32_nf8: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd0 && inst[86:84] == 3'd7 && !inst[83] && inst[82:81] == 2'd1 && inst[80] && inst[79:75] == 5'd8 && inst[69:67] == 3'd6 && inst[66:62] == 5'd16 && inst[8:6] == 3'd2 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_load_ordered_index_e8_nf1; four shared preconditions now above.
  coral_local_accept_load_ordered_index_e8_nf1: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd0 && inst[86:84] == 3'd0 && !inst[83] && inst[82:81] == 2'd3 && inst[80] && inst[79:75] == 5'd8 && inst[69:67] == 3'd0 && inst[66:62] == 5'd16 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_load_ordered_index_e8_nf2; four shared preconditions now above.
  coral_local_accept_load_ordered_index_e8_nf2: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd0 && inst[86:84] == 3'd1 && !inst[83] && inst[82:81] == 2'd3 && inst[80] && inst[79:75] == 5'd8 && inst[69:67] == 3'd0 && inst[66:62] == 5'd16 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_load_ordered_index_e8_nf3; four shared preconditions now above.
  coral_local_accept_load_ordered_index_e8_nf3: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd0 && inst[86:84] == 3'd2 && !inst[83] && inst[82:81] == 2'd3 && inst[80] && inst[79:75] == 5'd8 && inst[69:67] == 3'd0 && inst[66:62] == 5'd16 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_load_ordered_index_e8_nf4; four shared preconditions now above.
  coral_local_accept_load_ordered_index_e8_nf4: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd0 && inst[86:84] == 3'd3 && !inst[83] && inst[82:81] == 2'd3 && inst[80] && inst[79:75] == 5'd8 && inst[69:67] == 3'd0 && inst[66:62] == 5'd16 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_load_ordered_index_e8_nf5; four shared preconditions now above.
  coral_local_accept_load_ordered_index_e8_nf5: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd0 && inst[86:84] == 3'd4 && !inst[83] && inst[82:81] == 2'd3 && inst[80] && inst[79:75] == 5'd8 && inst[69:67] == 3'd0 && inst[66:62] == 5'd16 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_load_ordered_index_e8_nf6; four shared preconditions now above.
  coral_local_accept_load_ordered_index_e8_nf6: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd0 && inst[86:84] == 3'd5 && !inst[83] && inst[82:81] == 2'd3 && inst[80] && inst[79:75] == 5'd8 && inst[69:67] == 3'd0 && inst[66:62] == 5'd16 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_load_ordered_index_e8_nf7; four shared preconditions now above.
  coral_local_accept_load_ordered_index_e8_nf7: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd0 && inst[86:84] == 3'd6 && !inst[83] && inst[82:81] == 2'd3 && inst[80] && inst[79:75] == 5'd8 && inst[69:67] == 3'd0 && inst[66:62] == 5'd16 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_load_ordered_index_e8_nf8; four shared preconditions now above.
  coral_local_accept_load_ordered_index_e8_nf8: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd0 && inst[86:84] == 3'd7 && !inst[83] && inst[82:81] == 2'd3 && inst[80] && inst[79:75] == 5'd8 && inst[69:67] == 3'd0 && inst[66:62] == 5'd16 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_load_ordered_index_e16_nf1; four shared preconditions now above.
  coral_local_accept_load_ordered_index_e16_nf1: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd0 && inst[86:84] == 3'd0 && !inst[83] && inst[82:81] == 2'd3 && inst[80] && inst[79:75] == 5'd8 && inst[69:67] == 3'd5 && inst[66:62] == 5'd16 && inst[8:6] == 3'd1 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_load_ordered_index_e16_nf2; four shared preconditions now above.
  coral_local_accept_load_ordered_index_e16_nf2: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd0 && inst[86:84] == 3'd1 && !inst[83] && inst[82:81] == 2'd3 && inst[80] && inst[79:75] == 5'd8 && inst[69:67] == 3'd5 && inst[66:62] == 5'd16 && inst[8:6] == 3'd1 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_load_ordered_index_e16_nf3; four shared preconditions now above.
  coral_local_accept_load_ordered_index_e16_nf3: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd0 && inst[86:84] == 3'd2 && !inst[83] && inst[82:81] == 2'd3 && inst[80] && inst[79:75] == 5'd8 && inst[69:67] == 3'd5 && inst[66:62] == 5'd16 && inst[8:6] == 3'd1 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_load_ordered_index_e16_nf4; four shared preconditions now above.
  coral_local_accept_load_ordered_index_e16_nf4: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd0 && inst[86:84] == 3'd3 && !inst[83] && inst[82:81] == 2'd3 && inst[80] && inst[79:75] == 5'd8 && inst[69:67] == 3'd5 && inst[66:62] == 5'd16 && inst[8:6] == 3'd1 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_load_ordered_index_e16_nf5; four shared preconditions now above.
  coral_local_accept_load_ordered_index_e16_nf5: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd0 && inst[86:84] == 3'd4 && !inst[83] && inst[82:81] == 2'd3 && inst[80] && inst[79:75] == 5'd8 && inst[69:67] == 3'd5 && inst[66:62] == 5'd16 && inst[8:6] == 3'd1 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_load_ordered_index_e16_nf6; four shared preconditions now above.
  coral_local_accept_load_ordered_index_e16_nf6: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd0 && inst[86:84] == 3'd5 && !inst[83] && inst[82:81] == 2'd3 && inst[80] && inst[79:75] == 5'd8 && inst[69:67] == 3'd5 && inst[66:62] == 5'd16 && inst[8:6] == 3'd1 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_load_ordered_index_e16_nf7; four shared preconditions now above.
  coral_local_accept_load_ordered_index_e16_nf7: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd0 && inst[86:84] == 3'd6 && !inst[83] && inst[82:81] == 2'd3 && inst[80] && inst[79:75] == 5'd8 && inst[69:67] == 3'd5 && inst[66:62] == 5'd16 && inst[8:6] == 3'd1 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_load_ordered_index_e16_nf8; four shared preconditions now above.
  coral_local_accept_load_ordered_index_e16_nf8: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd0 && inst[86:84] == 3'd7 && !inst[83] && inst[82:81] == 2'd3 && inst[80] && inst[79:75] == 5'd8 && inst[69:67] == 3'd5 && inst[66:62] == 5'd16 && inst[8:6] == 3'd1 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_load_ordered_index_e32_nf1; four shared preconditions now above.
  coral_local_accept_load_ordered_index_e32_nf1: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd0 && inst[86:84] == 3'd0 && !inst[83] && inst[82:81] == 2'd3 && inst[80] && inst[79:75] == 5'd8 && inst[69:67] == 3'd6 && inst[66:62] == 5'd16 && inst[8:6] == 3'd2 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_load_ordered_index_e32_nf2; four shared preconditions now above.
  coral_local_accept_load_ordered_index_e32_nf2: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd0 && inst[86:84] == 3'd1 && !inst[83] && inst[82:81] == 2'd3 && inst[80] && inst[79:75] == 5'd8 && inst[69:67] == 3'd6 && inst[66:62] == 5'd16 && inst[8:6] == 3'd2 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_load_ordered_index_e32_nf3; four shared preconditions now above.
  coral_local_accept_load_ordered_index_e32_nf3: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd0 && inst[86:84] == 3'd2 && !inst[83] && inst[82:81] == 2'd3 && inst[80] && inst[79:75] == 5'd8 && inst[69:67] == 3'd6 && inst[66:62] == 5'd16 && inst[8:6] == 3'd2 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_load_ordered_index_e32_nf4; four shared preconditions now above.
  coral_local_accept_load_ordered_index_e32_nf4: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd0 && inst[86:84] == 3'd3 && !inst[83] && inst[82:81] == 2'd3 && inst[80] && inst[79:75] == 5'd8 && inst[69:67] == 3'd6 && inst[66:62] == 5'd16 && inst[8:6] == 3'd2 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_load_ordered_index_e32_nf5; four shared preconditions now above.
  coral_local_accept_load_ordered_index_e32_nf5: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd0 && inst[86:84] == 3'd4 && !inst[83] && inst[82:81] == 2'd3 && inst[80] && inst[79:75] == 5'd8 && inst[69:67] == 3'd6 && inst[66:62] == 5'd16 && inst[8:6] == 3'd2 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_load_ordered_index_e32_nf6; four shared preconditions now above.
  coral_local_accept_load_ordered_index_e32_nf6: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd0 && inst[86:84] == 3'd5 && !inst[83] && inst[82:81] == 2'd3 && inst[80] && inst[79:75] == 5'd8 && inst[69:67] == 3'd6 && inst[66:62] == 5'd16 && inst[8:6] == 3'd2 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_load_ordered_index_e32_nf7; four shared preconditions now above.
  coral_local_accept_load_ordered_index_e32_nf7: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd0 && inst[86:84] == 3'd6 && !inst[83] && inst[82:81] == 2'd3 && inst[80] && inst[79:75] == 5'd8 && inst[69:67] == 3'd6 && inst[66:62] == 5'd16 && inst[8:6] == 3'd2 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_load_ordered_index_e32_nf8; four shared preconditions now above.
  coral_local_accept_load_ordered_index_e32_nf8: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd0 && inst[86:84] == 3'd7 && !inst[83] && inst[82:81] == 2'd3 && inst[80] && inst[79:75] == 5'd8 && inst[69:67] == 3'd6 && inst[66:62] == 5'd16 && inst[8:6] == 3'd2 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_load_mask; four shared preconditions now above.
  coral_local_accept_load_mask: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd0 && inst[86:84] == 3'd0 && !inst[83] && inst[82:81] == 2'd0 && inst[80] && inst[79:75] == 5'd11 && inst[69:67] == 3'd0 && inst[66:62] == 5'd16 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_load_whole_e8_nr1; four shared preconditions now above.
  coral_local_accept_load_whole_e8_nr1: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd0 && inst[86:84] == 3'd0 && !inst[83] && inst[82:81] == 2'd0 && inst[80] && inst[79:75] == 5'd8 && inst[69:67] == 3'd0 && inst[66:62] == 5'd16 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_load_whole_e16_nr1; four shared preconditions now above.
  coral_local_accept_load_whole_e16_nr1: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd0 && inst[86:84] == 3'd0 && !inst[83] && inst[82:81] == 2'd0 && inst[80] && inst[79:75] == 5'd8 && inst[69:67] == 3'd5 && inst[66:62] == 5'd16 && inst[8:6] == 3'd1 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_load_whole_e32_nr1; four shared preconditions now above.
  coral_local_accept_load_whole_e32_nr1: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd0 && inst[86:84] == 3'd0 && !inst[83] && inst[82:81] == 2'd0 && inst[80] && inst[79:75] == 5'd8 && inst[69:67] == 3'd6 && inst[66:62] == 5'd16 && inst[8:6] == 3'd2 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_load_whole_e8_nr2; four shared preconditions now above.
  coral_local_accept_load_whole_e8_nr2: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd0 && inst[86:84] == 3'd1 && !inst[83] && inst[82:81] == 2'd0 && inst[80] && inst[79:75] == 5'd8 && inst[69:67] == 3'd0 && inst[66:62] == 5'd16 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_load_whole_e16_nr2; four shared preconditions now above.
  coral_local_accept_load_whole_e16_nr2: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd0 && inst[86:84] == 3'd1 && !inst[83] && inst[82:81] == 2'd0 && inst[80] && inst[79:75] == 5'd8 && inst[69:67] == 3'd5 && inst[66:62] == 5'd16 && inst[8:6] == 3'd1 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_load_whole_e32_nr2; four shared preconditions now above.
  coral_local_accept_load_whole_e32_nr2: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd0 && inst[86:84] == 3'd1 && !inst[83] && inst[82:81] == 2'd0 && inst[80] && inst[79:75] == 5'd8 && inst[69:67] == 3'd6 && inst[66:62] == 5'd16 && inst[8:6] == 3'd2 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_load_whole_e8_nr4; four shared preconditions now above.
  coral_local_accept_load_whole_e8_nr4: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd0 && inst[86:84] == 3'd3 && !inst[83] && inst[82:81] == 2'd0 && inst[80] && inst[79:75] == 5'd8 && inst[69:67] == 3'd0 && inst[66:62] == 5'd16 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_load_whole_e16_nr4; four shared preconditions now above.
  coral_local_accept_load_whole_e16_nr4: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd0 && inst[86:84] == 3'd3 && !inst[83] && inst[82:81] == 2'd0 && inst[80] && inst[79:75] == 5'd8 && inst[69:67] == 3'd5 && inst[66:62] == 5'd16 && inst[8:6] == 3'd1 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_load_whole_e32_nr4; four shared preconditions now above.
  coral_local_accept_load_whole_e32_nr4: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd0 && inst[86:84] == 3'd3 && !inst[83] && inst[82:81] == 2'd0 && inst[80] && inst[79:75] == 5'd8 && inst[69:67] == 3'd6 && inst[66:62] == 5'd16 && inst[8:6] == 3'd2 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_load_whole_e8_nr8; four shared preconditions now above.
  coral_local_accept_load_whole_e8_nr8: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd0 && inst[86:84] == 3'd7 && !inst[83] && inst[82:81] == 2'd0 && inst[80] && inst[79:75] == 5'd8 && inst[69:67] == 3'd0 && inst[66:62] == 5'd16 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_load_whole_e16_nr8; four shared preconditions now above.
  coral_local_accept_load_whole_e16_nr8: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd0 && inst[86:84] == 3'd7 && !inst[83] && inst[82:81] == 2'd0 && inst[80] && inst[79:75] == 5'd8 && inst[69:67] == 3'd5 && inst[66:62] == 5'd16 && inst[8:6] == 3'd1 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_load_whole_e32_nr8; four shared preconditions now above.
  coral_local_accept_load_whole_e32_nr8: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd0 && inst[86:84] == 3'd7 && !inst[83] && inst[82:81] == 2'd0 && inst[80] && inst[79:75] == 5'd8 && inst[69:67] == 3'd6 && inst[66:62] == 5'd16 && inst[8:6] == 3'd2 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_store_unit_e8_nf1; four shared preconditions now above.
  coral_local_accept_store_unit_e8_nf1: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd1 && inst[86:84] == 3'd0 && !inst[83] && inst[82:81] == 2'd0 && inst[80] && inst[79:75] == 5'd0 && inst[69:67] == 3'd0 && inst[66:62] == 5'd16 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_store_unit_e8_nf2; four shared preconditions now above.
  coral_local_accept_store_unit_e8_nf2: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd1 && inst[86:84] == 3'd1 && !inst[83] && inst[82:81] == 2'd0 && inst[80] && inst[79:75] == 5'd0 && inst[69:67] == 3'd0 && inst[66:62] == 5'd16 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_store_unit_e8_nf3; four shared preconditions now above.
  coral_local_accept_store_unit_e8_nf3: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd1 && inst[86:84] == 3'd2 && !inst[83] && inst[82:81] == 2'd0 && inst[80] && inst[79:75] == 5'd0 && inst[69:67] == 3'd0 && inst[66:62] == 5'd16 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_store_unit_e8_nf4; four shared preconditions now above.
  coral_local_accept_store_unit_e8_nf4: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd1 && inst[86:84] == 3'd3 && !inst[83] && inst[82:81] == 2'd0 && inst[80] && inst[79:75] == 5'd0 && inst[69:67] == 3'd0 && inst[66:62] == 5'd16 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_store_unit_e8_nf5; four shared preconditions now above.
  coral_local_accept_store_unit_e8_nf5: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd1 && inst[86:84] == 3'd4 && !inst[83] && inst[82:81] == 2'd0 && inst[80] && inst[79:75] == 5'd0 && inst[69:67] == 3'd0 && inst[66:62] == 5'd16 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_store_unit_e8_nf6; four shared preconditions now above.
  coral_local_accept_store_unit_e8_nf6: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd1 && inst[86:84] == 3'd5 && !inst[83] && inst[82:81] == 2'd0 && inst[80] && inst[79:75] == 5'd0 && inst[69:67] == 3'd0 && inst[66:62] == 5'd16 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_store_unit_e8_nf7; four shared preconditions now above.
  coral_local_accept_store_unit_e8_nf7: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd1 && inst[86:84] == 3'd6 && !inst[83] && inst[82:81] == 2'd0 && inst[80] && inst[79:75] == 5'd0 && inst[69:67] == 3'd0 && inst[66:62] == 5'd16 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_store_unit_e8_nf8; four shared preconditions now above.
  coral_local_accept_store_unit_e8_nf8: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd1 && inst[86:84] == 3'd7 && !inst[83] && inst[82:81] == 2'd0 && inst[80] && inst[79:75] == 5'd0 && inst[69:67] == 3'd0 && inst[66:62] == 5'd16 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_store_unit_e16_nf1; four shared preconditions now above.
  coral_local_accept_store_unit_e16_nf1: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd1 && inst[86:84] == 3'd0 && !inst[83] && inst[82:81] == 2'd0 && inst[80] && inst[79:75] == 5'd0 && inst[69:67] == 3'd5 && inst[66:62] == 5'd16 && inst[8:6] == 3'd1 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_store_unit_e16_nf2; four shared preconditions now above.
  coral_local_accept_store_unit_e16_nf2: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd1 && inst[86:84] == 3'd1 && !inst[83] && inst[82:81] == 2'd0 && inst[80] && inst[79:75] == 5'd0 && inst[69:67] == 3'd5 && inst[66:62] == 5'd16 && inst[8:6] == 3'd1 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_store_unit_e16_nf3; four shared preconditions now above.
  coral_local_accept_store_unit_e16_nf3: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd1 && inst[86:84] == 3'd2 && !inst[83] && inst[82:81] == 2'd0 && inst[80] && inst[79:75] == 5'd0 && inst[69:67] == 3'd5 && inst[66:62] == 5'd16 && inst[8:6] == 3'd1 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_store_unit_e16_nf4; four shared preconditions now above.
  coral_local_accept_store_unit_e16_nf4: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd1 && inst[86:84] == 3'd3 && !inst[83] && inst[82:81] == 2'd0 && inst[80] && inst[79:75] == 5'd0 && inst[69:67] == 3'd5 && inst[66:62] == 5'd16 && inst[8:6] == 3'd1 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_store_unit_e16_nf5; four shared preconditions now above.
  coral_local_accept_store_unit_e16_nf5: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd1 && inst[86:84] == 3'd4 && !inst[83] && inst[82:81] == 2'd0 && inst[80] && inst[79:75] == 5'd0 && inst[69:67] == 3'd5 && inst[66:62] == 5'd16 && inst[8:6] == 3'd1 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_store_unit_e16_nf6; four shared preconditions now above.
  coral_local_accept_store_unit_e16_nf6: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd1 && inst[86:84] == 3'd5 && !inst[83] && inst[82:81] == 2'd0 && inst[80] && inst[79:75] == 5'd0 && inst[69:67] == 3'd5 && inst[66:62] == 5'd16 && inst[8:6] == 3'd1 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_store_unit_e16_nf7; four shared preconditions now above.
  coral_local_accept_store_unit_e16_nf7: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd1 && inst[86:84] == 3'd6 && !inst[83] && inst[82:81] == 2'd0 && inst[80] && inst[79:75] == 5'd0 && inst[69:67] == 3'd5 && inst[66:62] == 5'd16 && inst[8:6] == 3'd1 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_store_unit_e16_nf8; four shared preconditions now above.
  coral_local_accept_store_unit_e16_nf8: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd1 && inst[86:84] == 3'd7 && !inst[83] && inst[82:81] == 2'd0 && inst[80] && inst[79:75] == 5'd0 && inst[69:67] == 3'd5 && inst[66:62] == 5'd16 && inst[8:6] == 3'd1 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_store_unit_e32_nf1; four shared preconditions now above.
  coral_local_accept_store_unit_e32_nf1: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd1 && inst[86:84] == 3'd0 && !inst[83] && inst[82:81] == 2'd0 && inst[80] && inst[79:75] == 5'd0 && inst[69:67] == 3'd6 && inst[66:62] == 5'd16 && inst[8:6] == 3'd2 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_store_unit_e32_nf2; four shared preconditions now above.
  coral_local_accept_store_unit_e32_nf2: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd1 && inst[86:84] == 3'd1 && !inst[83] && inst[82:81] == 2'd0 && inst[80] && inst[79:75] == 5'd0 && inst[69:67] == 3'd6 && inst[66:62] == 5'd16 && inst[8:6] == 3'd2 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_store_unit_e32_nf3; four shared preconditions now above.
  coral_local_accept_store_unit_e32_nf3: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd1 && inst[86:84] == 3'd2 && !inst[83] && inst[82:81] == 2'd0 && inst[80] && inst[79:75] == 5'd0 && inst[69:67] == 3'd6 && inst[66:62] == 5'd16 && inst[8:6] == 3'd2 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_store_unit_e32_nf4; four shared preconditions now above.
  coral_local_accept_store_unit_e32_nf4: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd1 && inst[86:84] == 3'd3 && !inst[83] && inst[82:81] == 2'd0 && inst[80] && inst[79:75] == 5'd0 && inst[69:67] == 3'd6 && inst[66:62] == 5'd16 && inst[8:6] == 3'd2 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_store_unit_e32_nf5; four shared preconditions now above.
  coral_local_accept_store_unit_e32_nf5: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd1 && inst[86:84] == 3'd4 && !inst[83] && inst[82:81] == 2'd0 && inst[80] && inst[79:75] == 5'd0 && inst[69:67] == 3'd6 && inst[66:62] == 5'd16 && inst[8:6] == 3'd2 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_store_unit_e32_nf6; four shared preconditions now above.
  coral_local_accept_store_unit_e32_nf6: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd1 && inst[86:84] == 3'd5 && !inst[83] && inst[82:81] == 2'd0 && inst[80] && inst[79:75] == 5'd0 && inst[69:67] == 3'd6 && inst[66:62] == 5'd16 && inst[8:6] == 3'd2 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_store_unit_e32_nf7; four shared preconditions now above.
  coral_local_accept_store_unit_e32_nf7: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd1 && inst[86:84] == 3'd6 && !inst[83] && inst[82:81] == 2'd0 && inst[80] && inst[79:75] == 5'd0 && inst[69:67] == 3'd6 && inst[66:62] == 5'd16 && inst[8:6] == 3'd2 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_store_unit_e32_nf8; four shared preconditions now above.
  coral_local_accept_store_unit_e32_nf8: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd1 && inst[86:84] == 3'd7 && !inst[83] && inst[82:81] == 2'd0 && inst[80] && inst[79:75] == 5'd0 && inst[69:67] == 3'd6 && inst[66:62] == 5'd16 && inst[8:6] == 3'd2 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_store_strided_e8_nf1; four shared preconditions now above.
  coral_local_accept_store_strided_e8_nf1: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd1 && inst[86:84] == 3'd0 && !inst[83] && inst[82:81] == 2'd2 && inst[80] && inst[79:75] == 5'd8 && inst[69:67] == 3'd0 && inst[66:62] == 5'd16 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_store_strided_e8_nf2; four shared preconditions now above.
  coral_local_accept_store_strided_e8_nf2: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd1 && inst[86:84] == 3'd1 && !inst[83] && inst[82:81] == 2'd2 && inst[80] && inst[79:75] == 5'd8 && inst[69:67] == 3'd0 && inst[66:62] == 5'd16 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_store_strided_e8_nf3; four shared preconditions now above.
  coral_local_accept_store_strided_e8_nf3: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd1 && inst[86:84] == 3'd2 && !inst[83] && inst[82:81] == 2'd2 && inst[80] && inst[79:75] == 5'd8 && inst[69:67] == 3'd0 && inst[66:62] == 5'd16 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_store_strided_e8_nf4; four shared preconditions now above.
  coral_local_accept_store_strided_e8_nf4: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd1 && inst[86:84] == 3'd3 && !inst[83] && inst[82:81] == 2'd2 && inst[80] && inst[79:75] == 5'd8 && inst[69:67] == 3'd0 && inst[66:62] == 5'd16 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_store_strided_e8_nf5; four shared preconditions now above.
  coral_local_accept_store_strided_e8_nf5: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd1 && inst[86:84] == 3'd4 && !inst[83] && inst[82:81] == 2'd2 && inst[80] && inst[79:75] == 5'd8 && inst[69:67] == 3'd0 && inst[66:62] == 5'd16 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_store_strided_e8_nf6; four shared preconditions now above.
  coral_local_accept_store_strided_e8_nf6: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd1 && inst[86:84] == 3'd5 && !inst[83] && inst[82:81] == 2'd2 && inst[80] && inst[79:75] == 5'd8 && inst[69:67] == 3'd0 && inst[66:62] == 5'd16 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_store_strided_e8_nf7; four shared preconditions now above.
  coral_local_accept_store_strided_e8_nf7: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd1 && inst[86:84] == 3'd6 && !inst[83] && inst[82:81] == 2'd2 && inst[80] && inst[79:75] == 5'd8 && inst[69:67] == 3'd0 && inst[66:62] == 5'd16 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_store_strided_e8_nf8; four shared preconditions now above.
  coral_local_accept_store_strided_e8_nf8: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd1 && inst[86:84] == 3'd7 && !inst[83] && inst[82:81] == 2'd2 && inst[80] && inst[79:75] == 5'd8 && inst[69:67] == 3'd0 && inst[66:62] == 5'd16 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_store_strided_e16_nf1; four shared preconditions now above.
  coral_local_accept_store_strided_e16_nf1: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd1 && inst[86:84] == 3'd0 && !inst[83] && inst[82:81] == 2'd2 && inst[80] && inst[79:75] == 5'd8 && inst[69:67] == 3'd5 && inst[66:62] == 5'd16 && inst[8:6] == 3'd1 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_store_strided_e16_nf2; four shared preconditions now above.
  coral_local_accept_store_strided_e16_nf2: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd1 && inst[86:84] == 3'd1 && !inst[83] && inst[82:81] == 2'd2 && inst[80] && inst[79:75] == 5'd8 && inst[69:67] == 3'd5 && inst[66:62] == 5'd16 && inst[8:6] == 3'd1 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_store_strided_e16_nf3; four shared preconditions now above.
  coral_local_accept_store_strided_e16_nf3: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd1 && inst[86:84] == 3'd2 && !inst[83] && inst[82:81] == 2'd2 && inst[80] && inst[79:75] == 5'd8 && inst[69:67] == 3'd5 && inst[66:62] == 5'd16 && inst[8:6] == 3'd1 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_store_strided_e16_nf4; four shared preconditions now above.
  coral_local_accept_store_strided_e16_nf4: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd1 && inst[86:84] == 3'd3 && !inst[83] && inst[82:81] == 2'd2 && inst[80] && inst[79:75] == 5'd8 && inst[69:67] == 3'd5 && inst[66:62] == 5'd16 && inst[8:6] == 3'd1 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_store_strided_e16_nf5; four shared preconditions now above.
  coral_local_accept_store_strided_e16_nf5: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd1 && inst[86:84] == 3'd4 && !inst[83] && inst[82:81] == 2'd2 && inst[80] && inst[79:75] == 5'd8 && inst[69:67] == 3'd5 && inst[66:62] == 5'd16 && inst[8:6] == 3'd1 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_store_strided_e16_nf6; four shared preconditions now above.
  coral_local_accept_store_strided_e16_nf6: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd1 && inst[86:84] == 3'd5 && !inst[83] && inst[82:81] == 2'd2 && inst[80] && inst[79:75] == 5'd8 && inst[69:67] == 3'd5 && inst[66:62] == 5'd16 && inst[8:6] == 3'd1 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_store_strided_e16_nf7; four shared preconditions now above.
  coral_local_accept_store_strided_e16_nf7: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd1 && inst[86:84] == 3'd6 && !inst[83] && inst[82:81] == 2'd2 && inst[80] && inst[79:75] == 5'd8 && inst[69:67] == 3'd5 && inst[66:62] == 5'd16 && inst[8:6] == 3'd1 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_store_strided_e16_nf8; four shared preconditions now above.
  coral_local_accept_store_strided_e16_nf8: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd1 && inst[86:84] == 3'd7 && !inst[83] && inst[82:81] == 2'd2 && inst[80] && inst[79:75] == 5'd8 && inst[69:67] == 3'd5 && inst[66:62] == 5'd16 && inst[8:6] == 3'd1 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_store_strided_e32_nf1; four shared preconditions now above.
  coral_local_accept_store_strided_e32_nf1: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd1 && inst[86:84] == 3'd0 && !inst[83] && inst[82:81] == 2'd2 && inst[80] && inst[79:75] == 5'd8 && inst[69:67] == 3'd6 && inst[66:62] == 5'd16 && inst[8:6] == 3'd2 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_store_strided_e32_nf2; four shared preconditions now above.
  coral_local_accept_store_strided_e32_nf2: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd1 && inst[86:84] == 3'd1 && !inst[83] && inst[82:81] == 2'd2 && inst[80] && inst[79:75] == 5'd8 && inst[69:67] == 3'd6 && inst[66:62] == 5'd16 && inst[8:6] == 3'd2 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_store_strided_e32_nf3; four shared preconditions now above.
  coral_local_accept_store_strided_e32_nf3: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd1 && inst[86:84] == 3'd2 && !inst[83] && inst[82:81] == 2'd2 && inst[80] && inst[79:75] == 5'd8 && inst[69:67] == 3'd6 && inst[66:62] == 5'd16 && inst[8:6] == 3'd2 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_store_strided_e32_nf4; four shared preconditions now above.
  coral_local_accept_store_strided_e32_nf4: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd1 && inst[86:84] == 3'd3 && !inst[83] && inst[82:81] == 2'd2 && inst[80] && inst[79:75] == 5'd8 && inst[69:67] == 3'd6 && inst[66:62] == 5'd16 && inst[8:6] == 3'd2 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_store_strided_e32_nf5; four shared preconditions now above.
  coral_local_accept_store_strided_e32_nf5: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd1 && inst[86:84] == 3'd4 && !inst[83] && inst[82:81] == 2'd2 && inst[80] && inst[79:75] == 5'd8 && inst[69:67] == 3'd6 && inst[66:62] == 5'd16 && inst[8:6] == 3'd2 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_store_strided_e32_nf6; four shared preconditions now above.
  coral_local_accept_store_strided_e32_nf6: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd1 && inst[86:84] == 3'd5 && !inst[83] && inst[82:81] == 2'd2 && inst[80] && inst[79:75] == 5'd8 && inst[69:67] == 3'd6 && inst[66:62] == 5'd16 && inst[8:6] == 3'd2 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_store_strided_e32_nf7; four shared preconditions now above.
  coral_local_accept_store_strided_e32_nf7: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd1 && inst[86:84] == 3'd6 && !inst[83] && inst[82:81] == 2'd2 && inst[80] && inst[79:75] == 5'd8 && inst[69:67] == 3'd6 && inst[66:62] == 5'd16 && inst[8:6] == 3'd2 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_store_strided_e32_nf8; four shared preconditions now above.
  coral_local_accept_store_strided_e32_nf8: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd1 && inst[86:84] == 3'd7 && !inst[83] && inst[82:81] == 2'd2 && inst[80] && inst[79:75] == 5'd8 && inst[69:67] == 3'd6 && inst[66:62] == 5'd16 && inst[8:6] == 3'd2 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_store_unordered_index_e8_nf1; four shared preconditions now above.
  coral_local_accept_store_unordered_index_e8_nf1: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd1 && inst[86:84] == 3'd0 && !inst[83] && inst[82:81] == 2'd1 && inst[80] && inst[79:75] == 5'd8 && inst[69:67] == 3'd0 && inst[66:62] == 5'd16 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_store_unordered_index_e8_nf2; four shared preconditions now above.
  coral_local_accept_store_unordered_index_e8_nf2: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd1 && inst[86:84] == 3'd1 && !inst[83] && inst[82:81] == 2'd1 && inst[80] && inst[79:75] == 5'd8 && inst[69:67] == 3'd0 && inst[66:62] == 5'd16 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_store_unordered_index_e8_nf3; four shared preconditions now above.
  coral_local_accept_store_unordered_index_e8_nf3: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd1 && inst[86:84] == 3'd2 && !inst[83] && inst[82:81] == 2'd1 && inst[80] && inst[79:75] == 5'd8 && inst[69:67] == 3'd0 && inst[66:62] == 5'd16 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_store_unordered_index_e8_nf4; four shared preconditions now above.
  coral_local_accept_store_unordered_index_e8_nf4: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd1 && inst[86:84] == 3'd3 && !inst[83] && inst[82:81] == 2'd1 && inst[80] && inst[79:75] == 5'd8 && inst[69:67] == 3'd0 && inst[66:62] == 5'd16 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_store_unordered_index_e8_nf5; four shared preconditions now above.
  coral_local_accept_store_unordered_index_e8_nf5: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd1 && inst[86:84] == 3'd4 && !inst[83] && inst[82:81] == 2'd1 && inst[80] && inst[79:75] == 5'd8 && inst[69:67] == 3'd0 && inst[66:62] == 5'd16 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_store_unordered_index_e8_nf6; four shared preconditions now above.
  coral_local_accept_store_unordered_index_e8_nf6: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd1 && inst[86:84] == 3'd5 && !inst[83] && inst[82:81] == 2'd1 && inst[80] && inst[79:75] == 5'd8 && inst[69:67] == 3'd0 && inst[66:62] == 5'd16 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_store_unordered_index_e8_nf7; four shared preconditions now above.
  coral_local_accept_store_unordered_index_e8_nf7: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd1 && inst[86:84] == 3'd6 && !inst[83] && inst[82:81] == 2'd1 && inst[80] && inst[79:75] == 5'd8 && inst[69:67] == 3'd0 && inst[66:62] == 5'd16 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_store_unordered_index_e8_nf8; four shared preconditions now above.
  coral_local_accept_store_unordered_index_e8_nf8: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd1 && inst[86:84] == 3'd7 && !inst[83] && inst[82:81] == 2'd1 && inst[80] && inst[79:75] == 5'd8 && inst[69:67] == 3'd0 && inst[66:62] == 5'd16 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_store_unordered_index_e16_nf1; four shared preconditions now above.
  coral_local_accept_store_unordered_index_e16_nf1: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd1 && inst[86:84] == 3'd0 && !inst[83] && inst[82:81] == 2'd1 && inst[80] && inst[79:75] == 5'd8 && inst[69:67] == 3'd5 && inst[66:62] == 5'd16 && inst[8:6] == 3'd1 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_store_unordered_index_e16_nf2; four shared preconditions now above.
  coral_local_accept_store_unordered_index_e16_nf2: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd1 && inst[86:84] == 3'd1 && !inst[83] && inst[82:81] == 2'd1 && inst[80] && inst[79:75] == 5'd8 && inst[69:67] == 3'd5 && inst[66:62] == 5'd16 && inst[8:6] == 3'd1 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_store_unordered_index_e16_nf3; four shared preconditions now above.
  coral_local_accept_store_unordered_index_e16_nf3: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd1 && inst[86:84] == 3'd2 && !inst[83] && inst[82:81] == 2'd1 && inst[80] && inst[79:75] == 5'd8 && inst[69:67] == 3'd5 && inst[66:62] == 5'd16 && inst[8:6] == 3'd1 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_store_unordered_index_e16_nf4; four shared preconditions now above.
  coral_local_accept_store_unordered_index_e16_nf4: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd1 && inst[86:84] == 3'd3 && !inst[83] && inst[82:81] == 2'd1 && inst[80] && inst[79:75] == 5'd8 && inst[69:67] == 3'd5 && inst[66:62] == 5'd16 && inst[8:6] == 3'd1 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_store_unordered_index_e16_nf5; four shared preconditions now above.
  coral_local_accept_store_unordered_index_e16_nf5: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd1 && inst[86:84] == 3'd4 && !inst[83] && inst[82:81] == 2'd1 && inst[80] && inst[79:75] == 5'd8 && inst[69:67] == 3'd5 && inst[66:62] == 5'd16 && inst[8:6] == 3'd1 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_store_unordered_index_e16_nf6; four shared preconditions now above.
  coral_local_accept_store_unordered_index_e16_nf6: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd1 && inst[86:84] == 3'd5 && !inst[83] && inst[82:81] == 2'd1 && inst[80] && inst[79:75] == 5'd8 && inst[69:67] == 3'd5 && inst[66:62] == 5'd16 && inst[8:6] == 3'd1 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_store_unordered_index_e16_nf7; four shared preconditions now above.
  coral_local_accept_store_unordered_index_e16_nf7: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd1 && inst[86:84] == 3'd6 && !inst[83] && inst[82:81] == 2'd1 && inst[80] && inst[79:75] == 5'd8 && inst[69:67] == 3'd5 && inst[66:62] == 5'd16 && inst[8:6] == 3'd1 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_store_unordered_index_e16_nf8; four shared preconditions now above.
  coral_local_accept_store_unordered_index_e16_nf8: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd1 && inst[86:84] == 3'd7 && !inst[83] && inst[82:81] == 2'd1 && inst[80] && inst[79:75] == 5'd8 && inst[69:67] == 3'd5 && inst[66:62] == 5'd16 && inst[8:6] == 3'd1 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_store_unordered_index_e32_nf1; four shared preconditions now above.
  coral_local_accept_store_unordered_index_e32_nf1: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd1 && inst[86:84] == 3'd0 && !inst[83] && inst[82:81] == 2'd1 && inst[80] && inst[79:75] == 5'd8 && inst[69:67] == 3'd6 && inst[66:62] == 5'd16 && inst[8:6] == 3'd2 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_store_unordered_index_e32_nf2; four shared preconditions now above.
  coral_local_accept_store_unordered_index_e32_nf2: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd1 && inst[86:84] == 3'd1 && !inst[83] && inst[82:81] == 2'd1 && inst[80] && inst[79:75] == 5'd8 && inst[69:67] == 3'd6 && inst[66:62] == 5'd16 && inst[8:6] == 3'd2 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_store_unordered_index_e32_nf3; four shared preconditions now above.
  coral_local_accept_store_unordered_index_e32_nf3: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd1 && inst[86:84] == 3'd2 && !inst[83] && inst[82:81] == 2'd1 && inst[80] && inst[79:75] == 5'd8 && inst[69:67] == 3'd6 && inst[66:62] == 5'd16 && inst[8:6] == 3'd2 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_store_unordered_index_e32_nf4; four shared preconditions now above.
  coral_local_accept_store_unordered_index_e32_nf4: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd1 && inst[86:84] == 3'd3 && !inst[83] && inst[82:81] == 2'd1 && inst[80] && inst[79:75] == 5'd8 && inst[69:67] == 3'd6 && inst[66:62] == 5'd16 && inst[8:6] == 3'd2 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_store_unordered_index_e32_nf5; four shared preconditions now above.
  coral_local_accept_store_unordered_index_e32_nf5: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd1 && inst[86:84] == 3'd4 && !inst[83] && inst[82:81] == 2'd1 && inst[80] && inst[79:75] == 5'd8 && inst[69:67] == 3'd6 && inst[66:62] == 5'd16 && inst[8:6] == 3'd2 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_store_unordered_index_e32_nf6; four shared preconditions now above.
  coral_local_accept_store_unordered_index_e32_nf6: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd1 && inst[86:84] == 3'd5 && !inst[83] && inst[82:81] == 2'd1 && inst[80] && inst[79:75] == 5'd8 && inst[69:67] == 3'd6 && inst[66:62] == 5'd16 && inst[8:6] == 3'd2 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_store_unordered_index_e32_nf7; four shared preconditions now above.
  coral_local_accept_store_unordered_index_e32_nf7: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd1 && inst[86:84] == 3'd6 && !inst[83] && inst[82:81] == 2'd1 && inst[80] && inst[79:75] == 5'd8 && inst[69:67] == 3'd6 && inst[66:62] == 5'd16 && inst[8:6] == 3'd2 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_store_unordered_index_e32_nf8; four shared preconditions now above.
  coral_local_accept_store_unordered_index_e32_nf8: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd1 && inst[86:84] == 3'd7 && !inst[83] && inst[82:81] == 2'd1 && inst[80] && inst[79:75] == 5'd8 && inst[69:67] == 3'd6 && inst[66:62] == 5'd16 && inst[8:6] == 3'd2 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_store_ordered_index_e8_nf1; four shared preconditions now above.
  coral_local_accept_store_ordered_index_e8_nf1: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd1 && inst[86:84] == 3'd0 && !inst[83] && inst[82:81] == 2'd3 && inst[80] && inst[79:75] == 5'd8 && inst[69:67] == 3'd0 && inst[66:62] == 5'd16 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_store_ordered_index_e8_nf2; four shared preconditions now above.
  coral_local_accept_store_ordered_index_e8_nf2: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd1 && inst[86:84] == 3'd1 && !inst[83] && inst[82:81] == 2'd3 && inst[80] && inst[79:75] == 5'd8 && inst[69:67] == 3'd0 && inst[66:62] == 5'd16 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_store_ordered_index_e8_nf3; four shared preconditions now above.
  coral_local_accept_store_ordered_index_e8_nf3: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd1 && inst[86:84] == 3'd2 && !inst[83] && inst[82:81] == 2'd3 && inst[80] && inst[79:75] == 5'd8 && inst[69:67] == 3'd0 && inst[66:62] == 5'd16 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_store_ordered_index_e8_nf4; four shared preconditions now above.
  coral_local_accept_store_ordered_index_e8_nf4: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd1 && inst[86:84] == 3'd3 && !inst[83] && inst[82:81] == 2'd3 && inst[80] && inst[79:75] == 5'd8 && inst[69:67] == 3'd0 && inst[66:62] == 5'd16 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_store_ordered_index_e8_nf5; four shared preconditions now above.
  coral_local_accept_store_ordered_index_e8_nf5: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd1 && inst[86:84] == 3'd4 && !inst[83] && inst[82:81] == 2'd3 && inst[80] && inst[79:75] == 5'd8 && inst[69:67] == 3'd0 && inst[66:62] == 5'd16 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_store_ordered_index_e8_nf6; four shared preconditions now above.
  coral_local_accept_store_ordered_index_e8_nf6: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd1 && inst[86:84] == 3'd5 && !inst[83] && inst[82:81] == 2'd3 && inst[80] && inst[79:75] == 5'd8 && inst[69:67] == 3'd0 && inst[66:62] == 5'd16 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_store_ordered_index_e8_nf7; four shared preconditions now above.
  coral_local_accept_store_ordered_index_e8_nf7: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd1 && inst[86:84] == 3'd6 && !inst[83] && inst[82:81] == 2'd3 && inst[80] && inst[79:75] == 5'd8 && inst[69:67] == 3'd0 && inst[66:62] == 5'd16 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_store_ordered_index_e8_nf8; four shared preconditions now above.
  coral_local_accept_store_ordered_index_e8_nf8: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd1 && inst[86:84] == 3'd7 && !inst[83] && inst[82:81] == 2'd3 && inst[80] && inst[79:75] == 5'd8 && inst[69:67] == 3'd0 && inst[66:62] == 5'd16 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_store_ordered_index_e16_nf1; four shared preconditions now above.
  coral_local_accept_store_ordered_index_e16_nf1: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd1 && inst[86:84] == 3'd0 && !inst[83] && inst[82:81] == 2'd3 && inst[80] && inst[79:75] == 5'd8 && inst[69:67] == 3'd5 && inst[66:62] == 5'd16 && inst[8:6] == 3'd1 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_store_ordered_index_e16_nf2; four shared preconditions now above.
  coral_local_accept_store_ordered_index_e16_nf2: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd1 && inst[86:84] == 3'd1 && !inst[83] && inst[82:81] == 2'd3 && inst[80] && inst[79:75] == 5'd8 && inst[69:67] == 3'd5 && inst[66:62] == 5'd16 && inst[8:6] == 3'd1 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_store_ordered_index_e16_nf3; four shared preconditions now above.
  coral_local_accept_store_ordered_index_e16_nf3: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd1 && inst[86:84] == 3'd2 && !inst[83] && inst[82:81] == 2'd3 && inst[80] && inst[79:75] == 5'd8 && inst[69:67] == 3'd5 && inst[66:62] == 5'd16 && inst[8:6] == 3'd1 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_store_ordered_index_e16_nf4; four shared preconditions now above.
  coral_local_accept_store_ordered_index_e16_nf4: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd1 && inst[86:84] == 3'd3 && !inst[83] && inst[82:81] == 2'd3 && inst[80] && inst[79:75] == 5'd8 && inst[69:67] == 3'd5 && inst[66:62] == 5'd16 && inst[8:6] == 3'd1 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_store_ordered_index_e16_nf5; four shared preconditions now above.
  coral_local_accept_store_ordered_index_e16_nf5: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd1 && inst[86:84] == 3'd4 && !inst[83] && inst[82:81] == 2'd3 && inst[80] && inst[79:75] == 5'd8 && inst[69:67] == 3'd5 && inst[66:62] == 5'd16 && inst[8:6] == 3'd1 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_store_ordered_index_e16_nf6; four shared preconditions now above.
  coral_local_accept_store_ordered_index_e16_nf6: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd1 && inst[86:84] == 3'd5 && !inst[83] && inst[82:81] == 2'd3 && inst[80] && inst[79:75] == 5'd8 && inst[69:67] == 3'd5 && inst[66:62] == 5'd16 && inst[8:6] == 3'd1 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_store_ordered_index_e16_nf7; four shared preconditions now above.
  coral_local_accept_store_ordered_index_e16_nf7: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd1 && inst[86:84] == 3'd6 && !inst[83] && inst[82:81] == 2'd3 && inst[80] && inst[79:75] == 5'd8 && inst[69:67] == 3'd5 && inst[66:62] == 5'd16 && inst[8:6] == 3'd1 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_store_ordered_index_e16_nf8; four shared preconditions now above.
  coral_local_accept_store_ordered_index_e16_nf8: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd1 && inst[86:84] == 3'd7 && !inst[83] && inst[82:81] == 2'd3 && inst[80] && inst[79:75] == 5'd8 && inst[69:67] == 3'd5 && inst[66:62] == 5'd16 && inst[8:6] == 3'd1 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_store_ordered_index_e32_nf1; four shared preconditions now above.
  coral_local_accept_store_ordered_index_e32_nf1: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd1 && inst[86:84] == 3'd0 && !inst[83] && inst[82:81] == 2'd3 && inst[80] && inst[79:75] == 5'd8 && inst[69:67] == 3'd6 && inst[66:62] == 5'd16 && inst[8:6] == 3'd2 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_store_ordered_index_e32_nf2; four shared preconditions now above.
  coral_local_accept_store_ordered_index_e32_nf2: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd1 && inst[86:84] == 3'd1 && !inst[83] && inst[82:81] == 2'd3 && inst[80] && inst[79:75] == 5'd8 && inst[69:67] == 3'd6 && inst[66:62] == 5'd16 && inst[8:6] == 3'd2 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_store_ordered_index_e32_nf3; four shared preconditions now above.
  coral_local_accept_store_ordered_index_e32_nf3: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd1 && inst[86:84] == 3'd2 && !inst[83] && inst[82:81] == 2'd3 && inst[80] && inst[79:75] == 5'd8 && inst[69:67] == 3'd6 && inst[66:62] == 5'd16 && inst[8:6] == 3'd2 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_store_ordered_index_e32_nf4; four shared preconditions now above.
  coral_local_accept_store_ordered_index_e32_nf4: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd1 && inst[86:84] == 3'd3 && !inst[83] && inst[82:81] == 2'd3 && inst[80] && inst[79:75] == 5'd8 && inst[69:67] == 3'd6 && inst[66:62] == 5'd16 && inst[8:6] == 3'd2 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_store_ordered_index_e32_nf5; four shared preconditions now above.
  coral_local_accept_store_ordered_index_e32_nf5: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd1 && inst[86:84] == 3'd4 && !inst[83] && inst[82:81] == 2'd3 && inst[80] && inst[79:75] == 5'd8 && inst[69:67] == 3'd6 && inst[66:62] == 5'd16 && inst[8:6] == 3'd2 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_store_ordered_index_e32_nf6; four shared preconditions now above.
  coral_local_accept_store_ordered_index_e32_nf6: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd1 && inst[86:84] == 3'd5 && !inst[83] && inst[82:81] == 2'd3 && inst[80] && inst[79:75] == 5'd8 && inst[69:67] == 3'd6 && inst[66:62] == 5'd16 && inst[8:6] == 3'd2 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_store_ordered_index_e32_nf7; four shared preconditions now above.
  coral_local_accept_store_ordered_index_e32_nf7: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd1 && inst[86:84] == 3'd6 && !inst[83] && inst[82:81] == 2'd3 && inst[80] && inst[79:75] == 5'd8 && inst[69:67] == 3'd6 && inst[66:62] == 5'd16 && inst[8:6] == 3'd2 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_store_ordered_index_e32_nf8; four shared preconditions now above.
  coral_local_accept_store_ordered_index_e32_nf8: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd1 && inst[86:84] == 3'd7 && !inst[83] && inst[82:81] == 2'd3 && inst[80] && inst[79:75] == 5'd8 && inst[69:67] == 3'd6 && inst[66:62] == 5'd16 && inst[8:6] == 3'd2 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_store_mask; four shared preconditions now above.
  coral_local_accept_store_mask: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd1 && inst[86:84] == 3'd0 && !inst[83] && inst[82:81] == 2'd0 && inst[80] && inst[79:75] == 5'd11 && inst[69:67] == 3'd0 && inst[66:62] == 5'd16 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_store_whole_e8_nr1; four shared preconditions now above.
  coral_local_accept_store_whole_e8_nr1: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd1 && inst[86:84] == 3'd0 && !inst[83] && inst[82:81] == 2'd0 && inst[80] && inst[79:75] == 5'd8 && inst[69:67] == 3'd0 && inst[66:62] == 5'd16 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_store_whole_e8_nr2; four shared preconditions now above.
  coral_local_accept_store_whole_e8_nr2: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd1 && inst[86:84] == 3'd1 && !inst[83] && inst[82:81] == 2'd0 && inst[80] && inst[79:75] == 5'd8 && inst[69:67] == 3'd0 && inst[66:62] == 5'd16 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_store_whole_e8_nr4; four shared preconditions now above.
  coral_local_accept_store_whole_e8_nr4: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd1 && inst[86:84] == 3'd3 && !inst[83] && inst[82:81] == 2'd0 && inst[80] && inst[79:75] == 5'd8 && inst[69:67] == 3'd0 && inst[66:62] == 5'd16 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_store_whole_e8_nr8; four shared preconditions now above.
  coral_local_accept_store_whole_e8_nr8: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd1 && inst[86:84] == 3'd7 && !inst[83] && inst[82:81] == 2'd0 && inst[80] && inst[79:75] == 5'd8 && inst[69:67] == 3'd0 && inst[66:62] == 5'd16 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_load_fault_first_e8_nf1; four shared preconditions now above.
  coral_local_accept_load_fault_first_e8_nf1: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd0 && inst[86:84] == 3'd0 && !inst[83] && inst[82:81] == 2'd0 && inst[80] && inst[79:75] == 5'd16 && inst[69:67] == 3'd0 && inst[66:62] == 5'd16 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_load_fault_first_e8_nf2; four shared preconditions now above.
  coral_local_accept_load_fault_first_e8_nf2: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd0 && inst[86:84] == 3'd1 && !inst[83] && inst[82:81] == 2'd0 && inst[80] && inst[79:75] == 5'd16 && inst[69:67] == 3'd0 && inst[66:62] == 5'd16 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_load_fault_first_e8_nf3; four shared preconditions now above.
  coral_local_accept_load_fault_first_e8_nf3: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd0 && inst[86:84] == 3'd2 && !inst[83] && inst[82:81] == 2'd0 && inst[80] && inst[79:75] == 5'd16 && inst[69:67] == 3'd0 && inst[66:62] == 5'd16 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_load_fault_first_e8_nf4; four shared preconditions now above.
  coral_local_accept_load_fault_first_e8_nf4: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd0 && inst[86:84] == 3'd3 && !inst[83] && inst[82:81] == 2'd0 && inst[80] && inst[79:75] == 5'd16 && inst[69:67] == 3'd0 && inst[66:62] == 5'd16 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_load_fault_first_e8_nf5; four shared preconditions now above.
  coral_local_accept_load_fault_first_e8_nf5: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd0 && inst[86:84] == 3'd4 && !inst[83] && inst[82:81] == 2'd0 && inst[80] && inst[79:75] == 5'd16 && inst[69:67] == 3'd0 && inst[66:62] == 5'd16 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_load_fault_first_e8_nf6; four shared preconditions now above.
  coral_local_accept_load_fault_first_e8_nf6: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd0 && inst[86:84] == 3'd5 && !inst[83] && inst[82:81] == 2'd0 && inst[80] && inst[79:75] == 5'd16 && inst[69:67] == 3'd0 && inst[66:62] == 5'd16 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_load_fault_first_e8_nf7; four shared preconditions now above.
  coral_local_accept_load_fault_first_e8_nf7: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd0 && inst[86:84] == 3'd6 && !inst[83] && inst[82:81] == 2'd0 && inst[80] && inst[79:75] == 5'd16 && inst[69:67] == 3'd0 && inst[66:62] == 5'd16 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_load_fault_first_e8_nf8; four shared preconditions now above.
  coral_local_accept_load_fault_first_e8_nf8: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd0 && inst[86:84] == 3'd7 && !inst[83] && inst[82:81] == 2'd0 && inst[80] && inst[79:75] == 5'd16 && inst[69:67] == 3'd0 && inst[66:62] == 5'd16 && inst[8:6] == 3'd0 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_load_fault_first_e16_nf1; four shared preconditions now above.
  coral_local_accept_load_fault_first_e16_nf1: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd0 && inst[86:84] == 3'd0 && !inst[83] && inst[82:81] == 2'd0 && inst[80] && inst[79:75] == 5'd16 && inst[69:67] == 3'd5 && inst[66:62] == 5'd16 && inst[8:6] == 3'd1 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_load_fault_first_e16_nf2; four shared preconditions now above.
  coral_local_accept_load_fault_first_e16_nf2: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd0 && inst[86:84] == 3'd1 && !inst[83] && inst[82:81] == 2'd0 && inst[80] && inst[79:75] == 5'd16 && inst[69:67] == 3'd5 && inst[66:62] == 5'd16 && inst[8:6] == 3'd1 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_load_fault_first_e16_nf3; four shared preconditions now above.
  coral_local_accept_load_fault_first_e16_nf3: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd0 && inst[86:84] == 3'd2 && !inst[83] && inst[82:81] == 2'd0 && inst[80] && inst[79:75] == 5'd16 && inst[69:67] == 3'd5 && inst[66:62] == 5'd16 && inst[8:6] == 3'd1 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_load_fault_first_e16_nf4; four shared preconditions now above.
  coral_local_accept_load_fault_first_e16_nf4: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd0 && inst[86:84] == 3'd3 && !inst[83] && inst[82:81] == 2'd0 && inst[80] && inst[79:75] == 5'd16 && inst[69:67] == 3'd5 && inst[66:62] == 5'd16 && inst[8:6] == 3'd1 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_load_fault_first_e16_nf5; four shared preconditions now above.
  coral_local_accept_load_fault_first_e16_nf5: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd0 && inst[86:84] == 3'd4 && !inst[83] && inst[82:81] == 2'd0 && inst[80] && inst[79:75] == 5'd16 && inst[69:67] == 3'd5 && inst[66:62] == 5'd16 && inst[8:6] == 3'd1 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_load_fault_first_e16_nf6; four shared preconditions now above.
  coral_local_accept_load_fault_first_e16_nf6: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd0 && inst[86:84] == 3'd5 && !inst[83] && inst[82:81] == 2'd0 && inst[80] && inst[79:75] == 5'd16 && inst[69:67] == 3'd5 && inst[66:62] == 5'd16 && inst[8:6] == 3'd1 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_load_fault_first_e16_nf7; four shared preconditions now above.
  coral_local_accept_load_fault_first_e16_nf7: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd0 && inst[86:84] == 3'd6 && !inst[83] && inst[82:81] == 2'd0 && inst[80] && inst[79:75] == 5'd16 && inst[69:67] == 3'd5 && inst[66:62] == 5'd16 && inst[8:6] == 3'd1 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_load_fault_first_e16_nf8; four shared preconditions now above.
  coral_local_accept_load_fault_first_e16_nf8: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd0 && inst[86:84] == 3'd7 && !inst[83] && inst[82:81] == 2'd0 && inst[80] && inst[79:75] == 5'd16 && inst[69:67] == 3'd5 && inst[66:62] == 5'd16 && inst[8:6] == 3'd1 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_load_fault_first_e32_nf1; four shared preconditions now above.
  coral_local_accept_load_fault_first_e32_nf1: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd0 && inst[86:84] == 3'd0 && !inst[83] && inst[82:81] == 2'd0 && inst[80] && inst[79:75] == 5'd16 && inst[69:67] == 3'd6 && inst[66:62] == 5'd16 && inst[8:6] == 3'd2 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_load_fault_first_e32_nf2; four shared preconditions now above.
  coral_local_accept_load_fault_first_e32_nf2: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd0 && inst[86:84] == 3'd1 && !inst[83] && inst[82:81] == 2'd0 && inst[80] && inst[79:75] == 5'd16 && inst[69:67] == 3'd6 && inst[66:62] == 5'd16 && inst[8:6] == 3'd2 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_load_fault_first_e32_nf3; four shared preconditions now above.
  coral_local_accept_load_fault_first_e32_nf3: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd0 && inst[86:84] == 3'd2 && !inst[83] && inst[82:81] == 2'd0 && inst[80] && inst[79:75] == 5'd16 && inst[69:67] == 3'd6 && inst[66:62] == 5'd16 && inst[8:6] == 3'd2 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_load_fault_first_e32_nf4; four shared preconditions now above.
  coral_local_accept_load_fault_first_e32_nf4: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd0 && inst[86:84] == 3'd3 && !inst[83] && inst[82:81] == 2'd0 && inst[80] && inst[79:75] == 5'd16 && inst[69:67] == 3'd6 && inst[66:62] == 5'd16 && inst[8:6] == 3'd2 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_load_fault_first_e32_nf5; four shared preconditions now above.
  coral_local_accept_load_fault_first_e32_nf5: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd0 && inst[86:84] == 3'd4 && !inst[83] && inst[82:81] == 2'd0 && inst[80] && inst[79:75] == 5'd16 && inst[69:67] == 3'd6 && inst[66:62] == 5'd16 && inst[8:6] == 3'd2 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_load_fault_first_e32_nf6; four shared preconditions now above.
  coral_local_accept_load_fault_first_e32_nf6: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd0 && inst[86:84] == 3'd5 && !inst[83] && inst[82:81] == 2'd0 && inst[80] && inst[79:75] == 5'd16 && inst[69:67] == 3'd6 && inst[66:62] == 5'd16 && inst[8:6] == 3'd2 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_load_fault_first_e32_nf7; four shared preconditions now above.
  coral_local_accept_load_fault_first_e32_nf7: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd0 && inst[86:84] == 3'd6 && !inst[83] && inst[82:81] == 2'd0 && inst[80] && inst[79:75] == 5'd16 && inst[69:67] == 3'd6 && inst[66:62] == 5'd16 && inst[8:6] == 3'd2 |-> u_dut.lcmd_valid_lsu);
  // Existing acceptance requirement: rvv_rules_accept_load_fault_first_e32_nf8; four shared preconditions now above.
  coral_local_accept_load_fault_first_e32_nf8: assert property (@(posedge clk) u_dut.valid_lsu && inst[88:87] == 2'd0 && inst[86:84] == 3'd7 && !inst[83] && inst[82:81] == 2'd0 && inst[80] && inst[79:75] == 5'd16 && inst[69:67] == 3'd6 && inst[66:62] == 5'd16 && inst[8:6] == 3'd2 |-> u_dut.lcmd_valid_lsu);
  // RVV v1.0 vadd: same instruction/form at SEW=16, ELEN=32; no width-changing operation.
  coral_local_accept_vadd_0_e16: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd0 && inst[86:81] == 6'd0 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd1 |-> u_dut.lcmd_valid_ari);
  // RVV v1.0 vadd: same instruction/form at SEW=32, ELEN=32; no width-changing operation.
  coral_local_accept_vadd_0_e32: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd0 && inst[86:81] == 6'd0 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd2 |-> u_dut.lcmd_valid_ari);
  // RVV v1.0 vadd: same instruction/form at SEW=16, ELEN=32; no width-changing operation.
  coral_local_accept_vadd_4_e16: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd4 && inst[86:81] == 6'd0 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd1 |-> u_dut.lcmd_valid_ari);
  // RVV v1.0 vadd: same instruction/form at SEW=32, ELEN=32; no width-changing operation.
  coral_local_accept_vadd_4_e32: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd4 && inst[86:81] == 6'd0 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd2 |-> u_dut.lcmd_valid_ari);
  // RVV v1.0 vadd: same instruction/form at SEW=16, ELEN=32; no width-changing operation.
  coral_local_accept_vadd_3_e16: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd3 && inst[86:81] == 6'd0 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd1 && inst[66:62] == 5'd24 && inst[8:6] == 3'd1 |-> u_dut.lcmd_valid_ari);
  // RVV v1.0 vadd: same instruction/form at SEW=32, ELEN=32; no width-changing operation.
  coral_local_accept_vadd_3_e32: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd3 && inst[86:81] == 6'd0 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd1 && inst[66:62] == 5'd24 && inst[8:6] == 3'd2 |-> u_dut.lcmd_valid_ari);
  // RVV v1.0 vsub: same instruction/form at SEW=16, ELEN=32; no width-changing operation.
  coral_local_accept_vsub_0_e16: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd0 && inst[86:81] == 6'd2 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd1 |-> u_dut.lcmd_valid_ari);
  // RVV v1.0 vsub: same instruction/form at SEW=32, ELEN=32; no width-changing operation.
  coral_local_accept_vsub_0_e32: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd0 && inst[86:81] == 6'd2 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd2 |-> u_dut.lcmd_valid_ari);
  // RVV v1.0 vsub: same instruction/form at SEW=16, ELEN=32; no width-changing operation.
  coral_local_accept_vsub_4_e16: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd4 && inst[86:81] == 6'd2 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd1 |-> u_dut.lcmd_valid_ari);
  // RVV v1.0 vsub: same instruction/form at SEW=32, ELEN=32; no width-changing operation.
  coral_local_accept_vsub_4_e32: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd4 && inst[86:81] == 6'd2 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd2 |-> u_dut.lcmd_valid_ari);
  // RVV v1.0 vrsub: same instruction/form at SEW=16, ELEN=32; no width-changing operation.
  coral_local_accept_vrsub_4_e16: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd4 && inst[86:81] == 6'd3 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd1 |-> u_dut.lcmd_valid_ari);
  // RVV v1.0 vrsub: same instruction/form at SEW=32, ELEN=32; no width-changing operation.
  coral_local_accept_vrsub_4_e32: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd4 && inst[86:81] == 6'd3 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd2 |-> u_dut.lcmd_valid_ari);
  // RVV v1.0 vrsub: same instruction/form at SEW=16, ELEN=32; no width-changing operation.
  coral_local_accept_vrsub_3_e16: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd3 && inst[86:81] == 6'd3 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd1 && inst[66:62] == 5'd24 && inst[8:6] == 3'd1 |-> u_dut.lcmd_valid_ari);
  // RVV v1.0 vrsub: same instruction/form at SEW=32, ELEN=32; no width-changing operation.
  coral_local_accept_vrsub_3_e32: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd3 && inst[86:81] == 6'd3 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd1 && inst[66:62] == 5'd24 && inst[8:6] == 3'd2 |-> u_dut.lcmd_valid_ari);
  // RVV v1.0 vminu: same instruction/form at SEW=16, ELEN=32; no width-changing operation.
  coral_local_accept_vminu_0_e16: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd0 && inst[86:81] == 6'd4 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd1 |-> u_dut.lcmd_valid_ari);
  // RVV v1.0 vminu: same instruction/form at SEW=32, ELEN=32; no width-changing operation.
  coral_local_accept_vminu_0_e32: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd0 && inst[86:81] == 6'd4 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd2 |-> u_dut.lcmd_valid_ari);
  // RVV v1.0 vminu: same instruction/form at SEW=16, ELEN=32; no width-changing operation.
  coral_local_accept_vminu_4_e16: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd4 && inst[86:81] == 6'd4 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd1 |-> u_dut.lcmd_valid_ari);
  // RVV v1.0 vminu: same instruction/form at SEW=32, ELEN=32; no width-changing operation.
  coral_local_accept_vminu_4_e32: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd4 && inst[86:81] == 6'd4 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd2 |-> u_dut.lcmd_valid_ari);
  // RVV v1.0 vmin: same instruction/form at SEW=16, ELEN=32; no width-changing operation.
  coral_local_accept_vmin_0_e16: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd0 && inst[86:81] == 6'd5 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd1 |-> u_dut.lcmd_valid_ari);
  // RVV v1.0 vmin: same instruction/form at SEW=32, ELEN=32; no width-changing operation.
  coral_local_accept_vmin_0_e32: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd0 && inst[86:81] == 6'd5 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd2 |-> u_dut.lcmd_valid_ari);
  // RVV v1.0 vmin: same instruction/form at SEW=16, ELEN=32; no width-changing operation.
  coral_local_accept_vmin_4_e16: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd4 && inst[86:81] == 6'd5 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd1 |-> u_dut.lcmd_valid_ari);
  // RVV v1.0 vmin: same instruction/form at SEW=32, ELEN=32; no width-changing operation.
  coral_local_accept_vmin_4_e32: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd4 && inst[86:81] == 6'd5 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd2 |-> u_dut.lcmd_valid_ari);
  // RVV v1.0 vmaxu: same instruction/form at SEW=16, ELEN=32; no width-changing operation.
  coral_local_accept_vmaxu_0_e16: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd0 && inst[86:81] == 6'd6 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd1 |-> u_dut.lcmd_valid_ari);
  // RVV v1.0 vmaxu: same instruction/form at SEW=32, ELEN=32; no width-changing operation.
  coral_local_accept_vmaxu_0_e32: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd0 && inst[86:81] == 6'd6 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd2 |-> u_dut.lcmd_valid_ari);
  // RVV v1.0 vmaxu: same instruction/form at SEW=16, ELEN=32; no width-changing operation.
  coral_local_accept_vmaxu_4_e16: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd4 && inst[86:81] == 6'd6 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd1 |-> u_dut.lcmd_valid_ari);
  // RVV v1.0 vmaxu: same instruction/form at SEW=32, ELEN=32; no width-changing operation.
  coral_local_accept_vmaxu_4_e32: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd4 && inst[86:81] == 6'd6 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd2 |-> u_dut.lcmd_valid_ari);
  // RVV v1.0 vmax: same instruction/form at SEW=16, ELEN=32; no width-changing operation.
  coral_local_accept_vmax_0_e16: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd0 && inst[86:81] == 6'd7 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd1 |-> u_dut.lcmd_valid_ari);
  // RVV v1.0 vmax: same instruction/form at SEW=32, ELEN=32; no width-changing operation.
  coral_local_accept_vmax_0_e32: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd0 && inst[86:81] == 6'd7 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd2 |-> u_dut.lcmd_valid_ari);
  // RVV v1.0 vmax: same instruction/form at SEW=16, ELEN=32; no width-changing operation.
  coral_local_accept_vmax_4_e16: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd4 && inst[86:81] == 6'd7 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd1 |-> u_dut.lcmd_valid_ari);
  // RVV v1.0 vmax: same instruction/form at SEW=32, ELEN=32; no width-changing operation.
  coral_local_accept_vmax_4_e32: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd4 && inst[86:81] == 6'd7 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd2 |-> u_dut.lcmd_valid_ari);
  // RVV v1.0 vaaddu: same instruction/form at SEW=16, ELEN=32; no width-changing operation.
  coral_local_accept_vaaddu_2_e16: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd2 && inst[86:81] == 6'd8 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd1 |-> u_dut.lcmd_valid_ari);
  // RVV v1.0 vaaddu: same instruction/form at SEW=32, ELEN=32; no width-changing operation.
  coral_local_accept_vaaddu_2_e32: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd2 && inst[86:81] == 6'd8 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd2 |-> u_dut.lcmd_valid_ari);
  // RVV v1.0 vaaddu: same instruction/form at SEW=16, ELEN=32; no width-changing operation.
  coral_local_accept_vaaddu_6_e16: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd6 && inst[86:81] == 6'd8 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd1 |-> u_dut.lcmd_valid_ari);
  // RVV v1.0 vaaddu: same instruction/form at SEW=32, ELEN=32; no width-changing operation.
  coral_local_accept_vaaddu_6_e32: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd6 && inst[86:81] == 6'd8 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd2 |-> u_dut.lcmd_valid_ari);
  // RVV v1.0 vand: same instruction/form at SEW=16, ELEN=32; no width-changing operation.
  coral_local_accept_vand_0_e16: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd0 && inst[86:81] == 6'd9 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd1 |-> u_dut.lcmd_valid_ari);
  // RVV v1.0 vand: same instruction/form at SEW=32, ELEN=32; no width-changing operation.
  coral_local_accept_vand_0_e32: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd0 && inst[86:81] == 6'd9 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd2 |-> u_dut.lcmd_valid_ari);
  // RVV v1.0 vand: same instruction/form at SEW=16, ELEN=32; no width-changing operation.
  coral_local_accept_vand_4_e16: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd4 && inst[86:81] == 6'd9 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd1 |-> u_dut.lcmd_valid_ari);
  // RVV v1.0 vand: same instruction/form at SEW=32, ELEN=32; no width-changing operation.
  coral_local_accept_vand_4_e32: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd4 && inst[86:81] == 6'd9 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd2 |-> u_dut.lcmd_valid_ari);
  // RVV v1.0 vand: same instruction/form at SEW=16, ELEN=32; no width-changing operation.
  coral_local_accept_vand_3_e16: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd3 && inst[86:81] == 6'd9 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd1 && inst[66:62] == 5'd24 && inst[8:6] == 3'd1 |-> u_dut.lcmd_valid_ari);
  // RVV v1.0 vand: same instruction/form at SEW=32, ELEN=32; no width-changing operation.
  coral_local_accept_vand_3_e32: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd3 && inst[86:81] == 6'd9 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd1 && inst[66:62] == 5'd24 && inst[8:6] == 3'd2 |-> u_dut.lcmd_valid_ari);
  // RVV v1.0 vaadd: same instruction/form at SEW=16, ELEN=32; no width-changing operation.
  coral_local_accept_vaadd_2_e16: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd2 && inst[86:81] == 6'd9 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd1 |-> u_dut.lcmd_valid_ari);
  // RVV v1.0 vaadd: same instruction/form at SEW=32, ELEN=32; no width-changing operation.
  coral_local_accept_vaadd_2_e32: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd2 && inst[86:81] == 6'd9 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd2 |-> u_dut.lcmd_valid_ari);
  // RVV v1.0 vaadd: same instruction/form at SEW=16, ELEN=32; no width-changing operation.
  coral_local_accept_vaadd_6_e16: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd6 && inst[86:81] == 6'd9 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd1 |-> u_dut.lcmd_valid_ari);
  // RVV v1.0 vaadd: same instruction/form at SEW=32, ELEN=32; no width-changing operation.
  coral_local_accept_vaadd_6_e32: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd6 && inst[86:81] == 6'd9 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd2 |-> u_dut.lcmd_valid_ari);
  // RVV v1.0 vor: same instruction/form at SEW=16, ELEN=32; no width-changing operation.
  coral_local_accept_vor_0_e16: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd0 && inst[86:81] == 6'd10 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd1 |-> u_dut.lcmd_valid_ari);
  // RVV v1.0 vor: same instruction/form at SEW=32, ELEN=32; no width-changing operation.
  coral_local_accept_vor_0_e32: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd0 && inst[86:81] == 6'd10 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd2 |-> u_dut.lcmd_valid_ari);
  // RVV v1.0 vor: same instruction/form at SEW=16, ELEN=32; no width-changing operation.
  coral_local_accept_vor_4_e16: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd4 && inst[86:81] == 6'd10 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd1 |-> u_dut.lcmd_valid_ari);
  // RVV v1.0 vor: same instruction/form at SEW=32, ELEN=32; no width-changing operation.
  coral_local_accept_vor_4_e32: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd4 && inst[86:81] == 6'd10 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd2 |-> u_dut.lcmd_valid_ari);
  // RVV v1.0 vor: same instruction/form at SEW=16, ELEN=32; no width-changing operation.
  coral_local_accept_vor_3_e16: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd3 && inst[86:81] == 6'd10 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd1 && inst[66:62] == 5'd24 && inst[8:6] == 3'd1 |-> u_dut.lcmd_valid_ari);
  // RVV v1.0 vor: same instruction/form at SEW=32, ELEN=32; no width-changing operation.
  coral_local_accept_vor_3_e32: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd3 && inst[86:81] == 6'd10 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd1 && inst[66:62] == 5'd24 && inst[8:6] == 3'd2 |-> u_dut.lcmd_valid_ari);
  // RVV v1.0 vasubu: same instruction/form at SEW=16, ELEN=32; no width-changing operation.
  coral_local_accept_vasubu_2_e16: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd2 && inst[86:81] == 6'd10 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd1 |-> u_dut.lcmd_valid_ari);
  // RVV v1.0 vasubu: same instruction/form at SEW=32, ELEN=32; no width-changing operation.
  coral_local_accept_vasubu_2_e32: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd2 && inst[86:81] == 6'd10 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd2 |-> u_dut.lcmd_valid_ari);
  // RVV v1.0 vasubu: same instruction/form at SEW=16, ELEN=32; no width-changing operation.
  coral_local_accept_vasubu_6_e16: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd6 && inst[86:81] == 6'd10 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd1 |-> u_dut.lcmd_valid_ari);
  // RVV v1.0 vasubu: same instruction/form at SEW=32, ELEN=32; no width-changing operation.
  coral_local_accept_vasubu_6_e32: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd6 && inst[86:81] == 6'd10 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd2 |-> u_dut.lcmd_valid_ari);
  // RVV v1.0 vxor: same instruction/form at SEW=16, ELEN=32; no width-changing operation.
  coral_local_accept_vxor_0_e16: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd0 && inst[86:81] == 6'd11 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd1 |-> u_dut.lcmd_valid_ari);
  // RVV v1.0 vxor: same instruction/form at SEW=32, ELEN=32; no width-changing operation.
  coral_local_accept_vxor_0_e32: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd0 && inst[86:81] == 6'd11 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd2 |-> u_dut.lcmd_valid_ari);
  // RVV v1.0 vxor: same instruction/form at SEW=16, ELEN=32; no width-changing operation.
  coral_local_accept_vxor_4_e16: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd4 && inst[86:81] == 6'd11 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd1 |-> u_dut.lcmd_valid_ari);
  // RVV v1.0 vxor: same instruction/form at SEW=32, ELEN=32; no width-changing operation.
  coral_local_accept_vxor_4_e32: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd4 && inst[86:81] == 6'd11 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd2 |-> u_dut.lcmd_valid_ari);
  // RVV v1.0 vxor: same instruction/form at SEW=16, ELEN=32; no width-changing operation.
  coral_local_accept_vxor_3_e16: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd3 && inst[86:81] == 6'd11 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd1 && inst[66:62] == 5'd24 && inst[8:6] == 3'd1 |-> u_dut.lcmd_valid_ari);
  // RVV v1.0 vxor: same instruction/form at SEW=32, ELEN=32; no width-changing operation.
  coral_local_accept_vxor_3_e32: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd3 && inst[86:81] == 6'd11 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd1 && inst[66:62] == 5'd24 && inst[8:6] == 3'd2 |-> u_dut.lcmd_valid_ari);
  // RVV v1.0 vasub: same instruction/form at SEW=16, ELEN=32; no width-changing operation.
  coral_local_accept_vasub_2_e16: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd2 && inst[86:81] == 6'd11 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd1 |-> u_dut.lcmd_valid_ari);
  // RVV v1.0 vasub: same instruction/form at SEW=32, ELEN=32; no width-changing operation.
  coral_local_accept_vasub_2_e32: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd2 && inst[86:81] == 6'd11 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd2 |-> u_dut.lcmd_valid_ari);
  // RVV v1.0 vasub: same instruction/form at SEW=16, ELEN=32; no width-changing operation.
  coral_local_accept_vasub_6_e16: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd6 && inst[86:81] == 6'd11 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd1 |-> u_dut.lcmd_valid_ari);
  // RVV v1.0 vasub: same instruction/form at SEW=32, ELEN=32; no width-changing operation.
  coral_local_accept_vasub_6_e32: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd6 && inst[86:81] == 6'd11 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd2 |-> u_dut.lcmd_valid_ari);
  // RVV v1.0 vsaddu: same instruction/form at SEW=16, ELEN=32; no width-changing operation.
  coral_local_accept_vsaddu_0_e16: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd0 && inst[86:81] == 6'd32 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd1 |-> u_dut.lcmd_valid_ari);
  // RVV v1.0 vsaddu: same instruction/form at SEW=32, ELEN=32; no width-changing operation.
  coral_local_accept_vsaddu_0_e32: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd0 && inst[86:81] == 6'd32 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd2 |-> u_dut.lcmd_valid_ari);
  // RVV v1.0 vsaddu: same instruction/form at SEW=16, ELEN=32; no width-changing operation.
  coral_local_accept_vsaddu_4_e16: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd4 && inst[86:81] == 6'd32 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd1 |-> u_dut.lcmd_valid_ari);
  // RVV v1.0 vsaddu: same instruction/form at SEW=32, ELEN=32; no width-changing operation.
  coral_local_accept_vsaddu_4_e32: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd4 && inst[86:81] == 6'd32 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd2 |-> u_dut.lcmd_valid_ari);
  // RVV v1.0 vsaddu: same instruction/form at SEW=16, ELEN=32; no width-changing operation.
  coral_local_accept_vsaddu_3_e16: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd3 && inst[86:81] == 6'd32 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd1 && inst[66:62] == 5'd24 && inst[8:6] == 3'd1 |-> u_dut.lcmd_valid_ari);
  // RVV v1.0 vsaddu: same instruction/form at SEW=32, ELEN=32; no width-changing operation.
  coral_local_accept_vsaddu_3_e32: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd3 && inst[86:81] == 6'd32 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd1 && inst[66:62] == 5'd24 && inst[8:6] == 3'd2 |-> u_dut.lcmd_valid_ari);
  // RVV v1.0 vsadd: same instruction/form at SEW=16, ELEN=32; no width-changing operation.
  coral_local_accept_vsadd_0_e16: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd0 && inst[86:81] == 6'd33 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd1 |-> u_dut.lcmd_valid_ari);
  // RVV v1.0 vsadd: same instruction/form at SEW=32, ELEN=32; no width-changing operation.
  coral_local_accept_vsadd_0_e32: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd0 && inst[86:81] == 6'd33 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd2 |-> u_dut.lcmd_valid_ari);
  // RVV v1.0 vsadd: same instruction/form at SEW=16, ELEN=32; no width-changing operation.
  coral_local_accept_vsadd_4_e16: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd4 && inst[86:81] == 6'd33 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd1 |-> u_dut.lcmd_valid_ari);
  // RVV v1.0 vsadd: same instruction/form at SEW=32, ELEN=32; no width-changing operation.
  coral_local_accept_vsadd_4_e32: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd4 && inst[86:81] == 6'd33 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd2 |-> u_dut.lcmd_valid_ari);
  // RVV v1.0 vsadd: same instruction/form at SEW=16, ELEN=32; no width-changing operation.
  coral_local_accept_vsadd_3_e16: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd3 && inst[86:81] == 6'd33 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd1 && inst[66:62] == 5'd24 && inst[8:6] == 3'd1 |-> u_dut.lcmd_valid_ari);
  // RVV v1.0 vsadd: same instruction/form at SEW=32, ELEN=32; no width-changing operation.
  coral_local_accept_vsadd_3_e32: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd3 && inst[86:81] == 6'd33 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd1 && inst[66:62] == 5'd24 && inst[8:6] == 3'd2 |-> u_dut.lcmd_valid_ari);
  // RVV v1.0 vssubu: same instruction/form at SEW=16, ELEN=32; no width-changing operation.
  coral_local_accept_vssubu_0_e16: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd0 && inst[86:81] == 6'd34 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd1 |-> u_dut.lcmd_valid_ari);
  // RVV v1.0 vssubu: same instruction/form at SEW=32, ELEN=32; no width-changing operation.
  coral_local_accept_vssubu_0_e32: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd0 && inst[86:81] == 6'd34 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd2 |-> u_dut.lcmd_valid_ari);
  // RVV v1.0 vssubu: same instruction/form at SEW=16, ELEN=32; no width-changing operation.
  coral_local_accept_vssubu_4_e16: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd4 && inst[86:81] == 6'd34 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd1 |-> u_dut.lcmd_valid_ari);
  // RVV v1.0 vssubu: same instruction/form at SEW=32, ELEN=32; no width-changing operation.
  coral_local_accept_vssubu_4_e32: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd4 && inst[86:81] == 6'd34 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd2 |-> u_dut.lcmd_valid_ari);
  // RVV v1.0 vssub: same instruction/form at SEW=16, ELEN=32; no width-changing operation.
  coral_local_accept_vssub_0_e16: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd0 && inst[86:81] == 6'd35 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd1 |-> u_dut.lcmd_valid_ari);
  // RVV v1.0 vssub: same instruction/form at SEW=32, ELEN=32; no width-changing operation.
  coral_local_accept_vssub_0_e32: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd0 && inst[86:81] == 6'd35 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd2 |-> u_dut.lcmd_valid_ari);
  // RVV v1.0 vssub: same instruction/form at SEW=16, ELEN=32; no width-changing operation.
  coral_local_accept_vssub_4_e16: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd4 && inst[86:81] == 6'd35 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd1 |-> u_dut.lcmd_valid_ari);
  // RVV v1.0 vssub: same instruction/form at SEW=32, ELEN=32; no width-changing operation.
  coral_local_accept_vssub_4_e32: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd4 && inst[86:81] == 6'd35 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd2 |-> u_dut.lcmd_valid_ari);
  // RVV v1.0 vsll: same instruction/form at SEW=16, ELEN=32; no width-changing operation.
  coral_local_accept_vsll_0_e16: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd0 && inst[86:81] == 6'd37 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd1 |-> u_dut.lcmd_valid_ari);
  // RVV v1.0 vsll: same instruction/form at SEW=32, ELEN=32; no width-changing operation.
  coral_local_accept_vsll_0_e32: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd0 && inst[86:81] == 6'd37 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd2 |-> u_dut.lcmd_valid_ari);
  // RVV v1.0 vsll: same instruction/form at SEW=16, ELEN=32; no width-changing operation.
  coral_local_accept_vsll_4_e16: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd4 && inst[86:81] == 6'd37 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd1 |-> u_dut.lcmd_valid_ari);
  // RVV v1.0 vsll: same instruction/form at SEW=32, ELEN=32; no width-changing operation.
  coral_local_accept_vsll_4_e32: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd4 && inst[86:81] == 6'd37 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd2 |-> u_dut.lcmd_valid_ari);
  // RVV v1.0 vsll: same instruction/form at SEW=16, ELEN=32; no width-changing operation.
  coral_local_accept_vsll_3_e16: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd3 && inst[86:81] == 6'd37 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd1 && inst[66:62] == 5'd24 && inst[8:6] == 3'd1 |-> u_dut.lcmd_valid_ari);
  // RVV v1.0 vsll: same instruction/form at SEW=32, ELEN=32; no width-changing operation.
  coral_local_accept_vsll_3_e32: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd3 && inst[86:81] == 6'd37 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd1 && inst[66:62] == 5'd24 && inst[8:6] == 3'd2 |-> u_dut.lcmd_valid_ari);
  // RVV v1.0 vsrl: same instruction/form at SEW=16, ELEN=32; no width-changing operation.
  coral_local_accept_vsrl_0_e16: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd0 && inst[86:81] == 6'd40 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd1 |-> u_dut.lcmd_valid_ari);
  // RVV v1.0 vsrl: same instruction/form at SEW=32, ELEN=32; no width-changing operation.
  coral_local_accept_vsrl_0_e32: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd0 && inst[86:81] == 6'd40 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd2 |-> u_dut.lcmd_valid_ari);
  // RVV v1.0 vsrl: same instruction/form at SEW=16, ELEN=32; no width-changing operation.
  coral_local_accept_vsrl_4_e16: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd4 && inst[86:81] == 6'd40 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd1 |-> u_dut.lcmd_valid_ari);
  // RVV v1.0 vsrl: same instruction/form at SEW=32, ELEN=32; no width-changing operation.
  coral_local_accept_vsrl_4_e32: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd4 && inst[86:81] == 6'd40 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd2 |-> u_dut.lcmd_valid_ari);
  // RVV v1.0 vsrl: same instruction/form at SEW=16, ELEN=32; no width-changing operation.
  coral_local_accept_vsrl_3_e16: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd3 && inst[86:81] == 6'd40 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd1 && inst[66:62] == 5'd24 && inst[8:6] == 3'd1 |-> u_dut.lcmd_valid_ari);
  // RVV v1.0 vsrl: same instruction/form at SEW=32, ELEN=32; no width-changing operation.
  coral_local_accept_vsrl_3_e32: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd3 && inst[86:81] == 6'd40 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd1 && inst[66:62] == 5'd24 && inst[8:6] == 3'd2 |-> u_dut.lcmd_valid_ari);
  // RVV v1.0 vsra: same instruction/form at SEW=16, ELEN=32; no width-changing operation.
  coral_local_accept_vsra_0_e16: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd0 && inst[86:81] == 6'd41 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd1 |-> u_dut.lcmd_valid_ari);
  // RVV v1.0 vsra: same instruction/form at SEW=32, ELEN=32; no width-changing operation.
  coral_local_accept_vsra_0_e32: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd0 && inst[86:81] == 6'd41 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd2 |-> u_dut.lcmd_valid_ari);
  // RVV v1.0 vsra: same instruction/form at SEW=16, ELEN=32; no width-changing operation.
  coral_local_accept_vsra_4_e16: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd4 && inst[86:81] == 6'd41 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd1 |-> u_dut.lcmd_valid_ari);
  // RVV v1.0 vsra: same instruction/form at SEW=32, ELEN=32; no width-changing operation.
  coral_local_accept_vsra_4_e32: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd4 && inst[86:81] == 6'd41 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && inst[8:6] == 3'd2 |-> u_dut.lcmd_valid_ari);
  // RVV v1.0 vsra: same instruction/form at SEW=16, ELEN=32; no width-changing operation.
  coral_local_accept_vsra_3_e16: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd3 && inst[86:81] == 6'd41 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd1 && inst[66:62] == 5'd24 && inst[8:6] == 3'd1 |-> u_dut.lcmd_valid_ari);
  // RVV v1.0 vsra: same instruction/form at SEW=32, ELEN=32; no width-changing operation.
  coral_local_accept_vsra_3_e32: assert property (@(posedge clk) u_dut.valid_ari && inst[88:87] == 2'd2 && inst[69:67] == 3'd3 && inst[86:81] == 6'd41 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd1 && inst[66:62] == 5'd24 && inst[8:6] == 3'd2 |-> u_dut.lcmd_valid_ari);
endmodule
