// 2026-11-09 approved v8: unbounded idle and first-output waits.
// Phase B source: authored before generation and outcomes.
// Scope: only own-DUT inter-module interfaces.
module plena_isa_chip_decode_c(input logic clk, input logic rst, output logic system_break, input logic instr_mem_tl_a_ready_i, output logic instr_mem_tl_a_valid_o, output logic [179:0] instr_mem_tl_a_o, output logic instr_mem_tl_b_ready_o, input logic instr_mem_tl_b_valid_i, input logic [142:0] instr_mem_tl_b_i, input logic instr_mem_tl_c_ready_i, output logic instr_mem_tl_c_valid_o, output logic [175:0] instr_mem_tl_c_o, output logic instr_mem_tl_d_ready_o, input logic instr_mem_tl_d_valid_i, input logic [49:0] instr_mem_tl_d_i, input logic instr_mem_tl_e_ready_i, output logic instr_mem_tl_e_valid_o, output logic instr_mem_tl_e_o, input logic m_out_element_a_ready_i, output logic m_out_element_a_valid_o, output logic [215:0] m_out_element_a_o, output logic m_out_element_b_ready_o, input logic m_out_element_b_valid_i, input logic [142:0] m_out_element_b_i, input logic m_out_element_c_ready_i, output logic m_out_element_c_valid_o, output logic [207:0] m_out_element_c_o, output logic m_out_element_d_ready_o, input logic m_out_element_d_valid_i, input logic [81:0] m_out_element_d_i, input logic m_out_element_e_ready_i, output logic m_out_element_e_valid_o, output logic m_out_element_e_o, input logic m_out_scale_a_ready_i, output logic m_out_scale_a_valid_o, output logic [152:0] m_out_scale_a_o, output logic m_out_scale_b_ready_o, input logic m_out_scale_b_valid_i, input logic [142:0] m_out_scale_b_i, input logic m_out_scale_c_ready_i, output logic m_out_scale_c_valid_o, output logic [151:0] m_out_scale_c_o, output logic m_out_scale_d_ready_o, input logic m_out_scale_d_valid_i, input logic [25:0] m_out_scale_d_i, input logic m_out_scale_e_ready_i, output logic m_out_scale_e_valid_o, output logic m_out_scale_e_o, input logic v_out_element_a_ready_i, output logic v_out_element_a_valid_o, output logic [215:0] v_out_element_a_o, output logic v_out_element_b_ready_o, input logic v_out_element_b_valid_i, input logic [142:0] v_out_element_b_i, input logic v_out_element_c_ready_i, output logic v_out_element_c_valid_o, output logic [207:0] v_out_element_c_o, output logic v_out_element_d_ready_o, input logic v_out_element_d_valid_i, input logic [81:0] v_out_element_d_i, input logic v_out_element_e_ready_i, output logic v_out_element_e_valid_o, output logic v_out_element_e_o, input logic v_out_scale_a_ready_i, output logic v_out_scale_a_valid_o, output logic [152:0] v_out_scale_a_o, output logic v_out_scale_b_ready_o, input logic v_out_scale_b_valid_i, input logic [142:0] v_out_scale_b_i, input logic v_out_scale_c_ready_i, output logic v_out_scale_c_valid_o, output logic [151:0] v_out_scale_c_o, output logic v_out_scale_d_ready_o, input logic v_out_scale_d_valid_i, input logic [25:0] v_out_scale_d_i, input logic v_out_scale_e_ready_i, output logic v_out_scale_e_valid_o, output logic v_out_scale_e_o, output logic [95:0] debug_vsram_data, input logic debug_vsram_en, input logic [31:0] debug_row);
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
  // Manual: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#c_set_addr_reg
  // Requirement: Emit the documented instruction class to the required execution unit
  // Binding: frozen RTL 0cb63778; instruction opcode -> fetched_instruction[5:0] == 0x2B
  // Scope: first fetch after reset/idle; first real output while STEP holds; no latency bound.
  // matrix command -> u_dut.decode_stage_op[154:151]==4'h0
  // vector element command -> u_dut.decode_stage_op[150:147]==4'h0
  // vector reduction command -> u_dut.decode_stage_op[146:144]==3'h0
  // scalar FP/storage command -> u_dut.decode_stage_op[143:140]==4'h0
  // control command -> u_dut.decode_stage_op[139:137]==3'h1
  // HBM command -> u_dut.decode_stage_op[136:134]==3'h0
  // integer/address command -> u_dut.assigned_int_op==4'h8
  property relation_c_set_addr_reg__decode_destination;
    logic [31:0] word;
    @(posedge clk)
      (rst
       ##1 (!rst && !u_dut.fetched_instruction_valid && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && !(u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9))))[*1:$]
       ##1 (!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid && u_dut.fetched_instruction_addr==0 && u_dut.fetched_instruction[5:0]==6'h2B, word=u_dut.fetched_instruction)
       ##1 ((!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid) && !(u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9))))[*0:$]
       ##1 ((!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid) && (u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9)))))
      |-> (u_dut.decode_stage_op[154:151]==4'h0 && u_dut.decode_stage_op[150:147]==4'h0 && u_dut.decode_stage_op[146:144]==3'h0 && u_dut.decode_stage_op[143:140]==4'h0 && u_dut.decode_stage_op[139:137]==3'h1 && u_dut.decode_stage_op[136:134]==3'h0 && u_dut.assigned_int_op==4'h8);
  endproperty

  // C_SET_ADDR_REG__decode_destination: Emit the documented instruction class to the required execution unit
  // Source: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#c_set_addr_reg
  // Numeric encoding/timing: frozen RTL 0cb63778.
  c_set_addr_reg__decode_destination: assert property (relation_c_set_addr_reg__decode_destination);

  // Manual: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#c_set_addr_reg
  // Requirement: Deliver each documented register/immediate field to the consumer interface
  // Binding: frozen RTL 0cb63778; instruction opcode -> fetched_instruction[5:0] == 0x2B
  // Scope: first fetch after reset/idle; first real output while STEP holds; no latency bound.
  // GP destination/address register -> u_dut.s_rd==word[9:6]
  // GP source 1 -> u_dut.s_rs1==word[13:10]
  // GP source 2 -> u_dut.s_rs2==word[17:14]
  property relation_c_set_addr_reg__decode_operands;
    logic [31:0] word;
    @(posedge clk)
      (rst
       ##1 (!rst && !u_dut.fetched_instruction_valid && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && !(u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9))))[*1:$]
       ##1 (!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid && u_dut.fetched_instruction_addr==0 && u_dut.fetched_instruction[5:0]==6'h2B, word=u_dut.fetched_instruction)
       ##1 ((!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid) && !(u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9))))[*0:$]
       ##1 ((!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid) && (u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9)))))
      |-> (u_dut.s_rd==word[9:6] && u_dut.s_rs1==word[13:10] && u_dut.s_rs2==word[17:14]);
  endproperty

  // C_SET_ADDR_REG__decode_operands: Deliver each documented register/immediate field to the consumer interface
  // Source: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#c_set_addr_reg
  // Numeric encoding/timing: frozen RTL 0cb63778.
  c_set_addr_reg__decode_operands: assert property (relation_c_set_addr_reg__decode_operands);

  // Manual: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#c_set_scale_reg
  // Requirement: Emit the documented instruction class to the required execution unit
  // Binding: frozen RTL 0cb63778; instruction opcode -> fetched_instruction[5:0] == 0x2C
  // Scope: first fetch after reset/idle; first real output while STEP holds; no latency bound.
  // matrix command -> u_dut.decode_stage_op[154:151]==4'h0
  // vector element command -> u_dut.decode_stage_op[150:147]==4'h0
  // vector reduction command -> u_dut.decode_stage_op[146:144]==3'h0
  // scalar FP/storage command -> u_dut.decode_stage_op[143:140]==4'h0
  // control command -> u_dut.decode_stage_op[139:137]==3'h3
  // HBM command -> u_dut.decode_stage_op[136:134]==3'h0
  // integer/address command -> u_dut.assigned_int_op==4'h9
  property relation_c_set_scale_reg__decode_destination;
    logic [31:0] word;
    @(posedge clk)
      (rst
       ##1 (!rst && !u_dut.fetched_instruction_valid && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && !(u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9))))[*1:$]
       ##1 (!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid && u_dut.fetched_instruction_addr==0 && u_dut.fetched_instruction[5:0]==6'h2C, word=u_dut.fetched_instruction)
       ##1 ((!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid) && !(u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9))))[*0:$]
       ##1 ((!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid) && (u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9)))))
      |-> (u_dut.decode_stage_op[154:151]==4'h0 && u_dut.decode_stage_op[150:147]==4'h0 && u_dut.decode_stage_op[146:144]==3'h0 && u_dut.decode_stage_op[143:140]==4'h0 && u_dut.decode_stage_op[139:137]==3'h3 && u_dut.decode_stage_op[136:134]==3'h0 && u_dut.assigned_int_op==4'h9);
  endproperty

  // C_SET_SCALE_REG__decode_destination: Emit the documented instruction class to the required execution unit
  // Source: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#c_set_scale_reg
  // Numeric encoding/timing: frozen RTL 0cb63778.
  c_set_scale_reg__decode_destination: assert property (relation_c_set_scale_reg__decode_destination);

  // Manual: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#c_set_scale_reg
  // Requirement: Deliver each documented register/immediate field to the consumer interface
  // Binding: frozen RTL 0cb63778; instruction opcode -> fetched_instruction[5:0] == 0x2C
  // Scope: first fetch after reset/idle; first real output while STEP holds; no latency bound.
  // GP destination/address register -> u_dut.s_rd==word[9:6]
  property relation_c_set_scale_reg__decode_operands;
    logic [31:0] word;
    @(posedge clk)
      (rst
       ##1 (!rst && !u_dut.fetched_instruction_valid && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && !(u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9))))[*1:$]
       ##1 (!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid && u_dut.fetched_instruction_addr==0 && u_dut.fetched_instruction[5:0]==6'h2C, word=u_dut.fetched_instruction)
       ##1 ((!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid) && !(u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9))))[*0:$]
       ##1 ((!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid) && (u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9)))))
      |-> (u_dut.s_rd==word[9:6]);
  endproperty

  // C_SET_SCALE_REG__decode_operands: Deliver each documented register/immediate field to the consumer interface
  // Source: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#c_set_scale_reg
  // Numeric encoding/timing: frozen RTL 0cb63778.
  c_set_scale_reg__decode_operands: assert property (relation_c_set_scale_reg__decode_operands);

  // Manual: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#c_set_stride_reg
  // Requirement: Emit the documented instruction class to the required execution unit
  // Binding: frozen RTL 0cb63778; instruction opcode -> fetched_instruction[5:0] == 0x2D
  // Scope: first fetch after reset/idle; first real output while STEP holds; no latency bound.
  // matrix command -> u_dut.decode_stage_op[154:151]==4'h0
  // vector element command -> u_dut.decode_stage_op[150:147]==4'h0
  // vector reduction command -> u_dut.decode_stage_op[146:144]==3'h0
  // scalar FP/storage command -> u_dut.decode_stage_op[143:140]==4'h0
  // control command -> u_dut.decode_stage_op[139:137]==3'h2
  // HBM command -> u_dut.decode_stage_op[136:134]==3'h0
  // integer/address command -> u_dut.assigned_int_op==4'h9
  property relation_c_set_stride_reg__decode_destination;
    logic [31:0] word;
    @(posedge clk)
      (rst
       ##1 (!rst && !u_dut.fetched_instruction_valid && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && !(u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9))))[*1:$]
       ##1 (!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid && u_dut.fetched_instruction_addr==0 && u_dut.fetched_instruction[5:0]==6'h2D, word=u_dut.fetched_instruction)
       ##1 ((!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid) && !(u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9))))[*0:$]
       ##1 ((!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid) && (u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9)))))
      |-> (u_dut.decode_stage_op[154:151]==4'h0 && u_dut.decode_stage_op[150:147]==4'h0 && u_dut.decode_stage_op[146:144]==3'h0 && u_dut.decode_stage_op[143:140]==4'h0 && u_dut.decode_stage_op[139:137]==3'h2 && u_dut.decode_stage_op[136:134]==3'h0 && u_dut.assigned_int_op==4'h9);
  endproperty

  // C_SET_STRIDE_REG__decode_destination: Emit the documented instruction class to the required execution unit
  // Source: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#c_set_stride_reg
  // Numeric encoding/timing: frozen RTL 0cb63778.
  c_set_stride_reg__decode_destination: assert property (relation_c_set_stride_reg__decode_destination);

  // Manual: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#c_set_stride_reg
  // Requirement: Deliver each documented register/immediate field to the consumer interface
  // Binding: frozen RTL 0cb63778; instruction opcode -> fetched_instruction[5:0] == 0x2D
  // Scope: first fetch after reset/idle; first real output while STEP holds; no latency bound.
  // GP destination/address register -> u_dut.s_rd==word[9:6]
  property relation_c_set_stride_reg__decode_operands;
    logic [31:0] word;
    @(posedge clk)
      (rst
       ##1 (!rst && !u_dut.fetched_instruction_valid && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && !(u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9))))[*1:$]
       ##1 (!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid && u_dut.fetched_instruction_addr==0 && u_dut.fetched_instruction[5:0]==6'h2D, word=u_dut.fetched_instruction)
       ##1 ((!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid) && !(u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9))))[*0:$]
       ##1 ((!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid) && (u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9)))))
      |-> (u_dut.s_rd==word[9:6]);
  endproperty

  // C_SET_STRIDE_REG__decode_operands: Deliver each documented register/immediate field to the consumer interface
  // Source: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#c_set_stride_reg
  // Numeric encoding/timing: frozen RTL 0cb63778.
  c_set_stride_reg__decode_operands: assert property (relation_c_set_stride_reg__decode_operands);

  // Removed c_set_v_mask_reg__decode_destination: C_SET_V_MASK_REG is not implemented by the frozen RTL.

  // C_SET_V_MASK_REG__decode_destination: Emit the documented instruction class to the required execution unit
  // Source: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#c_set_v_mask_reg
  // Numeric encoding/timing: frozen RTL 0cb63778.

  // Removed c_set_v_mask_reg__decode_operands: C_SET_V_MASK_REG is not implemented by the frozen RTL.

  // C_SET_V_MASK_REG__decode_operands: Deliver each documented register/immediate field to the consumer interface
  // Source: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#c_set_v_mask_reg
  // Numeric encoding/timing: frozen RTL 0cb63778.

  // Manual: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#c_loop_start
  // Requirement: Emit the documented instruction class to the required execution unit
  // Binding: frozen RTL 0cb63778; instruction opcode -> fetched_instruction[5:0] == 0x2F
  // Scope: first fetch after reset/idle; first real output while STEP holds; no latency bound.
  // matrix command -> u_dut.decode_stage_op[154:151]==4'h0
  // vector element command -> u_dut.decode_stage_op[150:147]==4'h0
  // vector reduction command -> u_dut.decode_stage_op[146:144]==3'h0
  // scalar FP/storage command -> u_dut.decode_stage_op[143:140]==4'h0
  // control command -> u_dut.decode_stage_op[139:137]==3'h5
  // HBM command -> u_dut.decode_stage_op[136:134]==3'h0
  // integer/address command -> u_dut.assigned_int_op==4'hc
  property relation_c_loop_start__decode_destination;
    logic [31:0] word;
    @(posedge clk)
      (rst
       ##1 (!rst && !u_dut.fetched_instruction_valid && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && !(u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9))))[*1:$]
       ##1 (!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid && u_dut.fetched_instruction_addr==0 && u_dut.fetched_instruction[5:0]==6'h2F, word=u_dut.fetched_instruction)
       ##1 ((!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid) && !(u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9))))[*0:$]
       ##1 ((!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid) && (u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9)))))
      |-> (u_dut.decode_stage_op[154:151]==4'h0 && u_dut.decode_stage_op[150:147]==4'h0 && u_dut.decode_stage_op[146:144]==3'h0 && u_dut.decode_stage_op[143:140]==4'h0 && u_dut.decode_stage_op[139:137]==3'h5 && u_dut.decode_stage_op[136:134]==3'h0 && u_dut.assigned_int_op==4'hc);
  endproperty

  // C_LOOP_START__decode_destination: Emit the documented instruction class to the required execution unit
  // Source: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#c_loop_start
  // Numeric encoding/timing: frozen RTL 0cb63778.
  c_loop_start__decode_destination: assert property (relation_c_loop_start__decode_destination);

  // Manual: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#c_loop_start
  // Requirement: Deliver each documented register/immediate field to the consumer interface
  // Binding: frozen RTL 0cb63778; instruction opcode -> fetched_instruction[5:0] == 0x2F
  // Scope: first fetch after reset/idle; first real output while STEP holds; no latency bound.
  // GP destination/address register -> u_dut.s_rd==word[9:6]
  // immediate -> u_dut.s_imm==word[31:10]
  property relation_c_loop_start__decode_operands;
    logic [31:0] word;
    @(posedge clk)
      (rst
       ##1 (!rst && !u_dut.fetched_instruction_valid && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && !(u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9))))[*1:$]
       ##1 (!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid && u_dut.fetched_instruction_addr==0 && u_dut.fetched_instruction[5:0]==6'h2F, word=u_dut.fetched_instruction)
       ##1 ((!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid) && !(u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9))))[*0:$]
       ##1 ((!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid) && (u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9)))))
      |-> (u_dut.s_rd==word[9:6] && u_dut.s_imm==word[31:10]);
  endproperty

  // C_LOOP_START__decode_operands: Deliver each documented register/immediate field to the consumer interface
  // Source: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#c_loop_start
  // Numeric encoding/timing: frozen RTL 0cb63778.
  c_loop_start__decode_operands: assert property (relation_c_loop_start__decode_operands);

  // Manual: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#c_loop_end
  // Requirement: Emit the documented instruction class to the required execution unit
  // Binding: frozen RTL 0cb63778; instruction opcode -> fetched_instruction[5:0] == 0x30
  // Scope: first fetch after reset/idle; first real output while STEP holds; no latency bound.
  // matrix command -> u_dut.decode_stage_op[154:151]==4'h0
  // vector element command -> u_dut.decode_stage_op[150:147]==4'h0
  // vector reduction command -> u_dut.decode_stage_op[146:144]==3'h0
  // scalar FP/storage command -> u_dut.decode_stage_op[143:140]==4'h0
  // control command -> u_dut.decode_stage_op[139:137]==3'h6
  // HBM command -> u_dut.decode_stage_op[136:134]==3'h0
  // integer/address command -> u_dut.assigned_int_op==4'hd
  property relation_c_loop_end__decode_destination;
    logic [31:0] word;
    @(posedge clk)
      (rst
       ##1 (!rst && !u_dut.fetched_instruction_valid && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && !(u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9))))[*1:$]
       ##1 (!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid && u_dut.fetched_instruction_addr==0 && u_dut.fetched_instruction[5:0]==6'h30, word=u_dut.fetched_instruction)
       ##1 ((!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid) && !(u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9))))[*0:$]
       ##1 ((!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid) && (u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9)))))
      |-> (u_dut.decode_stage_op[154:151]==4'h0 && u_dut.decode_stage_op[150:147]==4'h0 && u_dut.decode_stage_op[146:144]==3'h0 && u_dut.decode_stage_op[143:140]==4'h0 && u_dut.decode_stage_op[139:137]==3'h6 && u_dut.decode_stage_op[136:134]==3'h0 && u_dut.assigned_int_op==4'hd);
  endproperty

  // C_LOOP_END__decode_destination: Emit the documented instruction class to the required execution unit
  // Source: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#c_loop_end
  // Numeric encoding/timing: frozen RTL 0cb63778.
  c_loop_end__decode_destination: assert property (relation_c_loop_end__decode_destination);

  // Manual: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#c_loop_end
  // Requirement: Deliver each documented register/immediate field to the consumer interface
  // Binding: frozen RTL 0cb63778; instruction opcode -> fetched_instruction[5:0] == 0x30
  // Scope: first fetch after reset/idle; first real output while STEP holds; no latency bound.
  // GP destination/address register -> u_dut.s_rd==word[9:6]
  // GP source 1 -> u_dut.s_rs1==word[9:6]
  property relation_c_loop_end__decode_operands;
    logic [31:0] word;
    @(posedge clk)
      (rst
       ##1 (!rst && !u_dut.fetched_instruction_valid && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && !(u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9))))[*1:$]
       ##1 (!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid && u_dut.fetched_instruction_addr==0 && u_dut.fetched_instruction[5:0]==6'h30, word=u_dut.fetched_instruction)
       ##1 ((!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid) && !(u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9))))[*0:$]
       ##1 ((!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid) && (u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9)))))
      |-> (u_dut.s_rd==word[9:6] && u_dut.s_rs1==word[9:6]);
  endproperty

  // C_LOOP_END__decode_operands: Deliver each documented register/immediate field to the consumer interface
  // Source: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#c_loop_end
  // Numeric encoding/timing: frozen RTL 0cb63778.
  c_loop_end__decode_operands: assert property (relation_c_loop_end__decode_operands);

  // Manual: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#c_break
  // Requirement: Emit the documented instruction class to the required execution unit
  // Binding: frozen RTL 0cb63778; instruction opcode -> fetched_instruction[5:0] == 0x34
  // Scope: first fetch after reset/idle; first real output while STEP holds; no latency bound.
  // matrix command -> u_dut.decode_stage_op[154:151]==4'h0
  // vector element command -> u_dut.decode_stage_op[150:147]==4'h0
  // vector reduction command -> u_dut.decode_stage_op[146:144]==3'h0
  // scalar FP/storage command -> u_dut.decode_stage_op[143:140]==4'h0
  // control command -> u_dut.decode_stage_op[139:137]==3'h4
  // HBM command -> u_dut.decode_stage_op[136:134]==3'h0
  // integer/address command -> u_dut.assigned_int_op==4'h0
  property relation_c_break__decode_destination;
    logic [31:0] word;
    @(posedge clk)
      (rst
       ##1 (!rst && !u_dut.fetched_instruction_valid && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && !(u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9))))[*1:$]
       ##1 (!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid && u_dut.fetched_instruction_addr==0 && u_dut.fetched_instruction[5:0]==6'h34, word=u_dut.fetched_instruction)
       ##1 ((!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid) && !(u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9))))[*0:$]
       ##1 ((!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid) && (u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9)))))
      |-> (u_dut.decode_stage_op[154:151]==4'h0 && u_dut.decode_stage_op[150:147]==4'h0 && u_dut.decode_stage_op[146:144]==3'h0 && u_dut.decode_stage_op[143:140]==4'h0 && u_dut.decode_stage_op[139:137]==3'h4 && u_dut.decode_stage_op[136:134]==3'h0 && u_dut.assigned_int_op==4'h0);
  endproperty

  // C_BREAK__decode_destination: Emit the documented instruction class to the required execution unit
  // Source: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#c_break
  // Numeric encoding/timing: frozen RTL 0cb63778.
  c_break__decode_destination: assert property (relation_c_break__decode_destination);

  // Manual: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#c_break
  // Requirement: Operand-free BREAK does not issue GP or FP operand operations
  // Binding: frozen RTL 0cb63778; instruction opcode -> fetched_instruction[5:0] == 0x34
  // Scope: first fetch after reset/idle; first real output while STEP holds; no latency bound.
  // integer/address command -> u_dut.assigned_int_op==0
  // scalar FP/storage command -> u_dut.decode_stage_op[143:140]==0
  property relation_c_break__decode_operands;
    logic [31:0] word;
    @(posedge clk)
      (rst
       ##1 (!rst && !u_dut.fetched_instruction_valid && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && !(u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9))))[*1:$]
       ##1 (!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid && u_dut.fetched_instruction_addr==0 && u_dut.fetched_instruction[5:0]==6'h34, word=u_dut.fetched_instruction)
       ##1 ((!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid) && !(u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9))))[*0:$]
       ##1 ((!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid) && (u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9)))))
      |-> (u_dut.assigned_int_op==0 && u_dut.decode_stage_op[143:140]==0);
  endproperty

  // C_BREAK__decode_operands: Operand-free BREAK does not issue GP or FP operand operations
  // Source: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#c_break
  // Numeric encoding/timing: frozen RTL 0cb63778.
  c_break__decode_operands: assert property (relation_c_break__decode_operands);

  // C_LOOP_END__reserved_zero: LOOP_END second operand is a documented zero placeholder
  // Source: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#c_loop_end
  // Numeric encoding/timing: frozen RTL 0cb63778.
  c_loop_end__reserved_zero: assume property (@(posedge clk) disable iff (rst) u_dut.fetched_instruction_valid && u_dut.fetched_instruction[5:0]==6'h30 |-> u_dut.fetched_instruction[13:10]==0);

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

  // Manual: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#c_set_v_mask_reg
  // Requirement: Emit the documented instruction class to the required execution unit
  // Binding: frozen RTL 0cb63778; instruction opcode -> fetched_instruction[5:0] == 0x2E
  // Scope: first fetch after reset/idle; first real output while STEP holds; no latency bound.
  // matrix command -> u_dut.decode_stage_op[154:151]==4'h0
  // vector element command -> u_dut.decode_stage_op[150:147]==4'h0
  // vector reduction command -> u_dut.decode_stage_op[146:144]==3'h0
  // scalar FP/storage command -> u_dut.decode_stage_op[143:140]==4'h0
  // control command -> u_dut.decode_stage_op[139:137]!=0
  // HBM command -> u_dut.decode_stage_op[136:134]==3'h0
  // integer/address command -> u_dut.assigned_int_op==4'h9
  property relation_c_set_v_mask_reg__decode_destination;
    logic [31:0] word;
    @(posedge clk)
      (rst
       ##1 (!rst && !u_dut.fetched_instruction_valid && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && !(u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9))))[*1:$]
       ##1 (!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid && u_dut.fetched_instruction_addr==0 && u_dut.fetched_instruction[5:0]==6'h2E, word=u_dut.fetched_instruction)
       ##1 ((!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid) && !(u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9))))[*0:$]
       ##1 ((!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid) && (u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9)))))
      |-> (u_dut.decode_stage_op[154:151]==4'h0 && u_dut.decode_stage_op[150:147]==4'h0 && u_dut.decode_stage_op[146:144]==3'h0 && u_dut.decode_stage_op[143:140]==4'h0 && u_dut.decode_stage_op[139:137]!=0 && u_dut.decode_stage_op[136:134]==3'h0 && u_dut.assigned_int_op==4'h9);
  endproperty
  c_set_v_mask_reg__decode_destination: assert property (relation_c_set_v_mask_reg__decode_destination);

  // Manual: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#c_set_v_mask_reg
  // Requirement: Deliver each documented register/immediate field to the consumer interface
  // Binding: frozen RTL 0cb63778; instruction opcode -> fetched_instruction[5:0] == 0x2E
  // Scope: first fetch after reset/idle; first real output while STEP holds; no latency bound.
  // GP destination/address register -> u_dut.s_rd==word[9:6]
  property relation_c_set_v_mask_reg__decode_operands;
    logic [31:0] word;
    @(posedge clk)
      (rst
       ##1 (!rst && !u_dut.fetched_instruction_valid && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && !(u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9))))[*1:$]
       ##1 (!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid && u_dut.fetched_instruction_addr==0 && u_dut.fetched_instruction[5:0]==6'h2E, word=u_dut.fetched_instruction)
       ##1 ((!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid) && !(u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9))))[*0:$]
       ##1 ((!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid) && (u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9)))))
      |-> (u_dut.s_rd==word[9:6]);
  endproperty
  c_set_v_mask_reg__decode_operands: assert property (relation_c_set_v_mask_reg__decode_operands);

endmodule
