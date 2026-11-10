// 2026-11-09 approved v8: unbounded idle and first-output waits.
// Phase B source: authored before generation and outcomes.
// Scope: only own-DUT inter-module interfaces.
module plena_isa_chip_decode_v(input logic clk, input logic rst, output logic system_break, input logic instr_mem_tl_a_ready_i, output logic instr_mem_tl_a_valid_o, output logic [179:0] instr_mem_tl_a_o, output logic instr_mem_tl_b_ready_o, input logic instr_mem_tl_b_valid_i, input logic [142:0] instr_mem_tl_b_i, input logic instr_mem_tl_c_ready_i, output logic instr_mem_tl_c_valid_o, output logic [175:0] instr_mem_tl_c_o, output logic instr_mem_tl_d_ready_o, input logic instr_mem_tl_d_valid_i, input logic [49:0] instr_mem_tl_d_i, input logic instr_mem_tl_e_ready_i, output logic instr_mem_tl_e_valid_o, output logic instr_mem_tl_e_o, input logic m_out_element_a_ready_i, output logic m_out_element_a_valid_o, output logic [215:0] m_out_element_a_o, output logic m_out_element_b_ready_o, input logic m_out_element_b_valid_i, input logic [142:0] m_out_element_b_i, input logic m_out_element_c_ready_i, output logic m_out_element_c_valid_o, output logic [207:0] m_out_element_c_o, output logic m_out_element_d_ready_o, input logic m_out_element_d_valid_i, input logic [81:0] m_out_element_d_i, input logic m_out_element_e_ready_i, output logic m_out_element_e_valid_o, output logic m_out_element_e_o, input logic m_out_scale_a_ready_i, output logic m_out_scale_a_valid_o, output logic [152:0] m_out_scale_a_o, output logic m_out_scale_b_ready_o, input logic m_out_scale_b_valid_i, input logic [142:0] m_out_scale_b_i, input logic m_out_scale_c_ready_i, output logic m_out_scale_c_valid_o, output logic [151:0] m_out_scale_c_o, output logic m_out_scale_d_ready_o, input logic m_out_scale_d_valid_i, input logic [25:0] m_out_scale_d_i, input logic m_out_scale_e_ready_i, output logic m_out_scale_e_valid_o, output logic m_out_scale_e_o, input logic v_out_element_a_ready_i, output logic v_out_element_a_valid_o, output logic [215:0] v_out_element_a_o, output logic v_out_element_b_ready_o, input logic v_out_element_b_valid_i, input logic [142:0] v_out_element_b_i, input logic v_out_element_c_ready_i, output logic v_out_element_c_valid_o, output logic [207:0] v_out_element_c_o, output logic v_out_element_d_ready_o, input logic v_out_element_d_valid_i, input logic [81:0] v_out_element_d_i, input logic v_out_element_e_ready_i, output logic v_out_element_e_valid_o, output logic v_out_element_e_o, input logic v_out_scale_a_ready_i, output logic v_out_scale_a_valid_o, output logic [152:0] v_out_scale_a_o, output logic v_out_scale_b_ready_o, input logic v_out_scale_b_valid_i, input logic [142:0] v_out_scale_b_i, input logic v_out_scale_c_ready_i, output logic v_out_scale_c_valid_o, output logic [151:0] v_out_scale_c_o, output logic v_out_scale_d_ready_o, input logic v_out_scale_d_valid_i, input logic [25:0] v_out_scale_d_i, input logic v_out_scale_e_ready_i, output logic v_out_scale_e_valid_o, output logic v_out_scale_e_o, output logic [95:0] debug_vsram_data, input logic debug_vsram_en, input logic [31:0] debug_row);
  \plena  u_dut (
    .clk(clk),
    .rst(rst),
    .system_break(system_break),
    .instr_mem_tl_a_ready_i(instr_mem_tl_a_ready_i),
    .instr_mem_tl_a_valid_o(instr_mem_tl_a_valid_o),
    .instr_mem_tl_a_o(instr_mem_tl_a_o),
    .instr_mem_tl_b_ready_o(instr_mem_tl_b_ready_o),
    .instr_mem_tl_b_valid_i(instr_mem_tl_b_valid_i),
    .instr_mem_tl_b_i(instr_mem_tl_b_i),
    .instr_mem_tl_c_ready_i(instr_mem_tl_c_ready_i),
    .instr_mem_tl_c_valid_o(instr_mem_tl_c_valid_o),
    .instr_mem_tl_c_o(instr_mem_tl_c_o),
    .instr_mem_tl_d_ready_o(instr_mem_tl_d_ready_o),
    .instr_mem_tl_d_valid_i(instr_mem_tl_d_valid_i),
    .instr_mem_tl_d_i(instr_mem_tl_d_i),
    .instr_mem_tl_e_ready_i(instr_mem_tl_e_ready_i),
    .instr_mem_tl_e_valid_o(instr_mem_tl_e_valid_o),
    .instr_mem_tl_e_o(instr_mem_tl_e_o),
    .m_out_element_a_ready_i(m_out_element_a_ready_i),
    .m_out_element_a_valid_o(m_out_element_a_valid_o),
    .m_out_element_a_o(m_out_element_a_o),
    .m_out_element_b_ready_o(m_out_element_b_ready_o),
    .m_out_element_b_valid_i(m_out_element_b_valid_i),
    .m_out_element_b_i(m_out_element_b_i),
    .m_out_element_c_ready_i(m_out_element_c_ready_i),
    .m_out_element_c_valid_o(m_out_element_c_valid_o),
    .m_out_element_c_o(m_out_element_c_o),
    .m_out_element_d_ready_o(m_out_element_d_ready_o),
    .m_out_element_d_valid_i(m_out_element_d_valid_i),
    .m_out_element_d_i(m_out_element_d_i),
    .m_out_element_e_ready_i(m_out_element_e_ready_i),
    .m_out_element_e_valid_o(m_out_element_e_valid_o),
    .m_out_element_e_o(m_out_element_e_o),
    .m_out_scale_a_ready_i(m_out_scale_a_ready_i),
    .m_out_scale_a_valid_o(m_out_scale_a_valid_o),
    .m_out_scale_a_o(m_out_scale_a_o),
    .m_out_scale_b_ready_o(m_out_scale_b_ready_o),
    .m_out_scale_b_valid_i(m_out_scale_b_valid_i),
    .m_out_scale_b_i(m_out_scale_b_i),
    .m_out_scale_c_ready_i(m_out_scale_c_ready_i),
    .m_out_scale_c_valid_o(m_out_scale_c_valid_o),
    .m_out_scale_c_o(m_out_scale_c_o),
    .m_out_scale_d_ready_o(m_out_scale_d_ready_o),
    .m_out_scale_d_valid_i(m_out_scale_d_valid_i),
    .m_out_scale_d_i(m_out_scale_d_i),
    .m_out_scale_e_ready_i(m_out_scale_e_ready_i),
    .m_out_scale_e_valid_o(m_out_scale_e_valid_o),
    .m_out_scale_e_o(m_out_scale_e_o),
    .v_out_element_a_ready_i(v_out_element_a_ready_i),
    .v_out_element_a_valid_o(v_out_element_a_valid_o),
    .v_out_element_a_o(v_out_element_a_o),
    .v_out_element_b_ready_o(v_out_element_b_ready_o),
    .v_out_element_b_valid_i(v_out_element_b_valid_i),
    .v_out_element_b_i(v_out_element_b_i),
    .v_out_element_c_ready_i(v_out_element_c_ready_i),
    .v_out_element_c_valid_o(v_out_element_c_valid_o),
    .v_out_element_c_o(v_out_element_c_o),
    .v_out_element_d_ready_o(v_out_element_d_ready_o),
    .v_out_element_d_valid_i(v_out_element_d_valid_i),
    .v_out_element_d_i(v_out_element_d_i),
    .v_out_element_e_ready_i(v_out_element_e_ready_i),
    .v_out_element_e_valid_o(v_out_element_e_valid_o),
    .v_out_element_e_o(v_out_element_e_o),
    .v_out_scale_a_ready_i(v_out_scale_a_ready_i),
    .v_out_scale_a_valid_o(v_out_scale_a_valid_o),
    .v_out_scale_a_o(v_out_scale_a_o),
    .v_out_scale_b_ready_o(v_out_scale_b_ready_o),
    .v_out_scale_b_valid_i(v_out_scale_b_valid_i),
    .v_out_scale_b_i(v_out_scale_b_i),
    .v_out_scale_c_ready_i(v_out_scale_c_ready_i),
    .v_out_scale_c_valid_o(v_out_scale_c_valid_o),
    .v_out_scale_c_o(v_out_scale_c_o),
    .v_out_scale_d_ready_o(v_out_scale_d_ready_o),
    .v_out_scale_d_valid_i(v_out_scale_d_valid_i),
    .v_out_scale_d_i(v_out_scale_d_i),
    .v_out_scale_e_ready_i(v_out_scale_e_ready_i),
    .v_out_scale_e_valid_o(v_out_scale_e_valid_o),
    .v_out_scale_e_o(v_out_scale_e_o),
    .debug_vsram_data(debug_vsram_data),
    .debug_vsram_en(debug_vsram_en),
    .debug_row(debug_row));
  // Manual: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#v_add_vv
  // Requirement: Select scalar broadcast only for VF/unary element operations
  // Binding: frozen RTL 0cb63778; instruction opcode -> fetched_instruction[5:0] == 0x0D
  // Scope: first fetch after reset/idle; first real output while STEP holds; no latency bound.
  // scalar broadcast mode -> u_dut.decode_stage_op[131]==1'b0
  property relation_v_add_vv__decode_mode;
    logic [31:0] word;
    @(posedge clk)
      (rst
       ##1 (!rst && !u_dut.fetched_instruction_valid && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && !(u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9))))[*1:$]
       ##1 (!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid && u_dut.fetched_instruction_addr==0 && u_dut.fetched_instruction[5:0]==6'h0D, word=u_dut.fetched_instruction)
       ##1 ((!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid) && !(u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9))))[*0:$]
       ##1 ((!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid) && (u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9)))))
      |-> (u_dut.decode_stage_op[131]==1'b0);
  endproperty

  // V_ADD_VV__decode_mode: Select scalar broadcast only for VF/unary element operations
  // Source: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#v_add_vv
  // Numeric encoding/timing: frozen RTL 0cb63778.
  v_add_vv__decode_mode: assert property (relation_v_add_vv__decode_mode);

  // Manual: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#v_add_vv
  // Requirement: Emit the documented instruction class to the required execution unit
  // Binding: frozen RTL 0cb63778; instruction opcode -> fetched_instruction[5:0] == 0x0D
  // Scope: first fetch after reset/idle; first real output while STEP holds; no latency bound.
  // matrix command -> u_dut.decode_stage_op[154:151]==4'h0
  // vector element command -> u_dut.decode_stage_op[150:147]==4'h1
  // vector reduction command -> u_dut.decode_stage_op[146:144]==3'h0
  // scalar FP/storage command -> u_dut.decode_stage_op[143:140]==4'h0
  // control command -> u_dut.decode_stage_op[139:137]==3'h0
  // HBM command -> u_dut.decode_stage_op[136:134]==3'h0
  // integer/address command -> u_dut.assigned_int_op==4'h8
  property relation_v_add_vv__decode_destination;
    logic [31:0] word;
    @(posedge clk)
      (rst
       ##1 (!rst && !u_dut.fetched_instruction_valid && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && !(u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9))))[*1:$]
       ##1 (!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid && u_dut.fetched_instruction_addr==0 && u_dut.fetched_instruction[5:0]==6'h0D, word=u_dut.fetched_instruction)
       ##1 ((!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid) && !(u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9))))[*0:$]
       ##1 ((!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid) && (u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9)))))
      |-> (u_dut.decode_stage_op[154:151]==4'h0 && u_dut.decode_stage_op[150:147]==4'h1 && u_dut.decode_stage_op[146:144]==3'h0 && u_dut.decode_stage_op[143:140]==4'h0 && u_dut.decode_stage_op[139:137]==3'h0 && u_dut.decode_stage_op[136:134]==3'h0 && u_dut.assigned_int_op==4'h8);
  endproperty

  // V_ADD_VV__decode_destination: Emit the documented instruction class to the required execution unit
  // Source: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#v_add_vv
  // Numeric encoding/timing: frozen RTL 0cb63778.
  v_add_vv__decode_destination: assert property (relation_v_add_vv__decode_destination);

  // Manual: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#v_add_vv
  // Requirement: Deliver each documented register/immediate field to the consumer interface
  // Binding: frozen RTL 0cb63778; instruction opcode -> fetched_instruction[5:0] == 0x0D
  // Scope: first fetch after reset/idle; first real output while STEP holds; no latency bound.
  // GP source 1 -> u_dut.s_rs1==word[13:10]
  // GP source 2 -> u_dut.s_rs2==word[17:14]
  // GP destination/address register -> u_dut.s_rd==word[9:6]
  property relation_v_add_vv__decode_operands;
    logic [31:0] word;
    @(posedge clk)
      (rst
       ##1 (!rst && !u_dut.fetched_instruction_valid && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && !(u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9))))[*1:$]
       ##1 (!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid && u_dut.fetched_instruction_addr==0 && u_dut.fetched_instruction[5:0]==6'h0D, word=u_dut.fetched_instruction)
       ##1 ((!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid) && !(u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9))))[*0:$]
       ##1 ((!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid) && (u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9)))))
      |-> (u_dut.s_rs1==word[13:10] && u_dut.s_rs2==word[17:14] && u_dut.s_rd==word[9:6]);
  endproperty

  // V_ADD_VV__decode_operands: Deliver each documented register/immediate field to the consumer interface
  // Source: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#v_add_vv
  // Numeric encoding/timing: frozen RTL 0cb63778.
  v_add_vv__decode_operands: assert property (relation_v_add_vv__decode_operands);

  // Manual: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#v_add_vf
  // Requirement: Select scalar broadcast only for VF/unary element operations
  // Binding: frozen RTL 0cb63778; instruction opcode -> fetched_instruction[5:0] == 0x0E
  // Scope: first fetch after reset/idle; first real output while STEP holds; no latency bound.
  // scalar broadcast mode -> u_dut.decode_stage_op[131]==1'b1
  property relation_v_add_vf__decode_mode;
    logic [31:0] word;
    @(posedge clk)
      (rst
       ##1 (!rst && !u_dut.fetched_instruction_valid && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && !(u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9))))[*1:$]
       ##1 (!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid && u_dut.fetched_instruction_addr==0 && u_dut.fetched_instruction[5:0]==6'h0E, word=u_dut.fetched_instruction)
       ##1 ((!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid) && !(u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9))))[*0:$]
       ##1 ((!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid) && (u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9)))))
      |-> (u_dut.decode_stage_op[131]==1'b1);
  endproperty

  // V_ADD_VF__decode_mode: Select scalar broadcast only for VF/unary element operations
  // Source: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#v_add_vf
  // Numeric encoding/timing: frozen RTL 0cb63778.
  v_add_vf__decode_mode: assert property (relation_v_add_vf__decode_mode);

  // Manual: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#v_add_vf
  // Requirement: Emit the documented instruction class to the required execution unit
  // Binding: frozen RTL 0cb63778; instruction opcode -> fetched_instruction[5:0] == 0x0E
  // Scope: first fetch after reset/idle; first real output while STEP holds; no latency bound.
  // matrix command -> u_dut.decode_stage_op[154:151]==4'h0
  // vector element command -> u_dut.decode_stage_op[150:147]==4'h1
  // vector reduction command -> u_dut.decode_stage_op[146:144]==3'h0
  // scalar FP/storage command -> u_dut.decode_stage_op[143:140]==4'h9
  // control command -> u_dut.decode_stage_op[139:137]==3'h0
  // HBM command -> u_dut.decode_stage_op[136:134]==3'h0
  // integer/address command -> u_dut.assigned_int_op==4'h8
  property relation_v_add_vf__decode_destination;
    logic [31:0] word;
    @(posedge clk)
      (rst
       ##1 (!rst && !u_dut.fetched_instruction_valid && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && !(u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9))))[*1:$]
       ##1 (!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid && u_dut.fetched_instruction_addr==0 && u_dut.fetched_instruction[5:0]==6'h0E, word=u_dut.fetched_instruction)
       ##1 ((!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid) && !(u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9))))[*0:$]
       ##1 ((!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid) && (u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9)))))
      |-> (u_dut.decode_stage_op[154:151]==4'h0 && u_dut.decode_stage_op[150:147]==4'h1 && u_dut.decode_stage_op[146:144]==3'h0 && u_dut.decode_stage_op[143:140]==4'h9 && u_dut.decode_stage_op[139:137]==3'h0 && u_dut.decode_stage_op[136:134]==3'h0 && u_dut.assigned_int_op==4'h8);
  endproperty

  // V_ADD_VF__decode_destination: Emit the documented instruction class to the required execution unit
  // Source: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#v_add_vf
  // Numeric encoding/timing: frozen RTL 0cb63778.
  v_add_vf__decode_destination: assert property (relation_v_add_vf__decode_destination);

  // Manual: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#v_add_vf
  // Requirement: Deliver each documented register/immediate field to the consumer interface
  // Binding: frozen RTL 0cb63778; instruction opcode -> fetched_instruction[5:0] == 0x0E
  // Scope: first fetch after reset/idle; first real output while STEP holds; no latency bound.
  // GP source 1 -> u_dut.s_rs1==word[13:10]
  // FP source 2 -> u_dut.decode_stage_op[127:125]==word[16:14]
  // GP destination/address register -> u_dut.s_rd==word[9:6]
  // GP source 2 -> u_dut.s_rs2==word[9:6]
  property relation_v_add_vf__decode_operands;
    logic [31:0] word;
    @(posedge clk)
      (rst
       ##1 (!rst && !u_dut.fetched_instruction_valid && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && !(u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9))))[*1:$]
       ##1 (!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid && u_dut.fetched_instruction_addr==0 && u_dut.fetched_instruction[5:0]==6'h0E, word=u_dut.fetched_instruction)
       ##1 ((!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid) && !(u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9))))[*0:$]
       ##1 ((!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid) && (u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9)))))
      |-> (u_dut.s_rs1==word[13:10] && u_dut.decode_stage_op[127:125]==word[16:14] && u_dut.s_rd==word[9:6] && u_dut.s_rs2==word[9:6]);
  endproperty

  // V_ADD_VF__decode_operands: Deliver each documented register/immediate field to the consumer interface
  // Source: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#v_add_vf
  // Numeric encoding/timing: frozen RTL 0cb63778.
  v_add_vf__decode_operands: assert property (relation_v_add_vf__decode_operands);

  // Manual: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#v_sub_vv
  // Requirement: Select scalar broadcast only for VF/unary element operations
  // Binding: frozen RTL 0cb63778; instruction opcode -> fetched_instruction[5:0] == 0x0F
  // Scope: first fetch after reset/idle; first real output while STEP holds; no latency bound.
  // scalar broadcast mode -> u_dut.decode_stage_op[131]==1'b0
  property relation_v_sub_vv__decode_mode;
    logic [31:0] word;
    @(posedge clk)
      (rst
       ##1 (!rst && !u_dut.fetched_instruction_valid && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && !(u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9))))[*1:$]
       ##1 (!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid && u_dut.fetched_instruction_addr==0 && u_dut.fetched_instruction[5:0]==6'h0F, word=u_dut.fetched_instruction)
       ##1 ((!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid) && !(u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9))))[*0:$]
       ##1 ((!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid) && (u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9)))))
      |-> (u_dut.decode_stage_op[131]==1'b0);
  endproperty

  // V_SUB_VV__decode_mode: Select scalar broadcast only for VF/unary element operations
  // Source: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#v_sub_vv
  // Numeric encoding/timing: frozen RTL 0cb63778.
  v_sub_vv__decode_mode: assert property (relation_v_sub_vv__decode_mode);

  // Manual: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#v_sub_vv
  // Requirement: Emit the documented instruction class to the required execution unit
  // Binding: frozen RTL 0cb63778; instruction opcode -> fetched_instruction[5:0] == 0x0F
  // Scope: first fetch after reset/idle; first real output while STEP holds; no latency bound.
  // matrix command -> u_dut.decode_stage_op[154:151]==4'h0
  // vector element command -> u_dut.decode_stage_op[150:147]==4'h2
  // vector reduction command -> u_dut.decode_stage_op[146:144]==3'h0
  // scalar FP/storage command -> u_dut.decode_stage_op[143:140]==4'h0
  // control command -> u_dut.decode_stage_op[139:137]==3'h0
  // HBM command -> u_dut.decode_stage_op[136:134]==3'h0
  // integer/address command -> u_dut.assigned_int_op==4'h8
  property relation_v_sub_vv__decode_destination;
    logic [31:0] word;
    @(posedge clk)
      (rst
       ##1 (!rst && !u_dut.fetched_instruction_valid && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && !(u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9))))[*1:$]
       ##1 (!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid && u_dut.fetched_instruction_addr==0 && u_dut.fetched_instruction[5:0]==6'h0F && u_dut.fetched_instruction[25:22]==4'h0, word=u_dut.fetched_instruction)
       ##1 ((!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid) && !(u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9))))[*0:$]
       ##1 ((!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid) && (u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9)))))
      |-> (u_dut.decode_stage_op[154:151]==4'h0 && u_dut.decode_stage_op[150:147]==4'h2 && u_dut.decode_stage_op[146:144]==3'h0 && u_dut.decode_stage_op[143:140]==4'h0 && u_dut.decode_stage_op[139:137]==3'h0 && u_dut.decode_stage_op[136:134]==3'h0 && u_dut.assigned_int_op==4'h8);
  endproperty

  // V_SUB_VV__decode_destination: Emit the documented instruction class to the required execution unit
  // Source: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#v_sub_vv
  // Numeric encoding/timing: frozen RTL 0cb63778.
  v_sub_vv__decode_destination: assert property (relation_v_sub_vv__decode_destination);

  // Manual: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#v_sub_vv
  // Requirement: Deliver each documented register/immediate field to the consumer interface
  // Binding: frozen RTL 0cb63778; instruction opcode -> fetched_instruction[5:0] == 0x0F
  // Scope: first fetch after reset/idle; first real output while STEP holds; no latency bound.
  // GP source 1 -> u_dut.s_rs1==word[13:10]
  // GP source 2 -> u_dut.s_rs2==word[17:14]
  // GP destination/address register -> u_dut.s_rd==word[9:6]
  property relation_v_sub_vv__decode_operands;
    logic [31:0] word;
    @(posedge clk)
      (rst
       ##1 (!rst && !u_dut.fetched_instruction_valid && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && !(u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9))))[*1:$]
       ##1 (!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid && u_dut.fetched_instruction_addr==0 && u_dut.fetched_instruction[5:0]==6'h0F, word=u_dut.fetched_instruction)
       ##1 ((!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid) && !(u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9))))[*0:$]
       ##1 ((!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid) && (u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9)))))
      |-> (u_dut.s_rs1==word[13:10] && u_dut.s_rs2==word[17:14] && u_dut.s_rd==word[9:6]);
  endproperty

  // V_SUB_VV__decode_operands: Deliver each documented register/immediate field to the consumer interface
  // Source: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#v_sub_vv
  // Numeric encoding/timing: frozen RTL 0cb63778.
  v_sub_vv__decode_operands: assert property (relation_v_sub_vv__decode_operands);

  // Manual: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#v_sub_vf
  // Requirement: Select scalar broadcast only for VF/unary element operations
  // Binding: frozen RTL 0cb63778; instruction opcode -> fetched_instruction[5:0] == 0x10
  // Scope: first fetch after reset/idle; first real output while STEP holds; no latency bound.
  // scalar broadcast mode -> u_dut.decode_stage_op[131]==1'b1
  property relation_v_sub_vf__decode_mode;
    logic [31:0] word;
    @(posedge clk)
      (rst
       ##1 (!rst && !u_dut.fetched_instruction_valid && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && !(u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9))))[*1:$]
       ##1 (!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid && u_dut.fetched_instruction_addr==0 && u_dut.fetched_instruction[5:0]==6'h10, word=u_dut.fetched_instruction)
       ##1 ((!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid) && !(u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9))))[*0:$]
       ##1 ((!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid) && (u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9)))))
      |-> (u_dut.decode_stage_op[131]==1'b1);
  endproperty

  // V_SUB_VF__decode_mode: Select scalar broadcast only for VF/unary element operations
  // Source: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#v_sub_vf
  // Numeric encoding/timing: frozen RTL 0cb63778.
  v_sub_vf__decode_mode: assert property (relation_v_sub_vf__decode_mode);

  // Manual: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#v_sub_vf
  // Requirement: Emit the documented instruction class to the required execution unit
  // Binding: frozen RTL 0cb63778; instruction opcode -> fetched_instruction[5:0] == 0x10
  // Scope: first fetch after reset/idle; first real output while STEP holds; no latency bound.
  // matrix command -> u_dut.decode_stage_op[154:151]==4'h0
  // vector element command -> u_dut.decode_stage_op[150:147]==(word[25:22]==1 ? 4'h9:4'h2)
  // vector reduction command -> u_dut.decode_stage_op[146:144]==3'h0
  // scalar FP/storage command -> u_dut.decode_stage_op[143:140]==4'h9
  // control command -> u_dut.decode_stage_op[139:137]==3'h0
  // HBM command -> u_dut.decode_stage_op[136:134]==3'h0
  // integer/address command -> u_dut.assigned_int_op==4'h8
  property relation_v_sub_vf__decode_destination;
    logic [31:0] word;
    @(posedge clk)
      (rst
       ##1 (!rst && !u_dut.fetched_instruction_valid && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && !(u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9))))[*1:$]
       ##1 (!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid && u_dut.fetched_instruction_addr==0 && u_dut.fetched_instruction[5:0]==6'h10, word=u_dut.fetched_instruction)
       ##1 ((!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid) && !(u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9))))[*0:$]
       ##1 ((!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid) && (u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9)))))
      |-> (u_dut.decode_stage_op[154:151]==4'h0 && u_dut.decode_stage_op[150:147]==(word[25:22]==1 ? 4'h9:4'h2) && u_dut.decode_stage_op[146:144]==3'h0 && u_dut.decode_stage_op[143:140]==4'h9 && u_dut.decode_stage_op[139:137]==3'h0 && u_dut.decode_stage_op[136:134]==3'h0 && u_dut.assigned_int_op==4'h8);
  endproperty

  // V_SUB_VF__decode_destination: Emit the documented instruction class to the required execution unit
  // Source: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#v_sub_vf
  // Numeric encoding/timing: frozen RTL 0cb63778.
  v_sub_vf__decode_destination: assert property (relation_v_sub_vf__decode_destination);

  // Manual: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#v_sub_vf
  // Requirement: Deliver each documented register/immediate field to the consumer interface
  // Binding: frozen RTL 0cb63778; instruction opcode -> fetched_instruction[5:0] == 0x10
  // Scope: first fetch after reset/idle; first real output while STEP holds; no latency bound.
  // GP source 1 -> u_dut.s_rs1==word[13:10]
  // FP source 2 -> u_dut.decode_stage_op[127:125]==word[16:14]
  // GP destination/address register -> u_dut.s_rd==word[9:6]
  // GP source 2 -> u_dut.s_rs2==word[9:6]
  property relation_v_sub_vf__decode_operands;
    logic [31:0] word;
    @(posedge clk)
      (rst
       ##1 (!rst && !u_dut.fetched_instruction_valid && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && !(u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9))))[*1:$]
       ##1 (!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid && u_dut.fetched_instruction_addr==0 && u_dut.fetched_instruction[5:0]==6'h10, word=u_dut.fetched_instruction)
       ##1 ((!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid) && !(u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9))))[*0:$]
       ##1 ((!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid) && (u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9)))))
      |-> (u_dut.s_rs1==word[13:10] && u_dut.decode_stage_op[127:125]==word[16:14] && u_dut.s_rd==word[9:6] && u_dut.s_rs2==word[9:6]);
  endproperty

  // V_SUB_VF__decode_operands: Deliver each documented register/immediate field to the consumer interface
  // Source: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#v_sub_vf
  // Numeric encoding/timing: frozen RTL 0cb63778.
  v_sub_vf__decode_operands: assert property (relation_v_sub_vf__decode_operands);

  // Manual: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#v_mul_vv
  // Requirement: Select scalar broadcast only for VF/unary element operations
  // Binding: frozen RTL 0cb63778; instruction opcode -> fetched_instruction[5:0] == 0x11
  // Scope: first fetch after reset/idle; first real output while STEP holds; no latency bound.
  // scalar broadcast mode -> u_dut.decode_stage_op[131]==1'b0
  property relation_v_mul_vv__decode_mode;
    logic [31:0] word;
    @(posedge clk)
      (rst
       ##1 (!rst && !u_dut.fetched_instruction_valid && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && !(u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9))))[*1:$]
       ##1 (!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid && u_dut.fetched_instruction_addr==0 && u_dut.fetched_instruction[5:0]==6'h11, word=u_dut.fetched_instruction)
       ##1 ((!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid) && !(u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9))))[*0:$]
       ##1 ((!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid) && (u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9)))))
      |-> (u_dut.decode_stage_op[131]==1'b0);
  endproperty

  // V_MUL_VV__decode_mode: Select scalar broadcast only for VF/unary element operations
  // Source: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#v_mul_vv
  // Numeric encoding/timing: frozen RTL 0cb63778.
  v_mul_vv__decode_mode: assert property (relation_v_mul_vv__decode_mode);

  // Manual: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#v_mul_vv
  // Requirement: Emit the documented instruction class to the required execution unit
  // Binding: frozen RTL 0cb63778; instruction opcode -> fetched_instruction[5:0] == 0x11
  // Scope: first fetch after reset/idle; first real output while STEP holds; no latency bound.
  // matrix command -> u_dut.decode_stage_op[154:151]==4'h0
  // vector element command -> u_dut.decode_stage_op[150:147]==4'h3
  // vector reduction command -> u_dut.decode_stage_op[146:144]==3'h0
  // scalar FP/storage command -> u_dut.decode_stage_op[143:140]==4'h0
  // control command -> u_dut.decode_stage_op[139:137]==3'h0
  // HBM command -> u_dut.decode_stage_op[136:134]==3'h0
  // integer/address command -> u_dut.assigned_int_op==4'h8
  property relation_v_mul_vv__decode_destination;
    logic [31:0] word;
    @(posedge clk)
      (rst
       ##1 (!rst && !u_dut.fetched_instruction_valid && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && !(u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9))))[*1:$]
       ##1 (!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid && u_dut.fetched_instruction_addr==0 && u_dut.fetched_instruction[5:0]==6'h11, word=u_dut.fetched_instruction)
       ##1 ((!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid) && !(u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9))))[*0:$]
       ##1 ((!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid) && (u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9)))))
      |-> (u_dut.decode_stage_op[154:151]==4'h0 && u_dut.decode_stage_op[150:147]==4'h3 && u_dut.decode_stage_op[146:144]==3'h0 && u_dut.decode_stage_op[143:140]==4'h0 && u_dut.decode_stage_op[139:137]==3'h0 && u_dut.decode_stage_op[136:134]==3'h0 && u_dut.assigned_int_op==4'h8);
  endproperty

  // V_MUL_VV__decode_destination: Emit the documented instruction class to the required execution unit
  // Source: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#v_mul_vv
  // Numeric encoding/timing: frozen RTL 0cb63778.
  v_mul_vv__decode_destination: assert property (relation_v_mul_vv__decode_destination);

  // Manual: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#v_mul_vv
  // Requirement: Deliver each documented register/immediate field to the consumer interface
  // Binding: frozen RTL 0cb63778; instruction opcode -> fetched_instruction[5:0] == 0x11
  // Scope: first fetch after reset/idle; first real output while STEP holds; no latency bound.
  // GP source 1 -> u_dut.s_rs1==word[13:10]
  // GP source 2 -> u_dut.s_rs2==word[17:14]
  // GP destination/address register -> u_dut.s_rd==word[9:6]
  property relation_v_mul_vv__decode_operands;
    logic [31:0] word;
    @(posedge clk)
      (rst
       ##1 (!rst && !u_dut.fetched_instruction_valid && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && !(u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9))))[*1:$]
       ##1 (!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid && u_dut.fetched_instruction_addr==0 && u_dut.fetched_instruction[5:0]==6'h11, word=u_dut.fetched_instruction)
       ##1 ((!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid) && !(u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9))))[*0:$]
       ##1 ((!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid) && (u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9)))))
      |-> (u_dut.s_rs1==word[13:10] && u_dut.s_rs2==word[17:14] && u_dut.s_rd==word[9:6]);
  endproperty

  // V_MUL_VV__decode_operands: Deliver each documented register/immediate field to the consumer interface
  // Source: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#v_mul_vv
  // Numeric encoding/timing: frozen RTL 0cb63778.
  v_mul_vv__decode_operands: assert property (relation_v_mul_vv__decode_operands);

  // Manual: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#v_mul_vf
  // Requirement: Select scalar broadcast only for VF/unary element operations
  // Binding: frozen RTL 0cb63778; instruction opcode -> fetched_instruction[5:0] == 0x12
  // Scope: first fetch after reset/idle; first real output while STEP holds; no latency bound.
  // scalar broadcast mode -> u_dut.decode_stage_op[131]==1'b1
  property relation_v_mul_vf__decode_mode;
    logic [31:0] word;
    @(posedge clk)
      (rst
       ##1 (!rst && !u_dut.fetched_instruction_valid && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && !(u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9))))[*1:$]
       ##1 (!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid && u_dut.fetched_instruction_addr==0 && u_dut.fetched_instruction[5:0]==6'h12, word=u_dut.fetched_instruction)
       ##1 ((!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid) && !(u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9))))[*0:$]
       ##1 ((!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid) && (u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9)))))
      |-> (u_dut.decode_stage_op[131]==1'b1);
  endproperty

  // V_MUL_VF__decode_mode: Select scalar broadcast only for VF/unary element operations
  // Source: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#v_mul_vf
  // Numeric encoding/timing: frozen RTL 0cb63778.
  v_mul_vf__decode_mode: assert property (relation_v_mul_vf__decode_mode);

  // Manual: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#v_mul_vf
  // Requirement: Emit the documented instruction class to the required execution unit
  // Binding: frozen RTL 0cb63778; instruction opcode -> fetched_instruction[5:0] == 0x12
  // Scope: first fetch after reset/idle; first real output while STEP holds; no latency bound.
  // matrix command -> u_dut.decode_stage_op[154:151]==4'h0
  // vector element command -> u_dut.decode_stage_op[150:147]==4'h3
  // vector reduction command -> u_dut.decode_stage_op[146:144]==3'h0
  // scalar FP/storage command -> u_dut.decode_stage_op[143:140]==4'h9
  // control command -> u_dut.decode_stage_op[139:137]==3'h0
  // HBM command -> u_dut.decode_stage_op[136:134]==3'h0
  // integer/address command -> u_dut.assigned_int_op==4'h8
  property relation_v_mul_vf__decode_destination;
    logic [31:0] word;
    @(posedge clk)
      (rst
       ##1 (!rst && !u_dut.fetched_instruction_valid && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && !(u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9))))[*1:$]
       ##1 (!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid && u_dut.fetched_instruction_addr==0 && u_dut.fetched_instruction[5:0]==6'h12, word=u_dut.fetched_instruction)
       ##1 ((!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid) && !(u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9))))[*0:$]
       ##1 ((!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid) && (u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9)))))
      |-> (u_dut.decode_stage_op[154:151]==4'h0 && u_dut.decode_stage_op[150:147]==4'h3 && u_dut.decode_stage_op[146:144]==3'h0 && u_dut.decode_stage_op[143:140]==4'h9 && u_dut.decode_stage_op[139:137]==3'h0 && u_dut.decode_stage_op[136:134]==3'h0 && u_dut.assigned_int_op==4'h8);
  endproperty

  // V_MUL_VF__decode_destination: Emit the documented instruction class to the required execution unit
  // Source: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#v_mul_vf
  // Numeric encoding/timing: frozen RTL 0cb63778.
  v_mul_vf__decode_destination: assert property (relation_v_mul_vf__decode_destination);

  // Manual: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#v_mul_vf
  // Requirement: Deliver each documented register/immediate field to the consumer interface
  // Binding: frozen RTL 0cb63778; instruction opcode -> fetched_instruction[5:0] == 0x12
  // Scope: first fetch after reset/idle; first real output while STEP holds; no latency bound.
  // GP source 1 -> u_dut.s_rs1==word[13:10]
  // FP source 2 -> u_dut.decode_stage_op[127:125]==word[16:14]
  // GP destination/address register -> u_dut.s_rd==word[9:6]
  // GP source 2 -> u_dut.s_rs2==word[9:6]
  property relation_v_mul_vf__decode_operands;
    logic [31:0] word;
    @(posedge clk)
      (rst
       ##1 (!rst && !u_dut.fetched_instruction_valid && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && !(u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9))))[*1:$]
       ##1 (!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid && u_dut.fetched_instruction_addr==0 && u_dut.fetched_instruction[5:0]==6'h12, word=u_dut.fetched_instruction)
       ##1 ((!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid) && !(u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9))))[*0:$]
       ##1 ((!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid) && (u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9)))))
      |-> (u_dut.s_rs1==word[13:10] && u_dut.decode_stage_op[127:125]==word[16:14] && u_dut.s_rd==word[9:6] && u_dut.s_rs2==word[9:6]);
  endproperty

  // V_MUL_VF__decode_operands: Deliver each documented register/immediate field to the consumer interface
  // Source: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#v_mul_vf
  // Numeric encoding/timing: frozen RTL 0cb63778.
  v_mul_vf__decode_operands: assert property (relation_v_mul_vf__decode_operands);

  // Manual: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#v_exp_v
  // Requirement: Select scalar broadcast only for VF/unary element operations
  // Binding: frozen RTL 0cb63778; instruction opcode -> fetched_instruction[5:0] == 0x13
  // Scope: first fetch after reset/idle; first real output while STEP holds; no latency bound.
  // scalar broadcast mode -> u_dut.decode_stage_op[131]==1'b1
  property relation_v_exp_v__decode_mode;
    logic [31:0] word;
    @(posedge clk)
      (rst
       ##1 (!rst && !u_dut.fetched_instruction_valid && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && !(u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9))))[*1:$]
       ##1 (!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid && u_dut.fetched_instruction_addr==0 && u_dut.fetched_instruction[5:0]==6'h13, word=u_dut.fetched_instruction)
       ##1 ((!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid) && !(u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9))))[*0:$]
       ##1 ((!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid) && (u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9)))))
      |-> (u_dut.decode_stage_op[131]==1'b1);
  endproperty

  // V_EXP_V__decode_mode: Select scalar broadcast only for VF/unary element operations
  // Source: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#v_exp_v
  // Numeric encoding/timing: frozen RTL 0cb63778.
  v_exp_v__decode_mode: assert property (relation_v_exp_v__decode_mode);

  // Manual: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#v_exp_v
  // Requirement: Emit the documented instruction class to the required execution unit
  // Binding: frozen RTL 0cb63778; instruction opcode -> fetched_instruction[5:0] == 0x13
  // Scope: first fetch after reset/idle; first real output while STEP holds; no latency bound.
  // matrix command -> u_dut.decode_stage_op[154:151]==4'h0
  // vector element command -> u_dut.decode_stage_op[150:147]==4'h4
  // vector reduction command -> u_dut.decode_stage_op[146:144]==3'h0
  // scalar FP/storage command -> u_dut.decode_stage_op[143:140]==4'h0
  // control command -> u_dut.decode_stage_op[139:137]==3'h0
  // HBM command -> u_dut.decode_stage_op[136:134]==3'h0
  // integer/address command -> u_dut.assigned_int_op==4'h8
  property relation_v_exp_v__decode_destination;
    logic [31:0] word;
    @(posedge clk)
      (rst
       ##1 (!rst && !u_dut.fetched_instruction_valid && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && !(u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9))))[*1:$]
       ##1 (!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid && u_dut.fetched_instruction_addr==0 && u_dut.fetched_instruction[5:0]==6'h13, word=u_dut.fetched_instruction)
       ##1 ((!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid) && !(u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9))))[*0:$]
       ##1 ((!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid) && (u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9)))))
      |-> (u_dut.decode_stage_op[154:151]==4'h0 && u_dut.decode_stage_op[150:147]==4'h4 && u_dut.decode_stage_op[146:144]==3'h0 && u_dut.decode_stage_op[143:140]==4'h0 && u_dut.decode_stage_op[139:137]==3'h0 && u_dut.decode_stage_op[136:134]==3'h0 && u_dut.assigned_int_op==4'h8);
  endproperty

  // V_EXP_V__decode_destination: Emit the documented instruction class to the required execution unit
  // Source: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#v_exp_v
  // Numeric encoding/timing: frozen RTL 0cb63778.
  v_exp_v__decode_destination: assert property (relation_v_exp_v__decode_destination);

  // Manual: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#v_exp_v
  // Requirement: Deliver each documented register/immediate field to the consumer interface
  // Binding: frozen RTL 0cb63778; instruction opcode -> fetched_instruction[5:0] == 0x13
  // Scope: first fetch after reset/idle; first real output while STEP holds; no latency bound.
  // GP source 1 -> u_dut.s_rs1==word[13:10]
  // GP source 2 -> u_dut.s_rs2==word[9:6]
  // GP destination/address register -> u_dut.s_rd==word[9:6]
  property relation_v_exp_v__decode_operands;
    logic [31:0] word;
    @(posedge clk)
      (rst
       ##1 (!rst && !u_dut.fetched_instruction_valid && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && !(u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9))))[*1:$]
       ##1 (!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid && u_dut.fetched_instruction_addr==0 && u_dut.fetched_instruction[5:0]==6'h13, word=u_dut.fetched_instruction)
       ##1 ((!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid) && !(u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9))))[*0:$]
       ##1 ((!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid) && (u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9)))))
      |-> (u_dut.s_rs1==word[13:10] && u_dut.s_rs2==word[9:6] && u_dut.s_rd==word[9:6]);
  endproperty

  // V_EXP_V__decode_operands: Deliver each documented register/immediate field to the consumer interface
  // Source: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#v_exp_v
  // Numeric encoding/timing: frozen RTL 0cb63778.
  v_exp_v__decode_operands: assert property (relation_v_exp_v__decode_operands);

  // Manual: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#v_reci_v
  // Requirement: Select scalar broadcast only for VF/unary element operations
  // Binding: frozen RTL 0cb63778; instruction opcode -> fetched_instruction[5:0] == 0x14
  // Scope: first fetch after reset/idle; first real output while STEP holds; no latency bound.
  // scalar broadcast mode -> u_dut.decode_stage_op[131]==1'b1
  property relation_v_reci_v__decode_mode;
    logic [31:0] word;
    @(posedge clk)
      (rst
       ##1 (!rst && !u_dut.fetched_instruction_valid && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && !(u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9))))[*1:$]
       ##1 (!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid && u_dut.fetched_instruction_addr==0 && u_dut.fetched_instruction[5:0]==6'h14, word=u_dut.fetched_instruction)
       ##1 ((!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid) && !(u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9))))[*0:$]
       ##1 ((!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid) && (u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9)))))
      |-> (u_dut.decode_stage_op[131]==1'b1);
  endproperty

  // V_RECI_V__decode_mode: Select scalar broadcast only for VF/unary element operations
  // Source: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#v_reci_v
  // Numeric encoding/timing: frozen RTL 0cb63778.
  v_reci_v__decode_mode: assert property (relation_v_reci_v__decode_mode);

  // Manual: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#v_reci_v
  // Requirement: Emit the documented instruction class to the required execution unit
  // Binding: frozen RTL 0cb63778; instruction opcode -> fetched_instruction[5:0] == 0x14
  // Scope: first fetch after reset/idle; first real output while STEP holds; no latency bound.
  // matrix command -> u_dut.decode_stage_op[154:151]==4'h0
  // vector element command -> u_dut.decode_stage_op[150:147]==4'h5
  // vector reduction command -> u_dut.decode_stage_op[146:144]==3'h0
  // scalar FP/storage command -> u_dut.decode_stage_op[143:140]==4'h0
  // control command -> u_dut.decode_stage_op[139:137]==3'h0
  // HBM command -> u_dut.decode_stage_op[136:134]==3'h0
  // integer/address command -> u_dut.assigned_int_op==4'h8
  property relation_v_reci_v__decode_destination;
    logic [31:0] word;
    @(posedge clk)
      (rst
       ##1 (!rst && !u_dut.fetched_instruction_valid && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && !(u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9))))[*1:$]
       ##1 (!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid && u_dut.fetched_instruction_addr==0 && u_dut.fetched_instruction[5:0]==6'h14, word=u_dut.fetched_instruction)
       ##1 ((!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid) && !(u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9))))[*0:$]
       ##1 ((!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid) && (u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9)))))
      |-> (u_dut.decode_stage_op[154:151]==4'h0 && u_dut.decode_stage_op[150:147]==4'h5 && u_dut.decode_stage_op[146:144]==3'h0 && u_dut.decode_stage_op[143:140]==4'h0 && u_dut.decode_stage_op[139:137]==3'h0 && u_dut.decode_stage_op[136:134]==3'h0 && u_dut.assigned_int_op==4'h8);
  endproperty

  // V_RECI_V__decode_destination: Emit the documented instruction class to the required execution unit
  // Source: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#v_reci_v
  // Numeric encoding/timing: frozen RTL 0cb63778.
  v_reci_v__decode_destination: assert property (relation_v_reci_v__decode_destination);

  // Manual: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#v_reci_v
  // Requirement: Deliver each documented register/immediate field to the consumer interface
  // Binding: frozen RTL 0cb63778; instruction opcode -> fetched_instruction[5:0] == 0x14
  // Scope: first fetch after reset/idle; first real output while STEP holds; no latency bound.
  // GP source 1 -> u_dut.s_rs1==word[13:10]
  // GP source 2 -> u_dut.s_rs2==word[9:6]
  // GP destination/address register -> u_dut.s_rd==word[9:6]
  property relation_v_reci_v__decode_operands;
    logic [31:0] word;
    @(posedge clk)
      (rst
       ##1 (!rst && !u_dut.fetched_instruction_valid && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && !(u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9))))[*1:$]
       ##1 (!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid && u_dut.fetched_instruction_addr==0 && u_dut.fetched_instruction[5:0]==6'h14, word=u_dut.fetched_instruction)
       ##1 ((!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid) && !(u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9))))[*0:$]
       ##1 ((!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid) && (u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9)))))
      |-> (u_dut.s_rs1==word[13:10] && u_dut.s_rs2==word[9:6] && u_dut.s_rd==word[9:6]);
  endproperty

  // V_RECI_V__decode_operands: Deliver each documented register/immediate field to the consumer interface
  // Source: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#v_reci_v
  // Numeric encoding/timing: frozen RTL 0cb63778.
  v_reci_v__decode_operands: assert property (relation_v_reci_v__decode_operands);

  // Manual: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#v_red_sum
  // Requirement: Select scalar broadcast only for VF/unary element operations
  // Binding: frozen RTL 0cb63778; instruction opcode -> fetched_instruction[5:0] == 0x15
  // Scope: first fetch after reset/idle; first real output while STEP holds; no latency bound.
  // scalar broadcast mode -> u_dut.decode_stage_op[131]==1'b0
  property relation_v_red_sum__decode_mode;
    logic [31:0] word;
    @(posedge clk)
      (rst
       ##1 (!rst && !u_dut.fetched_instruction_valid && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && !(u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9))))[*1:$]
       ##1 (!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid && u_dut.fetched_instruction_addr==0 && u_dut.fetched_instruction[5:0]==6'h15, word=u_dut.fetched_instruction)
       ##1 ((!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid) && !(u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9))))[*0:$]
       ##1 ((!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid) && (u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9)))))
      |-> (u_dut.decode_stage_op[131]==1'b0);
  endproperty

  // V_RED_SUM__decode_mode: Select scalar broadcast only for VF/unary element operations
  // Source: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#v_red_sum
  // Numeric encoding/timing: frozen RTL 0cb63778.
  v_red_sum__decode_mode: assert property (relation_v_red_sum__decode_mode);

  // Manual: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#v_red_sum
  // Requirement: Emit the documented instruction class to the required execution unit
  // Binding: frozen RTL 0cb63778; instruction opcode -> fetched_instruction[5:0] == 0x15
  // Scope: first fetch after reset/idle; first real output while STEP holds; no latency bound.
  // matrix command -> u_dut.decode_stage_op[154:151]==4'h0
  // vector element command -> u_dut.decode_stage_op[150:147]==4'h0
  // vector reduction command -> u_dut.decode_stage_op[146:144]==3'h1
  // scalar FP/storage command -> u_dut.decode_stage_op[143:140]==4'h9
  // control command -> u_dut.decode_stage_op[139:137]==3'h0
  // HBM command -> u_dut.decode_stage_op[136:134]==3'h0
  // integer/address command -> u_dut.assigned_int_op==4'h8
  property relation_v_red_sum__decode_destination;
    logic [31:0] word;
    @(posedge clk)
      (rst
       ##1 (!rst && !u_dut.fetched_instruction_valid && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && !(u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9))))[*1:$]
       ##1 (!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid && u_dut.fetched_instruction_addr==0 && u_dut.fetched_instruction[5:0]==6'h15, word=u_dut.fetched_instruction)
       ##1 ((!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid) && !(u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9))))[*0:$]
       ##1 ((!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid) && (u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9)))))
      |-> (u_dut.decode_stage_op[154:151]==4'h0 && u_dut.decode_stage_op[150:147]==4'h0 && u_dut.decode_stage_op[146:144]==3'h1 && u_dut.decode_stage_op[143:140]==4'h9 && u_dut.decode_stage_op[139:137]==3'h0 && u_dut.decode_stage_op[136:134]==3'h0 && u_dut.assigned_int_op==4'h8);
  endproperty

  // V_RED_SUM__decode_destination: Emit the documented instruction class to the required execution unit
  // Source: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#v_red_sum
  // Numeric encoding/timing: frozen RTL 0cb63778.
  v_red_sum__decode_destination: assert property (relation_v_red_sum__decode_destination);

  // Manual: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#v_red_sum
  // Requirement: Deliver each documented register/immediate field to the consumer interface
  // Binding: frozen RTL 0cb63778; instruction opcode -> fetched_instruction[5:0] == 0x15
  // Scope: first fetch after reset/idle; first real output while STEP holds; no latency bound.
  // GP source 1 -> u_dut.s_rs1==word[13:10]
  // FP source 2 -> u_dut.decode_stage_op[127:125]==word[8:6]
  property relation_v_red_sum__decode_operands;
    logic [31:0] word;
    @(posedge clk)
      (rst
       ##1 (!rst && !u_dut.fetched_instruction_valid && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && !(u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9))))[*1:$]
       ##1 (!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid && u_dut.fetched_instruction_addr==0 && u_dut.fetched_instruction[5:0]==6'h15, word=u_dut.fetched_instruction)
       ##1 ((!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid) && !(u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9))))[*0:$]
       ##1 ((!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid) && (u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9)))))
      |-> (u_dut.s_rs1==word[13:10] && u_dut.decode_stage_op[127:125]==word[8:6]);
  endproperty

  // V_RED_SUM__decode_operands: Deliver each documented register/immediate field to the consumer interface
  // Source: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#v_red_sum
  // Numeric encoding/timing: frozen RTL 0cb63778.
  v_red_sum__decode_operands: assert property (relation_v_red_sum__decode_operands);

  // Manual: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#v_red_max
  // Requirement: Select scalar broadcast only for VF/unary element operations
  // Binding: frozen RTL 0cb63778; instruction opcode -> fetched_instruction[5:0] == 0x16
  // Scope: first fetch after reset/idle; first real output while STEP holds; no latency bound.
  // scalar broadcast mode -> u_dut.decode_stage_op[131]==1'b0
  property relation_v_red_max__decode_mode;
    logic [31:0] word;
    @(posedge clk)
      (rst
       ##1 (!rst && !u_dut.fetched_instruction_valid && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && !(u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9))))[*1:$]
       ##1 (!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid && u_dut.fetched_instruction_addr==0 && u_dut.fetched_instruction[5:0]==6'h16, word=u_dut.fetched_instruction)
       ##1 ((!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid) && !(u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9))))[*0:$]
       ##1 ((!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid) && (u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9)))))
      |-> (u_dut.decode_stage_op[131]==1'b0);
  endproperty

  // V_RED_MAX__decode_mode: Select scalar broadcast only for VF/unary element operations
  // Source: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#v_red_max
  // Numeric encoding/timing: frozen RTL 0cb63778.
  v_red_max__decode_mode: assert property (relation_v_red_max__decode_mode);

  // Manual: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#v_red_max
  // Requirement: Emit the documented instruction class to the required execution unit
  // Binding: frozen RTL 0cb63778; instruction opcode -> fetched_instruction[5:0] == 0x16
  // Scope: first fetch after reset/idle; first real output while STEP holds; no latency bound.
  // matrix command -> u_dut.decode_stage_op[154:151]==4'h0
  // vector element command -> u_dut.decode_stage_op[150:147]==4'h0
  // vector reduction command -> u_dut.decode_stage_op[146:144]==3'h2
  // scalar FP/storage command -> u_dut.decode_stage_op[143:140]==4'h9
  // control command -> u_dut.decode_stage_op[139:137]==3'h0
  // HBM command -> u_dut.decode_stage_op[136:134]==3'h0
  // integer/address command -> u_dut.assigned_int_op==4'h8
  property relation_v_red_max__decode_destination;
    logic [31:0] word;
    @(posedge clk)
      (rst
       ##1 (!rst && !u_dut.fetched_instruction_valid && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && !(u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9))))[*1:$]
       ##1 (!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid && u_dut.fetched_instruction_addr==0 && u_dut.fetched_instruction[5:0]==6'h16, word=u_dut.fetched_instruction)
       ##1 ((!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid) && !(u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9))))[*0:$]
       ##1 ((!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid) && (u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9)))))
      |-> (u_dut.decode_stage_op[154:151]==4'h0 && u_dut.decode_stage_op[150:147]==4'h0 && u_dut.decode_stage_op[146:144]==3'h2 && u_dut.decode_stage_op[143:140]==4'h9 && u_dut.decode_stage_op[139:137]==3'h0 && u_dut.decode_stage_op[136:134]==3'h0 && u_dut.assigned_int_op==4'h8);
  endproperty

  // V_RED_MAX__decode_destination: Emit the documented instruction class to the required execution unit
  // Source: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#v_red_max
  // Numeric encoding/timing: frozen RTL 0cb63778.
  v_red_max__decode_destination: assert property (relation_v_red_max__decode_destination);

  // Manual: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#v_red_max
  // Requirement: Deliver each documented register/immediate field to the consumer interface
  // Binding: frozen RTL 0cb63778; instruction opcode -> fetched_instruction[5:0] == 0x16
  // Scope: first fetch after reset/idle; first real output while STEP holds; no latency bound.
  // GP source 1 -> u_dut.s_rs1==word[13:10]
  // FP source 2 -> u_dut.decode_stage_op[127:125]==word[8:6]
  property relation_v_red_max__decode_operands;
    logic [31:0] word;
    @(posedge clk)
      (rst
       ##1 (!rst && !u_dut.fetched_instruction_valid && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && !(u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9))))[*1:$]
       ##1 (!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid && u_dut.fetched_instruction_addr==0 && u_dut.fetched_instruction[5:0]==6'h16, word=u_dut.fetched_instruction)
       ##1 ((!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid) && !(u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9))))[*0:$]
       ##1 ((!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid) && (u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9)))))
      |-> (u_dut.s_rs1==word[13:10] && u_dut.decode_stage_op[127:125]==word[8:6]);
  endproperty

  // V_RED_MAX__decode_operands: Deliver each documented register/immediate field to the consumer interface
  // Source: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#v_red_max
  // Numeric encoding/timing: frozen RTL 0cb63778.
  v_red_max__decode_operands: assert property (relation_v_red_max__decode_operands);

  // V_SUB_VF__order_legal: VF subtraction order is normal or reverse
  // Source: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#v_sub_vf
  // Numeric encoding/timing: frozen RTL 0cb63778.
  v_sub_vf__order_legal: assume property (@(posedge clk) disable iff (rst) u_dut.fetched_instruction_valid && u_dut.fetched_instruction[5:0]==6'h10 |-> u_dut.fetched_instruction[25:22]<=1);

  // 环境：上电复位，与旧 PLENA benchmark 同一契约
  reset_contract_power_on: assume property (@(posedge clk) rst);


  // Environment interface contract, authorized 2026-11-08; not an ISA rule.
  // Source: frozen PLENA 0cb63778, src/frontend/rtl/instr_mem.sv:54-63.
  // instruction_addr <= pc; reset makes instruction_ready=0, so the
  // first sample after reset does not require an invalid past address.
  fetch_contract_address_from_pc: assume property (@(posedge clk) disable iff (rst)
    u_dut.fetched_instruction_valid |->
      (u_dut.fetched_instruction_addr == $past(u_dut.decoder_pc)));


  // Interface contract round 2: instr_mem synchronous reset clears valid.
  // Authorized by Claude/Leiqi 2026-11-08; no disable iff on rst antecedent.
  fetch_contract_ready_low_after_reset: assume property (@(posedge clk)
    rst |=> !u_dut.fetched_instruction_valid);

  // Interface contract round 3: consecutive valid refetches at one address
  // return the same buffered instruction (Claude/Leiqi 2026-11-08).
  fetch_contract_stable_refetch: assume property (@(posedge clk) disable iff (rst)
    (u_dut.fetched_instruction_valid && $past(u_dut.fetched_instruction_valid) &&
     u_dut.fetched_instruction_addr == $past(u_dut.fetched_instruction_addr)) |->
      (u_dut.fetched_instruction == $past(u_dut.fetched_instruction)));
endmodule
