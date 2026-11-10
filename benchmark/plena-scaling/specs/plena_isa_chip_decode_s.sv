// 2026-11-09 approved v8: unbounded idle and first-output waits.
// Phase B source: authored before generation and outcomes.
// Scope: only own-DUT inter-module interfaces.
module plena_isa_chip_decode_s(input logic clk, input logic rst, output logic system_break, input logic instr_mem_tl_a_ready_i, output logic instr_mem_tl_a_valid_o, output logic [179:0] instr_mem_tl_a_o, output logic instr_mem_tl_b_ready_o, input logic instr_mem_tl_b_valid_i, input logic [142:0] instr_mem_tl_b_i, input logic instr_mem_tl_c_ready_i, output logic instr_mem_tl_c_valid_o, output logic [175:0] instr_mem_tl_c_o, output logic instr_mem_tl_d_ready_o, input logic instr_mem_tl_d_valid_i, input logic [49:0] instr_mem_tl_d_i, input logic instr_mem_tl_e_ready_i, output logic instr_mem_tl_e_valid_o, output logic instr_mem_tl_e_o, input logic m_out_element_a_ready_i, output logic m_out_element_a_valid_o, output logic [215:0] m_out_element_a_o, output logic m_out_element_b_ready_o, input logic m_out_element_b_valid_i, input logic [142:0] m_out_element_b_i, input logic m_out_element_c_ready_i, output logic m_out_element_c_valid_o, output logic [207:0] m_out_element_c_o, output logic m_out_element_d_ready_o, input logic m_out_element_d_valid_i, input logic [81:0] m_out_element_d_i, input logic m_out_element_e_ready_i, output logic m_out_element_e_valid_o, output logic m_out_element_e_o, input logic m_out_scale_a_ready_i, output logic m_out_scale_a_valid_o, output logic [152:0] m_out_scale_a_o, output logic m_out_scale_b_ready_o, input logic m_out_scale_b_valid_i, input logic [142:0] m_out_scale_b_i, input logic m_out_scale_c_ready_i, output logic m_out_scale_c_valid_o, output logic [151:0] m_out_scale_c_o, output logic m_out_scale_d_ready_o, input logic m_out_scale_d_valid_i, input logic [25:0] m_out_scale_d_i, input logic m_out_scale_e_ready_i, output logic m_out_scale_e_valid_o, output logic m_out_scale_e_o, input logic v_out_element_a_ready_i, output logic v_out_element_a_valid_o, output logic [215:0] v_out_element_a_o, output logic v_out_element_b_ready_o, input logic v_out_element_b_valid_i, input logic [142:0] v_out_element_b_i, input logic v_out_element_c_ready_i, output logic v_out_element_c_valid_o, output logic [207:0] v_out_element_c_o, output logic v_out_element_d_ready_o, input logic v_out_element_d_valid_i, input logic [81:0] v_out_element_d_i, input logic v_out_element_e_ready_i, output logic v_out_element_e_valid_o, output logic v_out_element_e_o, input logic v_out_scale_a_ready_i, output logic v_out_scale_a_valid_o, output logic [152:0] v_out_scale_a_o, output logic v_out_scale_b_ready_o, input logic v_out_scale_b_valid_i, input logic [142:0] v_out_scale_b_i, input logic v_out_scale_c_ready_i, output logic v_out_scale_c_valid_o, output logic [151:0] v_out_scale_c_o, output logic v_out_scale_d_ready_o, input logic v_out_scale_d_valid_i, input logic [25:0] v_out_scale_d_i, input logic v_out_scale_e_ready_i, output logic v_out_scale_e_valid_o, output logic v_out_scale_e_o, output logic [95:0] debug_vsram_data, input logic debug_vsram_en, input logic [31:0] debug_row);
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
  // Manual: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#s_add_int
  // Requirement: Emit the documented instruction class to the required execution unit
  // Binding: frozen RTL 0cb63778; instruction opcode -> fetched_instruction[5:0] == 0x21
  // Scope: first fetch after reset/idle; first real output while STEP holds; no latency bound.
  // matrix command -> u_dut.decode_stage_op[154:151]==4'h0
  // vector element command -> u_dut.decode_stage_op[150:147]==4'h0
  // vector reduction command -> u_dut.decode_stage_op[146:144]==3'h0
  // scalar FP/storage command -> u_dut.decode_stage_op[143:140]==4'h0
  // control command -> u_dut.decode_stage_op[139:137]==3'h0
  // HBM command -> u_dut.decode_stage_op[136:134]==3'h0
  // integer/address command -> u_dut.assigned_int_op==4'h1
  property relation_s_add_int__decode_destination;
    logic [31:0] word;
    @(posedge clk)
      (rst
       ##1 (!rst && !u_dut.fetched_instruction_valid && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && !(u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9))))[*1:$]
       ##1 (!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid && u_dut.fetched_instruction_addr==0 && u_dut.fetched_instruction[5:0]==6'h21, word=u_dut.fetched_instruction)
       ##1 ((!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid) && !(u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9))))[*0:$]
       ##1 ((!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid) && (u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9)))))
      |-> (u_dut.decode_stage_op[154:151]==4'h0 && u_dut.decode_stage_op[150:147]==4'h0 && u_dut.decode_stage_op[146:144]==3'h0 && u_dut.decode_stage_op[143:140]==4'h0 && u_dut.decode_stage_op[139:137]==3'h0 && u_dut.decode_stage_op[136:134]==3'h0 && u_dut.assigned_int_op==4'h1);
  endproperty

  // S_ADD_INT__decode_destination: Emit the documented instruction class to the required execution unit
  // Source: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#s_add_int
  // Numeric encoding/timing: frozen RTL 0cb63778.
  s_add_int__decode_destination: assert property (relation_s_add_int__decode_destination);

  // Manual: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#s_add_int
  // Requirement: Deliver each documented register/immediate field to the consumer interface
  // Binding: frozen RTL 0cb63778; instruction opcode -> fetched_instruction[5:0] == 0x21
  // Scope: first fetch after reset/idle; first real output while STEP holds; no latency bound.
  // GP destination/address register -> u_dut.s_rd==word[9:6]
  // GP source 1 -> u_dut.s_rs1==word[13:10]
  // GP source 2 -> u_dut.s_rs2==word[17:14]
  property relation_s_add_int__decode_operands;
    logic [31:0] word;
    @(posedge clk)
      (rst
       ##1 (!rst && !u_dut.fetched_instruction_valid && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && !(u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9))))[*1:$]
       ##1 (!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid && u_dut.fetched_instruction_addr==0 && u_dut.fetched_instruction[5:0]==6'h21, word=u_dut.fetched_instruction)
       ##1 ((!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid) && !(u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9))))[*0:$]
       ##1 ((!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid) && (u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9)))))
      |-> (u_dut.s_rd==word[9:6] && u_dut.s_rs1==word[13:10] && u_dut.s_rs2==word[17:14]);
  endproperty

  // S_ADD_INT__decode_operands: Deliver each documented register/immediate field to the consumer interface
  // Source: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#s_add_int
  // Numeric encoding/timing: frozen RTL 0cb63778.
  s_add_int__decode_operands: assert property (relation_s_add_int__decode_operands);

  // Manual: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#s_addi_int
  // Requirement: Emit the documented instruction class to the required execution unit
  // Binding: frozen RTL 0cb63778; instruction opcode -> fetched_instruction[5:0] == 0x22
  // Scope: first fetch after reset/idle; first real output while STEP holds; no latency bound.
  // matrix command -> u_dut.decode_stage_op[154:151]==4'h0
  // vector element command -> u_dut.decode_stage_op[150:147]==4'h0
  // vector reduction command -> u_dut.decode_stage_op[146:144]==3'h0
  // scalar FP/storage command -> u_dut.decode_stage_op[143:140]==4'h0
  // control command -> u_dut.decode_stage_op[139:137]==3'h0
  // HBM command -> u_dut.decode_stage_op[136:134]==3'h0
  // integer/address command -> u_dut.assigned_int_op==4'h2
  property relation_s_addi_int__decode_destination;
    logic [31:0] word;
    @(posedge clk)
      (rst
       ##1 (!rst && !u_dut.fetched_instruction_valid && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && !(u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9))))[*1:$]
       ##1 (!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid && u_dut.fetched_instruction_addr==0 && u_dut.fetched_instruction[5:0]==6'h22, word=u_dut.fetched_instruction)
       ##1 ((!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid) && !(u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9))))[*0:$]
       ##1 ((!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid) && (u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9)))))
      |-> (u_dut.decode_stage_op[154:151]==4'h0 && u_dut.decode_stage_op[150:147]==4'h0 && u_dut.decode_stage_op[146:144]==3'h0 && u_dut.decode_stage_op[143:140]==4'h0 && u_dut.decode_stage_op[139:137]==3'h0 && u_dut.decode_stage_op[136:134]==3'h0 && u_dut.assigned_int_op==4'h2);
  endproperty

  // S_ADDI_INT__decode_destination: Emit the documented instruction class to the required execution unit
  // Source: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#s_addi_int
  // Numeric encoding/timing: frozen RTL 0cb63778.
  s_addi_int__decode_destination: assert property (relation_s_addi_int__decode_destination);

  // Manual: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#s_addi_int
  // Requirement: Deliver each documented register/immediate field to the consumer interface
  // Binding: frozen RTL 0cb63778; instruction opcode -> fetched_instruction[5:0] == 0x22
  // Scope: first fetch after reset/idle; first real output while STEP holds; no latency bound.
  // GP destination/address register -> u_dut.s_rd==word[9:6]
  // GP source 1 -> u_dut.s_rs1==word[13:10]
  // immediate -> u_dut.s_imm=={4'b0,word[31:14]}
  property relation_s_addi_int__decode_operands;
    logic [31:0] word;
    @(posedge clk)
      (rst
       ##1 (!rst && !u_dut.fetched_instruction_valid && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && !(u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9))))[*1:$]
       ##1 (!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid && u_dut.fetched_instruction_addr==0 && u_dut.fetched_instruction[5:0]==6'h22, word=u_dut.fetched_instruction)
       ##1 ((!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid) && !(u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9))))[*0:$]
       ##1 ((!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid) && (u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9)))))
      |-> (u_dut.s_rd==word[9:6] && u_dut.s_rs1==word[13:10] && u_dut.s_imm=={4'b0,word[31:14]});
  endproperty

  // S_ADDI_INT__decode_operands: Deliver each documented register/immediate field to the consumer interface
  // Source: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#s_addi_int
  // Numeric encoding/timing: frozen RTL 0cb63778.
  s_addi_int__decode_operands: assert property (relation_s_addi_int__decode_operands);

  // Manual: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#s_sub_int
  // Requirement: Emit the documented instruction class to the required execution unit
  // Binding: frozen RTL 0cb63778; instruction opcode -> fetched_instruction[5:0] == 0x23
  // Scope: first fetch after reset/idle; first real output while STEP holds; no latency bound.
  // matrix command -> u_dut.decode_stage_op[154:151]==4'h0
  // vector element command -> u_dut.decode_stage_op[150:147]==4'h0
  // vector reduction command -> u_dut.decode_stage_op[146:144]==3'h0
  // scalar FP/storage command -> u_dut.decode_stage_op[143:140]==4'h0
  // control command -> u_dut.decode_stage_op[139:137]==3'h0
  // HBM command -> u_dut.decode_stage_op[136:134]==3'h0
  // integer/address command -> u_dut.assigned_int_op==4'h3
  property relation_s_sub_int__decode_destination;
    logic [31:0] word;
    @(posedge clk)
      (rst
       ##1 (!rst && !u_dut.fetched_instruction_valid && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && !(u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9))))[*1:$]
       ##1 (!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid && u_dut.fetched_instruction_addr==0 && u_dut.fetched_instruction[5:0]==6'h23, word=u_dut.fetched_instruction)
       ##1 ((!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid) && !(u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9))))[*0:$]
       ##1 ((!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid) && (u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9)))))
      |-> (u_dut.decode_stage_op[154:151]==4'h0 && u_dut.decode_stage_op[150:147]==4'h0 && u_dut.decode_stage_op[146:144]==3'h0 && u_dut.decode_stage_op[143:140]==4'h0 && u_dut.decode_stage_op[139:137]==3'h0 && u_dut.decode_stage_op[136:134]==3'h0 && u_dut.assigned_int_op==4'h3);
  endproperty

  // S_SUB_INT__decode_destination: Emit the documented instruction class to the required execution unit
  // Source: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#s_sub_int
  // Numeric encoding/timing: frozen RTL 0cb63778.
  s_sub_int__decode_destination: assert property (relation_s_sub_int__decode_destination);

  // Manual: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#s_sub_int
  // Requirement: Deliver each documented register/immediate field to the consumer interface
  // Binding: frozen RTL 0cb63778; instruction opcode -> fetched_instruction[5:0] == 0x23
  // Scope: first fetch after reset/idle; first real output while STEP holds; no latency bound.
  // GP destination/address register -> u_dut.s_rd==word[9:6]
  // GP source 1 -> u_dut.s_rs1==word[13:10]
  // GP source 2 -> u_dut.s_rs2==word[17:14]
  property relation_s_sub_int__decode_operands;
    logic [31:0] word;
    @(posedge clk)
      (rst
       ##1 (!rst && !u_dut.fetched_instruction_valid && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && !(u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9))))[*1:$]
       ##1 (!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid && u_dut.fetched_instruction_addr==0 && u_dut.fetched_instruction[5:0]==6'h23, word=u_dut.fetched_instruction)
       ##1 ((!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid) && !(u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9))))[*0:$]
       ##1 ((!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid) && (u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9)))))
      |-> (u_dut.s_rd==word[9:6] && u_dut.s_rs1==word[13:10] && u_dut.s_rs2==word[17:14]);
  endproperty

  // S_SUB_INT__decode_operands: Deliver each documented register/immediate field to the consumer interface
  // Source: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#s_sub_int
  // Numeric encoding/timing: frozen RTL 0cb63778.
  s_sub_int__decode_operands: assert property (relation_s_sub_int__decode_operands);

  // Manual: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#s_mul_int
  // Requirement: Emit the documented instruction class to the required execution unit
  // Binding: frozen RTL 0cb63778; instruction opcode -> fetched_instruction[5:0] == 0x24
  // Scope: first fetch after reset/idle; first real output while STEP holds; no latency bound.
  // matrix command -> u_dut.decode_stage_op[154:151]==4'h0
  // vector element command -> u_dut.decode_stage_op[150:147]==4'h0
  // vector reduction command -> u_dut.decode_stage_op[146:144]==3'h0
  // scalar FP/storage command -> u_dut.decode_stage_op[143:140]==4'h0
  // control command -> u_dut.decode_stage_op[139:137]==3'h0
  // HBM command -> u_dut.decode_stage_op[136:134]==3'h0
  // integer/address command -> u_dut.assigned_int_op==4'h4
  property relation_s_mul_int__decode_destination;
    logic [31:0] word;
    @(posedge clk)
      (rst
       ##1 (!rst && !u_dut.fetched_instruction_valid && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && !(u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9))))[*1:$]
       ##1 (!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid && u_dut.fetched_instruction_addr==0 && u_dut.fetched_instruction[5:0]==6'h24, word=u_dut.fetched_instruction)
       ##1 ((!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid) && !(u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9))))[*0:$]
       ##1 ((!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid) && (u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9)))))
      |-> (u_dut.decode_stage_op[154:151]==4'h0 && u_dut.decode_stage_op[150:147]==4'h0 && u_dut.decode_stage_op[146:144]==3'h0 && u_dut.decode_stage_op[143:140]==4'h0 && u_dut.decode_stage_op[139:137]==3'h0 && u_dut.decode_stage_op[136:134]==3'h0 && u_dut.assigned_int_op==4'h4);
  endproperty

  // S_MUL_INT__decode_destination: Emit the documented instruction class to the required execution unit
  // Source: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#s_mul_int
  // Numeric encoding/timing: frozen RTL 0cb63778.
  s_mul_int__decode_destination: assert property (relation_s_mul_int__decode_destination);

  // Manual: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#s_mul_int
  // Requirement: Deliver each documented register/immediate field to the consumer interface
  // Binding: frozen RTL 0cb63778; instruction opcode -> fetched_instruction[5:0] == 0x24
  // Scope: first fetch after reset/idle; first real output while STEP holds; no latency bound.
  // GP destination/address register -> u_dut.s_rd==word[9:6]
  // GP source 1 -> u_dut.s_rs1==word[13:10]
  // GP source 2 -> u_dut.s_rs2==word[17:14]
  property relation_s_mul_int__decode_operands;
    logic [31:0] word;
    @(posedge clk)
      (rst
       ##1 (!rst && !u_dut.fetched_instruction_valid && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && !(u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9))))[*1:$]
       ##1 (!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid && u_dut.fetched_instruction_addr==0 && u_dut.fetched_instruction[5:0]==6'h24, word=u_dut.fetched_instruction)
       ##1 ((!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid) && !(u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9))))[*0:$]
       ##1 ((!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid) && (u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9)))))
      |-> (u_dut.s_rd==word[9:6] && u_dut.s_rs1==word[13:10] && u_dut.s_rs2==word[17:14]);
  endproperty

  // S_MUL_INT__decode_operands: Deliver each documented register/immediate field to the consumer interface
  // Source: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#s_mul_int
  // Numeric encoding/timing: frozen RTL 0cb63778.
  s_mul_int__decode_operands: assert property (relation_s_mul_int__decode_operands);

  // Manual: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#s_lui_int
  // Requirement: Emit the documented instruction class to the required execution unit
  // Binding: frozen RTL 0cb63778; instruction opcode -> fetched_instruction[5:0] == 0x25
  // Scope: first fetch after reset/idle; first real output while STEP holds; no latency bound.
  // matrix command -> u_dut.decode_stage_op[154:151]==4'h0
  // vector element command -> u_dut.decode_stage_op[150:147]==4'h0
  // vector reduction command -> u_dut.decode_stage_op[146:144]==3'h0
  // scalar FP/storage command -> u_dut.decode_stage_op[143:140]==4'h0
  // control command -> u_dut.decode_stage_op[139:137]==3'h0
  // HBM command -> u_dut.decode_stage_op[136:134]==3'h0
  // integer/address command -> u_dut.assigned_int_op==4'h5
  property relation_s_lui_int__decode_destination;
    logic [31:0] word;
    @(posedge clk)
      (rst
       ##1 (!rst && !u_dut.fetched_instruction_valid && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && !(u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9))))[*1:$]
       ##1 (!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid && u_dut.fetched_instruction_addr==0 && u_dut.fetched_instruction[5:0]==6'h25, word=u_dut.fetched_instruction)
       ##1 ((!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid) && !(u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9))))[*0:$]
       ##1 ((!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid) && (u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9)))))
      |-> (u_dut.decode_stage_op[154:151]==4'h0 && u_dut.decode_stage_op[150:147]==4'h0 && u_dut.decode_stage_op[146:144]==3'h0 && u_dut.decode_stage_op[143:140]==4'h0 && u_dut.decode_stage_op[139:137]==3'h0 && u_dut.decode_stage_op[136:134]==3'h0 && u_dut.assigned_int_op==4'h5);
  endproperty

  // S_LUI_INT__decode_destination: Emit the documented instruction class to the required execution unit
  // Source: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#s_lui_int
  // Numeric encoding/timing: frozen RTL 0cb63778.
  s_lui_int__decode_destination: assert property (relation_s_lui_int__decode_destination);

  // Manual: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#s_lui_int
  // Requirement: Deliver each documented register/immediate field to the consumer interface
  // Binding: frozen RTL 0cb63778; instruction opcode -> fetched_instruction[5:0] == 0x25
  // Scope: first fetch after reset/idle; first real output while STEP holds; no latency bound.
  // GP destination/address register -> u_dut.s_rd==word[9:6]
  // immediate -> u_dut.s_imm==word[31:10]
  property relation_s_lui_int__decode_operands;
    logic [31:0] word;
    @(posedge clk)
      (rst
       ##1 (!rst && !u_dut.fetched_instruction_valid && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && !(u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9))))[*1:$]
       ##1 (!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid && u_dut.fetched_instruction_addr==0 && u_dut.fetched_instruction[5:0]==6'h25, word=u_dut.fetched_instruction)
       ##1 ((!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid) && !(u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9))))[*0:$]
       ##1 ((!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid) && (u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9)))))
      |-> (u_dut.s_rd==word[9:6] && u_dut.s_imm==word[31:10]);
  endproperty

  // S_LUI_INT__decode_operands: Deliver each documented register/immediate field to the consumer interface
  // Source: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#s_lui_int
  // Numeric encoding/timing: frozen RTL 0cb63778.
  s_lui_int__decode_operands: assert property (relation_s_lui_int__decode_operands);

  // Manual: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#s_ld_int
  // Requirement: Emit the documented instruction class to the required execution unit
  // Binding: frozen RTL 0cb63778; instruction opcode -> fetched_instruction[5:0] == 0x26
  // Scope: first fetch after reset/idle; first real output while STEP holds; no latency bound.
  // matrix command -> u_dut.decode_stage_op[154:151]==4'h0
  // vector element command -> u_dut.decode_stage_op[150:147]==4'h0
  // vector reduction command -> u_dut.decode_stage_op[146:144]==3'h0
  // scalar FP/storage command -> u_dut.decode_stage_op[143:140]==4'h0
  // control command -> u_dut.decode_stage_op[139:137]==3'h0
  // HBM command -> u_dut.decode_stage_op[136:134]==3'h0
  // integer/address command -> u_dut.assigned_int_op==4'h6
  property relation_s_ld_int__decode_destination;
    logic [31:0] word;
    @(posedge clk)
      (rst
       ##1 (!rst && !u_dut.fetched_instruction_valid && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && !(u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9))))[*1:$]
       ##1 (!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid && u_dut.fetched_instruction_addr==0 && u_dut.fetched_instruction[5:0]==6'h26, word=u_dut.fetched_instruction)
       ##1 ((!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid) && !(u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9))))[*0:$]
       ##1 ((!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid) && (u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9)))))
      |-> (u_dut.decode_stage_op[154:151]==4'h0 && u_dut.decode_stage_op[150:147]==4'h0 && u_dut.decode_stage_op[146:144]==3'h0 && u_dut.decode_stage_op[143:140]==4'h0 && u_dut.decode_stage_op[139:137]==3'h0 && u_dut.decode_stage_op[136:134]==3'h0 && u_dut.assigned_int_op==4'h6);
  endproperty

  // S_LD_INT__decode_destination: Emit the documented instruction class to the required execution unit
  // Source: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#s_ld_int
  // Numeric encoding/timing: frozen RTL 0cb63778.
  s_ld_int__decode_destination: assert property (relation_s_ld_int__decode_destination);

  // Manual: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#s_ld_int
  // Requirement: Deliver each documented register/immediate field to the consumer interface
  // Binding: frozen RTL 0cb63778; instruction opcode -> fetched_instruction[5:0] == 0x26
  // Scope: first fetch after reset/idle; first real output while STEP holds; no latency bound.
  // GP destination/address register -> u_dut.s_rd==word[9:6]
  // GP source 1 -> u_dut.s_rs1==word[13:10]
  // immediate -> u_dut.s_imm=={4'b0,word[31:14]}
  property relation_s_ld_int__decode_operands;
    logic [31:0] word;
    @(posedge clk)
      (rst
       ##1 (!rst && !u_dut.fetched_instruction_valid && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && !(u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9))))[*1:$]
       ##1 (!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid && u_dut.fetched_instruction_addr==0 && u_dut.fetched_instruction[5:0]==6'h26, word=u_dut.fetched_instruction)
       ##1 ((!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid) && !(u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9))))[*0:$]
       ##1 ((!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid) && (u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9)))))
      |-> (u_dut.s_rd==word[9:6] && u_dut.s_rs1==word[13:10] && u_dut.s_imm=={4'b0,word[31:14]});
  endproperty

  // S_LD_INT__decode_operands: Deliver each documented register/immediate field to the consumer interface
  // Source: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#s_ld_int
  // Numeric encoding/timing: frozen RTL 0cb63778.
  s_ld_int__decode_operands: assert property (relation_s_ld_int__decode_operands);

  // Manual: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#s_st_int
  // Requirement: Emit the documented instruction class to the required execution unit
  // Binding: frozen RTL 0cb63778; instruction opcode -> fetched_instruction[5:0] == 0x27
  // Scope: first fetch after reset/idle; first real output while STEP holds; no latency bound.
  // matrix command -> u_dut.decode_stage_op[154:151]==4'h0
  // vector element command -> u_dut.decode_stage_op[150:147]==4'h0
  // vector reduction command -> u_dut.decode_stage_op[146:144]==3'h0
  // scalar FP/storage command -> u_dut.decode_stage_op[143:140]==4'h0
  // control command -> u_dut.decode_stage_op[139:137]==3'h0
  // HBM command -> u_dut.decode_stage_op[136:134]==3'h0
  // integer/address command -> u_dut.assigned_int_op==4'h7
  property relation_s_st_int__decode_destination;
    logic [31:0] word;
    @(posedge clk)
      (rst
       ##1 (!rst && !u_dut.fetched_instruction_valid && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && !(u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9))))[*1:$]
       ##1 (!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid && u_dut.fetched_instruction_addr==0 && u_dut.fetched_instruction[5:0]==6'h27, word=u_dut.fetched_instruction)
       ##1 ((!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid) && !(u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9))))[*0:$]
       ##1 ((!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid) && (u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9)))))
      |-> (u_dut.decode_stage_op[154:151]==4'h0 && u_dut.decode_stage_op[150:147]==4'h0 && u_dut.decode_stage_op[146:144]==3'h0 && u_dut.decode_stage_op[143:140]==4'h0 && u_dut.decode_stage_op[139:137]==3'h0 && u_dut.decode_stage_op[136:134]==3'h0 && u_dut.assigned_int_op==4'h7);
  endproperty

  // S_ST_INT__decode_destination: Emit the documented instruction class to the required execution unit
  // Source: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#s_st_int
  // Numeric encoding/timing: frozen RTL 0cb63778.
  s_st_int__decode_destination: assert property (relation_s_st_int__decode_destination);

  // Manual: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#s_st_int
  // Requirement: Deliver each documented register/immediate field to the consumer interface
  // Binding: frozen RTL 0cb63778; instruction opcode -> fetched_instruction[5:0] == 0x27
  // Scope: first fetch after reset/idle; first real output while STEP holds; no latency bound.
  // GP destination/address register -> u_dut.s_rd==word[9:6]
  // GP source 1 -> u_dut.s_rs1==word[13:10]
  // immediate -> u_dut.s_imm=={4'b0,word[31:14]}
  property relation_s_st_int__decode_operands;
    logic [31:0] word;
    @(posedge clk)
      (rst
       ##1 (!rst && !u_dut.fetched_instruction_valid && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && !(u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9))))[*1:$]
       ##1 (!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid && u_dut.fetched_instruction_addr==0 && u_dut.fetched_instruction[5:0]==6'h27, word=u_dut.fetched_instruction)
       ##1 ((!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid) && !(u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9))))[*0:$]
       ##1 ((!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid) && (u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9)))))
      |-> (u_dut.s_rd==word[9:6] && u_dut.s_rs1==word[13:10] && u_dut.s_imm=={4'b0,word[31:14]});
  endproperty

  // S_ST_INT__decode_operands: Deliver each documented register/immediate field to the consumer interface
  // Source: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#s_st_int
  // Numeric encoding/timing: frozen RTL 0cb63778.
  s_st_int__decode_operands: assert property (relation_s_st_int__decode_operands);

  // Manual: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#s_add_fp
  // Requirement: Emit the documented instruction class to the required execution unit
  // Binding: frozen RTL 0cb63778; instruction opcode -> fetched_instruction[5:0] == 0x17
  // Scope: first fetch after reset/idle; first real output while STEP holds; no latency bound.
  // matrix command -> u_dut.decode_stage_op[154:151]==4'h0
  // vector element command -> u_dut.decode_stage_op[150:147]==4'h0
  // vector reduction command -> u_dut.decode_stage_op[146:144]==3'h0
  // scalar FP/storage command -> u_dut.decode_stage_op[143:140]==4'h1
  // control command -> u_dut.decode_stage_op[139:137]==3'h0
  // HBM command -> u_dut.decode_stage_op[136:134]==3'h0
  // integer/address command -> u_dut.assigned_int_op==4'h0
  property relation_s_add_fp__decode_destination;
    logic [31:0] word;
    @(posedge clk)
      (rst
       ##1 (!rst && !u_dut.fetched_instruction_valid && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && !(u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9))))[*1:$]
       ##1 (!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid && u_dut.fetched_instruction_addr==0 && u_dut.fetched_instruction[5:0]==6'h17, word=u_dut.fetched_instruction)
       ##1 ((!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid) && !(u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9))))[*0:$]
       ##1 ((!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid) && (u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9)))))
      |-> (u_dut.decode_stage_op[154:151]==4'h0 && u_dut.decode_stage_op[150:147]==4'h0 && u_dut.decode_stage_op[146:144]==3'h0 && u_dut.decode_stage_op[143:140]==4'h1 && u_dut.decode_stage_op[139:137]==3'h0 && u_dut.decode_stage_op[136:134]==3'h0 && u_dut.assigned_int_op==4'h0);
  endproperty

  // S_ADD_FP__decode_destination: Emit the documented instruction class to the required execution unit
  // Source: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#s_add_fp
  // Numeric encoding/timing: frozen RTL 0cb63778.
  s_add_fp__decode_destination: assert property (relation_s_add_fp__decode_destination);

  // Manual: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#s_add_fp
  // Requirement: Deliver each documented register/immediate field to the consumer interface
  // Binding: frozen RTL 0cb63778; instruction opcode -> fetched_instruction[5:0] == 0x17
  // Scope: first fetch after reset/idle; first real output while STEP holds; no latency bound.
  // FP source 1 -> u_dut.decode_stage_op[130:128]==word[12:10]
  // FP destination -> u_dut.decode_stage_op[124:122]==word[8:6]
  // FP source 2 -> u_dut.decode_stage_op[127:125]==word[16:14]
  property relation_s_add_fp__decode_operands;
    logic [31:0] word;
    @(posedge clk)
      (rst
       ##1 (!rst && !u_dut.fetched_instruction_valid && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && !(u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9))))[*1:$]
       ##1 (!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid && u_dut.fetched_instruction_addr==0 && u_dut.fetched_instruction[5:0]==6'h17, word=u_dut.fetched_instruction)
       ##1 ((!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid) && !(u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9))))[*0:$]
       ##1 ((!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid) && (u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9)))))
      |-> (u_dut.decode_stage_op[130:128]==word[12:10] && u_dut.decode_stage_op[124:122]==word[8:6] && u_dut.decode_stage_op[127:125]==word[16:14]);
  endproperty

  // S_ADD_FP__decode_operands: Deliver each documented register/immediate field to the consumer interface
  // Source: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#s_add_fp
  // Numeric encoding/timing: frozen RTL 0cb63778.
  s_add_fp__decode_operands: assert property (relation_s_add_fp__decode_operands);

  // Manual: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#s_sub_fp
  // Requirement: Emit the documented instruction class to the required execution unit
  // Binding: frozen RTL 0cb63778; instruction opcode -> fetched_instruction[5:0] == 0x18
  // Scope: first fetch after reset/idle; first real output while STEP holds; no latency bound.
  // matrix command -> u_dut.decode_stage_op[154:151]==4'h0
  // vector element command -> u_dut.decode_stage_op[150:147]==4'h0
  // vector reduction command -> u_dut.decode_stage_op[146:144]==3'h0
  // scalar FP/storage command -> u_dut.decode_stage_op[143:140]==4'h2
  // control command -> u_dut.decode_stage_op[139:137]==3'h0
  // HBM command -> u_dut.decode_stage_op[136:134]==3'h0
  // integer/address command -> u_dut.assigned_int_op==4'h0
  property relation_s_sub_fp__decode_destination;
    logic [31:0] word;
    @(posedge clk)
      (rst
       ##1 (!rst && !u_dut.fetched_instruction_valid && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && !(u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9))))[*1:$]
       ##1 (!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid && u_dut.fetched_instruction_addr==0 && u_dut.fetched_instruction[5:0]==6'h18, word=u_dut.fetched_instruction)
       ##1 ((!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid) && !(u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9))))[*0:$]
       ##1 ((!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid) && (u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9)))))
      |-> (u_dut.decode_stage_op[154:151]==4'h0 && u_dut.decode_stage_op[150:147]==4'h0 && u_dut.decode_stage_op[146:144]==3'h0 && u_dut.decode_stage_op[143:140]==4'h2 && u_dut.decode_stage_op[139:137]==3'h0 && u_dut.decode_stage_op[136:134]==3'h0 && u_dut.assigned_int_op==4'h0);
  endproperty

  // S_SUB_FP__decode_destination: Emit the documented instruction class to the required execution unit
  // Source: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#s_sub_fp
  // Numeric encoding/timing: frozen RTL 0cb63778.
  s_sub_fp__decode_destination: assert property (relation_s_sub_fp__decode_destination);

  // Manual: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#s_sub_fp
  // Requirement: Deliver each documented register/immediate field to the consumer interface
  // Binding: frozen RTL 0cb63778; instruction opcode -> fetched_instruction[5:0] == 0x18
  // Scope: first fetch after reset/idle; first real output while STEP holds; no latency bound.
  // FP source 1 -> u_dut.decode_stage_op[130:128]==word[12:10]
  // FP destination -> u_dut.decode_stage_op[124:122]==word[8:6]
  // FP source 2 -> u_dut.decode_stage_op[127:125]==word[16:14]
  property relation_s_sub_fp__decode_operands;
    logic [31:0] word;
    @(posedge clk)
      (rst
       ##1 (!rst && !u_dut.fetched_instruction_valid && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && !(u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9))))[*1:$]
       ##1 (!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid && u_dut.fetched_instruction_addr==0 && u_dut.fetched_instruction[5:0]==6'h18, word=u_dut.fetched_instruction)
       ##1 ((!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid) && !(u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9))))[*0:$]
       ##1 ((!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid) && (u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9)))))
      |-> (u_dut.decode_stage_op[130:128]==word[12:10] && u_dut.decode_stage_op[124:122]==word[8:6] && u_dut.decode_stage_op[127:125]==word[16:14]);
  endproperty

  // S_SUB_FP__decode_operands: Deliver each documented register/immediate field to the consumer interface
  // Source: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#s_sub_fp
  // Numeric encoding/timing: frozen RTL 0cb63778.
  s_sub_fp__decode_operands: assert property (relation_s_sub_fp__decode_operands);

  // Manual: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#s_max_fp
  // Requirement: Emit the documented instruction class to the required execution unit
  // Binding: frozen RTL 0cb63778; instruction opcode -> fetched_instruction[5:0] == 0x19
  // Scope: first fetch after reset/idle; first real output while STEP holds; no latency bound.
  // matrix command -> u_dut.decode_stage_op[154:151]==4'h0
  // vector element command -> u_dut.decode_stage_op[150:147]==4'h0
  // vector reduction command -> u_dut.decode_stage_op[146:144]==3'h0
  // scalar FP/storage command -> u_dut.decode_stage_op[143:140]==4'h3
  // control command -> u_dut.decode_stage_op[139:137]==3'h0
  // HBM command -> u_dut.decode_stage_op[136:134]==3'h0
  // integer/address command -> u_dut.assigned_int_op==4'h0
  property relation_s_max_fp__decode_destination;
    logic [31:0] word;
    @(posedge clk)
      (rst
       ##1 (!rst && !u_dut.fetched_instruction_valid && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && !(u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9))))[*1:$]
       ##1 (!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid && u_dut.fetched_instruction_addr==0 && u_dut.fetched_instruction[5:0]==6'h19, word=u_dut.fetched_instruction)
       ##1 ((!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid) && !(u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9))))[*0:$]
       ##1 ((!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid) && (u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9)))))
      |-> (u_dut.decode_stage_op[154:151]==4'h0 && u_dut.decode_stage_op[150:147]==4'h0 && u_dut.decode_stage_op[146:144]==3'h0 && u_dut.decode_stage_op[143:140]==4'h3 && u_dut.decode_stage_op[139:137]==3'h0 && u_dut.decode_stage_op[136:134]==3'h0 && u_dut.assigned_int_op==4'h0);
  endproperty

  // S_MAX_FP__decode_destination: Emit the documented instruction class to the required execution unit
  // Source: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#s_max_fp
  // Numeric encoding/timing: frozen RTL 0cb63778.
  s_max_fp__decode_destination: assert property (relation_s_max_fp__decode_destination);

  // Manual: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#s_max_fp
  // Requirement: Deliver each documented register/immediate field to the consumer interface
  // Binding: frozen RTL 0cb63778; instruction opcode -> fetched_instruction[5:0] == 0x19
  // Scope: first fetch after reset/idle; first real output while STEP holds; no latency bound.
  // FP source 1 -> u_dut.decode_stage_op[130:128]==word[12:10]
  // FP destination -> u_dut.decode_stage_op[124:122]==word[8:6]
  // FP source 2 -> u_dut.decode_stage_op[127:125]==word[16:14]
  property relation_s_max_fp__decode_operands;
    logic [31:0] word;
    @(posedge clk)
      (rst
       ##1 (!rst && !u_dut.fetched_instruction_valid && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && !(u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9))))[*1:$]
       ##1 (!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid && u_dut.fetched_instruction_addr==0 && u_dut.fetched_instruction[5:0]==6'h19, word=u_dut.fetched_instruction)
       ##1 ((!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid) && !(u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9))))[*0:$]
       ##1 ((!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid) && (u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9)))))
      |-> (u_dut.decode_stage_op[130:128]==word[12:10] && u_dut.decode_stage_op[124:122]==word[8:6] && u_dut.decode_stage_op[127:125]==word[16:14]);
  endproperty

  // S_MAX_FP__decode_operands: Deliver each documented register/immediate field to the consumer interface
  // Source: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#s_max_fp
  // Numeric encoding/timing: frozen RTL 0cb63778.
  s_max_fp__decode_operands: assert property (relation_s_max_fp__decode_operands);

  // Manual: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#s_mul_fp
  // Requirement: Emit the documented instruction class to the required execution unit
  // Binding: frozen RTL 0cb63778; instruction opcode -> fetched_instruction[5:0] == 0x1A
  // Scope: first fetch after reset/idle; first real output while STEP holds; no latency bound.
  // matrix command -> u_dut.decode_stage_op[154:151]==4'h0
  // vector element command -> u_dut.decode_stage_op[150:147]==4'h0
  // vector reduction command -> u_dut.decode_stage_op[146:144]==3'h0
  // scalar FP/storage command -> u_dut.decode_stage_op[143:140]==4'h4
  // control command -> u_dut.decode_stage_op[139:137]==3'h0
  // HBM command -> u_dut.decode_stage_op[136:134]==3'h0
  // integer/address command -> u_dut.assigned_int_op==4'h0
  property relation_s_mul_fp__decode_destination;
    logic [31:0] word;
    @(posedge clk)
      (rst
       ##1 (!rst && !u_dut.fetched_instruction_valid && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && !(u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9))))[*1:$]
       ##1 (!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid && u_dut.fetched_instruction_addr==0 && u_dut.fetched_instruction[5:0]==6'h1A, word=u_dut.fetched_instruction)
       ##1 ((!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid) && !(u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9))))[*0:$]
       ##1 ((!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid) && (u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9)))))
      |-> (u_dut.decode_stage_op[154:151]==4'h0 && u_dut.decode_stage_op[150:147]==4'h0 && u_dut.decode_stage_op[146:144]==3'h0 && u_dut.decode_stage_op[143:140]==4'h4 && u_dut.decode_stage_op[139:137]==3'h0 && u_dut.decode_stage_op[136:134]==3'h0 && u_dut.assigned_int_op==4'h0);
  endproperty

  // S_MUL_FP__decode_destination: Emit the documented instruction class to the required execution unit
  // Source: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#s_mul_fp
  // Numeric encoding/timing: frozen RTL 0cb63778.
  s_mul_fp__decode_destination: assert property (relation_s_mul_fp__decode_destination);

  // Manual: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#s_mul_fp
  // Requirement: Deliver each documented register/immediate field to the consumer interface
  // Binding: frozen RTL 0cb63778; instruction opcode -> fetched_instruction[5:0] == 0x1A
  // Scope: first fetch after reset/idle; first real output while STEP holds; no latency bound.
  // FP source 1 -> u_dut.decode_stage_op[130:128]==word[12:10]
  // FP destination -> u_dut.decode_stage_op[124:122]==word[8:6]
  // FP source 2 -> u_dut.decode_stage_op[127:125]==word[16:14]
  property relation_s_mul_fp__decode_operands;
    logic [31:0] word;
    @(posedge clk)
      (rst
       ##1 (!rst && !u_dut.fetched_instruction_valid && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && !(u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9))))[*1:$]
       ##1 (!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid && u_dut.fetched_instruction_addr==0 && u_dut.fetched_instruction[5:0]==6'h1A, word=u_dut.fetched_instruction)
       ##1 ((!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid) && !(u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9))))[*0:$]
       ##1 ((!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid) && (u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9)))))
      |-> (u_dut.decode_stage_op[130:128]==word[12:10] && u_dut.decode_stage_op[124:122]==word[8:6] && u_dut.decode_stage_op[127:125]==word[16:14]);
  endproperty

  // S_MUL_FP__decode_operands: Deliver each documented register/immediate field to the consumer interface
  // Source: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#s_mul_fp
  // Numeric encoding/timing: frozen RTL 0cb63778.
  s_mul_fp__decode_operands: assert property (relation_s_mul_fp__decode_operands);

  // Manual: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#s_exp_fp
  // Requirement: Emit the documented instruction class to the required execution unit
  // Binding: frozen RTL 0cb63778; instruction opcode -> fetched_instruction[5:0] == 0x1B
  // Scope: first fetch after reset/idle; first real output while STEP holds; no latency bound.
  // matrix command -> u_dut.decode_stage_op[154:151]==4'h0
  // vector element command -> u_dut.decode_stage_op[150:147]==4'h0
  // vector reduction command -> u_dut.decode_stage_op[146:144]==3'h0
  // scalar FP/storage command -> u_dut.decode_stage_op[143:140]==4'h5
  // control command -> u_dut.decode_stage_op[139:137]==3'h0
  // HBM command -> u_dut.decode_stage_op[136:134]==3'h0
  // integer/address command -> u_dut.assigned_int_op==4'h0
  property relation_s_exp_fp__decode_destination;
    logic [31:0] word;
    @(posedge clk)
      (rst
       ##1 (!rst && !u_dut.fetched_instruction_valid && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && !(u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9))))[*1:$]
       ##1 (!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid && u_dut.fetched_instruction_addr==0 && u_dut.fetched_instruction[5:0]==6'h1B, word=u_dut.fetched_instruction)
       ##1 ((!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid) && !(u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9))))[*0:$]
       ##1 ((!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid) && (u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9)))))
      |-> (u_dut.decode_stage_op[154:151]==4'h0 && u_dut.decode_stage_op[150:147]==4'h0 && u_dut.decode_stage_op[146:144]==3'h0 && u_dut.decode_stage_op[143:140]==4'h5 && u_dut.decode_stage_op[139:137]==3'h0 && u_dut.decode_stage_op[136:134]==3'h0 && u_dut.assigned_int_op==4'h0);
  endproperty

  // S_EXP_FP__decode_destination: Emit the documented instruction class to the required execution unit
  // Source: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#s_exp_fp
  // Numeric encoding/timing: frozen RTL 0cb63778.
  s_exp_fp__decode_destination: assert property (relation_s_exp_fp__decode_destination);

  // Manual: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#s_exp_fp
  // Requirement: Deliver each documented register/immediate field to the consumer interface
  // Binding: frozen RTL 0cb63778; instruction opcode -> fetched_instruction[5:0] == 0x1B
  // Scope: first fetch after reset/idle; first real output while STEP holds; no latency bound.
  // FP source 1 -> u_dut.decode_stage_op[130:128]==word[12:10]
  // FP destination -> u_dut.decode_stage_op[124:122]==word[8:6]
  property relation_s_exp_fp__decode_operands;
    logic [31:0] word;
    @(posedge clk)
      (rst
       ##1 (!rst && !u_dut.fetched_instruction_valid && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && !(u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9))))[*1:$]
       ##1 (!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid && u_dut.fetched_instruction_addr==0 && u_dut.fetched_instruction[5:0]==6'h1B, word=u_dut.fetched_instruction)
       ##1 ((!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid) && !(u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9))))[*0:$]
       ##1 ((!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid) && (u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9)))))
      |-> (u_dut.decode_stage_op[130:128]==word[12:10] && u_dut.decode_stage_op[124:122]==word[8:6]);
  endproperty

  // S_EXP_FP__decode_operands: Deliver each documented register/immediate field to the consumer interface
  // Source: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#s_exp_fp
  // Numeric encoding/timing: frozen RTL 0cb63778.
  s_exp_fp__decode_operands: assert property (relation_s_exp_fp__decode_operands);

  // Manual: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#s_reci_fp
  // Requirement: Emit the documented instruction class to the required execution unit
  // Binding: frozen RTL 0cb63778; instruction opcode -> fetched_instruction[5:0] == 0x1C
  // Scope: first fetch after reset/idle; first real output while STEP holds; no latency bound.
  // matrix command -> u_dut.decode_stage_op[154:151]==4'h0
  // vector element command -> u_dut.decode_stage_op[150:147]==4'h0
  // vector reduction command -> u_dut.decode_stage_op[146:144]==3'h0
  // scalar FP/storage command -> u_dut.decode_stage_op[143:140]==4'h6
  // control command -> u_dut.decode_stage_op[139:137]==3'h0
  // HBM command -> u_dut.decode_stage_op[136:134]==3'h0
  // integer/address command -> u_dut.assigned_int_op==4'h0
  property relation_s_reci_fp__decode_destination;
    logic [31:0] word;
    @(posedge clk)
      (rst
       ##1 (!rst && !u_dut.fetched_instruction_valid && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && !(u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9))))[*1:$]
       ##1 (!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid && u_dut.fetched_instruction_addr==0 && u_dut.fetched_instruction[5:0]==6'h1C, word=u_dut.fetched_instruction)
       ##1 ((!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid) && !(u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9))))[*0:$]
       ##1 ((!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid) && (u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9)))))
      |-> (u_dut.decode_stage_op[154:151]==4'h0 && u_dut.decode_stage_op[150:147]==4'h0 && u_dut.decode_stage_op[146:144]==3'h0 && u_dut.decode_stage_op[143:140]==4'h6 && u_dut.decode_stage_op[139:137]==3'h0 && u_dut.decode_stage_op[136:134]==3'h0 && u_dut.assigned_int_op==4'h0);
  endproperty

  // S_RECI_FP__decode_destination: Emit the documented instruction class to the required execution unit
  // Source: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#s_reci_fp
  // Numeric encoding/timing: frozen RTL 0cb63778.
  s_reci_fp__decode_destination: assert property (relation_s_reci_fp__decode_destination);

  // Manual: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#s_reci_fp
  // Requirement: Deliver each documented register/immediate field to the consumer interface
  // Binding: frozen RTL 0cb63778; instruction opcode -> fetched_instruction[5:0] == 0x1C
  // Scope: first fetch after reset/idle; first real output while STEP holds; no latency bound.
  // FP source 1 -> u_dut.decode_stage_op[130:128]==word[12:10]
  // FP destination -> u_dut.decode_stage_op[124:122]==word[8:6]
  property relation_s_reci_fp__decode_operands;
    logic [31:0] word;
    @(posedge clk)
      (rst
       ##1 (!rst && !u_dut.fetched_instruction_valid && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && !(u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9))))[*1:$]
       ##1 (!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid && u_dut.fetched_instruction_addr==0 && u_dut.fetched_instruction[5:0]==6'h1C, word=u_dut.fetched_instruction)
       ##1 ((!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid) && !(u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9))))[*0:$]
       ##1 ((!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid) && (u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9)))))
      |-> (u_dut.decode_stage_op[130:128]==word[12:10] && u_dut.decode_stage_op[124:122]==word[8:6]);
  endproperty

  // S_RECI_FP__decode_operands: Deliver each documented register/immediate field to the consumer interface
  // Source: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#s_reci_fp
  // Numeric encoding/timing: frozen RTL 0cb63778.
  s_reci_fp__decode_operands: assert property (relation_s_reci_fp__decode_operands);

  // Manual: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#s_sqrt_fp
  // Requirement: Emit the documented instruction class to the required execution unit
  // Binding: frozen RTL 0cb63778; instruction opcode -> fetched_instruction[5:0] == 0x1D
  // Scope: first fetch after reset/idle; first real output while STEP holds; no latency bound.
  // matrix command -> u_dut.decode_stage_op[154:151]==4'h0
  // vector element command -> u_dut.decode_stage_op[150:147]==4'h0
  // vector reduction command -> u_dut.decode_stage_op[146:144]==3'h0
  // scalar FP/storage command -> u_dut.decode_stage_op[143:140]==4'h7
  // control command -> u_dut.decode_stage_op[139:137]==3'h0
  // HBM command -> u_dut.decode_stage_op[136:134]==3'h0
  // integer/address command -> u_dut.assigned_int_op==4'h0
  property relation_s_sqrt_fp__decode_destination;
    logic [31:0] word;
    @(posedge clk)
      (rst
       ##1 (!rst && !u_dut.fetched_instruction_valid && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && !(u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9))))[*1:$]
       ##1 (!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid && u_dut.fetched_instruction_addr==0 && u_dut.fetched_instruction[5:0]==6'h1D, word=u_dut.fetched_instruction)
       ##1 ((!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid) && !(u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9))))[*0:$]
       ##1 ((!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid) && (u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9)))))
      |-> (u_dut.decode_stage_op[154:151]==4'h0 && u_dut.decode_stage_op[150:147]==4'h0 && u_dut.decode_stage_op[146:144]==3'h0 && u_dut.decode_stage_op[143:140]==4'h7 && u_dut.decode_stage_op[139:137]==3'h0 && u_dut.decode_stage_op[136:134]==3'h0 && u_dut.assigned_int_op==4'h0);
  endproperty

  // S_SQRT_FP__decode_destination: Emit the documented instruction class to the required execution unit
  // Source: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#s_sqrt_fp
  // Numeric encoding/timing: frozen RTL 0cb63778.
  s_sqrt_fp__decode_destination: assert property (relation_s_sqrt_fp__decode_destination);

  // Manual: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#s_sqrt_fp
  // Requirement: Deliver each documented register/immediate field to the consumer interface
  // Binding: frozen RTL 0cb63778; instruction opcode -> fetched_instruction[5:0] == 0x1D
  // Scope: first fetch after reset/idle; first real output while STEP holds; no latency bound.
  // FP source 1 -> u_dut.decode_stage_op[130:128]==word[12:10]
  // FP destination -> u_dut.decode_stage_op[124:122]==word[8:6]
  property relation_s_sqrt_fp__decode_operands;
    logic [31:0] word;
    @(posedge clk)
      (rst
       ##1 (!rst && !u_dut.fetched_instruction_valid && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && !(u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9))))[*1:$]
       ##1 (!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid && u_dut.fetched_instruction_addr==0 && u_dut.fetched_instruction[5:0]==6'h1D, word=u_dut.fetched_instruction)
       ##1 ((!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid) && !(u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9))))[*0:$]
       ##1 ((!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid) && (u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9)))))
      |-> (u_dut.decode_stage_op[130:128]==word[12:10] && u_dut.decode_stage_op[124:122]==word[8:6]);
  endproperty

  // S_SQRT_FP__decode_operands: Deliver each documented register/immediate field to the consumer interface
  // Source: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#s_sqrt_fp
  // Numeric encoding/timing: frozen RTL 0cb63778.
  s_sqrt_fp__decode_operands: assert property (relation_s_sqrt_fp__decode_operands);

  // Manual: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#s_ld_fp
  // Requirement: Emit the documented instruction class to the required execution unit
  // Binding: frozen RTL 0cb63778; instruction opcode -> fetched_instruction[5:0] == 0x1E
  // Scope: first fetch after reset/idle; first real output while STEP holds; no latency bound.
  // matrix command -> u_dut.decode_stage_op[154:151]==4'h0
  // vector element command -> u_dut.decode_stage_op[150:147]==4'h0
  // vector reduction command -> u_dut.decode_stage_op[146:144]==3'h0
  // scalar FP/storage command -> u_dut.decode_stage_op[143:140]==4'h8
  // control command -> u_dut.decode_stage_op[139:137]==3'h0
  // HBM command -> u_dut.decode_stage_op[136:134]==3'h0
  // integer/address command -> u_dut.assigned_int_op==4'ha
  property relation_s_ld_fp__decode_destination;
    logic [31:0] word;
    @(posedge clk)
      (rst
       ##1 (!rst && !u_dut.fetched_instruction_valid && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && !(u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9))))[*1:$]
       ##1 (!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid && u_dut.fetched_instruction_addr==0 && u_dut.fetched_instruction[5:0]==6'h1E, word=u_dut.fetched_instruction)
       ##1 ((!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid) && !(u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9))))[*0:$]
       ##1 ((!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid) && (u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9)))))
      |-> (u_dut.decode_stage_op[154:151]==4'h0 && u_dut.decode_stage_op[150:147]==4'h0 && u_dut.decode_stage_op[146:144]==3'h0 && u_dut.decode_stage_op[143:140]==4'h8 && u_dut.decode_stage_op[139:137]==3'h0 && u_dut.decode_stage_op[136:134]==3'h0 && u_dut.assigned_int_op==4'ha);
  endproperty

  // S_LD_FP__decode_destination: Emit the documented instruction class to the required execution unit
  // Source: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#s_ld_fp
  // Numeric encoding/timing: frozen RTL 0cb63778.
  s_ld_fp__decode_destination: assert property (relation_s_ld_fp__decode_destination);

  // Manual: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#s_ld_fp
  // Requirement: Deliver each documented register/immediate field to the consumer interface
  // Binding: frozen RTL 0cb63778; instruction opcode -> fetched_instruction[5:0] == 0x1E
  // Scope: first fetch after reset/idle; first real output while STEP holds; no latency bound.
  // GP source 1 -> u_dut.s_rs1==word[13:10]
  // immediate -> u_dut.s_imm=={4'b0,word[31:14]}
  // FP destination -> u_dut.decode_stage_op[124:122]==word[8:6]
  property relation_s_ld_fp__decode_operands;
    logic [31:0] word;
    @(posedge clk)
      (rst
       ##1 (!rst && !u_dut.fetched_instruction_valid && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && !(u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9))))[*1:$]
       ##1 (!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid && u_dut.fetched_instruction_addr==0 && u_dut.fetched_instruction[5:0]==6'h1E, word=u_dut.fetched_instruction)
       ##1 ((!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid) && !(u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9))))[*0:$]
       ##1 ((!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid) && (u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9)))))
      |-> (u_dut.s_rs1==word[13:10] && u_dut.s_imm=={4'b0,word[31:14]} && u_dut.decode_stage_op[124:122]==word[8:6]);
  endproperty

  // S_LD_FP__decode_operands: Deliver each documented register/immediate field to the consumer interface
  // Source: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#s_ld_fp
  // Numeric encoding/timing: frozen RTL 0cb63778.
  s_ld_fp__decode_operands: assert property (relation_s_ld_fp__decode_operands);

  // Manual: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#s_st_fp
  // Requirement: Emit the documented instruction class to the required execution unit
  // Binding: frozen RTL 0cb63778; instruction opcode -> fetched_instruction[5:0] == 0x1F
  // Scope: first fetch after reset/idle; first real output while STEP holds; no latency bound.
  // matrix command -> u_dut.decode_stage_op[154:151]==4'h0
  // vector element command -> u_dut.decode_stage_op[150:147]==4'h0
  // vector reduction command -> u_dut.decode_stage_op[146:144]==3'h0
  // scalar FP/storage command -> u_dut.decode_stage_op[143:140]==4'ha
  // control command -> u_dut.decode_stage_op[139:137]==3'h0
  // HBM command -> u_dut.decode_stage_op[136:134]==3'h0
  // integer/address command -> u_dut.assigned_int_op==4'ha
  property relation_s_st_fp__decode_destination;
    logic [31:0] word;
    @(posedge clk)
      (rst
       ##1 (!rst && !u_dut.fetched_instruction_valid && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && !(u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9))))[*1:$]
       ##1 (!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid && u_dut.fetched_instruction_addr==0 && u_dut.fetched_instruction[5:0]==6'h1F, word=u_dut.fetched_instruction)
       ##1 ((!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid) && !(u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9))))[*0:$]
       ##1 ((!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid) && (u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9)))))
      |-> (u_dut.decode_stage_op[154:151]==4'h0 && u_dut.decode_stage_op[150:147]==4'h0 && u_dut.decode_stage_op[146:144]==3'h0 && u_dut.decode_stage_op[143:140]==4'ha && u_dut.decode_stage_op[139:137]==3'h0 && u_dut.decode_stage_op[136:134]==3'h0 && u_dut.assigned_int_op==4'ha);
  endproperty

  // S_ST_FP__decode_destination: Emit the documented instruction class to the required execution unit
  // Source: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#s_st_fp
  // Numeric encoding/timing: frozen RTL 0cb63778.
  s_st_fp__decode_destination: assert property (relation_s_st_fp__decode_destination);

  // Manual: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#s_st_fp
  // Requirement: Deliver each documented register/immediate field to the consumer interface
  // Binding: frozen RTL 0cb63778; instruction opcode -> fetched_instruction[5:0] == 0x1F
  // Scope: first fetch after reset/idle; first real output while STEP holds; no latency bound.
  // GP source 1 -> u_dut.s_rs1==word[13:10]
  // immediate -> u_dut.s_imm=={4'b0,word[31:14]}
  // FP destination -> u_dut.decode_stage_op[124:122]==word[8:6]
  property relation_s_st_fp__decode_operands;
    logic [31:0] word;
    @(posedge clk)
      (rst
       ##1 (!rst && !u_dut.fetched_instruction_valid && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && !(u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9))))[*1:$]
       ##1 (!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid && u_dut.fetched_instruction_addr==0 && u_dut.fetched_instruction[5:0]==6'h1F, word=u_dut.fetched_instruction)
       ##1 ((!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid) && !(u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9))))[*0:$]
       ##1 ((!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid) && (u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9)))))
      |-> (u_dut.s_rs1==word[13:10] && u_dut.s_imm=={4'b0,word[31:14]} && u_dut.decode_stage_op[124:122]==word[8:6]);
  endproperty

  // S_ST_FP__decode_operands: Deliver each documented register/immediate field to the consumer interface
  // Source: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#s_st_fp
  // Numeric encoding/timing: frozen RTL 0cb63778.
  s_st_fp__decode_operands: assert property (relation_s_st_fp__decode_operands);

  // Manual: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#s_map_v_fp
  // Requirement: Emit the documented instruction class to the required execution unit
  // Binding: frozen RTL 0cb63778; instruction opcode -> fetched_instruction[5:0] == 0x20
  // Scope: first fetch after reset/idle; first real output while STEP holds; no latency bound.
  // matrix command -> u_dut.decode_stage_op[154:151]==4'h0
  // vector element command -> u_dut.decode_stage_op[150:147]==4'h0
  // vector reduction command -> u_dut.decode_stage_op[146:144]==3'h0
  // scalar FP/storage command -> u_dut.decode_stage_op[143:140]==4'hd
  // control command -> u_dut.decode_stage_op[139:137]==3'h0
  // HBM command -> u_dut.decode_stage_op[136:134]==3'h0
  // integer/address command -> u_dut.assigned_int_op==4'hb
  property relation_s_map_v_fp__decode_destination;
    logic [31:0] word;
    @(posedge clk)
      (rst
       ##1 (!rst && !u_dut.fetched_instruction_valid && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && !(u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9))))[*1:$]
       ##1 (!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid && u_dut.fetched_instruction_addr==0 && u_dut.fetched_instruction[5:0]==6'h20, word=u_dut.fetched_instruction)
       ##1 ((!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid) && !(u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9))))[*0:$]
       ##1 ((!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid) && (u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9)))))
      |-> (u_dut.decode_stage_op[154:151]==4'h0 && u_dut.decode_stage_op[150:147]==4'h0 && u_dut.decode_stage_op[146:144]==3'h0 && u_dut.decode_stage_op[143:140]==4'hd && u_dut.decode_stage_op[139:137]==3'h0 && u_dut.decode_stage_op[136:134]==3'h0 && u_dut.assigned_int_op==4'hb);
  endproperty

  // S_MAP_V_FP__decode_destination: Emit the documented instruction class to the required execution unit
  // Source: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#s_map_v_fp
  // Numeric encoding/timing: frozen RTL 0cb63778.
  s_map_v_fp__decode_destination: assert property (relation_s_map_v_fp__decode_destination);

  // Manual: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#s_map_v_fp
  // Requirement: Deliver each documented register/immediate field to the consumer interface
  // Binding: frozen RTL 0cb63778; instruction opcode -> fetched_instruction[5:0] == 0x20
  // Scope: first fetch after reset/idle; first real output while STEP holds; no latency bound.
  // GP source 1 -> u_dut.s_rs1==word[13:10]
  // immediate -> u_dut.s_imm=={4'b0,word[31:14]}
  // GP destination/address register -> u_dut.s_rd==word[9:6]
  property relation_s_map_v_fp__decode_operands;
    logic [31:0] word;
    @(posedge clk)
      (rst
       ##1 (!rst && !u_dut.fetched_instruction_valid && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && !(u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9))))[*1:$]
       ##1 (!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid && u_dut.fetched_instruction_addr==0 && u_dut.fetched_instruction[5:0]==6'h20, word=u_dut.fetched_instruction)
       ##1 ((!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid) && !(u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9))))[*0:$]
       ##1 ((!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid) && (u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9)))))
      |-> (u_dut.s_rs1==word[13:10] && u_dut.s_imm=={4'b0,word[31:14]} && u_dut.s_rd==word[9:6]);
  endproperty

  // S_MAP_V_FP__decode_operands: Deliver each documented register/immediate field to the consumer interface
  // Source: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#s_map_v_fp
  // Numeric encoding/timing: frozen RTL 0cb63778.
  s_map_v_fp__decode_operands: assert property (relation_s_map_v_fp__decode_operands);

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
