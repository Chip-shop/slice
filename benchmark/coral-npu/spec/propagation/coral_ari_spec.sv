// Independently rooted actual ari module; see experiment/propagation-expansion-20261103/coral/README.md.
module coral_ari_spec(input logic clk, input logic inst_valid, input logic [88:0] inst, output logic lcmd_valid, output logic [136:0] lcmd);
  \rvv_backend_decode_unit_ari$RvvCore.backend.u_decode_de1.DECODE_UNIT[0].u_decode_unit.u_ari_decode  u_dut (
    .inst_valid(inst_valid),
    .inst(inst),
    .lcmd_valid(lcmd_valid),
    .lcmd(lcmd));
  // Original rvvcore_spec.sv:3545; re-rooted source identity.
  rvvcore_decode_map_vminu: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b000 && inst[86:81] == 6'b000100 && lcmd_valid |-> lcmd[41:39] == (inst[8:6] + 3'd2) && lcmd[44:42] == (inst[8:6] + 3'd2));
  // Original rvvcore_spec.sv:3564; re-rooted source identity.
  rvvcore_decode_lcmd_needs_inst: assert property (@(posedge clk) lcmd_valid |-> inst_valid);
  // Original rvvcore_spec.sv:3824; re-rooted source identity.
  rvvcore_decode_map_vadd: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b000 && inst[86:81] == 6'b000000 && lcmd_valid |-> lcmd[41:39] == (inst[8:6] + 3'd2) && lcmd[44:42] == (inst[8:6] + 3'd2));
  // Original rvvcore_spec.sv:3837; re-rooted source identity.
  rvvcore_decode_map_vsub: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b000 && inst[86:81] == 6'b000010 && lcmd_valid |-> lcmd[41:39] == (inst[8:6] + 3'd2) && lcmd[44:42] == (inst[8:6] + 3'd2));
  // Original rvvcore_spec.sv:3855; re-rooted source identity.
  rvvcore_decode_map_vmin: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b000 && inst[86:81] == 6'b000101 && lcmd_valid |-> lcmd[41:39] == (inst[8:6] + 3'd2) && lcmd[44:42] == (inst[8:6] + 3'd2));
  // Original rvvcore_spec.sv:3868; re-rooted source identity.
  rvvcore_decode_map_vmaxu: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b000 && inst[86:81] == 6'b000110 && lcmd_valid |-> lcmd[41:39] == (inst[8:6] + 3'd2) && lcmd[44:42] == (inst[8:6] + 3'd2));
  // Original rvvcore_spec.sv:3881; re-rooted source identity.
  rvvcore_decode_map_vmax: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b000 && inst[86:81] == 6'b000111 && lcmd_valid |-> lcmd[41:39] == (inst[8:6] + 3'd2) && lcmd[44:42] == (inst[8:6] + 3'd2));
  // Original rvvcore_spec.sv:3894; re-rooted source identity.
  rvvcore_decode_map_vand: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b000 && inst[86:81] == 6'b001001 && lcmd_valid |-> lcmd[41:39] == (inst[8:6] + 3'd2) && lcmd[44:42] == (inst[8:6] + 3'd2));
  // Original rvvcore_spec.sv:3907; re-rooted source identity.
  rvvcore_decode_map_vor: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b000 && inst[86:81] == 6'b001010 && lcmd_valid |-> lcmd[41:39] == (inst[8:6] + 3'd2) && lcmd[44:42] == (inst[8:6] + 3'd2));
  // Original rvvcore_spec.sv:3920; re-rooted source identity.
  rvvcore_decode_map_vxor: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b000 && inst[86:81] == 6'b001011 && lcmd_valid |-> lcmd[41:39] == (inst[8:6] + 3'd2) && lcmd[44:42] == (inst[8:6] + 3'd2));
  // Original rvvcore_spec.sv:3933; re-rooted source identity.
  rvvcore_decode_map_vadc: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b000 && inst[86:81] == 6'b010000 && lcmd_valid |-> lcmd[41:39] == (inst[8:6] + 3'd2) && lcmd[44:42] == (inst[8:6] + 3'd2));
  // Original rvvcore_spec.sv:3946; re-rooted source identity.
  rvvcore_decode_map_vsbc: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b000 && inst[86:81] == 6'b010010 && lcmd_valid |-> lcmd[41:39] == (inst[8:6] + 3'd2) && lcmd[44:42] == (inst[8:6] + 3'd2));
  // Original rvvcore_spec.sv:3963; re-rooted source identity.
  rvvcore_decode_map_vmerge_vmv: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b000 && inst[86:81] == 6'b010111 && lcmd_valid |-> lcmd[41:39] == (inst[8:6] + 3'd2));
  // Original rvvcore_spec.sv:3974; re-rooted source identity.
  rvvcore_decode_map_vsaddu: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b000 && inst[86:81] == 6'b100000 && lcmd_valid |-> lcmd[41:39] == (inst[8:6] + 3'd2) && lcmd[44:42] == (inst[8:6] + 3'd2));
  // Original rvvcore_spec.sv:3987; re-rooted source identity.
  rvvcore_decode_map_vsadd: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b000 && inst[86:81] == 6'b100001 && lcmd_valid |-> lcmd[41:39] == (inst[8:6] + 3'd2) && lcmd[44:42] == (inst[8:6] + 3'd2));
  // Original rvvcore_spec.sv:4000; re-rooted source identity.
  rvvcore_decode_map_vssubu: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b000 && inst[86:81] == 6'b100010 && lcmd_valid |-> lcmd[41:39] == (inst[8:6] + 3'd2) && lcmd[44:42] == (inst[8:6] + 3'd2));
  // Original rvvcore_spec.sv:4013; re-rooted source identity.
  rvvcore_decode_map_vssub: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b000 && inst[86:81] == 6'b100011 && lcmd_valid |-> lcmd[41:39] == (inst[8:6] + 3'd2) && lcmd[44:42] == (inst[8:6] + 3'd2));
  // Original rvvcore_spec.sv:4026; re-rooted source identity.
  rvvcore_decode_map_vsll: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b000 && inst[86:81] == 6'b100101 && lcmd_valid |-> lcmd[41:39] == (inst[8:6] + 3'd2) && lcmd[44:42] == (inst[8:6] + 3'd2));
  // Original rvvcore_spec.sv:4039; re-rooted source identity.
  rvvcore_decode_map_vsmul: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b000 && inst[86:81] == 6'b100111 && lcmd_valid |-> lcmd[41:39] == (inst[8:6] + 3'd2) && lcmd[44:42] == (inst[8:6] + 3'd2));
  // Original rvvcore_spec.sv:4052; re-rooted source identity.
  rvvcore_decode_map_vsrl: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b000 && inst[86:81] == 6'b101000 && lcmd_valid |-> lcmd[41:39] == (inst[8:6] + 3'd2) && lcmd[44:42] == (inst[8:6] + 3'd2));
  // Original rvvcore_spec.sv:4065; re-rooted source identity.
  rvvcore_decode_map_vsra: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b000 && inst[86:81] == 6'b101001 && lcmd_valid |-> lcmd[41:39] == (inst[8:6] + 3'd2) && lcmd[44:42] == (inst[8:6] + 3'd2));
  // Original rvvcore_spec.sv:4078; re-rooted source identity.
  rvvcore_decode_map_vssrl: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b000 && inst[86:81] == 6'b101010 && lcmd_valid |-> lcmd[41:39] == (inst[8:6] + 3'd2) && lcmd[44:42] == (inst[8:6] + 3'd2));
  // Original rvvcore_spec.sv:4091; re-rooted source identity.
  rvvcore_decode_map_vssra: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b000 && inst[86:81] == 6'b101011 && lcmd_valid |-> lcmd[41:39] == (inst[8:6] + 3'd2) && lcmd[44:42] == (inst[8:6] + 3'd2));
  // Original rvvcore_spec.sv:4112; re-rooted source identity.
  rvvcore_decode_map_vrgather: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b000 && inst[86:81] == 6'b001100 && lcmd_valid |-> lcmd[41:39] == (inst[8:6] + 3'd2) && lcmd[44:42] == (inst[8:6] + 3'd2) && lcmd[47:45] == (inst[8:6] + 3'd2));
  // Original rvvcore_spec.sv:4127; re-rooted source identity.
  rvvcore_decode_map_vrgatherei16: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b000 && inst[86:81] == 6'b001110 && lcmd_valid |-> lcmd[41:39] == (inst[8:6] + 3'd2) && lcmd[44:42] == (inst[8:6] + 3'd2) && lcmd[47:45] == 3'd3);
  // Original rvvcore_spec.sv:4150; re-rooted source identity.
  rvvcore_decode_map_vmadc: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b000 && inst[86:81] == 6'b010001 && lcmd_valid |-> lcmd[41:39] == 3'd1 && lcmd[44:42] == (inst[8:6] + 3'd2));
  // Original rvvcore_spec.sv:4162; re-rooted source identity.
  rvvcore_decode_map_vmsbc: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b000 && inst[86:81] == 6'b010011 && lcmd_valid |-> lcmd[41:39] == 3'd1 && lcmd[44:42] == (inst[8:6] + 3'd2));
  // Original rvvcore_spec.sv:4174; re-rooted source identity.
  rvvcore_decode_map_vmseq: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b000 && inst[86:81] == 6'b011000 && lcmd_valid |-> lcmd[41:39] == 3'd1 && lcmd[44:42] == (inst[8:6] + 3'd2));
  // Original rvvcore_spec.sv:4186; re-rooted source identity.
  rvvcore_decode_map_vmsne: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b000 && inst[86:81] == 6'b011001 && lcmd_valid |-> lcmd[41:39] == 3'd1 && lcmd[44:42] == (inst[8:6] + 3'd2));
  // Original rvvcore_spec.sv:4198; re-rooted source identity.
  rvvcore_decode_map_vmsltu: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b000 && inst[86:81] == 6'b011010 && lcmd_valid |-> lcmd[41:39] == 3'd1 && lcmd[44:42] == (inst[8:6] + 3'd2));
  // Original rvvcore_spec.sv:4210; re-rooted source identity.
  rvvcore_decode_map_vmslt: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b000 && inst[86:81] == 6'b011011 && lcmd_valid |-> lcmd[41:39] == 3'd1 && lcmd[44:42] == (inst[8:6] + 3'd2));
  // Original rvvcore_spec.sv:4222; re-rooted source identity.
  rvvcore_decode_map_vmsleu: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b000 && inst[86:81] == 6'b011100 && lcmd_valid |-> lcmd[41:39] == 3'd1 && lcmd[44:42] == (inst[8:6] + 3'd2));
  // Original rvvcore_spec.sv:4234; re-rooted source identity.
  rvvcore_decode_map_vmsle: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b000 && inst[86:81] == 6'b011101 && lcmd_valid |-> lcmd[41:39] == 3'd1 && lcmd[44:42] == (inst[8:6] + 3'd2));
  // Original rvvcore_spec.sv:4254; re-rooted source identity.
  rvvcore_decode_map_vnsrl: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b000 && inst[86:81] == 6'b101100 && lcmd_valid |-> lcmd[41:39] == (inst[8:6] + 3'd2) && lcmd[44:42] == (inst[8:6] + 3'd3));
  // Original rvvcore_spec.sv:4267; re-rooted source identity.
  rvvcore_decode_map_vnsra: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b000 && inst[86:81] == 6'b101101 && lcmd_valid |-> lcmd[41:39] == (inst[8:6] + 3'd2) && lcmd[44:42] == (inst[8:6] + 3'd3));
  // Original rvvcore_spec.sv:4280; re-rooted source identity.
  rvvcore_decode_map_vnclipu: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b000 && inst[86:81] == 6'b101110 && lcmd_valid |-> lcmd[41:39] == (inst[8:6] + 3'd2) && lcmd[44:42] == (inst[8:6] + 3'd3));
  // Original rvvcore_spec.sv:4293; re-rooted source identity.
  rvvcore_decode_map_vnclip: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b000 && inst[86:81] == 6'b101111 && lcmd_valid |-> lcmd[41:39] == (inst[8:6] + 3'd2) && lcmd[44:42] == (inst[8:6] + 3'd3));
  // Original rvvcore_spec.sv:4313; re-rooted source identity.
  rvvcore_decode_map_vwredsumu: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b000 && inst[86:81] == 6'b110000 && lcmd_valid |-> lcmd[41:39] == (inst[8:6] + 3'd3) && lcmd[44:42] == (inst[8:6] + 3'd2));
  // Original rvvcore_spec.sv:4326; re-rooted source identity.
  rvvcore_decode_map_vwredsum: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b000 && inst[86:81] == 6'b110001 && lcmd_valid |-> lcmd[41:39] == (inst[8:6] + 3'd3) && lcmd[44:42] == (inst[8:6] + 3'd2));
  // Original rvvcore_spec.sv:4438; re-rooted source identity.
  rvvcore_decode_map_vadd_vx: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b100 && inst[86:81] == 6'b000000 && lcmd_valid |-> lcmd[41:39] == (inst[8:6] + 3'd2) && lcmd[44:42] == (inst[8:6] + 3'd2));
  // Original rvvcore_spec.sv:4451; re-rooted source identity.
  rvvcore_decode_map_vsub_vx: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b100 && inst[86:81] == 6'b000010 && lcmd_valid |-> lcmd[41:39] == (inst[8:6] + 3'd2) && lcmd[44:42] == (inst[8:6] + 3'd2));
  // Original rvvcore_spec.sv:4464; re-rooted source identity.
  rvvcore_decode_map_vrsub_vx: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b100 && inst[86:81] == 6'b000011 && lcmd_valid |-> lcmd[41:39] == (inst[8:6] + 3'd2) && lcmd[44:42] == (inst[8:6] + 3'd2));
  // Original rvvcore_spec.sv:4477; re-rooted source identity.
  rvvcore_decode_map_vminu_vx: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b100 && inst[86:81] == 6'b000100 && lcmd_valid |-> lcmd[41:39] == (inst[8:6] + 3'd2) && lcmd[44:42] == (inst[8:6] + 3'd2));
  // Original rvvcore_spec.sv:4490; re-rooted source identity.
  rvvcore_decode_map_vmin_vx: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b100 && inst[86:81] == 6'b000101 && lcmd_valid |-> lcmd[41:39] == (inst[8:6] + 3'd2) && lcmd[44:42] == (inst[8:6] + 3'd2));
  // Original rvvcore_spec.sv:4503; re-rooted source identity.
  rvvcore_decode_map_vmaxu_vx: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b100 && inst[86:81] == 6'b000110 && lcmd_valid |-> lcmd[41:39] == (inst[8:6] + 3'd2) && lcmd[44:42] == (inst[8:6] + 3'd2));
  // Original rvvcore_spec.sv:4516; re-rooted source identity.
  rvvcore_decode_map_vmax_vx: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b100 && inst[86:81] == 6'b000111 && lcmd_valid |-> lcmd[41:39] == (inst[8:6] + 3'd2) && lcmd[44:42] == (inst[8:6] + 3'd2));
  // Original rvvcore_spec.sv:4529; re-rooted source identity.
  rvvcore_decode_map_vand_vx: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b100 && inst[86:81] == 6'b001001 && lcmd_valid |-> lcmd[41:39] == (inst[8:6] + 3'd2) && lcmd[44:42] == (inst[8:6] + 3'd2));
  // Original rvvcore_spec.sv:4542; re-rooted source identity.
  rvvcore_decode_map_vor_vx: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b100 && inst[86:81] == 6'b001010 && lcmd_valid |-> lcmd[41:39] == (inst[8:6] + 3'd2) && lcmd[44:42] == (inst[8:6] + 3'd2));
  // Original rvvcore_spec.sv:4555; re-rooted source identity.
  rvvcore_decode_map_vxor_vx: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b100 && inst[86:81] == 6'b001011 && lcmd_valid |-> lcmd[41:39] == (inst[8:6] + 3'd2) && lcmd[44:42] == (inst[8:6] + 3'd2));
  // Original rvvcore_spec.sv:4568; re-rooted source identity.
  rvvcore_decode_map_vadc_vx: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b100 && inst[86:81] == 6'b010000 && lcmd_valid |-> lcmd[41:39] == (inst[8:6] + 3'd2) && lcmd[44:42] == (inst[8:6] + 3'd2));
  // Original rvvcore_spec.sv:4581; re-rooted source identity.
  rvvcore_decode_map_vsbc_vx: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b100 && inst[86:81] == 6'b010010 && lcmd_valid |-> lcmd[41:39] == (inst[8:6] + 3'd2) && lcmd[44:42] == (inst[8:6] + 3'd2));
  // Original rvvcore_spec.sv:4594; re-rooted source identity.
  rvvcore_decode_map_vsaddu_vx: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b100 && inst[86:81] == 6'b100000 && lcmd_valid |-> lcmd[41:39] == (inst[8:6] + 3'd2) && lcmd[44:42] == (inst[8:6] + 3'd2));
  // Original rvvcore_spec.sv:4607; re-rooted source identity.
  rvvcore_decode_map_vsadd_vx: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b100 && inst[86:81] == 6'b100001 && lcmd_valid |-> lcmd[41:39] == (inst[8:6] + 3'd2) && lcmd[44:42] == (inst[8:6] + 3'd2));
  // Original rvvcore_spec.sv:4620; re-rooted source identity.
  rvvcore_decode_map_vssubu_vx: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b100 && inst[86:81] == 6'b100010 && lcmd_valid |-> lcmd[41:39] == (inst[8:6] + 3'd2) && lcmd[44:42] == (inst[8:6] + 3'd2));
  // Original rvvcore_spec.sv:4633; re-rooted source identity.
  rvvcore_decode_map_vssub_vx: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b100 && inst[86:81] == 6'b100011 && lcmd_valid |-> lcmd[41:39] == (inst[8:6] + 3'd2) && lcmd[44:42] == (inst[8:6] + 3'd2));
  // Original rvvcore_spec.sv:4646; re-rooted source identity.
  rvvcore_decode_map_vsll_vx: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b100 && inst[86:81] == 6'b100101 && lcmd_valid |-> lcmd[41:39] == (inst[8:6] + 3'd2) && lcmd[44:42] == (inst[8:6] + 3'd2));
  // Original rvvcore_spec.sv:4659; re-rooted source identity.
  rvvcore_decode_map_vsmul_vx: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b100 && inst[86:81] == 6'b100111 && lcmd_valid |-> lcmd[41:39] == (inst[8:6] + 3'd2) && lcmd[44:42] == (inst[8:6] + 3'd2));
  // Original rvvcore_spec.sv:4672; re-rooted source identity.
  rvvcore_decode_map_vsrl_vx: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b100 && inst[86:81] == 6'b101000 && lcmd_valid |-> lcmd[41:39] == (inst[8:6] + 3'd2) && lcmd[44:42] == (inst[8:6] + 3'd2));
  // Original rvvcore_spec.sv:4685; re-rooted source identity.
  rvvcore_decode_map_vsra_vx: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b100 && inst[86:81] == 6'b101001 && lcmd_valid |-> lcmd[41:39] == (inst[8:6] + 3'd2) && lcmd[44:42] == (inst[8:6] + 3'd2));
  // Original rvvcore_spec.sv:4698; re-rooted source identity.
  rvvcore_decode_map_vssrl_vx: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b100 && inst[86:81] == 6'b101010 && lcmd_valid |-> lcmd[41:39] == (inst[8:6] + 3'd2) && lcmd[44:42] == (inst[8:6] + 3'd2));
  // Original rvvcore_spec.sv:4711; re-rooted source identity.
  rvvcore_decode_map_vssra_vx: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b100 && inst[86:81] == 6'b101011 && lcmd_valid |-> lcmd[41:39] == (inst[8:6] + 3'd2) && lcmd[44:42] == (inst[8:6] + 3'd2));
  // Original rvvcore_spec.sv:4732; re-rooted source identity.
  rvvcore_decode_map_vrgather_vx: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b100 && inst[86:81] == 6'b001100 && lcmd_valid |-> lcmd[41:39] == (inst[8:6] + 3'd2) && lcmd[44:42] == (inst[8:6] + 3'd2));
  // Original rvvcore_spec.sv:4745; re-rooted source identity.
  rvvcore_decode_map_vslideup_vx: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b100 && inst[86:81] == 6'b001110 && lcmd_valid |-> lcmd[41:39] == (inst[8:6] + 3'd2) && lcmd[44:42] == (inst[8:6] + 3'd2));
  // Original rvvcore_spec.sv:4758; re-rooted source identity.
  rvvcore_decode_map_vslidedown_vx: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b100 && inst[86:81] == 6'b001111 && lcmd_valid |-> lcmd[41:39] == (inst[8:6] + 3'd2) && lcmd[44:42] == (inst[8:6] + 3'd2));
  // Original rvvcore_spec.sv:4775; re-rooted source identity.
  rvvcore_decode_map_vmerge_vmv_vx: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b100 && inst[86:81] == 6'b010111 && lcmd_valid |-> lcmd[41:39] == (inst[8:6] + 3'd2));
  // Original rvvcore_spec.sv:4792; re-rooted source identity.
  rvvcore_decode_map_vmadc_vx: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b100 && inst[86:81] == 6'b010001 && lcmd_valid |-> lcmd[41:39] == 3'd1 && lcmd[44:42] == (inst[8:6] + 3'd2));
  // Original rvvcore_spec.sv:4804; re-rooted source identity.
  rvvcore_decode_map_vmsbc_vx: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b100 && inst[86:81] == 6'b010011 && lcmd_valid |-> lcmd[41:39] == 3'd1 && lcmd[44:42] == (inst[8:6] + 3'd2));
  // Original rvvcore_spec.sv:4816; re-rooted source identity.
  rvvcore_decode_map_vmseq_vx: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b100 && inst[86:81] == 6'b011000 && lcmd_valid |-> lcmd[41:39] == 3'd1 && lcmd[44:42] == (inst[8:6] + 3'd2));
  // Original rvvcore_spec.sv:4828; re-rooted source identity.
  rvvcore_decode_map_vmsne_vx: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b100 && inst[86:81] == 6'b011001 && lcmd_valid |-> lcmd[41:39] == 3'd1 && lcmd[44:42] == (inst[8:6] + 3'd2));
  // Original rvvcore_spec.sv:4840; re-rooted source identity.
  rvvcore_decode_map_vmsltu_vx: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b100 && inst[86:81] == 6'b011010 && lcmd_valid |-> lcmd[41:39] == 3'd1 && lcmd[44:42] == (inst[8:6] + 3'd2));
  // Original rvvcore_spec.sv:4852; re-rooted source identity.
  rvvcore_decode_map_vmslt_vx: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b100 && inst[86:81] == 6'b011011 && lcmd_valid |-> lcmd[41:39] == 3'd1 && lcmd[44:42] == (inst[8:6] + 3'd2));
  // Original rvvcore_spec.sv:4864; re-rooted source identity.
  rvvcore_decode_map_vmsleu_vx: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b100 && inst[86:81] == 6'b011100 && lcmd_valid |-> lcmd[41:39] == 3'd1 && lcmd[44:42] == (inst[8:6] + 3'd2));
  // Original rvvcore_spec.sv:4876; re-rooted source identity.
  rvvcore_decode_map_vmsle_vx: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b100 && inst[86:81] == 6'b011101 && lcmd_valid |-> lcmd[41:39] == 3'd1 && lcmd[44:42] == (inst[8:6] + 3'd2));
  // Original rvvcore_spec.sv:4888; re-rooted source identity.
  rvvcore_decode_map_vmsgtu_vx: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b100 && inst[86:81] == 6'b011110 && lcmd_valid |-> lcmd[41:39] == 3'd1 && lcmd[44:42] == (inst[8:6] + 3'd2));
  // Original rvvcore_spec.sv:4900; re-rooted source identity.
  rvvcore_decode_map_vmsgt_vx: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b100 && inst[86:81] == 6'b011111 && lcmd_valid |-> lcmd[41:39] == 3'd1 && lcmd[44:42] == (inst[8:6] + 3'd2));
  // Original rvvcore_spec.sv:4914; re-rooted source identity.
  rvvcore_decode_map_vnsrl_vx: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b100 && inst[86:81] == 6'b101100 && lcmd_valid |-> lcmd[41:39] == (inst[8:6] + 3'd2) && lcmd[44:42] == (inst[8:6] + 3'd3));
  // Original rvvcore_spec.sv:4927; re-rooted source identity.
  rvvcore_decode_map_vnsra_vx: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b100 && inst[86:81] == 6'b101101 && lcmd_valid |-> lcmd[41:39] == (inst[8:6] + 3'd2) && lcmd[44:42] == (inst[8:6] + 3'd3));
  // Original rvvcore_spec.sv:4940; re-rooted source identity.
  rvvcore_decode_map_vnclipu_vx: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b100 && inst[86:81] == 6'b101110 && lcmd_valid |-> lcmd[41:39] == (inst[8:6] + 3'd2) && lcmd[44:42] == (inst[8:6] + 3'd3));
  // Original rvvcore_spec.sv:4953; re-rooted source identity.
  rvvcore_decode_map_vnclip_vx: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b100 && inst[86:81] == 6'b101111 && lcmd_valid |-> lcmd[41:39] == (inst[8:6] + 3'd2) && lcmd[44:42] == (inst[8:6] + 3'd3));
  // Original rvvcore_spec.sv:4983; re-rooted source identity.
  rvvcore_decode_map_vadd_vi: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b011 && inst[86:81] == 6'b000000 && lcmd_valid |-> lcmd[41:39] == (inst[8:6] + 3'd2) && lcmd[44:42] == (inst[8:6] + 3'd2));
  // Original rvvcore_spec.sv:4996; re-rooted source identity.
  rvvcore_decode_map_vrsub_vi: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b011 && inst[86:81] == 6'b000011 && lcmd_valid |-> lcmd[41:39] == (inst[8:6] + 3'd2) && lcmd[44:42] == (inst[8:6] + 3'd2));
  // Original rvvcore_spec.sv:5009; re-rooted source identity.
  rvvcore_decode_map_vand_vi: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b011 && inst[86:81] == 6'b001001 && lcmd_valid |-> lcmd[41:39] == (inst[8:6] + 3'd2) && lcmd[44:42] == (inst[8:6] + 3'd2));
  // Original rvvcore_spec.sv:5022; re-rooted source identity.
  rvvcore_decode_map_vor_vi: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b011 && inst[86:81] == 6'b001010 && lcmd_valid |-> lcmd[41:39] == (inst[8:6] + 3'd2) && lcmd[44:42] == (inst[8:6] + 3'd2));
  // Original rvvcore_spec.sv:5035; re-rooted source identity.
  rvvcore_decode_map_vxor_vi: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b011 && inst[86:81] == 6'b001011 && lcmd_valid |-> lcmd[41:39] == (inst[8:6] + 3'd2) && lcmd[44:42] == (inst[8:6] + 3'd2));
  // Original rvvcore_spec.sv:5048; re-rooted source identity.
  rvvcore_decode_map_vadc_vi: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b011 && inst[86:81] == 6'b010000 && lcmd_valid |-> lcmd[41:39] == (inst[8:6] + 3'd2) && lcmd[44:42] == (inst[8:6] + 3'd2));
  // Original rvvcore_spec.sv:5061; re-rooted source identity.
  rvvcore_decode_map_vsaddu_vi: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b011 && inst[86:81] == 6'b100000 && lcmd_valid |-> lcmd[41:39] == (inst[8:6] + 3'd2) && lcmd[44:42] == (inst[8:6] + 3'd2));
  // Original rvvcore_spec.sv:5074; re-rooted source identity.
  rvvcore_decode_map_vsadd_vi: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b011 && inst[86:81] == 6'b100001 && lcmd_valid |-> lcmd[41:39] == (inst[8:6] + 3'd2) && lcmd[44:42] == (inst[8:6] + 3'd2));
  // Original rvvcore_spec.sv:5087; re-rooted source identity.
  rvvcore_decode_map_vsll_vi: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b011 && inst[86:81] == 6'b100101 && lcmd_valid |-> lcmd[41:39] == (inst[8:6] + 3'd2) && lcmd[44:42] == (inst[8:6] + 3'd2));
  // Original rvvcore_spec.sv:5100; re-rooted source identity.
  rvvcore_decode_map_vsrl_vi: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b011 && inst[86:81] == 6'b101000 && lcmd_valid |-> lcmd[41:39] == (inst[8:6] + 3'd2) && lcmd[44:42] == (inst[8:6] + 3'd2));
  // Original rvvcore_spec.sv:5113; re-rooted source identity.
  rvvcore_decode_map_vsra_vi: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b011 && inst[86:81] == 6'b101001 && lcmd_valid |-> lcmd[41:39] == (inst[8:6] + 3'd2) && lcmd[44:42] == (inst[8:6] + 3'd2));
  // Original rvvcore_spec.sv:5126; re-rooted source identity.
  rvvcore_decode_map_vssrl_vi: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b011 && inst[86:81] == 6'b101010 && lcmd_valid |-> lcmd[41:39] == (inst[8:6] + 3'd2) && lcmd[44:42] == (inst[8:6] + 3'd2));
  // Original rvvcore_spec.sv:5139; re-rooted source identity.
  rvvcore_decode_map_vssra_vi: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b011 && inst[86:81] == 6'b101011 && lcmd_valid |-> lcmd[41:39] == (inst[8:6] + 3'd2) && lcmd[44:42] == (inst[8:6] + 3'd2));
  // Original rvvcore_spec.sv:5162; re-rooted source identity.
  rvvcore_decode_map_vrgather_vi: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b011 && inst[86:81] == 6'b001100 && lcmd_valid |-> lcmd[41:39] == (inst[8:6] + 3'd2) && lcmd[44:42] == (inst[8:6] + 3'd2));
  // Original rvvcore_spec.sv:5175; re-rooted source identity.
  rvvcore_decode_map_vslideup_vi: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b011 && inst[86:81] == 6'b001110 && lcmd_valid |-> lcmd[41:39] == (inst[8:6] + 3'd2) && lcmd[44:42] == (inst[8:6] + 3'd2));
  // Original rvvcore_spec.sv:5188; re-rooted source identity.
  rvvcore_decode_map_vslidedown_vi: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b011 && inst[86:81] == 6'b001111 && lcmd_valid |-> lcmd[41:39] == (inst[8:6] + 3'd2) && lcmd[44:42] == (inst[8:6] + 3'd2));
  // Original rvvcore_spec.sv:5201; re-rooted source identity.
  rvvcore_decode_map_vmvnrr_vi: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b011 && inst[86:81] == 6'b100111 && lcmd_valid |-> lcmd[41:39] == (inst[8:6] + 3'd2) && lcmd[44:42] == (inst[8:6] + 3'd2));
  // Original rvvcore_spec.sv:5217; re-rooted source identity.
  rvvcore_decode_map_vmerge_vmv_vi: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b011 && inst[86:81] == 6'b010111 && lcmd_valid |-> lcmd[41:39] == (inst[8:6] + 3'd2));
  // Original rvvcore_spec.sv:5230; re-rooted source identity.
  rvvcore_decode_map_vmadc_vi: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b011 && inst[86:81] == 6'b010001 && lcmd_valid |-> lcmd[41:39] == 3'd1 && lcmd[44:42] == (inst[8:6] + 3'd2));
  // Original rvvcore_spec.sv:5242; re-rooted source identity.
  rvvcore_decode_map_vmseq_vi: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b011 && inst[86:81] == 6'b011000 && lcmd_valid |-> lcmd[41:39] == 3'd1 && lcmd[44:42] == (inst[8:6] + 3'd2));
  // Original rvvcore_spec.sv:5254; re-rooted source identity.
  rvvcore_decode_map_vmsne_vi: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b011 && inst[86:81] == 6'b011001 && lcmd_valid |-> lcmd[41:39] == 3'd1 && lcmd[44:42] == (inst[8:6] + 3'd2));
  // Original rvvcore_spec.sv:5266; re-rooted source identity.
  rvvcore_decode_map_vmsleu_vi: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b011 && inst[86:81] == 6'b011100 && lcmd_valid |-> lcmd[41:39] == 3'd1 && lcmd[44:42] == (inst[8:6] + 3'd2));
  // Original rvvcore_spec.sv:5278; re-rooted source identity.
  rvvcore_decode_map_vmsle_vi: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b011 && inst[86:81] == 6'b011101 && lcmd_valid |-> lcmd[41:39] == 3'd1 && lcmd[44:42] == (inst[8:6] + 3'd2));
  // Original rvvcore_spec.sv:5290; re-rooted source identity.
  rvvcore_decode_map_vmsgtu_vi: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b011 && inst[86:81] == 6'b011110 && lcmd_valid |-> lcmd[41:39] == 3'd1 && lcmd[44:42] == (inst[8:6] + 3'd2));
  // Original rvvcore_spec.sv:5302; re-rooted source identity.
  rvvcore_decode_map_vmsgt_vi: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b011 && inst[86:81] == 6'b011111 && lcmd_valid |-> lcmd[41:39] == 3'd1 && lcmd[44:42] == (inst[8:6] + 3'd2));
  // Original rvvcore_spec.sv:5316; re-rooted source identity.
  rvvcore_decode_map_vnsrl_vi: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b011 && inst[86:81] == 6'b101100 && lcmd_valid |-> lcmd[41:39] == (inst[8:6] + 3'd2) && lcmd[44:42] == (inst[8:6] + 3'd3));
  // Original rvvcore_spec.sv:5329; re-rooted source identity.
  rvvcore_decode_map_vnsra_vi: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b011 && inst[86:81] == 6'b101101 && lcmd_valid |-> lcmd[41:39] == (inst[8:6] + 3'd2) && lcmd[44:42] == (inst[8:6] + 3'd3));
  // Original rvvcore_spec.sv:5342; re-rooted source identity.
  rvvcore_decode_map_vnclipu_vi: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b011 && inst[86:81] == 6'b101110 && lcmd_valid |-> lcmd[41:39] == (inst[8:6] + 3'd2) && lcmd[44:42] == (inst[8:6] + 3'd3));
  // Original rvvcore_spec.sv:5355; re-rooted source identity.
  rvvcore_decode_map_vnclip_vi: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b011 && inst[86:81] == 6'b101111 && lcmd_valid |-> lcmd[41:39] == (inst[8:6] + 3'd2) && lcmd[44:42] == (inst[8:6] + 3'd3));
  // Original rvvcore_spec.sv:5395; re-rooted source identity.
  rvvcore_decode_map_vredsum_mvv: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b010 && inst[86:81] == 6'b000000 && lcmd_valid |-> lcmd[41:39] == (inst[8:6] + 3'd2) && lcmd[44:42] == (inst[8:6] + 3'd2) && lcmd[47:45] == (inst[8:6] + 3'd2));
  // Original rvvcore_spec.sv:5410; re-rooted source identity.
  rvvcore_decode_map_vredand_mvv: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b010 && inst[86:81] == 6'b000001 && lcmd_valid |-> lcmd[41:39] == (inst[8:6] + 3'd2) && lcmd[44:42] == (inst[8:6] + 3'd2) && lcmd[47:45] == (inst[8:6] + 3'd2));
  // Original rvvcore_spec.sv:5425; re-rooted source identity.
  rvvcore_decode_map_vredor_mvv: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b010 && inst[86:81] == 6'b000010 && lcmd_valid |-> lcmd[41:39] == (inst[8:6] + 3'd2) && lcmd[44:42] == (inst[8:6] + 3'd2) && lcmd[47:45] == (inst[8:6] + 3'd2));
  // Original rvvcore_spec.sv:5440; re-rooted source identity.
  rvvcore_decode_map_vredxor_mvv: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b010 && inst[86:81] == 6'b000011 && lcmd_valid |-> lcmd[41:39] == (inst[8:6] + 3'd2) && lcmd[44:42] == (inst[8:6] + 3'd2) && lcmd[47:45] == (inst[8:6] + 3'd2));
  // Original rvvcore_spec.sv:5455; re-rooted source identity.
  rvvcore_decode_map_vredminu_mvv: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b010 && inst[86:81] == 6'b000100 && lcmd_valid |-> lcmd[41:39] == (inst[8:6] + 3'd2) && lcmd[44:42] == (inst[8:6] + 3'd2) && lcmd[47:45] == (inst[8:6] + 3'd2));
  // Original rvvcore_spec.sv:5470; re-rooted source identity.
  rvvcore_decode_map_vredmin_mvv: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b010 && inst[86:81] == 6'b000101 && lcmd_valid |-> lcmd[41:39] == (inst[8:6] + 3'd2) && lcmd[44:42] == (inst[8:6] + 3'd2) && lcmd[47:45] == (inst[8:6] + 3'd2));
  // Original rvvcore_spec.sv:5485; re-rooted source identity.
  rvvcore_decode_map_vredmaxu_mvv: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b010 && inst[86:81] == 6'b000110 && lcmd_valid |-> lcmd[41:39] == (inst[8:6] + 3'd2) && lcmd[44:42] == (inst[8:6] + 3'd2) && lcmd[47:45] == (inst[8:6] + 3'd2));
  // Original rvvcore_spec.sv:5500; re-rooted source identity.
  rvvcore_decode_map_vredmax_mvv: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b010 && inst[86:81] == 6'b000111 && lcmd_valid |-> lcmd[41:39] == (inst[8:6] + 3'd2) && lcmd[44:42] == (inst[8:6] + 3'd2) && lcmd[47:45] == (inst[8:6] + 3'd2));
  // Original rvvcore_spec.sv:5519; re-rooted source identity.
  rvvcore_decode_map_vaaddu_mvv: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b010 && inst[86:81] == 6'b001000 && lcmd_valid |-> lcmd[41:39] == (inst[8:6] + 3'd2) && lcmd[44:42] == (inst[8:6] + 3'd2) && lcmd[47:45] == (inst[8:6] + 3'd2));
  // Original rvvcore_spec.sv:5534; re-rooted source identity.
  rvvcore_decode_map_vaadd_mvv: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b010 && inst[86:81] == 6'b001001 && lcmd_valid |-> lcmd[41:39] == (inst[8:6] + 3'd2) && lcmd[44:42] == (inst[8:6] + 3'd2) && lcmd[47:45] == (inst[8:6] + 3'd2));
  // Original rvvcore_spec.sv:5549; re-rooted source identity.
  rvvcore_decode_map_vasubu_mvv: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b010 && inst[86:81] == 6'b001010 && lcmd_valid |-> lcmd[41:39] == (inst[8:6] + 3'd2) && lcmd[44:42] == (inst[8:6] + 3'd2) && lcmd[47:45] == (inst[8:6] + 3'd2));
  // Original rvvcore_spec.sv:5564; re-rooted source identity.
  rvvcore_decode_map_vasub_mvv: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b010 && inst[86:81] == 6'b001011 && lcmd_valid |-> lcmd[41:39] == (inst[8:6] + 3'd2) && lcmd[44:42] == (inst[8:6] + 3'd2) && lcmd[47:45] == (inst[8:6] + 3'd2));
  // Original rvvcore_spec.sv:5602; re-rooted source identity.
  rvvcore_decode_map_vxunary0_mvv: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b010 && inst[86:81] == 6'b010010 && lcmd_valid |-> lcmd[41:39] == (inst[8:6] + 3'd2));
  // Original rvvcore_spec.sv:5632; re-rooted source identity.
  rvvcore_decode_map_vcompress_mvv: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b010 && inst[86:81] == 6'b010111 && lcmd_valid |-> lcmd[41:39] == (inst[8:6] + 3'd2) && lcmd[44:42] == (inst[8:6] + 3'd2) && lcmd[47:45] == 3'd1);
  // Original rvvcore_spec.sv:5660; re-rooted source identity.
  rvvcore_decode_map_vmandnot_mvv: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b010 && inst[86:81] == 6'b011000 && lcmd_valid |-> lcmd[41:39] == 3'd1 && lcmd[44:42] == 3'd1 && lcmd[47:45] == 3'd1);
  // Original rvvcore_spec.sv:5672; re-rooted source identity.
  rvvcore_decode_map_vmand_mvv: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b010 && inst[86:81] == 6'b011001 && lcmd_valid |-> lcmd[41:39] == 3'd1 && lcmd[44:42] == 3'd1 && lcmd[47:45] == 3'd1);
  // Original rvvcore_spec.sv:5684; re-rooted source identity.
  rvvcore_decode_map_vmor_mvv: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b010 && inst[86:81] == 6'b011010 && lcmd_valid |-> lcmd[41:39] == 3'd1 && lcmd[44:42] == 3'd1 && lcmd[47:45] == 3'd1);
  // Original rvvcore_spec.sv:5696; re-rooted source identity.
  rvvcore_decode_map_vmxor_mvv: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b010 && inst[86:81] == 6'b011011 && lcmd_valid |-> lcmd[41:39] == 3'd1 && lcmd[44:42] == 3'd1 && lcmd[47:45] == 3'd1);
  // Original rvvcore_spec.sv:5708; re-rooted source identity.
  rvvcore_decode_map_vmornot_mvv: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b010 && inst[86:81] == 6'b011100 && lcmd_valid |-> lcmd[41:39] == 3'd1 && lcmd[44:42] == 3'd1 && lcmd[47:45] == 3'd1);
  // Original rvvcore_spec.sv:5720; re-rooted source identity.
  rvvcore_decode_map_vmnand_mvv: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b010 && inst[86:81] == 6'b011101 && lcmd_valid |-> lcmd[41:39] == 3'd1 && lcmd[44:42] == 3'd1 && lcmd[47:45] == 3'd1);
  // Original rvvcore_spec.sv:5732; re-rooted source identity.
  rvvcore_decode_map_vmnor_mvv: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b010 && inst[86:81] == 6'b011110 && lcmd_valid |-> lcmd[41:39] == 3'd1 && lcmd[44:42] == 3'd1 && lcmd[47:45] == 3'd1);
  // Original rvvcore_spec.sv:5744; re-rooted source identity.
  rvvcore_decode_map_vmxnor_mvv: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b010 && inst[86:81] == 6'b011111 && lcmd_valid |-> lcmd[41:39] == 3'd1 && lcmd[44:42] == 3'd1 && lcmd[47:45] == 3'd1);
  // Original rvvcore_spec.sv:5763; re-rooted source identity.
  rvvcore_decode_map_vdivu_mvv: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b010 && inst[86:81] == 6'b100000 && lcmd_valid |-> lcmd[41:39] == (inst[8:6] + 3'd2) && lcmd[44:42] == (inst[8:6] + 3'd2) && lcmd[47:45] == (inst[8:6] + 3'd2));
  // Original rvvcore_spec.sv:5778; re-rooted source identity.
  rvvcore_decode_map_vdiv_mvv: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b010 && inst[86:81] == 6'b100001 && lcmd_valid |-> lcmd[41:39] == (inst[8:6] + 3'd2) && lcmd[44:42] == (inst[8:6] + 3'd2) && lcmd[47:45] == (inst[8:6] + 3'd2));
  // Original rvvcore_spec.sv:5793; re-rooted source identity.
  rvvcore_decode_map_vremu_mvv: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b010 && inst[86:81] == 6'b100010 && lcmd_valid |-> lcmd[41:39] == (inst[8:6] + 3'd2) && lcmd[44:42] == (inst[8:6] + 3'd2) && lcmd[47:45] == (inst[8:6] + 3'd2));
  // Original rvvcore_spec.sv:5808; re-rooted source identity.
  rvvcore_decode_map_vrem_mvv: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b010 && inst[86:81] == 6'b100011 && lcmd_valid |-> lcmd[41:39] == (inst[8:6] + 3'd2) && lcmd[44:42] == (inst[8:6] + 3'd2) && lcmd[47:45] == (inst[8:6] + 3'd2));
  // Original rvvcore_spec.sv:5823; re-rooted source identity.
  rvvcore_decode_map_vmulhu_mvv: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b010 && inst[86:81] == 6'b100100 && lcmd_valid |-> lcmd[41:39] == (inst[8:6] + 3'd2) && lcmd[44:42] == (inst[8:6] + 3'd2) && lcmd[47:45] == (inst[8:6] + 3'd2));
  // Original rvvcore_spec.sv:5838; re-rooted source identity.
  rvvcore_decode_map_vmul_mvv: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b010 && inst[86:81] == 6'b100101 && lcmd_valid |-> lcmd[41:39] == (inst[8:6] + 3'd2) && lcmd[44:42] == (inst[8:6] + 3'd2) && lcmd[47:45] == (inst[8:6] + 3'd2));
  // Original rvvcore_spec.sv:5853; re-rooted source identity.
  rvvcore_decode_map_vmulhsu_mvv: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b010 && inst[86:81] == 6'b100110 && lcmd_valid |-> lcmd[41:39] == (inst[8:6] + 3'd2) && lcmd[44:42] == (inst[8:6] + 3'd2) && lcmd[47:45] == (inst[8:6] + 3'd2));
  // Original rvvcore_spec.sv:5868; re-rooted source identity.
  rvvcore_decode_map_vmulh_mvv: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b010 && inst[86:81] == 6'b100111 && lcmd_valid |-> lcmd[41:39] == (inst[8:6] + 3'd2) && lcmd[44:42] == (inst[8:6] + 3'd2) && lcmd[47:45] == (inst[8:6] + 3'd2));
  // Original rvvcore_spec.sv:5889; re-rooted source identity.
  rvvcore_decode_map_vmadd_mvv: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b010 && inst[86:81] == 6'b101001 && lcmd_valid |-> lcmd[41:39] == (inst[8:6] + 3'd2) && lcmd[44:42] == (inst[8:6] + 3'd2) && lcmd[47:45] == (inst[8:6] + 3'd2));
  // Original rvvcore_spec.sv:5904; re-rooted source identity.
  rvvcore_decode_map_vnmsub_mvv: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b010 && inst[86:81] == 6'b101011 && lcmd_valid |-> lcmd[41:39] == (inst[8:6] + 3'd2) && lcmd[44:42] == (inst[8:6] + 3'd2) && lcmd[47:45] == (inst[8:6] + 3'd2));
  // Original rvvcore_spec.sv:5919; re-rooted source identity.
  rvvcore_decode_map_vmacc_mvv: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b010 && inst[86:81] == 6'b101101 && lcmd_valid |-> lcmd[41:39] == (inst[8:6] + 3'd2) && lcmd[44:42] == (inst[8:6] + 3'd2) && lcmd[47:45] == (inst[8:6] + 3'd2));
  // Original rvvcore_spec.sv:5934; re-rooted source identity.
  rvvcore_decode_map_vnmsac_mvv: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b010 && inst[86:81] == 6'b101111 && lcmd_valid |-> lcmd[41:39] == (inst[8:6] + 3'd2) && lcmd[44:42] == (inst[8:6] + 3'd2) && lcmd[47:45] == (inst[8:6] + 3'd2));
  // Original rvvcore_spec.sv:5952; re-rooted source identity.
  rvvcore_decode_map_vwaddu_mvv: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b010 && inst[86:81] == 6'b110000 && lcmd_valid |-> lcmd[41:39] == (inst[8:6] + 3'd3) && lcmd[44:42] == (inst[8:6] + 3'd2) && lcmd[47:45] == (inst[8:6] + 3'd2));
  // Original rvvcore_spec.sv:5967; re-rooted source identity.
  rvvcore_decode_map_vwadd_mvv: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b010 && inst[86:81] == 6'b110001 && lcmd_valid |-> lcmd[41:39] == (inst[8:6] + 3'd3) && lcmd[44:42] == (inst[8:6] + 3'd2) && lcmd[47:45] == (inst[8:6] + 3'd2));
  // Original rvvcore_spec.sv:5982; re-rooted source identity.
  rvvcore_decode_map_vwsubu_mvv: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b010 && inst[86:81] == 6'b110010 && lcmd_valid |-> lcmd[41:39] == (inst[8:6] + 3'd3) && lcmd[44:42] == (inst[8:6] + 3'd2) && lcmd[47:45] == (inst[8:6] + 3'd2));
  // Original rvvcore_spec.sv:5997; re-rooted source identity.
  rvvcore_decode_map_vwsub_mvv: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b010 && inst[86:81] == 6'b110011 && lcmd_valid |-> lcmd[41:39] == (inst[8:6] + 3'd3) && lcmd[44:42] == (inst[8:6] + 3'd2) && lcmd[47:45] == (inst[8:6] + 3'd2));
  // Original rvvcore_spec.sv:6018; re-rooted source identity.
  rvvcore_decode_map_vwaddu_w_mvv: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b010 && inst[86:81] == 6'b110100 && lcmd_valid |-> lcmd[41:39] == (inst[8:6] + 3'd3) && lcmd[44:42] == (inst[8:6] + 3'd3) && lcmd[47:45] == (inst[8:6] + 3'd2));
  // Original rvvcore_spec.sv:6033; re-rooted source identity.
  rvvcore_decode_map_vwadd_w_mvv: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b010 && inst[86:81] == 6'b110101 && lcmd_valid |-> lcmd[41:39] == (inst[8:6] + 3'd3) && lcmd[44:42] == (inst[8:6] + 3'd3) && lcmd[47:45] == (inst[8:6] + 3'd2));
  // Original rvvcore_spec.sv:6048; re-rooted source identity.
  rvvcore_decode_map_vwsubu_w_mvv: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b010 && inst[86:81] == 6'b110110 && lcmd_valid |-> lcmd[41:39] == (inst[8:6] + 3'd3) && lcmd[44:42] == (inst[8:6] + 3'd3) && lcmd[47:45] == (inst[8:6] + 3'd2));
  // Original rvvcore_spec.sv:6063; re-rooted source identity.
  rvvcore_decode_map_vwsub_w_mvv: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b010 && inst[86:81] == 6'b110111 && lcmd_valid |-> lcmd[41:39] == (inst[8:6] + 3'd3) && lcmd[44:42] == (inst[8:6] + 3'd3) && lcmd[47:45] == (inst[8:6] + 3'd2));
  // Original rvvcore_spec.sv:6084; re-rooted source identity.
  rvvcore_decode_map_vwmulu_mvv: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b010 && inst[86:81] == 6'b111000 && lcmd_valid |-> lcmd[41:39] == (inst[8:6] + 3'd3) && lcmd[44:42] == (inst[8:6] + 3'd2) && lcmd[47:45] == (inst[8:6] + 3'd2));
  // Original rvvcore_spec.sv:6099; re-rooted source identity.
  rvvcore_decode_map_vwmulsu_mvv: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b010 && inst[86:81] == 6'b111010 && lcmd_valid |-> lcmd[41:39] == (inst[8:6] + 3'd3) && lcmd[44:42] == (inst[8:6] + 3'd2) && lcmd[47:45] == (inst[8:6] + 3'd2));
  // Original rvvcore_spec.sv:6114; re-rooted source identity.
  rvvcore_decode_map_vwmul_mvv: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b010 && inst[86:81] == 6'b111011 && lcmd_valid |-> lcmd[41:39] == (inst[8:6] + 3'd3) && lcmd[44:42] == (inst[8:6] + 3'd2) && lcmd[47:45] == (inst[8:6] + 3'd2));
  // Original rvvcore_spec.sv:6129; re-rooted source identity.
  rvvcore_decode_map_vwmaccu_mvv: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b010 && inst[86:81] == 6'b111100 && lcmd_valid |-> lcmd[41:39] == (inst[8:6] + 3'd3) && lcmd[44:42] == (inst[8:6] + 3'd2) && lcmd[47:45] == (inst[8:6] + 3'd2));
  // Original rvvcore_spec.sv:6144; re-rooted source identity.
  rvvcore_decode_map_vwmacc_mvv: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b010 && inst[86:81] == 6'b111101 && lcmd_valid |-> lcmd[41:39] == (inst[8:6] + 3'd3) && lcmd[44:42] == (inst[8:6] + 3'd2) && lcmd[47:45] == (inst[8:6] + 3'd2));
  // Original rvvcore_spec.sv:6159; re-rooted source identity.
  rvvcore_decode_map_vwmaccsu_mvv: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b010 && inst[86:81] == 6'b111111 && lcmd_valid |-> lcmd[41:39] == (inst[8:6] + 3'd3) && lcmd[44:42] == (inst[8:6] + 3'd2) && lcmd[47:45] == (inst[8:6] + 3'd2));
  // Original rvvcore_spec.sv:6188; re-rooted source identity.
  rvvcore_decode_map_vaaddu_mvx: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b110 && inst[86:81] == 6'b001000 && lcmd_valid |-> lcmd[41:39] == (inst[8:6] + 3'd2) && lcmd[44:42] == (inst[8:6] + 3'd2));
  // Original rvvcore_spec.sv:6201; re-rooted source identity.
  rvvcore_decode_map_vaadd_mvx: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b110 && inst[86:81] == 6'b001001 && lcmd_valid |-> lcmd[41:39] == (inst[8:6] + 3'd2) && lcmd[44:42] == (inst[8:6] + 3'd2));
  // Original rvvcore_spec.sv:6214; re-rooted source identity.
  rvvcore_decode_map_vasubu_mvx: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b110 && inst[86:81] == 6'b001010 && lcmd_valid |-> lcmd[41:39] == (inst[8:6] + 3'd2) && lcmd[44:42] == (inst[8:6] + 3'd2));
  // Original rvvcore_spec.sv:6227; re-rooted source identity.
  rvvcore_decode_map_vasub_mvx: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b110 && inst[86:81] == 6'b001011 && lcmd_valid |-> lcmd[41:39] == (inst[8:6] + 3'd2) && lcmd[44:42] == (inst[8:6] + 3'd2));
  // Original rvvcore_spec.sv:6248; re-rooted source identity.
  rvvcore_decode_map_vslide1up_mvx: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b110 && inst[86:81] == 6'b001110 && lcmd_valid |-> lcmd[41:39] == (inst[8:6] + 3'd2) && lcmd[44:42] == (inst[8:6] + 3'd2));
  // Original rvvcore_spec.sv:6261; re-rooted source identity.
  rvvcore_decode_map_vslide1down_mvx: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b110 && inst[86:81] == 6'b001111 && lcmd_valid |-> lcmd[41:39] == (inst[8:6] + 3'd2) && lcmd[44:42] == (inst[8:6] + 3'd2));
  // Original rvvcore_spec.sv:6283; re-rooted source identity.
  rvvcore_decode_map_vmv_s_x_mvx: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b110 && inst[86:81] == 6'b010000 && lcmd_valid |-> lcmd[41:39] == (inst[8:6] + 3'd2));
  // Original rvvcore_spec.sv:6297; re-rooted source identity.
  rvvcore_decode_map_vdivu_mvx: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b110 && inst[86:81] == 6'b100000 && lcmd_valid |-> lcmd[41:39] == (inst[8:6] + 3'd2) && lcmd[44:42] == (inst[8:6] + 3'd2));
  // Original rvvcore_spec.sv:6310; re-rooted source identity.
  rvvcore_decode_map_vdiv_mvx: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b110 && inst[86:81] == 6'b100001 && lcmd_valid |-> lcmd[41:39] == (inst[8:6] + 3'd2) && lcmd[44:42] == (inst[8:6] + 3'd2));
  // Original rvvcore_spec.sv:6323; re-rooted source identity.
  rvvcore_decode_map_vremu_mvx: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b110 && inst[86:81] == 6'b100010 && lcmd_valid |-> lcmd[41:39] == (inst[8:6] + 3'd2) && lcmd[44:42] == (inst[8:6] + 3'd2));
  // Original rvvcore_spec.sv:6336; re-rooted source identity.
  rvvcore_decode_map_vrem_mvx: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b110 && inst[86:81] == 6'b100011 && lcmd_valid |-> lcmd[41:39] == (inst[8:6] + 3'd2) && lcmd[44:42] == (inst[8:6] + 3'd2));
  // Original rvvcore_spec.sv:6349; re-rooted source identity.
  rvvcore_decode_map_vmulhu_mvx: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b110 && inst[86:81] == 6'b100100 && lcmd_valid |-> lcmd[41:39] == (inst[8:6] + 3'd2) && lcmd[44:42] == (inst[8:6] + 3'd2));
  // Original rvvcore_spec.sv:6362; re-rooted source identity.
  rvvcore_decode_map_vmul_mvx: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b110 && inst[86:81] == 6'b100101 && lcmd_valid |-> lcmd[41:39] == (inst[8:6] + 3'd2) && lcmd[44:42] == (inst[8:6] + 3'd2));
  // Original rvvcore_spec.sv:6375; re-rooted source identity.
  rvvcore_decode_map_vmulhsu_mvx: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b110 && inst[86:81] == 6'b100110 && lcmd_valid |-> lcmd[41:39] == (inst[8:6] + 3'd2) && lcmd[44:42] == (inst[8:6] + 3'd2));
  // Original rvvcore_spec.sv:6388; re-rooted source identity.
  rvvcore_decode_map_vmulh_mvx: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b110 && inst[86:81] == 6'b100111 && lcmd_valid |-> lcmd[41:39] == (inst[8:6] + 3'd2) && lcmd[44:42] == (inst[8:6] + 3'd2));
  // Original rvvcore_spec.sv:6401; re-rooted source identity.
  rvvcore_decode_map_vmadd_mvx: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b110 && inst[86:81] == 6'b101001 && lcmd_valid |-> lcmd[41:39] == (inst[8:6] + 3'd2) && lcmd[44:42] == (inst[8:6] + 3'd2));
  // Original rvvcore_spec.sv:6414; re-rooted source identity.
  rvvcore_decode_map_vnmsub_mvx: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b110 && inst[86:81] == 6'b101011 && lcmd_valid |-> lcmd[41:39] == (inst[8:6] + 3'd2) && lcmd[44:42] == (inst[8:6] + 3'd2));
  // Original rvvcore_spec.sv:6427; re-rooted source identity.
  rvvcore_decode_map_vmacc_mvx: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b110 && inst[86:81] == 6'b101101 && lcmd_valid |-> lcmd[41:39] == (inst[8:6] + 3'd2) && lcmd[44:42] == (inst[8:6] + 3'd2));
  // Original rvvcore_spec.sv:6440; re-rooted source identity.
  rvvcore_decode_map_vnmsac_mvx: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b110 && inst[86:81] == 6'b101111 && lcmd_valid |-> lcmd[41:39] == (inst[8:6] + 3'd2) && lcmd[44:42] == (inst[8:6] + 3'd2));
  // Original rvvcore_spec.sv:6456; re-rooted source identity.
  rvvcore_decode_map_vwaddu_mvx: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b110 && inst[86:81] == 6'b110000 && lcmd_valid |-> lcmd[41:39] == (inst[8:6] + 3'd3) && lcmd[44:42] == (inst[8:6] + 3'd2));
  // Original rvvcore_spec.sv:6469; re-rooted source identity.
  rvvcore_decode_map_vwadd_mvx: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b110 && inst[86:81] == 6'b110001 && lcmd_valid |-> lcmd[41:39] == (inst[8:6] + 3'd3) && lcmd[44:42] == (inst[8:6] + 3'd2));
  // Original rvvcore_spec.sv:6482; re-rooted source identity.
  rvvcore_decode_map_vwsubu_mvx: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b110 && inst[86:81] == 6'b110010 && lcmd_valid |-> lcmd[41:39] == (inst[8:6] + 3'd3) && lcmd[44:42] == (inst[8:6] + 3'd2));
  // Original rvvcore_spec.sv:6495; re-rooted source identity.
  rvvcore_decode_map_vwsub_mvx: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b110 && inst[86:81] == 6'b110011 && lcmd_valid |-> lcmd[41:39] == (inst[8:6] + 3'd3) && lcmd[44:42] == (inst[8:6] + 3'd2));
  // Original rvvcore_spec.sv:6508; re-rooted source identity.
  rvvcore_decode_map_vwaddu_w_mvx: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b110 && inst[86:81] == 6'b110100 && lcmd_valid |-> lcmd[41:39] == (inst[8:6] + 3'd3) && lcmd[44:42] == (inst[8:6] + 3'd3));
  // Original rvvcore_spec.sv:6521; re-rooted source identity.
  rvvcore_decode_map_vwadd_w_mvx: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b110 && inst[86:81] == 6'b110101 && lcmd_valid |-> lcmd[41:39] == (inst[8:6] + 3'd3) && lcmd[44:42] == (inst[8:6] + 3'd3));
  // Original rvvcore_spec.sv:6534; re-rooted source identity.
  rvvcore_decode_map_vwsubu_w_mvx: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b110 && inst[86:81] == 6'b110110 && lcmd_valid |-> lcmd[41:39] == (inst[8:6] + 3'd3) && lcmd[44:42] == (inst[8:6] + 3'd3));
  // Original rvvcore_spec.sv:6547; re-rooted source identity.
  rvvcore_decode_map_vwsub_w_mvx: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b110 && inst[86:81] == 6'b110111 && lcmd_valid |-> lcmd[41:39] == (inst[8:6] + 3'd3) && lcmd[44:42] == (inst[8:6] + 3'd3));
  // Original rvvcore_spec.sv:6567; re-rooted source identity.
  rvvcore_decode_map_vwmulu_mvx: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b110 && inst[86:81] == 6'b111000 && lcmd_valid |-> lcmd[41:39] == (inst[8:6] + 3'd3) && lcmd[44:42] == (inst[8:6] + 3'd2));
  // Original rvvcore_spec.sv:6580; re-rooted source identity.
  rvvcore_decode_map_vwmulsu_mvx: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b110 && inst[86:81] == 6'b111010 && lcmd_valid |-> lcmd[41:39] == (inst[8:6] + 3'd3) && lcmd[44:42] == (inst[8:6] + 3'd2));
  // Original rvvcore_spec.sv:6593; re-rooted source identity.
  rvvcore_decode_map_vwmul_mvx: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b110 && inst[86:81] == 6'b111011 && lcmd_valid |-> lcmd[41:39] == (inst[8:6] + 3'd3) && lcmd[44:42] == (inst[8:6] + 3'd2));
  // Original rvvcore_spec.sv:6606; re-rooted source identity.
  rvvcore_decode_map_vwmaccu_mvx: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b110 && inst[86:81] == 6'b111100 && lcmd_valid |-> lcmd[41:39] == (inst[8:6] + 3'd3) && lcmd[44:42] == (inst[8:6] + 3'd2));
  // Original rvvcore_spec.sv:6619; re-rooted source identity.
  rvvcore_decode_map_vwmacc_mvx: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b110 && inst[86:81] == 6'b111101 && lcmd_valid |-> lcmd[41:39] == (inst[8:6] + 3'd3) && lcmd[44:42] == (inst[8:6] + 3'd2));
  // Original rvvcore_spec.sv:6632; re-rooted source identity.
  rvvcore_decode_map_vwmaccus_mvx: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b110 && inst[86:81] == 6'b111110 && lcmd_valid |-> lcmd[41:39] == (inst[8:6] + 3'd3) && lcmd[44:42] == (inst[8:6] + 3'd2));
  // Original rvvcore_spec.sv:6645; re-rooted source identity.
  rvvcore_decode_map_vwmaccsu_mvx: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b110 && inst[86:81] == 6'b111111 && lcmd_valid |-> lcmd[41:39] == (inst[8:6] + 3'd3) && lcmd[44:42] == (inst[8:6] + 3'd2));
  // Original rvvcore_spec.sv:6728; re-rooted source identity.
  rvvcore_decode_zve32x_no_fp_decode: assert property (@(posedge clk) inst_valid && (inst[69:67] == 3'b001 || inst[69:67] == 3'b101) |-> !lcmd_valid);
  // Original rvvcore_spec.sv:6740; re-rooted source identity.
  rvvcore_decode_vill_rejects_arithmetic: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'b10 && inst[69:67] != 3'b111 && inst[29] |-> !lcmd_valid);
  // Original rvvcore_spec.sv:6785; re-rooted source identity.
  rvvcore_decode_zve32x_no_sew64_decode: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'b10 && inst[69:67] != 3'b111 && inst[8:6] == 3'b011 |-> !lcmd_valid);
  // Original rvvcore_spec.sv:6819; re-rooted source identity.
  rvvcore_decode_carry_requires_mask: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'b10 && ((inst[86:81] == 6'b010000 && (inst[69:67] == 3'b000 || inst[69:67] == 3'b011 || inst[69:67] == 3'b100)) || (inst[86:81] == 6'b010010 && (inst[69:67] == 3'b000 || inst[69:67] == 3'b100))) && inst[80] == 1'b1 |-> !lcmd_valid);
  // Original rvvcore_spec.sv:6835; re-rooted source identity.
  rvvcore_decode_move_requires_v0_vs2: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'b10 && (inst[69:67] == 3'b000 || inst[69:67] == 3'b011 || inst[69:67] == 3'b100) && inst[86:81] == 6'b010111 && inst[80] == 1'b1 && inst[79:75] != 5'b00000 |-> !lcmd_valid);
  // Original rvvcore_spec.sv:6890; re-rooted source identity.
  rvvcore_decode_masked_vadd_vd_not_v0: assert property (@(posedge clk) inst_valid && inst[69:67] == 3'b000 && inst[86:81] == 6'b000000 && inst[80] == 1'b0 && inst[66:62] == 5'b00000 |-> !lcmd_valid);
  // Original rvvcore_spec.sv:6934; re-rooted source identity.
  rvvcore_decode_vadd_group_alignment: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b000 && inst[86:81] == 6'b000000 && ((inst[5:3] == 3'b001 && (inst[62] || inst[70] || inst[75])) || (inst[5:3] == 3'b010 && (inst[63:62] != 2'b00 || inst[71:70] != 2'b00 || inst[76:75] != 2'b00)) || (inst[5:3] == 3'b011 && (inst[64:62] != 3'b000 || inst[72:70] != 3'b000 || inst[77:75] != 3'b000))) |-> !lcmd_valid);
  // Original rvvcore_spec.sv:6968; re-rooted source identity.
  rvvcore_decode_vadd_group_alignment_arch: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b000 && inst[86:81] == 6'b000000 && ((inst[2:0] == 3'b001 && (inst[62] || inst[70] || inst[75])) || (inst[2:0] == 3'b010 && (inst[63:62] != 2'b00 || inst[71:70] != 2'b00 || inst[76:75] != 2'b00)) || (inst[2:0] == 3'b011 && (inst[64:62] != 3'b000 || inst[72:70] != 3'b000 || inst[77:75] != 3'b000))) |-> !lcmd_valid);
  // Original rvvcore_spec.sv:6990; re-rooted source identity.
  rvvcore_decode_carry_vd_not_v0: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'b10 && ((inst[86:81] == 6'b010000 && (inst[69:67] == 3'b000 || inst[69:67] == 3'b011 || inst[69:67] == 3'b100)) || (inst[86:81] == 6'b010010 && (inst[69:67] == 3'b000 || inst[69:67] == 3'b100))) && inst[66:62] == 5'b00000 |-> !lcmd_valid);
  // Original rvvcore_spec.sv:7038; re-rooted source identity.
  rvvcore_decode_reserved_opivv_quiet: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b000 && inst[86:81] == 6'b010100 |-> !lcmd_valid);
  // Original rvvcore_spec.sv:7047; re-rooted source identity.
  rvvcore_decode_reserved_vsub_vi_quiet: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b011 && inst[86:81] == 6'b000010 |-> !lcmd_valid);
  // Original rvvcore_spec.sv:7058; re-rooted source identity.
  rvvcore_decode_reserved_opivx_quiet: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b100 && inst[86:81] == 6'b110000 |-> !lcmd_valid);
  // Original rvvcore_spec.sv:7069; re-rooted source identity.
  rvvcore_decode_reserved_opmvv_quiet: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b010 && inst[86:81] == 6'b001110 |-> !lcmd_valid);
  // Original rvvcore_spec.sv:7080; re-rooted source identity.
  rvvcore_decode_reserved_opmvx_quiet: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b110 && inst[86:81] == 6'b000000 |-> !lcmd_valid);
  // Original rvvcore_spec.sv:7193; re-rooted source identity.
  rvvcore_decode_map_vmv_x_s_mvv: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b010 && inst[86:81] == 6'b010000 && inst[74:70] == 5'b00000 && lcmd_valid |-> lcmd[44:42] == (inst[8:6] + 3'd2));
  // Original rvvcore_spec.sv:7217; re-rooted source identity.
  rvvcore_decode_map_vcpop_mvv: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b010 && inst[86:81] == 6'b010000 && inst[74:70] == 5'b10000 && lcmd_valid |-> lcmd[44:42] == 3'd1);
  // Original rvvcore_spec.sv:7227; re-rooted source identity.
  rvvcore_decode_map_vfirst_mvv: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b010 && inst[86:81] == 6'b010000 && inst[74:70] == 5'b10001 && lcmd_valid |-> lcmd[44:42] == 3'd1);
  // Original rvvcore_spec.sv:7248; re-rooted source identity.
  rvvcore_decode_map_vmsbf_mvv: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b010 && inst[86:81] == 6'b010100 && inst[74:70] == 5'b00001 && lcmd_valid |-> lcmd[41:39] == 3'd1 && lcmd[44:42] == 3'd1);
  // Original rvvcore_spec.sv:7259; re-rooted source identity.
  rvvcore_decode_map_vmsof_mvv: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b010 && inst[86:81] == 6'b010100 && inst[74:70] == 5'b00010 && lcmd_valid |-> lcmd[41:39] == 3'd1 && lcmd[44:42] == 3'd1);
  // Original rvvcore_spec.sv:7270; re-rooted source identity.
  rvvcore_decode_map_vmsif_mvv: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b010 && inst[86:81] == 6'b010100 && inst[74:70] == 5'b00011 && lcmd_valid |-> lcmd[41:39] == 3'd1 && lcmd[44:42] == 3'd1);
  // Original rvvcore_spec.sv:7285; re-rooted source identity.
  rvvcore_decode_map_viota_mvv: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b010 && inst[86:81] == 6'b010100 && inst[74:70] == 5'b10000 && lcmd_valid |-> lcmd[41:39] == (inst[8:6] + 3'd2) && lcmd[44:42] == 3'd1);
  // Original rvvcore_spec.sv:7297; re-rooted source identity.
  rvvcore_decode_map_vid_mvv: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b010 && inst[86:81] == 6'b010100 && inst[74:70] == 5'b10001 && lcmd_valid |-> lcmd[41:39] == (inst[8:6] + 3'd2));
  // Original rvvcore_spec.sv:7327; re-rooted source identity.
  rvvcore_decode_map_vzext_vsext_vf2_mvv: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b010 && inst[86:81] == 6'b010010 && (inst[74:70] == 5'b00110 || inst[74:70] == 5'b00111) && inst[8:6] != 3'b000 && lcmd_valid |-> lcmd[44:42] == (inst[8:6] + 3'd1));
  // Original rvvcore_spec.sv:7340; re-rooted source identity.
  rvvcore_decode_map_vzext_vsext_vf4_mvv: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b010 && inst[86:81] == 6'b010010 && (inst[74:70] == 5'b00100 || inst[74:70] == 5'b00101) && inst[8:6] == 3'b010 && lcmd_valid |-> lcmd[44:42] == inst[8:6]);
  // Original rvvcore_spec.sv:7363; re-rooted source identity.
  rvv_rules_accept_vadd_0: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'd2 && inst[69:67] == 3'd0 && inst[86:81] == 6'd0 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && !inst[29] && inst[28:21] == 8'd1 && inst[20:14] == 7'd0 && inst[8:6] == 3'd0 && inst[5:0] == 6'd0 |-> lcmd_valid);
  // Original rvvcore_spec.sv:7379; re-rooted source identity.
  rvv_rules_accept_vadd_4: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'd2 && inst[69:67] == 3'd4 && inst[86:81] == 6'd0 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && !inst[29] && inst[28:21] == 8'd1 && inst[20:14] == 7'd0 && inst[8:6] == 3'd0 && inst[5:0] == 6'd0 |-> lcmd_valid);
  // Original rvvcore_spec.sv:7395; re-rooted source identity.
  rvv_rules_accept_vadd_3: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'd2 && inst[69:67] == 3'd3 && inst[86:81] == 6'd0 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd1 && inst[66:62] == 5'd24 && !inst[29] && inst[28:21] == 8'd1 && inst[20:14] == 7'd0 && inst[8:6] == 3'd0 && inst[5:0] == 6'd0 |-> lcmd_valid);
  // Original rvvcore_spec.sv:7411; re-rooted source identity.
  rvv_rules_accept_vredsum_2: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'd2 && inst[69:67] == 3'd2 && inst[86:81] == 6'd0 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && !inst[29] && inst[28:21] == 8'd1 && inst[20:14] == 7'd0 && inst[8:6] == 3'd0 && inst[5:0] == 6'd0 |-> lcmd_valid);
  // Original rvvcore_spec.sv:7427; re-rooted source identity.
  rvv_rules_accept_vredand_2: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'd2 && inst[69:67] == 3'd2 && inst[86:81] == 6'd1 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && !inst[29] && inst[28:21] == 8'd1 && inst[20:14] == 7'd0 && inst[8:6] == 3'd0 && inst[5:0] == 6'd0 |-> lcmd_valid);
  // Original rvvcore_spec.sv:7443; re-rooted source identity.
  rvv_rules_accept_vsub_0: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'd2 && inst[69:67] == 3'd0 && inst[86:81] == 6'd2 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && !inst[29] && inst[28:21] == 8'd1 && inst[20:14] == 7'd0 && inst[8:6] == 3'd0 && inst[5:0] == 6'd0 |-> lcmd_valid);
  // Original rvvcore_spec.sv:7459; re-rooted source identity.
  rvv_rules_accept_vsub_4: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'd2 && inst[69:67] == 3'd4 && inst[86:81] == 6'd2 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && !inst[29] && inst[28:21] == 8'd1 && inst[20:14] == 7'd0 && inst[8:6] == 3'd0 && inst[5:0] == 6'd0 |-> lcmd_valid);
  // Original rvvcore_spec.sv:7475; re-rooted source identity.
  rvv_rules_accept_vredor_2: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'd2 && inst[69:67] == 3'd2 && inst[86:81] == 6'd2 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && !inst[29] && inst[28:21] == 8'd1 && inst[20:14] == 7'd0 && inst[8:6] == 3'd0 && inst[5:0] == 6'd0 |-> lcmd_valid);
  // Original rvvcore_spec.sv:7491; re-rooted source identity.
  rvv_rules_accept_vrsub_4: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'd2 && inst[69:67] == 3'd4 && inst[86:81] == 6'd3 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && !inst[29] && inst[28:21] == 8'd1 && inst[20:14] == 7'd0 && inst[8:6] == 3'd0 && inst[5:0] == 6'd0 |-> lcmd_valid);
  // Original rvvcore_spec.sv:7507; re-rooted source identity.
  rvv_rules_accept_vrsub_3: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'd2 && inst[69:67] == 3'd3 && inst[86:81] == 6'd3 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd1 && inst[66:62] == 5'd24 && !inst[29] && inst[28:21] == 8'd1 && inst[20:14] == 7'd0 && inst[8:6] == 3'd0 && inst[5:0] == 6'd0 |-> lcmd_valid);
  // Original rvvcore_spec.sv:7523; re-rooted source identity.
  rvv_rules_accept_vredxor_2: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'd2 && inst[69:67] == 3'd2 && inst[86:81] == 6'd3 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && !inst[29] && inst[28:21] == 8'd1 && inst[20:14] == 7'd0 && inst[8:6] == 3'd0 && inst[5:0] == 6'd0 |-> lcmd_valid);
  // Original rvvcore_spec.sv:7539; re-rooted source identity.
  rvv_rules_accept_vminu_0: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'd2 && inst[69:67] == 3'd0 && inst[86:81] == 6'd4 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && !inst[29] && inst[28:21] == 8'd1 && inst[20:14] == 7'd0 && inst[8:6] == 3'd0 && inst[5:0] == 6'd0 |-> lcmd_valid);
  // Original rvvcore_spec.sv:7555; re-rooted source identity.
  rvv_rules_accept_vminu_4: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'd2 && inst[69:67] == 3'd4 && inst[86:81] == 6'd4 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && !inst[29] && inst[28:21] == 8'd1 && inst[20:14] == 7'd0 && inst[8:6] == 3'd0 && inst[5:0] == 6'd0 |-> lcmd_valid);
  // Original rvvcore_spec.sv:7571; re-rooted source identity.
  rvv_rules_accept_vredminu_2: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'd2 && inst[69:67] == 3'd2 && inst[86:81] == 6'd4 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && !inst[29] && inst[28:21] == 8'd1 && inst[20:14] == 7'd0 && inst[8:6] == 3'd0 && inst[5:0] == 6'd0 |-> lcmd_valid);
  // Original rvvcore_spec.sv:7587; re-rooted source identity.
  rvv_rules_accept_vmin_0: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'd2 && inst[69:67] == 3'd0 && inst[86:81] == 6'd5 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && !inst[29] && inst[28:21] == 8'd1 && inst[20:14] == 7'd0 && inst[8:6] == 3'd0 && inst[5:0] == 6'd0 |-> lcmd_valid);
  // Original rvvcore_spec.sv:7603; re-rooted source identity.
  rvv_rules_accept_vmin_4: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'd2 && inst[69:67] == 3'd4 && inst[86:81] == 6'd5 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && !inst[29] && inst[28:21] == 8'd1 && inst[20:14] == 7'd0 && inst[8:6] == 3'd0 && inst[5:0] == 6'd0 |-> lcmd_valid);
  // Original rvvcore_spec.sv:7619; re-rooted source identity.
  rvv_rules_accept_vredmin_2: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'd2 && inst[69:67] == 3'd2 && inst[86:81] == 6'd5 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && !inst[29] && inst[28:21] == 8'd1 && inst[20:14] == 7'd0 && inst[8:6] == 3'd0 && inst[5:0] == 6'd0 |-> lcmd_valid);
  // Original rvvcore_spec.sv:7635; re-rooted source identity.
  rvv_rules_accept_vmaxu_0: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'd2 && inst[69:67] == 3'd0 && inst[86:81] == 6'd6 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && !inst[29] && inst[28:21] == 8'd1 && inst[20:14] == 7'd0 && inst[8:6] == 3'd0 && inst[5:0] == 6'd0 |-> lcmd_valid);
  // Original rvvcore_spec.sv:7651; re-rooted source identity.
  rvv_rules_accept_vmaxu_4: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'd2 && inst[69:67] == 3'd4 && inst[86:81] == 6'd6 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && !inst[29] && inst[28:21] == 8'd1 && inst[20:14] == 7'd0 && inst[8:6] == 3'd0 && inst[5:0] == 6'd0 |-> lcmd_valid);
  // Original rvvcore_spec.sv:7667; re-rooted source identity.
  rvv_rules_accept_vredmaxu_2: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'd2 && inst[69:67] == 3'd2 && inst[86:81] == 6'd6 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && !inst[29] && inst[28:21] == 8'd1 && inst[20:14] == 7'd0 && inst[8:6] == 3'd0 && inst[5:0] == 6'd0 |-> lcmd_valid);
  // Original rvvcore_spec.sv:7683; re-rooted source identity.
  rvv_rules_accept_vmax_0: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'd2 && inst[69:67] == 3'd0 && inst[86:81] == 6'd7 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && !inst[29] && inst[28:21] == 8'd1 && inst[20:14] == 7'd0 && inst[8:6] == 3'd0 && inst[5:0] == 6'd0 |-> lcmd_valid);
  // Original rvvcore_spec.sv:7699; re-rooted source identity.
  rvv_rules_accept_vmax_4: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'd2 && inst[69:67] == 3'd4 && inst[86:81] == 6'd7 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && !inst[29] && inst[28:21] == 8'd1 && inst[20:14] == 7'd0 && inst[8:6] == 3'd0 && inst[5:0] == 6'd0 |-> lcmd_valid);
  // Original rvvcore_spec.sv:7715; re-rooted source identity.
  rvv_rules_accept_vredmax_2: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'd2 && inst[69:67] == 3'd2 && inst[86:81] == 6'd7 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && !inst[29] && inst[28:21] == 8'd1 && inst[20:14] == 7'd0 && inst[8:6] == 3'd0 && inst[5:0] == 6'd0 |-> lcmd_valid);
  // Original rvvcore_spec.sv:7731; re-rooted source identity.
  rvv_rules_accept_vaaddu_2: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'd2 && inst[69:67] == 3'd2 && inst[86:81] == 6'd8 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && !inst[29] && inst[28:21] == 8'd1 && inst[20:14] == 7'd0 && inst[8:6] == 3'd0 && inst[5:0] == 6'd0 |-> lcmd_valid);
  // Original rvvcore_spec.sv:7747; re-rooted source identity.
  rvv_rules_accept_vaaddu_6: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'd2 && inst[69:67] == 3'd6 && inst[86:81] == 6'd8 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && !inst[29] && inst[28:21] == 8'd1 && inst[20:14] == 7'd0 && inst[8:6] == 3'd0 && inst[5:0] == 6'd0 |-> lcmd_valid);
  // Original rvvcore_spec.sv:7763; re-rooted source identity.
  rvv_rules_accept_vand_0: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'd2 && inst[69:67] == 3'd0 && inst[86:81] == 6'd9 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && !inst[29] && inst[28:21] == 8'd1 && inst[20:14] == 7'd0 && inst[8:6] == 3'd0 && inst[5:0] == 6'd0 |-> lcmd_valid);
  // Original rvvcore_spec.sv:7779; re-rooted source identity.
  rvv_rules_accept_vand_4: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'd2 && inst[69:67] == 3'd4 && inst[86:81] == 6'd9 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && !inst[29] && inst[28:21] == 8'd1 && inst[20:14] == 7'd0 && inst[8:6] == 3'd0 && inst[5:0] == 6'd0 |-> lcmd_valid);
  // Original rvvcore_spec.sv:7795; re-rooted source identity.
  rvv_rules_accept_vand_3: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'd2 && inst[69:67] == 3'd3 && inst[86:81] == 6'd9 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd1 && inst[66:62] == 5'd24 && !inst[29] && inst[28:21] == 8'd1 && inst[20:14] == 7'd0 && inst[8:6] == 3'd0 && inst[5:0] == 6'd0 |-> lcmd_valid);
  // Original rvvcore_spec.sv:7811; re-rooted source identity.
  rvv_rules_accept_vaadd_2: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'd2 && inst[69:67] == 3'd2 && inst[86:81] == 6'd9 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && !inst[29] && inst[28:21] == 8'd1 && inst[20:14] == 7'd0 && inst[8:6] == 3'd0 && inst[5:0] == 6'd0 |-> lcmd_valid);
  // Original rvvcore_spec.sv:7827; re-rooted source identity.
  rvv_rules_accept_vaadd_6: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'd2 && inst[69:67] == 3'd6 && inst[86:81] == 6'd9 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && !inst[29] && inst[28:21] == 8'd1 && inst[20:14] == 7'd0 && inst[8:6] == 3'd0 && inst[5:0] == 6'd0 |-> lcmd_valid);
  // Original rvvcore_spec.sv:7843; re-rooted source identity.
  rvv_rules_accept_vor_0: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'd2 && inst[69:67] == 3'd0 && inst[86:81] == 6'd10 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && !inst[29] && inst[28:21] == 8'd1 && inst[20:14] == 7'd0 && inst[8:6] == 3'd0 && inst[5:0] == 6'd0 |-> lcmd_valid);
  // Original rvvcore_spec.sv:7859; re-rooted source identity.
  rvv_rules_accept_vor_4: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'd2 && inst[69:67] == 3'd4 && inst[86:81] == 6'd10 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && !inst[29] && inst[28:21] == 8'd1 && inst[20:14] == 7'd0 && inst[8:6] == 3'd0 && inst[5:0] == 6'd0 |-> lcmd_valid);
  // Original rvvcore_spec.sv:7875; re-rooted source identity.
  rvv_rules_accept_vor_3: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'd2 && inst[69:67] == 3'd3 && inst[86:81] == 6'd10 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd1 && inst[66:62] == 5'd24 && !inst[29] && inst[28:21] == 8'd1 && inst[20:14] == 7'd0 && inst[8:6] == 3'd0 && inst[5:0] == 6'd0 |-> lcmd_valid);
  // Original rvvcore_spec.sv:7891; re-rooted source identity.
  rvv_rules_accept_vasubu_2: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'd2 && inst[69:67] == 3'd2 && inst[86:81] == 6'd10 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && !inst[29] && inst[28:21] == 8'd1 && inst[20:14] == 7'd0 && inst[8:6] == 3'd0 && inst[5:0] == 6'd0 |-> lcmd_valid);
  // Original rvvcore_spec.sv:7907; re-rooted source identity.
  rvv_rules_accept_vasubu_6: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'd2 && inst[69:67] == 3'd6 && inst[86:81] == 6'd10 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && !inst[29] && inst[28:21] == 8'd1 && inst[20:14] == 7'd0 && inst[8:6] == 3'd0 && inst[5:0] == 6'd0 |-> lcmd_valid);
  // Original rvvcore_spec.sv:7923; re-rooted source identity.
  rvv_rules_accept_vxor_0: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'd2 && inst[69:67] == 3'd0 && inst[86:81] == 6'd11 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && !inst[29] && inst[28:21] == 8'd1 && inst[20:14] == 7'd0 && inst[8:6] == 3'd0 && inst[5:0] == 6'd0 |-> lcmd_valid);
  // Original rvvcore_spec.sv:7939; re-rooted source identity.
  rvv_rules_accept_vxor_4: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'd2 && inst[69:67] == 3'd4 && inst[86:81] == 6'd11 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && !inst[29] && inst[28:21] == 8'd1 && inst[20:14] == 7'd0 && inst[8:6] == 3'd0 && inst[5:0] == 6'd0 |-> lcmd_valid);
  // Original rvvcore_spec.sv:7955; re-rooted source identity.
  rvv_rules_accept_vxor_3: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'd2 && inst[69:67] == 3'd3 && inst[86:81] == 6'd11 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd1 && inst[66:62] == 5'd24 && !inst[29] && inst[28:21] == 8'd1 && inst[20:14] == 7'd0 && inst[8:6] == 3'd0 && inst[5:0] == 6'd0 |-> lcmd_valid);
  // Original rvvcore_spec.sv:7971; re-rooted source identity.
  rvv_rules_accept_vasub_2: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'd2 && inst[69:67] == 3'd2 && inst[86:81] == 6'd11 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && !inst[29] && inst[28:21] == 8'd1 && inst[20:14] == 7'd0 && inst[8:6] == 3'd0 && inst[5:0] == 6'd0 |-> lcmd_valid);
  // Original rvvcore_spec.sv:7987; re-rooted source identity.
  rvv_rules_accept_vasub_6: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'd2 && inst[69:67] == 3'd6 && inst[86:81] == 6'd11 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && !inst[29] && inst[28:21] == 8'd1 && inst[20:14] == 7'd0 && inst[8:6] == 3'd0 && inst[5:0] == 6'd0 |-> lcmd_valid);
  // Original rvvcore_spec.sv:8003; re-rooted source identity.
  rvv_rules_accept_vrgather_0: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'd2 && inst[69:67] == 3'd0 && inst[86:81] == 6'd12 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && !inst[29] && inst[28:21] == 8'd1 && inst[20:14] == 7'd0 && inst[8:6] == 3'd0 && inst[5:0] == 6'd0 |-> lcmd_valid);
  // Original rvvcore_spec.sv:8019; re-rooted source identity.
  rvv_rules_accept_vrgather_4: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'd2 && inst[69:67] == 3'd4 && inst[86:81] == 6'd12 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && !inst[29] && inst[28:21] == 8'd1 && inst[20:14] == 7'd0 && inst[8:6] == 3'd0 && inst[5:0] == 6'd0 |-> lcmd_valid);
  // Original rvvcore_spec.sv:8035; re-rooted source identity.
  rvv_rules_accept_vrgather_3: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'd2 && inst[69:67] == 3'd3 && inst[86:81] == 6'd12 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd1 && inst[66:62] == 5'd24 && !inst[29] && inst[28:21] == 8'd1 && inst[20:14] == 7'd0 && inst[8:6] == 3'd0 && inst[5:0] == 6'd0 |-> lcmd_valid);
  // Original rvvcore_spec.sv:8051; re-rooted source identity.
  rvv_rules_accept_vslideup_4: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'd2 && inst[69:67] == 3'd4 && inst[86:81] == 6'd14 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && !inst[29] && inst[28:21] == 8'd1 && inst[20:14] == 7'd0 && inst[8:6] == 3'd0 && inst[5:0] == 6'd0 |-> lcmd_valid);
  // Original rvvcore_spec.sv:8067; re-rooted source identity.
  rvv_rules_accept_vslideup_3: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'd2 && inst[69:67] == 3'd3 && inst[86:81] == 6'd14 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd1 && inst[66:62] == 5'd24 && !inst[29] && inst[28:21] == 8'd1 && inst[20:14] == 7'd0 && inst[8:6] == 3'd0 && inst[5:0] == 6'd0 |-> lcmd_valid);
  // Original rvvcore_spec.sv:8083; re-rooted source identity.
  rvv_rules_accept_vslide1up_6: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'd2 && inst[69:67] == 3'd6 && inst[86:81] == 6'd14 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && !inst[29] && inst[28:21] == 8'd1 && inst[20:14] == 7'd0 && inst[8:6] == 3'd0 && inst[5:0] == 6'd0 |-> lcmd_valid);
  // Original rvvcore_spec.sv:8099; re-rooted source identity.
  rvv_rules_accept_vrgatherei16_0: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'd2 && inst[69:67] == 3'd0 && inst[86:81] == 6'd14 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && !inst[29] && inst[28:21] == 8'd1 && inst[20:14] == 7'd0 && inst[8:6] == 3'd0 && inst[5:0] == 6'd0 |-> lcmd_valid);
  // Original rvvcore_spec.sv:8115; re-rooted source identity.
  rvv_rules_accept_vslidedown_4: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'd2 && inst[69:67] == 3'd4 && inst[86:81] == 6'd15 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && !inst[29] && inst[28:21] == 8'd1 && inst[20:14] == 7'd0 && inst[8:6] == 3'd0 && inst[5:0] == 6'd0 |-> lcmd_valid);
  // Original rvvcore_spec.sv:8131; re-rooted source identity.
  rvv_rules_accept_vslidedown_3: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'd2 && inst[69:67] == 3'd3 && inst[86:81] == 6'd15 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd1 && inst[66:62] == 5'd24 && !inst[29] && inst[28:21] == 8'd1 && inst[20:14] == 7'd0 && inst[8:6] == 3'd0 && inst[5:0] == 6'd0 |-> lcmd_valid);
  // Original rvvcore_spec.sv:8147; re-rooted source identity.
  rvv_rules_accept_vslide1down_6: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'd2 && inst[69:67] == 3'd6 && inst[86:81] == 6'd15 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && !inst[29] && inst[28:21] == 8'd1 && inst[20:14] == 7'd0 && inst[8:6] == 3'd0 && inst[5:0] == 6'd0 |-> lcmd_valid);
  // Original rvvcore_spec.sv:8163; re-rooted source identity.
  rvv_rules_accept_vadc_0: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'd2 && inst[69:67] == 3'd0 && inst[86:81] == 6'd16 && inst[80] == 1'b0 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && !inst[29] && inst[28:21] == 8'd1 && inst[20:14] == 7'd0 && inst[8:6] == 3'd0 && inst[5:0] == 6'd0 |-> lcmd_valid);
  // Original rvvcore_spec.sv:8179; re-rooted source identity.
  rvv_rules_accept_vadc_4: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'd2 && inst[69:67] == 3'd4 && inst[86:81] == 6'd16 && inst[80] == 1'b0 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && !inst[29] && inst[28:21] == 8'd1 && inst[20:14] == 7'd0 && inst[8:6] == 3'd0 && inst[5:0] == 6'd0 |-> lcmd_valid);
  // Original rvvcore_spec.sv:8195; re-rooted source identity.
  rvv_rules_accept_vadc_3: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'd2 && inst[69:67] == 3'd3 && inst[86:81] == 6'd16 && inst[80] == 1'b0 && inst[79:75] == 5'd8 && inst[74:70] == 5'd1 && inst[66:62] == 5'd24 && !inst[29] && inst[28:21] == 8'd1 && inst[20:14] == 7'd0 && inst[8:6] == 3'd0 && inst[5:0] == 6'd0 |-> lcmd_valid);
  // Original rvvcore_spec.sv:8211; re-rooted source identity.
  rvv_rules_accept_vmv_x_s_2: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'd2 && inst[69:67] == 3'd2 && inst[86:81] == 6'd16 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd0 && inst[66:62] == 5'd24 && !inst[29] && inst[28:21] == 8'd1 && inst[20:14] == 7'd0 && inst[8:6] == 3'd0 && inst[5:0] == 6'd0 |-> lcmd_valid);
  // Original rvvcore_spec.sv:8227; re-rooted source identity.
  rvv_rules_accept_vcpop_2: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'd2 && inst[69:67] == 3'd2 && inst[86:81] == 6'd16 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && !inst[29] && inst[28:21] == 8'd1 && inst[20:14] == 7'd0 && inst[8:6] == 3'd0 && inst[5:0] == 6'd0 |-> lcmd_valid);
  // Original rvvcore_spec.sv:8243; re-rooted source identity.
  rvv_rules_accept_vfirst_2: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'd2 && inst[69:67] == 3'd2 && inst[86:81] == 6'd16 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd17 && inst[66:62] == 5'd24 && !inst[29] && inst[28:21] == 8'd1 && inst[20:14] == 7'd0 && inst[8:6] == 3'd0 && inst[5:0] == 6'd0 |-> lcmd_valid);
  // Original rvvcore_spec.sv:8259; re-rooted source identity.
  rvv_rules_accept_vmv_s_x_6: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'd2 && inst[69:67] == 3'd6 && inst[86:81] == 6'd16 && inst[80] == 1'b1 && inst[79:75] == 5'd0 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && !inst[29] && inst[28:21] == 8'd1 && inst[20:14] == 7'd0 && inst[8:6] == 3'd0 && inst[5:0] == 6'd0 |-> lcmd_valid);
  // Original rvvcore_spec.sv:8275; re-rooted source identity.
  rvv_rules_accept_vmadc_0: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'd2 && inst[69:67] == 3'd0 && inst[86:81] == 6'd17 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && !inst[29] && inst[28:21] == 8'd1 && inst[20:14] == 7'd0 && inst[8:6] == 3'd0 && inst[5:0] == 6'd0 |-> lcmd_valid);
  // Original rvvcore_spec.sv:8291; re-rooted source identity.
  rvv_rules_accept_vmadc_4: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'd2 && inst[69:67] == 3'd4 && inst[86:81] == 6'd17 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && !inst[29] && inst[28:21] == 8'd1 && inst[20:14] == 7'd0 && inst[8:6] == 3'd0 && inst[5:0] == 6'd0 |-> lcmd_valid);
  // Original rvvcore_spec.sv:8307; re-rooted source identity.
  rvv_rules_accept_vmadc_3: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'd2 && inst[69:67] == 3'd3 && inst[86:81] == 6'd17 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd1 && inst[66:62] == 5'd24 && !inst[29] && inst[28:21] == 8'd1 && inst[20:14] == 7'd0 && inst[8:6] == 3'd0 && inst[5:0] == 6'd0 |-> lcmd_valid);
  // Original rvvcore_spec.sv:8323; re-rooted source identity.
  rvv_rules_accept_vsbc_0: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'd2 && inst[69:67] == 3'd0 && inst[86:81] == 6'd18 && inst[80] == 1'b0 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && !inst[29] && inst[28:21] == 8'd1 && inst[20:14] == 7'd0 && inst[8:6] == 3'd0 && inst[5:0] == 6'd0 |-> lcmd_valid);
  // Original rvvcore_spec.sv:8339; re-rooted source identity.
  rvv_rules_accept_vsbc_4: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'd2 && inst[69:67] == 3'd4 && inst[86:81] == 6'd18 && inst[80] == 1'b0 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && !inst[29] && inst[28:21] == 8'd1 && inst[20:14] == 7'd0 && inst[8:6] == 3'd0 && inst[5:0] == 6'd0 |-> lcmd_valid);
  // Original rvvcore_spec.sv:8355; re-rooted source identity.
  rvv_rules_accept_vzext_vf2_2: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'd2 && inst[69:67] == 3'd2 && inst[86:81] == 6'd18 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd6 && inst[66:62] == 5'd24 && !inst[29] && inst[28:21] == 8'd1 && inst[20:14] == 7'd0 && inst[8:6] == 3'd1 && inst[5:0] == 6'd0 |-> lcmd_valid);
  // Original rvvcore_spec.sv:8371; re-rooted source identity.
  rvv_rules_accept_vsext_vf2_2: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'd2 && inst[69:67] == 3'd2 && inst[86:81] == 6'd18 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd7 && inst[66:62] == 5'd24 && !inst[29] && inst[28:21] == 8'd1 && inst[20:14] == 7'd0 && inst[8:6] == 3'd1 && inst[5:0] == 6'd0 |-> lcmd_valid);
  // Original rvvcore_spec.sv:8387; re-rooted source identity.
  rvv_rules_accept_vzext_vf4_2: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'd2 && inst[69:67] == 3'd2 && inst[86:81] == 6'd18 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd4 && inst[66:62] == 5'd24 && !inst[29] && inst[28:21] == 8'd1 && inst[20:14] == 7'd0 && inst[8:6] == 3'd2 && inst[5:0] == 6'd0 |-> lcmd_valid);
  // Original rvvcore_spec.sv:8403; re-rooted source identity.
  rvv_rules_accept_vsext_vf4_2: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'd2 && inst[69:67] == 3'd2 && inst[86:81] == 6'd18 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd5 && inst[66:62] == 5'd24 && !inst[29] && inst[28:21] == 8'd1 && inst[20:14] == 7'd0 && inst[8:6] == 3'd2 && inst[5:0] == 6'd0 |-> lcmd_valid);
  // Original rvvcore_spec.sv:8419; re-rooted source identity.
  rvv_rules_accept_vmsbc_0: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'd2 && inst[69:67] == 3'd0 && inst[86:81] == 6'd19 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && !inst[29] && inst[28:21] == 8'd1 && inst[20:14] == 7'd0 && inst[8:6] == 3'd0 && inst[5:0] == 6'd0 |-> lcmd_valid);
  // Original rvvcore_spec.sv:8435; re-rooted source identity.
  rvv_rules_accept_vmsbc_4: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'd2 && inst[69:67] == 3'd4 && inst[86:81] == 6'd19 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && !inst[29] && inst[28:21] == 8'd1 && inst[20:14] == 7'd0 && inst[8:6] == 3'd0 && inst[5:0] == 6'd0 |-> lcmd_valid);
  // Original rvvcore_spec.sv:8451; re-rooted source identity.
  rvv_rules_accept_vmsbf_2: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'd2 && inst[69:67] == 3'd2 && inst[86:81] == 6'd20 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd1 && inst[66:62] == 5'd24 && !inst[29] && inst[28:21] == 8'd1 && inst[20:14] == 7'd0 && inst[8:6] == 3'd0 && inst[5:0] == 6'd0 |-> lcmd_valid);
  // Original rvvcore_spec.sv:8467; re-rooted source identity.
  rvv_rules_accept_vmsof_2: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'd2 && inst[69:67] == 3'd2 && inst[86:81] == 6'd20 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd2 && inst[66:62] == 5'd24 && !inst[29] && inst[28:21] == 8'd1 && inst[20:14] == 7'd0 && inst[8:6] == 3'd0 && inst[5:0] == 6'd0 |-> lcmd_valid);
  // Original rvvcore_spec.sv:8483; re-rooted source identity.
  rvv_rules_accept_vmsif_2: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'd2 && inst[69:67] == 3'd2 && inst[86:81] == 6'd20 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd3 && inst[66:62] == 5'd24 && !inst[29] && inst[28:21] == 8'd1 && inst[20:14] == 7'd0 && inst[8:6] == 3'd0 && inst[5:0] == 6'd0 |-> lcmd_valid);
  // Original rvvcore_spec.sv:8499; re-rooted source identity.
  rvv_rules_accept_viota_2: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'd2 && inst[69:67] == 3'd2 && inst[86:81] == 6'd20 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && !inst[29] && inst[28:21] == 8'd1 && inst[20:14] == 7'd0 && inst[8:6] == 3'd0 && inst[5:0] == 6'd0 |-> lcmd_valid);
  // Original rvvcore_spec.sv:8515; re-rooted source identity.
  rvv_rules_accept_vid_2: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'd2 && inst[69:67] == 3'd2 && inst[86:81] == 6'd20 && inst[80] == 1'b1 && inst[79:75] == 5'd0 && inst[74:70] == 5'd17 && inst[66:62] == 5'd24 && !inst[29] && inst[28:21] == 8'd1 && inst[20:14] == 7'd0 && inst[8:6] == 3'd0 && inst[5:0] == 6'd0 |-> lcmd_valid);
  // Original rvvcore_spec.sv:8531; re-rooted source identity.
  rvv_rules_accept_vmerge_0: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'd2 && inst[69:67] == 3'd0 && inst[86:81] == 6'd23 && inst[80] == 1'b0 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && !inst[29] && inst[28:21] == 8'd1 && inst[20:14] == 7'd0 && inst[8:6] == 3'd0 && inst[5:0] == 6'd0 |-> lcmd_valid);
  // Original rvvcore_spec.sv:8547; re-rooted source identity.
  rvv_rules_accept_vmv_0: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'd2 && inst[69:67] == 3'd0 && inst[86:81] == 6'd23 && inst[80] == 1'b1 && inst[79:75] == 5'd0 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && !inst[29] && inst[28:21] == 8'd1 && inst[20:14] == 7'd0 && inst[8:6] == 3'd0 && inst[5:0] == 6'd0 |-> lcmd_valid);
  // Original rvvcore_spec.sv:8563; re-rooted source identity.
  rvv_rules_accept_vmerge_4: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'd2 && inst[69:67] == 3'd4 && inst[86:81] == 6'd23 && inst[80] == 1'b0 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && !inst[29] && inst[28:21] == 8'd1 && inst[20:14] == 7'd0 && inst[8:6] == 3'd0 && inst[5:0] == 6'd0 |-> lcmd_valid);
  // Original rvvcore_spec.sv:8579; re-rooted source identity.
  rvv_rules_accept_vmv_4: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'd2 && inst[69:67] == 3'd4 && inst[86:81] == 6'd23 && inst[80] == 1'b1 && inst[79:75] == 5'd0 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && !inst[29] && inst[28:21] == 8'd1 && inst[20:14] == 7'd0 && inst[8:6] == 3'd0 && inst[5:0] == 6'd0 |-> lcmd_valid);
  // Original rvvcore_spec.sv:8595; re-rooted source identity.
  rvv_rules_accept_vmerge_3: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'd2 && inst[69:67] == 3'd3 && inst[86:81] == 6'd23 && inst[80] == 1'b0 && inst[79:75] == 5'd8 && inst[74:70] == 5'd1 && inst[66:62] == 5'd24 && !inst[29] && inst[28:21] == 8'd1 && inst[20:14] == 7'd0 && inst[8:6] == 3'd0 && inst[5:0] == 6'd0 |-> lcmd_valid);
  // Original rvvcore_spec.sv:8611; re-rooted source identity.
  rvv_rules_accept_vmv_3: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'd2 && inst[69:67] == 3'd3 && inst[86:81] == 6'd23 && inst[80] == 1'b1 && inst[79:75] == 5'd0 && inst[74:70] == 5'd1 && inst[66:62] == 5'd24 && !inst[29] && inst[28:21] == 8'd1 && inst[20:14] == 7'd0 && inst[8:6] == 3'd0 && inst[5:0] == 6'd0 |-> lcmd_valid);
  // Original rvvcore_spec.sv:8627; re-rooted source identity.
  rvv_rules_accept_vcompress_2: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'd2 && inst[69:67] == 3'd2 && inst[86:81] == 6'd23 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && !inst[29] && inst[28:21] == 8'd1 && inst[20:14] == 7'd0 && inst[8:6] == 3'd0 && inst[5:0] == 6'd0 |-> lcmd_valid);
  // Original rvvcore_spec.sv:8643; re-rooted source identity.
  rvv_rules_accept_vmseq_0: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'd2 && inst[69:67] == 3'd0 && inst[86:81] == 6'd24 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && !inst[29] && inst[28:21] == 8'd1 && inst[20:14] == 7'd0 && inst[8:6] == 3'd0 && inst[5:0] == 6'd0 |-> lcmd_valid);
  // Original rvvcore_spec.sv:8659; re-rooted source identity.
  rvv_rules_accept_vmseq_4: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'd2 && inst[69:67] == 3'd4 && inst[86:81] == 6'd24 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && !inst[29] && inst[28:21] == 8'd1 && inst[20:14] == 7'd0 && inst[8:6] == 3'd0 && inst[5:0] == 6'd0 |-> lcmd_valid);
  // Original rvvcore_spec.sv:8675; re-rooted source identity.
  rvv_rules_accept_vmseq_3: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'd2 && inst[69:67] == 3'd3 && inst[86:81] == 6'd24 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd1 && inst[66:62] == 5'd24 && !inst[29] && inst[28:21] == 8'd1 && inst[20:14] == 7'd0 && inst[8:6] == 3'd0 && inst[5:0] == 6'd0 |-> lcmd_valid);
  // Original rvvcore_spec.sv:8691; re-rooted source identity.
  rvv_rules_accept_vmandnot_2: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'd2 && inst[69:67] == 3'd2 && inst[86:81] == 6'd24 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && !inst[29] && inst[28:21] == 8'd1 && inst[20:14] == 7'd0 && inst[8:6] == 3'd0 && inst[5:0] == 6'd0 |-> lcmd_valid);
  // Original rvvcore_spec.sv:8707; re-rooted source identity.
  rvv_rules_accept_vmsne_0: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'd2 && inst[69:67] == 3'd0 && inst[86:81] == 6'd25 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && !inst[29] && inst[28:21] == 8'd1 && inst[20:14] == 7'd0 && inst[8:6] == 3'd0 && inst[5:0] == 6'd0 |-> lcmd_valid);
  // Original rvvcore_spec.sv:8723; re-rooted source identity.
  rvv_rules_accept_vmsne_4: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'd2 && inst[69:67] == 3'd4 && inst[86:81] == 6'd25 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && !inst[29] && inst[28:21] == 8'd1 && inst[20:14] == 7'd0 && inst[8:6] == 3'd0 && inst[5:0] == 6'd0 |-> lcmd_valid);
  // Original rvvcore_spec.sv:8739; re-rooted source identity.
  rvv_rules_accept_vmsne_3: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'd2 && inst[69:67] == 3'd3 && inst[86:81] == 6'd25 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd1 && inst[66:62] == 5'd24 && !inst[29] && inst[28:21] == 8'd1 && inst[20:14] == 7'd0 && inst[8:6] == 3'd0 && inst[5:0] == 6'd0 |-> lcmd_valid);
  // Original rvvcore_spec.sv:8755; re-rooted source identity.
  rvv_rules_accept_vmand_2: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'd2 && inst[69:67] == 3'd2 && inst[86:81] == 6'd25 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && !inst[29] && inst[28:21] == 8'd1 && inst[20:14] == 7'd0 && inst[8:6] == 3'd0 && inst[5:0] == 6'd0 |-> lcmd_valid);
  // Original rvvcore_spec.sv:8771; re-rooted source identity.
  rvv_rules_accept_vmsltu_0: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'd2 && inst[69:67] == 3'd0 && inst[86:81] == 6'd26 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && !inst[29] && inst[28:21] == 8'd1 && inst[20:14] == 7'd0 && inst[8:6] == 3'd0 && inst[5:0] == 6'd0 |-> lcmd_valid);
  // Original rvvcore_spec.sv:8787; re-rooted source identity.
  rvv_rules_accept_vmsltu_4: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'd2 && inst[69:67] == 3'd4 && inst[86:81] == 6'd26 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && !inst[29] && inst[28:21] == 8'd1 && inst[20:14] == 7'd0 && inst[8:6] == 3'd0 && inst[5:0] == 6'd0 |-> lcmd_valid);
  // Original rvvcore_spec.sv:8803; re-rooted source identity.
  rvv_rules_accept_vmor_2: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'd2 && inst[69:67] == 3'd2 && inst[86:81] == 6'd26 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && !inst[29] && inst[28:21] == 8'd1 && inst[20:14] == 7'd0 && inst[8:6] == 3'd0 && inst[5:0] == 6'd0 |-> lcmd_valid);
  // Original rvvcore_spec.sv:8819; re-rooted source identity.
  rvv_rules_accept_vmslt_0: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'd2 && inst[69:67] == 3'd0 && inst[86:81] == 6'd27 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && !inst[29] && inst[28:21] == 8'd1 && inst[20:14] == 7'd0 && inst[8:6] == 3'd0 && inst[5:0] == 6'd0 |-> lcmd_valid);
  // Original rvvcore_spec.sv:8835; re-rooted source identity.
  rvv_rules_accept_vmslt_4: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'd2 && inst[69:67] == 3'd4 && inst[86:81] == 6'd27 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && !inst[29] && inst[28:21] == 8'd1 && inst[20:14] == 7'd0 && inst[8:6] == 3'd0 && inst[5:0] == 6'd0 |-> lcmd_valid);
  // Original rvvcore_spec.sv:8851; re-rooted source identity.
  rvv_rules_accept_vmxor_2: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'd2 && inst[69:67] == 3'd2 && inst[86:81] == 6'd27 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && !inst[29] && inst[28:21] == 8'd1 && inst[20:14] == 7'd0 && inst[8:6] == 3'd0 && inst[5:0] == 6'd0 |-> lcmd_valid);
  // Original rvvcore_spec.sv:8867; re-rooted source identity.
  rvv_rules_accept_vmsleu_0: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'd2 && inst[69:67] == 3'd0 && inst[86:81] == 6'd28 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && !inst[29] && inst[28:21] == 8'd1 && inst[20:14] == 7'd0 && inst[8:6] == 3'd0 && inst[5:0] == 6'd0 |-> lcmd_valid);
  // Original rvvcore_spec.sv:8883; re-rooted source identity.
  rvv_rules_accept_vmsleu_4: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'd2 && inst[69:67] == 3'd4 && inst[86:81] == 6'd28 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && !inst[29] && inst[28:21] == 8'd1 && inst[20:14] == 7'd0 && inst[8:6] == 3'd0 && inst[5:0] == 6'd0 |-> lcmd_valid);
  // Original rvvcore_spec.sv:8899; re-rooted source identity.
  rvv_rules_accept_vmsleu_3: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'd2 && inst[69:67] == 3'd3 && inst[86:81] == 6'd28 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd1 && inst[66:62] == 5'd24 && !inst[29] && inst[28:21] == 8'd1 && inst[20:14] == 7'd0 && inst[8:6] == 3'd0 && inst[5:0] == 6'd0 |-> lcmd_valid);
  // Original rvvcore_spec.sv:8915; re-rooted source identity.
  rvv_rules_accept_vmornot_2: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'd2 && inst[69:67] == 3'd2 && inst[86:81] == 6'd28 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && !inst[29] && inst[28:21] == 8'd1 && inst[20:14] == 7'd0 && inst[8:6] == 3'd0 && inst[5:0] == 6'd0 |-> lcmd_valid);
  // Original rvvcore_spec.sv:8931; re-rooted source identity.
  rvv_rules_accept_vmsle_0: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'd2 && inst[69:67] == 3'd0 && inst[86:81] == 6'd29 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && !inst[29] && inst[28:21] == 8'd1 && inst[20:14] == 7'd0 && inst[8:6] == 3'd0 && inst[5:0] == 6'd0 |-> lcmd_valid);
  // Original rvvcore_spec.sv:8947; re-rooted source identity.
  rvv_rules_accept_vmsle_4: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'd2 && inst[69:67] == 3'd4 && inst[86:81] == 6'd29 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && !inst[29] && inst[28:21] == 8'd1 && inst[20:14] == 7'd0 && inst[8:6] == 3'd0 && inst[5:0] == 6'd0 |-> lcmd_valid);
  // Original rvvcore_spec.sv:8963; re-rooted source identity.
  rvv_rules_accept_vmsle_3: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'd2 && inst[69:67] == 3'd3 && inst[86:81] == 6'd29 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd1 && inst[66:62] == 5'd24 && !inst[29] && inst[28:21] == 8'd1 && inst[20:14] == 7'd0 && inst[8:6] == 3'd0 && inst[5:0] == 6'd0 |-> lcmd_valid);
  // Original rvvcore_spec.sv:8979; re-rooted source identity.
  rvv_rules_accept_vmnand_2: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'd2 && inst[69:67] == 3'd2 && inst[86:81] == 6'd29 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && !inst[29] && inst[28:21] == 8'd1 && inst[20:14] == 7'd0 && inst[8:6] == 3'd0 && inst[5:0] == 6'd0 |-> lcmd_valid);
  // Original rvvcore_spec.sv:8995; re-rooted source identity.
  rvv_rules_accept_vmsgtu_4: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'd2 && inst[69:67] == 3'd4 && inst[86:81] == 6'd30 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && !inst[29] && inst[28:21] == 8'd1 && inst[20:14] == 7'd0 && inst[8:6] == 3'd0 && inst[5:0] == 6'd0 |-> lcmd_valid);
  // Original rvvcore_spec.sv:9011; re-rooted source identity.
  rvv_rules_accept_vmsgtu_3: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'd2 && inst[69:67] == 3'd3 && inst[86:81] == 6'd30 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd1 && inst[66:62] == 5'd24 && !inst[29] && inst[28:21] == 8'd1 && inst[20:14] == 7'd0 && inst[8:6] == 3'd0 && inst[5:0] == 6'd0 |-> lcmd_valid);
  // Original rvvcore_spec.sv:9027; re-rooted source identity.
  rvv_rules_accept_vmnor_2: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'd2 && inst[69:67] == 3'd2 && inst[86:81] == 6'd30 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && !inst[29] && inst[28:21] == 8'd1 && inst[20:14] == 7'd0 && inst[8:6] == 3'd0 && inst[5:0] == 6'd0 |-> lcmd_valid);
  // Original rvvcore_spec.sv:9043; re-rooted source identity.
  rvv_rules_accept_vmsgt_4: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'd2 && inst[69:67] == 3'd4 && inst[86:81] == 6'd31 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && !inst[29] && inst[28:21] == 8'd1 && inst[20:14] == 7'd0 && inst[8:6] == 3'd0 && inst[5:0] == 6'd0 |-> lcmd_valid);
  // Original rvvcore_spec.sv:9059; re-rooted source identity.
  rvv_rules_accept_vmsgt_3: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'd2 && inst[69:67] == 3'd3 && inst[86:81] == 6'd31 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd1 && inst[66:62] == 5'd24 && !inst[29] && inst[28:21] == 8'd1 && inst[20:14] == 7'd0 && inst[8:6] == 3'd0 && inst[5:0] == 6'd0 |-> lcmd_valid);
  // Original rvvcore_spec.sv:9075; re-rooted source identity.
  rvv_rules_accept_vmxnor_2: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'd2 && inst[69:67] == 3'd2 && inst[86:81] == 6'd31 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && !inst[29] && inst[28:21] == 8'd1 && inst[20:14] == 7'd0 && inst[8:6] == 3'd0 && inst[5:0] == 6'd0 |-> lcmd_valid);
  // Original rvvcore_spec.sv:9091; re-rooted source identity.
  rvv_rules_accept_vsaddu_0: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'd2 && inst[69:67] == 3'd0 && inst[86:81] == 6'd32 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && !inst[29] && inst[28:21] == 8'd1 && inst[20:14] == 7'd0 && inst[8:6] == 3'd0 && inst[5:0] == 6'd0 |-> lcmd_valid);
  // Original rvvcore_spec.sv:9107; re-rooted source identity.
  rvv_rules_accept_vsaddu_4: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'd2 && inst[69:67] == 3'd4 && inst[86:81] == 6'd32 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && !inst[29] && inst[28:21] == 8'd1 && inst[20:14] == 7'd0 && inst[8:6] == 3'd0 && inst[5:0] == 6'd0 |-> lcmd_valid);
  // Original rvvcore_spec.sv:9123; re-rooted source identity.
  rvv_rules_accept_vsaddu_3: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'd2 && inst[69:67] == 3'd3 && inst[86:81] == 6'd32 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd1 && inst[66:62] == 5'd24 && !inst[29] && inst[28:21] == 8'd1 && inst[20:14] == 7'd0 && inst[8:6] == 3'd0 && inst[5:0] == 6'd0 |-> lcmd_valid);
  // Original rvvcore_spec.sv:9139; re-rooted source identity.
  rvv_rules_accept_vdivu_2: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'd2 && inst[69:67] == 3'd2 && inst[86:81] == 6'd32 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && !inst[29] && inst[28:21] == 8'd1 && inst[20:14] == 7'd0 && inst[8:6] == 3'd0 && inst[5:0] == 6'd0 |-> lcmd_valid);
  // Original rvvcore_spec.sv:9155; re-rooted source identity.
  rvv_rules_accept_vdivu_6: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'd2 && inst[69:67] == 3'd6 && inst[86:81] == 6'd32 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && !inst[29] && inst[28:21] == 8'd1 && inst[20:14] == 7'd0 && inst[8:6] == 3'd0 && inst[5:0] == 6'd0 |-> lcmd_valid);
  // Original rvvcore_spec.sv:9171; re-rooted source identity.
  rvv_rules_accept_vsadd_0: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'd2 && inst[69:67] == 3'd0 && inst[86:81] == 6'd33 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && !inst[29] && inst[28:21] == 8'd1 && inst[20:14] == 7'd0 && inst[8:6] == 3'd0 && inst[5:0] == 6'd0 |-> lcmd_valid);
  // Original rvvcore_spec.sv:9187; re-rooted source identity.
  rvv_rules_accept_vsadd_4: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'd2 && inst[69:67] == 3'd4 && inst[86:81] == 6'd33 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && !inst[29] && inst[28:21] == 8'd1 && inst[20:14] == 7'd0 && inst[8:6] == 3'd0 && inst[5:0] == 6'd0 |-> lcmd_valid);
  // Original rvvcore_spec.sv:9203; re-rooted source identity.
  rvv_rules_accept_vsadd_3: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'd2 && inst[69:67] == 3'd3 && inst[86:81] == 6'd33 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd1 && inst[66:62] == 5'd24 && !inst[29] && inst[28:21] == 8'd1 && inst[20:14] == 7'd0 && inst[8:6] == 3'd0 && inst[5:0] == 6'd0 |-> lcmd_valid);
  // Original rvvcore_spec.sv:9219; re-rooted source identity.
  rvv_rules_accept_vdiv_2: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'd2 && inst[69:67] == 3'd2 && inst[86:81] == 6'd33 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && !inst[29] && inst[28:21] == 8'd1 && inst[20:14] == 7'd0 && inst[8:6] == 3'd0 && inst[5:0] == 6'd0 |-> lcmd_valid);
  // Original rvvcore_spec.sv:9235; re-rooted source identity.
  rvv_rules_accept_vdiv_6: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'd2 && inst[69:67] == 3'd6 && inst[86:81] == 6'd33 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && !inst[29] && inst[28:21] == 8'd1 && inst[20:14] == 7'd0 && inst[8:6] == 3'd0 && inst[5:0] == 6'd0 |-> lcmd_valid);
  // Original rvvcore_spec.sv:9251; re-rooted source identity.
  rvv_rules_accept_vssubu_0: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'd2 && inst[69:67] == 3'd0 && inst[86:81] == 6'd34 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && !inst[29] && inst[28:21] == 8'd1 && inst[20:14] == 7'd0 && inst[8:6] == 3'd0 && inst[5:0] == 6'd0 |-> lcmd_valid);
  // Original rvvcore_spec.sv:9267; re-rooted source identity.
  rvv_rules_accept_vssubu_4: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'd2 && inst[69:67] == 3'd4 && inst[86:81] == 6'd34 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && !inst[29] && inst[28:21] == 8'd1 && inst[20:14] == 7'd0 && inst[8:6] == 3'd0 && inst[5:0] == 6'd0 |-> lcmd_valid);
  // Original rvvcore_spec.sv:9283; re-rooted source identity.
  rvv_rules_accept_vremu_2: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'd2 && inst[69:67] == 3'd2 && inst[86:81] == 6'd34 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && !inst[29] && inst[28:21] == 8'd1 && inst[20:14] == 7'd0 && inst[8:6] == 3'd0 && inst[5:0] == 6'd0 |-> lcmd_valid);
  // Original rvvcore_spec.sv:9299; re-rooted source identity.
  rvv_rules_accept_vremu_6: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'd2 && inst[69:67] == 3'd6 && inst[86:81] == 6'd34 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && !inst[29] && inst[28:21] == 8'd1 && inst[20:14] == 7'd0 && inst[8:6] == 3'd0 && inst[5:0] == 6'd0 |-> lcmd_valid);
  // Original rvvcore_spec.sv:9315; re-rooted source identity.
  rvv_rules_accept_vssub_0: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'd2 && inst[69:67] == 3'd0 && inst[86:81] == 6'd35 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && !inst[29] && inst[28:21] == 8'd1 && inst[20:14] == 7'd0 && inst[8:6] == 3'd0 && inst[5:0] == 6'd0 |-> lcmd_valid);
  // Original rvvcore_spec.sv:9331; re-rooted source identity.
  rvv_rules_accept_vssub_4: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'd2 && inst[69:67] == 3'd4 && inst[86:81] == 6'd35 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && !inst[29] && inst[28:21] == 8'd1 && inst[20:14] == 7'd0 && inst[8:6] == 3'd0 && inst[5:0] == 6'd0 |-> lcmd_valid);
  // Original rvvcore_spec.sv:9347; re-rooted source identity.
  rvv_rules_accept_vrem_2: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'd2 && inst[69:67] == 3'd2 && inst[86:81] == 6'd35 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && !inst[29] && inst[28:21] == 8'd1 && inst[20:14] == 7'd0 && inst[8:6] == 3'd0 && inst[5:0] == 6'd0 |-> lcmd_valid);
  // Original rvvcore_spec.sv:9363; re-rooted source identity.
  rvv_rules_accept_vrem_6: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'd2 && inst[69:67] == 3'd6 && inst[86:81] == 6'd35 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && !inst[29] && inst[28:21] == 8'd1 && inst[20:14] == 7'd0 && inst[8:6] == 3'd0 && inst[5:0] == 6'd0 |-> lcmd_valid);
  // Original rvvcore_spec.sv:9379; re-rooted source identity.
  rvv_rules_accept_vmulhu_2: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'd2 && inst[69:67] == 3'd2 && inst[86:81] == 6'd36 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && !inst[29] && inst[28:21] == 8'd1 && inst[20:14] == 7'd0 && inst[8:6] == 3'd0 && inst[5:0] == 6'd0 |-> lcmd_valid);
  // Original rvvcore_spec.sv:9395; re-rooted source identity.
  rvv_rules_accept_vmulhu_6: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'd2 && inst[69:67] == 3'd6 && inst[86:81] == 6'd36 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && !inst[29] && inst[28:21] == 8'd1 && inst[20:14] == 7'd0 && inst[8:6] == 3'd0 && inst[5:0] == 6'd0 |-> lcmd_valid);
  // Original rvvcore_spec.sv:9411; re-rooted source identity.
  rvv_rules_accept_vsll_0: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'd2 && inst[69:67] == 3'd0 && inst[86:81] == 6'd37 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && !inst[29] && inst[28:21] == 8'd1 && inst[20:14] == 7'd0 && inst[8:6] == 3'd0 && inst[5:0] == 6'd0 |-> lcmd_valid);
  // Original rvvcore_spec.sv:9427; re-rooted source identity.
  rvv_rules_accept_vsll_4: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'd2 && inst[69:67] == 3'd4 && inst[86:81] == 6'd37 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && !inst[29] && inst[28:21] == 8'd1 && inst[20:14] == 7'd0 && inst[8:6] == 3'd0 && inst[5:0] == 6'd0 |-> lcmd_valid);
  // Original rvvcore_spec.sv:9443; re-rooted source identity.
  rvv_rules_accept_vsll_3: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'd2 && inst[69:67] == 3'd3 && inst[86:81] == 6'd37 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd1 && inst[66:62] == 5'd24 && !inst[29] && inst[28:21] == 8'd1 && inst[20:14] == 7'd0 && inst[8:6] == 3'd0 && inst[5:0] == 6'd0 |-> lcmd_valid);
  // Original rvvcore_spec.sv:9459; re-rooted source identity.
  rvv_rules_accept_vmul_2: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'd2 && inst[69:67] == 3'd2 && inst[86:81] == 6'd37 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && !inst[29] && inst[28:21] == 8'd1 && inst[20:14] == 7'd0 && inst[8:6] == 3'd0 && inst[5:0] == 6'd0 |-> lcmd_valid);
  // Original rvvcore_spec.sv:9475; re-rooted source identity.
  rvv_rules_accept_vmul_6: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'd2 && inst[69:67] == 3'd6 && inst[86:81] == 6'd37 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && !inst[29] && inst[28:21] == 8'd1 && inst[20:14] == 7'd0 && inst[8:6] == 3'd0 && inst[5:0] == 6'd0 |-> lcmd_valid);
  // Original rvvcore_spec.sv:9491; re-rooted source identity.
  rvv_rules_accept_vmulhsu_2: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'd2 && inst[69:67] == 3'd2 && inst[86:81] == 6'd38 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && !inst[29] && inst[28:21] == 8'd1 && inst[20:14] == 7'd0 && inst[8:6] == 3'd0 && inst[5:0] == 6'd0 |-> lcmd_valid);
  // Original rvvcore_spec.sv:9507; re-rooted source identity.
  rvv_rules_accept_vmulhsu_6: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'd2 && inst[69:67] == 3'd6 && inst[86:81] == 6'd38 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && !inst[29] && inst[28:21] == 8'd1 && inst[20:14] == 7'd0 && inst[8:6] == 3'd0 && inst[5:0] == 6'd0 |-> lcmd_valid);
  // Original rvvcore_spec.sv:9523; re-rooted source identity.
  rvv_rules_accept_vsmul_0: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'd2 && inst[69:67] == 3'd0 && inst[86:81] == 6'd39 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && !inst[29] && inst[28:21] == 8'd1 && inst[20:14] == 7'd0 && inst[8:6] == 3'd0 && inst[5:0] == 6'd0 |-> lcmd_valid);
  // Original rvvcore_spec.sv:9539; re-rooted source identity.
  rvv_rules_accept_vsmul_4: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'd2 && inst[69:67] == 3'd4 && inst[86:81] == 6'd39 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && !inst[29] && inst[28:21] == 8'd1 && inst[20:14] == 7'd0 && inst[8:6] == 3'd0 && inst[5:0] == 6'd0 |-> lcmd_valid);
  // Original rvvcore_spec.sv:9555; re-rooted source identity.
  rvv_rules_accept_vmulh_2: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'd2 && inst[69:67] == 3'd2 && inst[86:81] == 6'd39 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && !inst[29] && inst[28:21] == 8'd1 && inst[20:14] == 7'd0 && inst[8:6] == 3'd0 && inst[5:0] == 6'd0 |-> lcmd_valid);
  // Original rvvcore_spec.sv:9571; re-rooted source identity.
  rvv_rules_accept_vmulh_6: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'd2 && inst[69:67] == 3'd6 && inst[86:81] == 6'd39 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && !inst[29] && inst[28:21] == 8'd1 && inst[20:14] == 7'd0 && inst[8:6] == 3'd0 && inst[5:0] == 6'd0 |-> lcmd_valid);
  // Original rvvcore_spec.sv:9587; re-rooted source identity.
  rvv_rules_accept_vsrl_0: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'd2 && inst[69:67] == 3'd0 && inst[86:81] == 6'd40 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && !inst[29] && inst[28:21] == 8'd1 && inst[20:14] == 7'd0 && inst[8:6] == 3'd0 && inst[5:0] == 6'd0 |-> lcmd_valid);
  // Original rvvcore_spec.sv:9603; re-rooted source identity.
  rvv_rules_accept_vsrl_4: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'd2 && inst[69:67] == 3'd4 && inst[86:81] == 6'd40 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && !inst[29] && inst[28:21] == 8'd1 && inst[20:14] == 7'd0 && inst[8:6] == 3'd0 && inst[5:0] == 6'd0 |-> lcmd_valid);
  // Original rvvcore_spec.sv:9619; re-rooted source identity.
  rvv_rules_accept_vsrl_3: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'd2 && inst[69:67] == 3'd3 && inst[86:81] == 6'd40 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd1 && inst[66:62] == 5'd24 && !inst[29] && inst[28:21] == 8'd1 && inst[20:14] == 7'd0 && inst[8:6] == 3'd0 && inst[5:0] == 6'd0 |-> lcmd_valid);
  // Original rvvcore_spec.sv:9635; re-rooted source identity.
  rvv_rules_accept_vsra_0: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'd2 && inst[69:67] == 3'd0 && inst[86:81] == 6'd41 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && !inst[29] && inst[28:21] == 8'd1 && inst[20:14] == 7'd0 && inst[8:6] == 3'd0 && inst[5:0] == 6'd0 |-> lcmd_valid);
  // Original rvvcore_spec.sv:9651; re-rooted source identity.
  rvv_rules_accept_vsra_4: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'd2 && inst[69:67] == 3'd4 && inst[86:81] == 6'd41 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && !inst[29] && inst[28:21] == 8'd1 && inst[20:14] == 7'd0 && inst[8:6] == 3'd0 && inst[5:0] == 6'd0 |-> lcmd_valid);
  // Original rvvcore_spec.sv:9667; re-rooted source identity.
  rvv_rules_accept_vsra_3: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'd2 && inst[69:67] == 3'd3 && inst[86:81] == 6'd41 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd1 && inst[66:62] == 5'd24 && !inst[29] && inst[28:21] == 8'd1 && inst[20:14] == 7'd0 && inst[8:6] == 3'd0 && inst[5:0] == 6'd0 |-> lcmd_valid);
  // Original rvvcore_spec.sv:9683; re-rooted source identity.
  rvv_rules_accept_vmadd_2: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'd2 && inst[69:67] == 3'd2 && inst[86:81] == 6'd41 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && !inst[29] && inst[28:21] == 8'd1 && inst[20:14] == 7'd0 && inst[8:6] == 3'd0 && inst[5:0] == 6'd0 |-> lcmd_valid);
  // Original rvvcore_spec.sv:9699; re-rooted source identity.
  rvv_rules_accept_vmadd_6: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'd2 && inst[69:67] == 3'd6 && inst[86:81] == 6'd41 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && !inst[29] && inst[28:21] == 8'd1 && inst[20:14] == 7'd0 && inst[8:6] == 3'd0 && inst[5:0] == 6'd0 |-> lcmd_valid);
  // Original rvvcore_spec.sv:9715; re-rooted source identity.
  rvv_rules_accept_vssrl_0: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'd2 && inst[69:67] == 3'd0 && inst[86:81] == 6'd42 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && !inst[29] && inst[28:21] == 8'd1 && inst[20:14] == 7'd0 && inst[8:6] == 3'd0 && inst[5:0] == 6'd0 |-> lcmd_valid);
  // Original rvvcore_spec.sv:9731; re-rooted source identity.
  rvv_rules_accept_vssrl_4: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'd2 && inst[69:67] == 3'd4 && inst[86:81] == 6'd42 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && !inst[29] && inst[28:21] == 8'd1 && inst[20:14] == 7'd0 && inst[8:6] == 3'd0 && inst[5:0] == 6'd0 |-> lcmd_valid);
  // Original rvvcore_spec.sv:9747; re-rooted source identity.
  rvv_rules_accept_vssrl_3: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'd2 && inst[69:67] == 3'd3 && inst[86:81] == 6'd42 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd1 && inst[66:62] == 5'd24 && !inst[29] && inst[28:21] == 8'd1 && inst[20:14] == 7'd0 && inst[8:6] == 3'd0 && inst[5:0] == 6'd0 |-> lcmd_valid);
  // Original rvvcore_spec.sv:9763; re-rooted source identity.
  rvv_rules_accept_vssra_0: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'd2 && inst[69:67] == 3'd0 && inst[86:81] == 6'd43 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && !inst[29] && inst[28:21] == 8'd1 && inst[20:14] == 7'd0 && inst[8:6] == 3'd0 && inst[5:0] == 6'd0 |-> lcmd_valid);
  // Original rvvcore_spec.sv:9779; re-rooted source identity.
  rvv_rules_accept_vssra_4: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'd2 && inst[69:67] == 3'd4 && inst[86:81] == 6'd43 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && !inst[29] && inst[28:21] == 8'd1 && inst[20:14] == 7'd0 && inst[8:6] == 3'd0 && inst[5:0] == 6'd0 |-> lcmd_valid);
  // Original rvvcore_spec.sv:9795; re-rooted source identity.
  rvv_rules_accept_vssra_3: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'd2 && inst[69:67] == 3'd3 && inst[86:81] == 6'd43 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd1 && inst[66:62] == 5'd24 && !inst[29] && inst[28:21] == 8'd1 && inst[20:14] == 7'd0 && inst[8:6] == 3'd0 && inst[5:0] == 6'd0 |-> lcmd_valid);
  // Original rvvcore_spec.sv:9811; re-rooted source identity.
  rvv_rules_accept_vnmsub_2: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'd2 && inst[69:67] == 3'd2 && inst[86:81] == 6'd43 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && !inst[29] && inst[28:21] == 8'd1 && inst[20:14] == 7'd0 && inst[8:6] == 3'd0 && inst[5:0] == 6'd0 |-> lcmd_valid);
  // Original rvvcore_spec.sv:9827; re-rooted source identity.
  rvv_rules_accept_vnmsub_6: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'd2 && inst[69:67] == 3'd6 && inst[86:81] == 6'd43 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && !inst[29] && inst[28:21] == 8'd1 && inst[20:14] == 7'd0 && inst[8:6] == 3'd0 && inst[5:0] == 6'd0 |-> lcmd_valid);
  // Original rvvcore_spec.sv:9843; re-rooted source identity.
  rvv_rules_accept_vnsrl_0: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'd2 && inst[69:67] == 3'd0 && inst[86:81] == 6'd44 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && !inst[29] && inst[28:21] == 8'd1 && inst[20:14] == 7'd0 && inst[8:6] == 3'd0 && inst[5:0] == 6'd0 |-> lcmd_valid);
  // Original rvvcore_spec.sv:9859; re-rooted source identity.
  rvv_rules_accept_vnsrl_4: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'd2 && inst[69:67] == 3'd4 && inst[86:81] == 6'd44 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && !inst[29] && inst[28:21] == 8'd1 && inst[20:14] == 7'd0 && inst[8:6] == 3'd0 && inst[5:0] == 6'd0 |-> lcmd_valid);
  // Original rvvcore_spec.sv:9875; re-rooted source identity.
  rvv_rules_accept_vnsrl_3: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'd2 && inst[69:67] == 3'd3 && inst[86:81] == 6'd44 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd1 && inst[66:62] == 5'd24 && !inst[29] && inst[28:21] == 8'd1 && inst[20:14] == 7'd0 && inst[8:6] == 3'd0 && inst[5:0] == 6'd0 |-> lcmd_valid);
  // Original rvvcore_spec.sv:9891; re-rooted source identity.
  rvv_rules_accept_vnsra_0: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'd2 && inst[69:67] == 3'd0 && inst[86:81] == 6'd45 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && !inst[29] && inst[28:21] == 8'd1 && inst[20:14] == 7'd0 && inst[8:6] == 3'd0 && inst[5:0] == 6'd0 |-> lcmd_valid);
  // Original rvvcore_spec.sv:9907; re-rooted source identity.
  rvv_rules_accept_vnsra_4: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'd2 && inst[69:67] == 3'd4 && inst[86:81] == 6'd45 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && !inst[29] && inst[28:21] == 8'd1 && inst[20:14] == 7'd0 && inst[8:6] == 3'd0 && inst[5:0] == 6'd0 |-> lcmd_valid);
  // Original rvvcore_spec.sv:9923; re-rooted source identity.
  rvv_rules_accept_vnsra_3: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'd2 && inst[69:67] == 3'd3 && inst[86:81] == 6'd45 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd1 && inst[66:62] == 5'd24 && !inst[29] && inst[28:21] == 8'd1 && inst[20:14] == 7'd0 && inst[8:6] == 3'd0 && inst[5:0] == 6'd0 |-> lcmd_valid);
  // Original rvvcore_spec.sv:9939; re-rooted source identity.
  rvv_rules_accept_vmacc_2: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'd2 && inst[69:67] == 3'd2 && inst[86:81] == 6'd45 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && !inst[29] && inst[28:21] == 8'd1 && inst[20:14] == 7'd0 && inst[8:6] == 3'd0 && inst[5:0] == 6'd0 |-> lcmd_valid);
  // Original rvvcore_spec.sv:9955; re-rooted source identity.
  rvv_rules_accept_vmacc_6: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'd2 && inst[69:67] == 3'd6 && inst[86:81] == 6'd45 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && !inst[29] && inst[28:21] == 8'd1 && inst[20:14] == 7'd0 && inst[8:6] == 3'd0 && inst[5:0] == 6'd0 |-> lcmd_valid);
  // Original rvvcore_spec.sv:9971; re-rooted source identity.
  rvv_rules_accept_vnclipu_0: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'd2 && inst[69:67] == 3'd0 && inst[86:81] == 6'd46 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && !inst[29] && inst[28:21] == 8'd1 && inst[20:14] == 7'd0 && inst[8:6] == 3'd0 && inst[5:0] == 6'd0 |-> lcmd_valid);
  // Original rvvcore_spec.sv:9987; re-rooted source identity.
  rvv_rules_accept_vnclipu_4: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'd2 && inst[69:67] == 3'd4 && inst[86:81] == 6'd46 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && !inst[29] && inst[28:21] == 8'd1 && inst[20:14] == 7'd0 && inst[8:6] == 3'd0 && inst[5:0] == 6'd0 |-> lcmd_valid);
  // Original rvvcore_spec.sv:10003; re-rooted source identity.
  rvv_rules_accept_vnclipu_3: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'd2 && inst[69:67] == 3'd3 && inst[86:81] == 6'd46 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd1 && inst[66:62] == 5'd24 && !inst[29] && inst[28:21] == 8'd1 && inst[20:14] == 7'd0 && inst[8:6] == 3'd0 && inst[5:0] == 6'd0 |-> lcmd_valid);
  // Original rvvcore_spec.sv:10019; re-rooted source identity.
  rvv_rules_accept_vnclip_0: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'd2 && inst[69:67] == 3'd0 && inst[86:81] == 6'd47 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && !inst[29] && inst[28:21] == 8'd1 && inst[20:14] == 7'd0 && inst[8:6] == 3'd0 && inst[5:0] == 6'd0 |-> lcmd_valid);
  // Original rvvcore_spec.sv:10035; re-rooted source identity.
  rvv_rules_accept_vnclip_4: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'd2 && inst[69:67] == 3'd4 && inst[86:81] == 6'd47 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && !inst[29] && inst[28:21] == 8'd1 && inst[20:14] == 7'd0 && inst[8:6] == 3'd0 && inst[5:0] == 6'd0 |-> lcmd_valid);
  // Original rvvcore_spec.sv:10051; re-rooted source identity.
  rvv_rules_accept_vnclip_3: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'd2 && inst[69:67] == 3'd3 && inst[86:81] == 6'd47 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd1 && inst[66:62] == 5'd24 && !inst[29] && inst[28:21] == 8'd1 && inst[20:14] == 7'd0 && inst[8:6] == 3'd0 && inst[5:0] == 6'd0 |-> lcmd_valid);
  // Original rvvcore_spec.sv:10067; re-rooted source identity.
  rvv_rules_accept_vnmsac_2: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'd2 && inst[69:67] == 3'd2 && inst[86:81] == 6'd47 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && !inst[29] && inst[28:21] == 8'd1 && inst[20:14] == 7'd0 && inst[8:6] == 3'd0 && inst[5:0] == 6'd0 |-> lcmd_valid);
  // Original rvvcore_spec.sv:10083; re-rooted source identity.
  rvv_rules_accept_vnmsac_6: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'd2 && inst[69:67] == 3'd6 && inst[86:81] == 6'd47 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && !inst[29] && inst[28:21] == 8'd1 && inst[20:14] == 7'd0 && inst[8:6] == 3'd0 && inst[5:0] == 6'd0 |-> lcmd_valid);
  // Original rvvcore_spec.sv:10099; re-rooted source identity.
  rvv_rules_accept_vwredsumu_0: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'd2 && inst[69:67] == 3'd0 && inst[86:81] == 6'd48 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && !inst[29] && inst[28:21] == 8'd1 && inst[20:14] == 7'd0 && inst[8:6] == 3'd0 && inst[5:0] == 6'd0 |-> lcmd_valid);
  // Original rvvcore_spec.sv:10115; re-rooted source identity.
  rvv_rules_accept_vwaddu_2: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'd2 && inst[69:67] == 3'd2 && inst[86:81] == 6'd48 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && !inst[29] && inst[28:21] == 8'd1 && inst[20:14] == 7'd0 && inst[8:6] == 3'd0 && inst[5:0] == 6'd0 |-> lcmd_valid);
  // Original rvvcore_spec.sv:10131; re-rooted source identity.
  rvv_rules_accept_vwaddu_6: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'd2 && inst[69:67] == 3'd6 && inst[86:81] == 6'd48 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && !inst[29] && inst[28:21] == 8'd1 && inst[20:14] == 7'd0 && inst[8:6] == 3'd0 && inst[5:0] == 6'd0 |-> lcmd_valid);
  // Original rvvcore_spec.sv:10147; re-rooted source identity.
  rvv_rules_accept_vwredsum_0: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'd2 && inst[69:67] == 3'd0 && inst[86:81] == 6'd49 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && !inst[29] && inst[28:21] == 8'd1 && inst[20:14] == 7'd0 && inst[8:6] == 3'd0 && inst[5:0] == 6'd0 |-> lcmd_valid);
  // Original rvvcore_spec.sv:10163; re-rooted source identity.
  rvv_rules_accept_vwadd_2: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'd2 && inst[69:67] == 3'd2 && inst[86:81] == 6'd49 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && !inst[29] && inst[28:21] == 8'd1 && inst[20:14] == 7'd0 && inst[8:6] == 3'd0 && inst[5:0] == 6'd0 |-> lcmd_valid);
  // Original rvvcore_spec.sv:10179; re-rooted source identity.
  rvv_rules_accept_vwadd_6: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'd2 && inst[69:67] == 3'd6 && inst[86:81] == 6'd49 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && !inst[29] && inst[28:21] == 8'd1 && inst[20:14] == 7'd0 && inst[8:6] == 3'd0 && inst[5:0] == 6'd0 |-> lcmd_valid);
  // Original rvvcore_spec.sv:10195; re-rooted source identity.
  rvv_rules_accept_vwsubu_2: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'd2 && inst[69:67] == 3'd2 && inst[86:81] == 6'd50 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && !inst[29] && inst[28:21] == 8'd1 && inst[20:14] == 7'd0 && inst[8:6] == 3'd0 && inst[5:0] == 6'd0 |-> lcmd_valid);
  // Original rvvcore_spec.sv:10211; re-rooted source identity.
  rvv_rules_accept_vwsubu_6: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'd2 && inst[69:67] == 3'd6 && inst[86:81] == 6'd50 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && !inst[29] && inst[28:21] == 8'd1 && inst[20:14] == 7'd0 && inst[8:6] == 3'd0 && inst[5:0] == 6'd0 |-> lcmd_valid);
  // Original rvvcore_spec.sv:10227; re-rooted source identity.
  rvv_rules_accept_vwsub_2: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'd2 && inst[69:67] == 3'd2 && inst[86:81] == 6'd51 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && !inst[29] && inst[28:21] == 8'd1 && inst[20:14] == 7'd0 && inst[8:6] == 3'd0 && inst[5:0] == 6'd0 |-> lcmd_valid);
  // Original rvvcore_spec.sv:10243; re-rooted source identity.
  rvv_rules_accept_vwsub_6: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'd2 && inst[69:67] == 3'd6 && inst[86:81] == 6'd51 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && !inst[29] && inst[28:21] == 8'd1 && inst[20:14] == 7'd0 && inst[8:6] == 3'd0 && inst[5:0] == 6'd0 |-> lcmd_valid);
  // Original rvvcore_spec.sv:10259; re-rooted source identity.
  rvv_rules_accept_vwaddu_w_2: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'd2 && inst[69:67] == 3'd2 && inst[86:81] == 6'd52 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && !inst[29] && inst[28:21] == 8'd1 && inst[20:14] == 7'd0 && inst[8:6] == 3'd0 && inst[5:0] == 6'd0 |-> lcmd_valid);
  // Original rvvcore_spec.sv:10275; re-rooted source identity.
  rvv_rules_accept_vwaddu_w_6: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'd2 && inst[69:67] == 3'd6 && inst[86:81] == 6'd52 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && !inst[29] && inst[28:21] == 8'd1 && inst[20:14] == 7'd0 && inst[8:6] == 3'd0 && inst[5:0] == 6'd0 |-> lcmd_valid);
  // Original rvvcore_spec.sv:10291; re-rooted source identity.
  rvv_rules_accept_vwadd_w_2: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'd2 && inst[69:67] == 3'd2 && inst[86:81] == 6'd53 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && !inst[29] && inst[28:21] == 8'd1 && inst[20:14] == 7'd0 && inst[8:6] == 3'd0 && inst[5:0] == 6'd0 |-> lcmd_valid);
  // Original rvvcore_spec.sv:10307; re-rooted source identity.
  rvv_rules_accept_vwadd_w_6: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'd2 && inst[69:67] == 3'd6 && inst[86:81] == 6'd53 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && !inst[29] && inst[28:21] == 8'd1 && inst[20:14] == 7'd0 && inst[8:6] == 3'd0 && inst[5:0] == 6'd0 |-> lcmd_valid);
  // Original rvvcore_spec.sv:10323; re-rooted source identity.
  rvv_rules_accept_vwsubu_w_2: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'd2 && inst[69:67] == 3'd2 && inst[86:81] == 6'd54 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && !inst[29] && inst[28:21] == 8'd1 && inst[20:14] == 7'd0 && inst[8:6] == 3'd0 && inst[5:0] == 6'd0 |-> lcmd_valid);
  // Original rvvcore_spec.sv:10339; re-rooted source identity.
  rvv_rules_accept_vwsubu_w_6: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'd2 && inst[69:67] == 3'd6 && inst[86:81] == 6'd54 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && !inst[29] && inst[28:21] == 8'd1 && inst[20:14] == 7'd0 && inst[8:6] == 3'd0 && inst[5:0] == 6'd0 |-> lcmd_valid);
  // Original rvvcore_spec.sv:10355; re-rooted source identity.
  rvv_rules_accept_vwsub_w_2: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'd2 && inst[69:67] == 3'd2 && inst[86:81] == 6'd55 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && !inst[29] && inst[28:21] == 8'd1 && inst[20:14] == 7'd0 && inst[8:6] == 3'd0 && inst[5:0] == 6'd0 |-> lcmd_valid);
  // Original rvvcore_spec.sv:10371; re-rooted source identity.
  rvv_rules_accept_vwsub_w_6: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'd2 && inst[69:67] == 3'd6 && inst[86:81] == 6'd55 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && !inst[29] && inst[28:21] == 8'd1 && inst[20:14] == 7'd0 && inst[8:6] == 3'd0 && inst[5:0] == 6'd0 |-> lcmd_valid);
  // Original rvvcore_spec.sv:10387; re-rooted source identity.
  rvv_rules_accept_vwmulu_2: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'd2 && inst[69:67] == 3'd2 && inst[86:81] == 6'd56 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && !inst[29] && inst[28:21] == 8'd1 && inst[20:14] == 7'd0 && inst[8:6] == 3'd0 && inst[5:0] == 6'd0 |-> lcmd_valid);
  // Original rvvcore_spec.sv:10403; re-rooted source identity.
  rvv_rules_accept_vwmulu_6: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'd2 && inst[69:67] == 3'd6 && inst[86:81] == 6'd56 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && !inst[29] && inst[28:21] == 8'd1 && inst[20:14] == 7'd0 && inst[8:6] == 3'd0 && inst[5:0] == 6'd0 |-> lcmd_valid);
  // Original rvvcore_spec.sv:10419; re-rooted source identity.
  rvv_rules_accept_vwmulsu_2: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'd2 && inst[69:67] == 3'd2 && inst[86:81] == 6'd58 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && !inst[29] && inst[28:21] == 8'd1 && inst[20:14] == 7'd0 && inst[8:6] == 3'd0 && inst[5:0] == 6'd0 |-> lcmd_valid);
  // Original rvvcore_spec.sv:10435; re-rooted source identity.
  rvv_rules_accept_vwmulsu_6: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'd2 && inst[69:67] == 3'd6 && inst[86:81] == 6'd58 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && !inst[29] && inst[28:21] == 8'd1 && inst[20:14] == 7'd0 && inst[8:6] == 3'd0 && inst[5:0] == 6'd0 |-> lcmd_valid);
  // Original rvvcore_spec.sv:10451; re-rooted source identity.
  rvv_rules_accept_vwmul_2: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'd2 && inst[69:67] == 3'd2 && inst[86:81] == 6'd59 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && !inst[29] && inst[28:21] == 8'd1 && inst[20:14] == 7'd0 && inst[8:6] == 3'd0 && inst[5:0] == 6'd0 |-> lcmd_valid);
  // Original rvvcore_spec.sv:10467; re-rooted source identity.
  rvv_rules_accept_vwmul_6: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'd2 && inst[69:67] == 3'd6 && inst[86:81] == 6'd59 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && !inst[29] && inst[28:21] == 8'd1 && inst[20:14] == 7'd0 && inst[8:6] == 3'd0 && inst[5:0] == 6'd0 |-> lcmd_valid);
  // Original rvvcore_spec.sv:10483; re-rooted source identity.
  rvv_rules_accept_vwmaccu_2: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'd2 && inst[69:67] == 3'd2 && inst[86:81] == 6'd60 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && !inst[29] && inst[28:21] == 8'd1 && inst[20:14] == 7'd0 && inst[8:6] == 3'd0 && inst[5:0] == 6'd0 |-> lcmd_valid);
  // Original rvvcore_spec.sv:10499; re-rooted source identity.
  rvv_rules_accept_vwmaccu_6: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'd2 && inst[69:67] == 3'd6 && inst[86:81] == 6'd60 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && !inst[29] && inst[28:21] == 8'd1 && inst[20:14] == 7'd0 && inst[8:6] == 3'd0 && inst[5:0] == 6'd0 |-> lcmd_valid);
  // Original rvvcore_spec.sv:10515; re-rooted source identity.
  rvv_rules_accept_vwmacc_2: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'd2 && inst[69:67] == 3'd2 && inst[86:81] == 6'd61 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && !inst[29] && inst[28:21] == 8'd1 && inst[20:14] == 7'd0 && inst[8:6] == 3'd0 && inst[5:0] == 6'd0 |-> lcmd_valid);
  // Original rvvcore_spec.sv:10531; re-rooted source identity.
  rvv_rules_accept_vwmacc_6: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'd2 && inst[69:67] == 3'd6 && inst[86:81] == 6'd61 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && !inst[29] && inst[28:21] == 8'd1 && inst[20:14] == 7'd0 && inst[8:6] == 3'd0 && inst[5:0] == 6'd0 |-> lcmd_valid);
  // Original rvvcore_spec.sv:10547; re-rooted source identity.
  rvv_rules_accept_vwmaccus_6: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'd2 && inst[69:67] == 3'd6 && inst[86:81] == 6'd62 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && !inst[29] && inst[28:21] == 8'd1 && inst[20:14] == 7'd0 && inst[8:6] == 3'd0 && inst[5:0] == 6'd0 |-> lcmd_valid);
  // Original rvvcore_spec.sv:10563; re-rooted source identity.
  rvv_rules_accept_vwmaccsu_2: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'd2 && inst[69:67] == 3'd2 && inst[86:81] == 6'd63 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && !inst[29] && inst[28:21] == 8'd1 && inst[20:14] == 7'd0 && inst[8:6] == 3'd0 && inst[5:0] == 6'd0 |-> lcmd_valid);
  // Original rvvcore_spec.sv:10579; re-rooted source identity.
  rvv_rules_accept_vwmaccsu_6: assert property (@(posedge clk) inst_valid && inst[88:87] == 2'd2 && inst[69:67] == 3'd6 && inst[86:81] == 6'd63 && inst[80] == 1'b1 && inst[79:75] == 5'd8 && inst[74:70] == 5'd16 && inst[66:62] == 5'd24 && !inst[29] && inst[28:21] == 8'd1 && inst[20:14] == 7'd0 && inst[8:6] == 3'd0 && inst[5:0] == 6'd0 |-> lcmd_valid);
endmodule
