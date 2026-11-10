// 2026-11-09 approved v8: unbounded idle and first-output waits.
// Phase B source: authored before generation and outcomes.
// Scope: only own-DUT inter-module interfaces.
module plena_isa_chip_decode_m(input logic clk, input logic rst, output logic system_break, input logic instr_mem_tl_a_ready_i, output logic instr_mem_tl_a_valid_o, output logic [179:0] instr_mem_tl_a_o, output logic instr_mem_tl_b_ready_o, input logic instr_mem_tl_b_valid_i, input logic [142:0] instr_mem_tl_b_i, input logic instr_mem_tl_c_ready_i, output logic instr_mem_tl_c_valid_o, output logic [175:0] instr_mem_tl_c_o, output logic instr_mem_tl_d_ready_o, input logic instr_mem_tl_d_valid_i, input logic [49:0] instr_mem_tl_d_i, input logic instr_mem_tl_e_ready_i, output logic instr_mem_tl_e_valid_o, output logic instr_mem_tl_e_o, input logic m_out_element_a_ready_i, output logic m_out_element_a_valid_o, output logic [215:0] m_out_element_a_o, output logic m_out_element_b_ready_o, input logic m_out_element_b_valid_i, input logic [142:0] m_out_element_b_i, input logic m_out_element_c_ready_i, output logic m_out_element_c_valid_o, output logic [207:0] m_out_element_c_o, output logic m_out_element_d_ready_o, input logic m_out_element_d_valid_i, input logic [81:0] m_out_element_d_i, input logic m_out_element_e_ready_i, output logic m_out_element_e_valid_o, output logic m_out_element_e_o, input logic m_out_scale_a_ready_i, output logic m_out_scale_a_valid_o, output logic [152:0] m_out_scale_a_o, output logic m_out_scale_b_ready_o, input logic m_out_scale_b_valid_i, input logic [142:0] m_out_scale_b_i, input logic m_out_scale_c_ready_i, output logic m_out_scale_c_valid_o, output logic [151:0] m_out_scale_c_o, output logic m_out_scale_d_ready_o, input logic m_out_scale_d_valid_i, input logic [25:0] m_out_scale_d_i, input logic m_out_scale_e_ready_i, output logic m_out_scale_e_valid_o, output logic m_out_scale_e_o, input logic v_out_element_a_ready_i, output logic v_out_element_a_valid_o, output logic [215:0] v_out_element_a_o, output logic v_out_element_b_ready_o, input logic v_out_element_b_valid_i, input logic [142:0] v_out_element_b_i, input logic v_out_element_c_ready_i, output logic v_out_element_c_valid_o, output logic [207:0] v_out_element_c_o, output logic v_out_element_d_ready_o, input logic v_out_element_d_valid_i, input logic [81:0] v_out_element_d_i, input logic v_out_element_e_ready_i, output logic v_out_element_e_valid_o, output logic v_out_element_e_o, input logic v_out_scale_a_ready_i, output logic v_out_scale_a_valid_o, output logic [152:0] v_out_scale_a_o, output logic v_out_scale_b_ready_o, input logic v_out_scale_b_valid_i, input logic [142:0] v_out_scale_b_i, input logic v_out_scale_c_ready_i, output logic v_out_scale_c_valid_o, output logic [151:0] v_out_scale_c_o, output logic v_out_scale_d_ready_o, input logic v_out_scale_d_valid_i, input logic [25:0] v_out_scale_d_i, input logic v_out_scale_e_ready_i, output logic v_out_scale_e_valid_o, output logic v_out_scale_e_o, output logic [95:0] debug_vsram_data, input logic debug_vsram_en, input logic [31:0] debug_row);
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
  // Manual: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#m_mm
  // Requirement: Transpose/per-head mode follows the documented matrix instruction
  // Binding: frozen RTL 0cb63778; instruction opcode -> fetched_instruction[5:0] == 0x01
  // Scope: first fetch after reset/idle; first real output while STEP holds; no latency bound.
  // transpose mode -> u_dut.decode_stage_op[133]==1'b0
  // per-head mode -> u_dut.decode_stage_op[132]==1'b0
  property relation_m_mm__decode_modes;
    logic [31:0] word;
    @(posedge clk)
      (rst
       ##1 (!rst && !u_dut.fetched_instruction_valid && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && !(u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9))))[*1:$]
       ##1 (!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid && u_dut.fetched_instruction_addr==0 && u_dut.fetched_instruction[5:0]==6'h01, word=u_dut.fetched_instruction)
       ##1 ((!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid) && !(u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9))))[*0:$]
       ##1 ((!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid) && (u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9)))))
      |-> (u_dut.decode_stage_op[133]==1'b0 && u_dut.decode_stage_op[132]==1'b0);
  endproperty

  // M_MM__decode_modes: Transpose/per-head mode follows the documented matrix instruction
  // Source: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#m_mm
  // Numeric encoding/timing: frozen RTL 0cb63778.
  m_mm__decode_modes: assert property (relation_m_mm__decode_modes);

  // Manual: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#m_mm
  // Requirement: Emit the documented instruction class to the required execution unit
  // Binding: frozen RTL 0cb63778; instruction opcode -> fetched_instruction[5:0] == 0x01
  // Scope: first fetch after reset/idle; first real output while STEP holds; no latency bound.
  // matrix command -> u_dut.decode_stage_op[154:151]==4'h5
  // vector element command -> u_dut.decode_stage_op[150:147]==4'h0
  // vector reduction command -> u_dut.decode_stage_op[146:144]==3'h0
  // scalar FP/storage command -> u_dut.decode_stage_op[143:140]==4'h0
  // control command -> u_dut.decode_stage_op[139:137]==3'h0
  // HBM command -> u_dut.decode_stage_op[136:134]==3'h0
  // integer/address command -> u_dut.assigned_int_op==4'h8
  property relation_m_mm__decode_destination;
    logic [31:0] word;
    @(posedge clk)
      (rst
       ##1 (!rst && !u_dut.fetched_instruction_valid && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && !(u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9))))[*1:$]
       ##1 (!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid && u_dut.fetched_instruction_addr==0 && u_dut.fetched_instruction[5:0]==6'h01, word=u_dut.fetched_instruction)
       ##1 ((!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid) && !(u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9))))[*0:$]
       ##1 ((!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid) && (u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9)))))
      |-> (u_dut.decode_stage_op[154:151]==4'h5 && u_dut.decode_stage_op[150:147]==4'h0 && u_dut.decode_stage_op[146:144]==3'h0 && u_dut.decode_stage_op[143:140]==4'h0 && u_dut.decode_stage_op[139:137]==3'h0 && u_dut.decode_stage_op[136:134]==3'h0 && u_dut.assigned_int_op==4'h8);
  endproperty

  // M_MM__decode_destination: Emit the documented instruction class to the required execution unit
  // Source: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#m_mm
  // Numeric encoding/timing: frozen RTL 0cb63778.
  m_mm__decode_destination: assert property (relation_m_mm__decode_destination);

  // Manual: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#m_mm
  // Requirement: Deliver each documented register/immediate field to the consumer interface
  // Binding: frozen RTL 0cb63778; instruction opcode -> fetched_instruction[5:0] == 0x01
  // Scope: first fetch after reset/idle; first real output while STEP holds; no latency bound.
  // GP destination/address register -> u_dut.s_rd==word[9:6]
  // GP source 1 -> u_dut.s_rs1==word[13:10]
  // GP source 2 -> u_dut.s_rs2==word[17:14]
  property relation_m_mm__decode_operands;
    logic [31:0] word;
    @(posedge clk)
      (rst
       ##1 (!rst && !u_dut.fetched_instruction_valid && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && !(u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9))))[*1:$]
       ##1 (!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid && u_dut.fetched_instruction_addr==0 && u_dut.fetched_instruction[5:0]==6'h01, word=u_dut.fetched_instruction)
       ##1 ((!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid) && !(u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9))))[*0:$]
       ##1 ((!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid) && (u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9)))))
      |-> (u_dut.s_rd==word[9:6] && u_dut.s_rs1==word[13:10] && u_dut.s_rs2==word[17:14]);
  endproperty

  // M_MM__decode_operands: Deliver each documented register/immediate field to the consumer interface
  // Source: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#m_mm
  // Numeric encoding/timing: frozen RTL 0cb63778.
  m_mm__decode_operands: assert property (relation_m_mm__decode_operands);

  // Manual: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#m_tmm
  // Requirement: Transpose/per-head mode follows the documented matrix instruction
  // Binding: frozen RTL 0cb63778; instruction opcode -> fetched_instruction[5:0] == 0x02
  // Scope: first fetch after reset/idle; first real output while STEP holds; no latency bound.
  // transpose mode -> u_dut.decode_stage_op[133]==1'b1
  // per-head mode -> u_dut.decode_stage_op[132]==1'b0
  property relation_m_tmm__decode_modes;
    logic [31:0] word;
    @(posedge clk)
      (rst
       ##1 (!rst && !u_dut.fetched_instruction_valid && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && !(u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9))))[*1:$]
       ##1 (!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid && u_dut.fetched_instruction_addr==0 && u_dut.fetched_instruction[5:0]==6'h02, word=u_dut.fetched_instruction)
       ##1 ((!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid) && !(u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9))))[*0:$]
       ##1 ((!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid) && (u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9)))))
      |-> (u_dut.decode_stage_op[133]==1'b1 && u_dut.decode_stage_op[132]==1'b0);
  endproperty

  // M_TMM__decode_modes: Transpose/per-head mode follows the documented matrix instruction
  // Source: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#m_tmm
  // Numeric encoding/timing: frozen RTL 0cb63778.
  m_tmm__decode_modes: assert property (relation_m_tmm__decode_modes);

  // Manual: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#m_tmm
  // Requirement: Emit the documented instruction class to the required execution unit
  // Binding: frozen RTL 0cb63778; instruction opcode -> fetched_instruction[5:0] == 0x02
  // Scope: first fetch after reset/idle; first real output while STEP holds; no latency bound.
  // matrix command -> u_dut.decode_stage_op[154:151]==4'h5
  // vector element command -> u_dut.decode_stage_op[150:147]==4'h0
  // vector reduction command -> u_dut.decode_stage_op[146:144]==3'h0
  // scalar FP/storage command -> u_dut.decode_stage_op[143:140]==4'h0
  // control command -> u_dut.decode_stage_op[139:137]==3'h0
  // HBM command -> u_dut.decode_stage_op[136:134]==3'h0
  // integer/address command -> u_dut.assigned_int_op==4'h8
  property relation_m_tmm__decode_destination;
    logic [31:0] word;
    @(posedge clk)
      (rst
       ##1 (!rst && !u_dut.fetched_instruction_valid && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && !(u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9))))[*1:$]
       ##1 (!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid && u_dut.fetched_instruction_addr==0 && u_dut.fetched_instruction[5:0]==6'h02, word=u_dut.fetched_instruction)
       ##1 ((!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid) && !(u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9))))[*0:$]
       ##1 ((!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid) && (u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9)))))
      |-> (u_dut.decode_stage_op[154:151]==4'h5 && u_dut.decode_stage_op[150:147]==4'h0 && u_dut.decode_stage_op[146:144]==3'h0 && u_dut.decode_stage_op[143:140]==4'h0 && u_dut.decode_stage_op[139:137]==3'h0 && u_dut.decode_stage_op[136:134]==3'h0 && u_dut.assigned_int_op==4'h8);
  endproperty

  // M_TMM__decode_destination: Emit the documented instruction class to the required execution unit
  // Source: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#m_tmm
  // Numeric encoding/timing: frozen RTL 0cb63778.
  m_tmm__decode_destination: assert property (relation_m_tmm__decode_destination);

  // Manual: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#m_tmm
  // Requirement: Deliver each documented register/immediate field to the consumer interface
  // Binding: frozen RTL 0cb63778; instruction opcode -> fetched_instruction[5:0] == 0x02
  // Scope: first fetch after reset/idle; first real output while STEP holds; no latency bound.
  // GP destination/address register -> u_dut.s_rd==word[9:6]
  // GP source 1 -> u_dut.s_rs1==word[13:10]
  // GP source 2 -> u_dut.s_rs2==word[17:14]
  property relation_m_tmm__decode_operands;
    logic [31:0] word;
    @(posedge clk)
      (rst
       ##1 (!rst && !u_dut.fetched_instruction_valid && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && !(u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9))))[*1:$]
       ##1 (!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid && u_dut.fetched_instruction_addr==0 && u_dut.fetched_instruction[5:0]==6'h02, word=u_dut.fetched_instruction)
       ##1 ((!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid) && !(u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9))))[*0:$]
       ##1 ((!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid) && (u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9)))))
      |-> (u_dut.s_rd==word[9:6] && u_dut.s_rs1==word[13:10] && u_dut.s_rs2==word[17:14]);
  endproperty

  // M_TMM__decode_operands: Deliver each documented register/immediate field to the consumer interface
  // Source: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#m_tmm
  // Numeric encoding/timing: frozen RTL 0cb63778.
  m_tmm__decode_operands: assert property (relation_m_tmm__decode_operands);

  // Manual: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#m_bmm
  // Requirement: Transpose/per-head mode follows the documented matrix instruction
  // Binding: frozen RTL 0cb63778; instruction opcode -> fetched_instruction[5:0] == 0x03
  // Scope: first fetch after reset/idle; first real output while STEP holds; no latency bound.
  // transpose mode -> u_dut.decode_stage_op[133]==1'b0
  // per-head mode -> u_dut.decode_stage_op[132]==1'b1
  property relation_m_bmm__decode_modes;
    logic [31:0] word;
    @(posedge clk)
      (rst
       ##1 (!rst && !u_dut.fetched_instruction_valid && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && !(u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9))))[*1:$]
       ##1 (!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid && u_dut.fetched_instruction_addr==0 && u_dut.fetched_instruction[5:0]==6'h03, word=u_dut.fetched_instruction)
       ##1 ((!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid) && !(u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9))))[*0:$]
       ##1 ((!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid) && (u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9)))))
      |-> (u_dut.decode_stage_op[133]==1'b0 && u_dut.decode_stage_op[132]==1'b1);
  endproperty

  // M_BMM__decode_modes: Transpose/per-head mode follows the documented matrix instruction
  // Source: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#m_bmm
  // Numeric encoding/timing: frozen RTL 0cb63778.
  m_bmm__decode_modes: assert property (relation_m_bmm__decode_modes);

  // Manual: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#m_bmm
  // Requirement: Emit the documented instruction class to the required execution unit
  // Binding: frozen RTL 0cb63778; instruction opcode -> fetched_instruction[5:0] == 0x03
  // Scope: first fetch after reset/idle; first real output while STEP holds; no latency bound.
  // matrix command -> u_dut.decode_stage_op[154:151]==4'h5
  // vector element command -> u_dut.decode_stage_op[150:147]==4'h0
  // vector reduction command -> u_dut.decode_stage_op[146:144]==3'h0
  // scalar FP/storage command -> u_dut.decode_stage_op[143:140]==4'h0
  // control command -> u_dut.decode_stage_op[139:137]==3'h0
  // HBM command -> u_dut.decode_stage_op[136:134]==3'h0
  // integer/address command -> u_dut.assigned_int_op==4'h8
  property relation_m_bmm__decode_destination;
    logic [31:0] word;
    @(posedge clk)
      (rst
       ##1 (!rst && !u_dut.fetched_instruction_valid && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && !(u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9))))[*1:$]
       ##1 (!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid && u_dut.fetched_instruction_addr==0 && u_dut.fetched_instruction[5:0]==6'h03, word=u_dut.fetched_instruction)
       ##1 ((!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid) && !(u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9))))[*0:$]
       ##1 ((!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid) && (u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9)))))
      |-> (u_dut.decode_stage_op[154:151]==4'h5 && u_dut.decode_stage_op[150:147]==4'h0 && u_dut.decode_stage_op[146:144]==3'h0 && u_dut.decode_stage_op[143:140]==4'h0 && u_dut.decode_stage_op[139:137]==3'h0 && u_dut.decode_stage_op[136:134]==3'h0 && u_dut.assigned_int_op==4'h8);
  endproperty

  // M_BMM__decode_destination: Emit the documented instruction class to the required execution unit
  // Source: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#m_bmm
  // Numeric encoding/timing: frozen RTL 0cb63778.
  m_bmm__decode_destination: assert property (relation_m_bmm__decode_destination);

  // Manual: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#m_bmm
  // Requirement: Deliver each documented register/immediate field to the consumer interface
  // Binding: frozen RTL 0cb63778; instruction opcode -> fetched_instruction[5:0] == 0x03
  // Scope: first fetch after reset/idle; first real output while STEP holds; no latency bound.
  // GP destination/address register -> u_dut.s_rd==word[9:6]
  // GP source 1 -> u_dut.s_rs1==word[13:10]
  // GP source 2 -> u_dut.s_rs2==word[17:14]
  property relation_m_bmm__decode_operands;
    logic [31:0] word;
    @(posedge clk)
      (rst
       ##1 (!rst && !u_dut.fetched_instruction_valid && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && !(u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9))))[*1:$]
       ##1 (!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid && u_dut.fetched_instruction_addr==0 && u_dut.fetched_instruction[5:0]==6'h03, word=u_dut.fetched_instruction)
       ##1 ((!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid) && !(u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9))))[*0:$]
       ##1 ((!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid) && (u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9)))))
      |-> (u_dut.s_rd==word[9:6] && u_dut.s_rs1==word[13:10] && u_dut.s_rs2==word[17:14]);
  endproperty

  // M_BMM__decode_operands: Deliver each documented register/immediate field to the consumer interface
  // Source: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#m_bmm
  // Numeric encoding/timing: frozen RTL 0cb63778.
  m_bmm__decode_operands: assert property (relation_m_bmm__decode_operands);

  // Manual: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#m_btmm
  // Requirement: Transpose/per-head mode follows the documented matrix instruction
  // Binding: frozen RTL 0cb63778; instruction opcode -> fetched_instruction[5:0] == 0x04
  // Scope: first fetch after reset/idle; first real output while STEP holds; no latency bound.
  // transpose mode -> u_dut.decode_stage_op[133]==1'b1
  // per-head mode -> u_dut.decode_stage_op[132]==1'b1
  property relation_m_btmm__decode_modes;
    logic [31:0] word;
    @(posedge clk)
      (rst
       ##1 (!rst && !u_dut.fetched_instruction_valid && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && !(u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9))))[*1:$]
       ##1 (!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid && u_dut.fetched_instruction_addr==0 && u_dut.fetched_instruction[5:0]==6'h04, word=u_dut.fetched_instruction)
       ##1 ((!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid) && !(u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9))))[*0:$]
       ##1 ((!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid) && (u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9)))))
      |-> (u_dut.decode_stage_op[133]==1'b1 && u_dut.decode_stage_op[132]==1'b1);
  endproperty

  // M_BTMM__decode_modes: Transpose/per-head mode follows the documented matrix instruction
  // Source: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#m_btmm
  // Numeric encoding/timing: frozen RTL 0cb63778.
  m_btmm__decode_modes: assert property (relation_m_btmm__decode_modes);

  // Manual: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#m_btmm
  // Requirement: Emit the documented instruction class to the required execution unit
  // Binding: frozen RTL 0cb63778; instruction opcode -> fetched_instruction[5:0] == 0x04
  // Scope: first fetch after reset/idle; first real output while STEP holds; no latency bound.
  // matrix command -> u_dut.decode_stage_op[154:151]==4'h5
  // vector element command -> u_dut.decode_stage_op[150:147]==4'h0
  // vector reduction command -> u_dut.decode_stage_op[146:144]==3'h0
  // scalar FP/storage command -> u_dut.decode_stage_op[143:140]==4'h0
  // control command -> u_dut.decode_stage_op[139:137]==3'h0
  // HBM command -> u_dut.decode_stage_op[136:134]==3'h0
  // integer/address command -> u_dut.assigned_int_op==4'h8
  property relation_m_btmm__decode_destination;
    logic [31:0] word;
    @(posedge clk)
      (rst
       ##1 (!rst && !u_dut.fetched_instruction_valid && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && !(u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9))))[*1:$]
       ##1 (!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid && u_dut.fetched_instruction_addr==0 && u_dut.fetched_instruction[5:0]==6'h04, word=u_dut.fetched_instruction)
       ##1 ((!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid) && !(u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9))))[*0:$]
       ##1 ((!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid) && (u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9)))))
      |-> (u_dut.decode_stage_op[154:151]==4'h5 && u_dut.decode_stage_op[150:147]==4'h0 && u_dut.decode_stage_op[146:144]==3'h0 && u_dut.decode_stage_op[143:140]==4'h0 && u_dut.decode_stage_op[139:137]==3'h0 && u_dut.decode_stage_op[136:134]==3'h0 && u_dut.assigned_int_op==4'h8);
  endproperty

  // M_BTMM__decode_destination: Emit the documented instruction class to the required execution unit
  // Source: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#m_btmm
  // Numeric encoding/timing: frozen RTL 0cb63778.
  m_btmm__decode_destination: assert property (relation_m_btmm__decode_destination);

  // Manual: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#m_btmm
  // Requirement: Deliver each documented register/immediate field to the consumer interface
  // Binding: frozen RTL 0cb63778; instruction opcode -> fetched_instruction[5:0] == 0x04
  // Scope: first fetch after reset/idle; first real output while STEP holds; no latency bound.
  // GP destination/address register -> u_dut.s_rd==word[9:6]
  // GP source 1 -> u_dut.s_rs1==word[13:10]
  // GP source 2 -> u_dut.s_rs2==word[17:14]
  property relation_m_btmm__decode_operands;
    logic [31:0] word;
    @(posedge clk)
      (rst
       ##1 (!rst && !u_dut.fetched_instruction_valid && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && !(u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9))))[*1:$]
       ##1 (!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid && u_dut.fetched_instruction_addr==0 && u_dut.fetched_instruction[5:0]==6'h04, word=u_dut.fetched_instruction)
       ##1 ((!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid) && !(u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9))))[*0:$]
       ##1 ((!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid) && (u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9)))))
      |-> (u_dut.s_rd==word[9:6] && u_dut.s_rs1==word[13:10] && u_dut.s_rs2==word[17:14]);
  endproperty

  // M_BTMM__decode_operands: Deliver each documented register/immediate field to the consumer interface
  // Source: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#m_btmm
  // Numeric encoding/timing: frozen RTL 0cb63778.
  m_btmm__decode_operands: assert property (relation_m_btmm__decode_operands);

  // Manual: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#m_mm_wo
  // Requirement: Transpose/per-head mode follows the documented matrix instruction
  // Binding: frozen RTL 0cb63778; instruction opcode -> fetched_instruction[5:0] == 0x06
  // Scope: first fetch after reset/idle; first real output while STEP holds; no latency bound.
  // transpose mode -> u_dut.decode_stage_op[133]==1'b0
  // per-head mode -> u_dut.decode_stage_op[132]==1'b0
  property relation_m_mm_wo__decode_modes;
    logic [31:0] word;
    @(posedge clk)
      (rst
       ##1 (!rst && !u_dut.fetched_instruction_valid && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && !(u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9))))[*1:$]
       ##1 (!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid && u_dut.fetched_instruction_addr==0 && u_dut.fetched_instruction[5:0]==6'h06, word=u_dut.fetched_instruction)
       ##1 ((!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid) && !(u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9))))[*0:$]
       ##1 ((!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid) && (u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9)))))
      |-> (u_dut.decode_stage_op[133]==1'b0 && u_dut.decode_stage_op[132]==1'b0);
  endproperty

  // M_MM_WO__decode_modes: Transpose/per-head mode follows the documented matrix instruction
  // Source: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#m_mm_wo
  // Numeric encoding/timing: frozen RTL 0cb63778.
  m_mm_wo__decode_modes: assert property (relation_m_mm_wo__decode_modes);

  // Manual: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#m_mm_wo
  // Requirement: Emit the documented instruction class to the required execution unit
  // Binding: frozen RTL 0cb63778; instruction opcode -> fetched_instruction[5:0] == 0x06
  // Scope: first fetch after reset/idle; first real output while STEP holds; no latency bound.
  // matrix command -> u_dut.decode_stage_op[154:151]==4'h7
  // vector element command -> u_dut.decode_stage_op[150:147]==4'h0
  // vector reduction command -> u_dut.decode_stage_op[146:144]==3'h0
  // scalar FP/storage command -> u_dut.decode_stage_op[143:140]==4'h0
  // control command -> u_dut.decode_stage_op[139:137]==3'h0
  // HBM command -> u_dut.decode_stage_op[136:134]==3'h0
  // integer/address command -> u_dut.assigned_int_op==4'h9
  property relation_m_mm_wo__decode_destination;
    logic [31:0] word;
    @(posedge clk)
      (rst
       ##1 (!rst && !u_dut.fetched_instruction_valid && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && !(u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9))))[*1:$]
       ##1 (!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid && u_dut.fetched_instruction_addr==0 && u_dut.fetched_instruction[5:0]==6'h06, word=u_dut.fetched_instruction)
       ##1 ((!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid) && !(u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9))))[*0:$]
       ##1 ((!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid) && (u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9)))))
      |-> (u_dut.decode_stage_op[154:151]==4'h7 && u_dut.decode_stage_op[150:147]==4'h0 && u_dut.decode_stage_op[146:144]==3'h0 && u_dut.decode_stage_op[143:140]==4'h0 && u_dut.decode_stage_op[139:137]==3'h0 && u_dut.decode_stage_op[136:134]==3'h0 && u_dut.assigned_int_op==4'h9);
  endproperty

  // M_MM_WO__decode_destination: Emit the documented instruction class to the required execution unit
  // Source: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#m_mm_wo
  // Numeric encoding/timing: frozen RTL 0cb63778.
  m_mm_wo__decode_destination: assert property (relation_m_mm_wo__decode_destination);

  // Manual: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#m_mm_wo
  // Requirement: Deliver each documented register/immediate field to the consumer interface
  // Binding: frozen RTL 0cb63778; instruction opcode -> fetched_instruction[5:0] == 0x06
  // Scope: first fetch after reset/idle; first real output while STEP holds; no latency bound.
  // GP destination/address register -> u_dut.s_rd==word[9:6]
  property relation_m_mm_wo__decode_operands;
    logic [31:0] word;
    @(posedge clk)
      (rst
       ##1 (!rst && !u_dut.fetched_instruction_valid && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && !(u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9))))[*1:$]
       ##1 (!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid && u_dut.fetched_instruction_addr==0 && u_dut.fetched_instruction[5:0]==6'h06, word=u_dut.fetched_instruction)
       ##1 ((!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid) && !(u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9))))[*0:$]
       ##1 ((!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid) && (u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9)))))
      |-> (u_dut.s_rd==word[9:6]);
  endproperty

  // M_MM_WO__decode_operands: Deliver each documented register/immediate field to the consumer interface
  // Source: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#m_mm_wo
  // Numeric encoding/timing: frozen RTL 0cb63778.
  m_mm_wo__decode_operands: assert property (relation_m_mm_wo__decode_operands);

  // Manual: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#m_bmm_wo
  // Requirement: Transpose/per-head mode follows the documented matrix instruction
  // Binding: frozen RTL 0cb63778; instruction opcode -> fetched_instruction[5:0] == 0x05
  // Scope: first fetch after reset/idle; first real output while STEP holds; no latency bound.
  // transpose mode -> u_dut.decode_stage_op[133]==1'b0
  // per-head mode -> u_dut.decode_stage_op[132]==1'b1
  property relation_m_bmm_wo__decode_modes;
    logic [31:0] word;
    @(posedge clk)
      (rst
       ##1 (!rst && !u_dut.fetched_instruction_valid && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && !(u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9))))[*1:$]
       ##1 (!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid && u_dut.fetched_instruction_addr==0 && u_dut.fetched_instruction[5:0]==6'h05, word=u_dut.fetched_instruction)
       ##1 ((!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid) && !(u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9))))[*0:$]
       ##1 ((!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid) && (u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9)))))
      |-> (u_dut.decode_stage_op[133]==1'b0 && u_dut.decode_stage_op[132]==1'b1);
  endproperty

  // M_BMM_WO__decode_modes: Transpose/per-head mode follows the documented matrix instruction
  // Source: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#m_bmm_wo
  // Numeric encoding/timing: frozen RTL 0cb63778.
  m_bmm_wo__decode_modes: assert property (relation_m_bmm_wo__decode_modes);

  // Manual: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#m_bmm_wo
  // Requirement: Emit the documented instruction class to the required execution unit
  // Binding: frozen RTL 0cb63778; instruction opcode -> fetched_instruction[5:0] == 0x05
  // Scope: first fetch after reset/idle; first real output while STEP holds; no latency bound.
  // matrix command -> u_dut.decode_stage_op[154:151]==4'h7
  // vector element command -> u_dut.decode_stage_op[150:147]==4'h0
  // vector reduction command -> u_dut.decode_stage_op[146:144]==3'h0
  // scalar FP/storage command -> u_dut.decode_stage_op[143:140]==4'h0
  // control command -> u_dut.decode_stage_op[139:137]==3'h0
  // HBM command -> u_dut.decode_stage_op[136:134]==3'h0
  // integer/address command -> u_dut.assigned_int_op==4'h9
  property relation_m_bmm_wo__decode_destination;
    logic [31:0] word;
    @(posedge clk)
      (rst
       ##1 (!rst && !u_dut.fetched_instruction_valid && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && !(u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9))))[*1:$]
       ##1 (!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid && u_dut.fetched_instruction_addr==0 && u_dut.fetched_instruction[5:0]==6'h05, word=u_dut.fetched_instruction)
       ##1 ((!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid) && !(u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9))))[*0:$]
       ##1 ((!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid) && (u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9)))))
      |-> (u_dut.decode_stage_op[154:151]==4'h7 && u_dut.decode_stage_op[150:147]==4'h0 && u_dut.decode_stage_op[146:144]==3'h0 && u_dut.decode_stage_op[143:140]==4'h0 && u_dut.decode_stage_op[139:137]==3'h0 && u_dut.decode_stage_op[136:134]==3'h0 && u_dut.assigned_int_op==4'h9);
  endproperty

  // M_BMM_WO__decode_destination: Emit the documented instruction class to the required execution unit
  // Source: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#m_bmm_wo
  // Numeric encoding/timing: frozen RTL 0cb63778.
  m_bmm_wo__decode_destination: assert property (relation_m_bmm_wo__decode_destination);

  // Manual: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#m_bmm_wo
  // Requirement: Deliver each documented register/immediate field to the consumer interface
  // Binding: frozen RTL 0cb63778; instruction opcode -> fetched_instruction[5:0] == 0x05
  // Scope: first fetch after reset/idle; first real output while STEP holds; no latency bound.
  // GP destination/address register -> u_dut.s_rd==word[9:6]
  property relation_m_bmm_wo__decode_operands;
    logic [31:0] word;
    @(posedge clk)
      (rst
       ##1 (!rst && !u_dut.fetched_instruction_valid && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && !(u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9))))[*1:$]
       ##1 (!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid && u_dut.fetched_instruction_addr==0 && u_dut.fetched_instruction[5:0]==6'h05, word=u_dut.fetched_instruction)
       ##1 ((!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid) && !(u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9))))[*0:$]
       ##1 ((!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid) && (u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9)))))
      |-> (u_dut.s_rd==word[9:6]);
  endproperty

  // M_BMM_WO__decode_operands: Deliver each documented register/immediate field to the consumer interface
  // Source: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#m_bmm_wo
  // Numeric encoding/timing: frozen RTL 0cb63778.
  m_bmm_wo__decode_operands: assert property (relation_m_bmm_wo__decode_operands);

  // Manual: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#m_mv
  // Requirement: Transpose/per-head mode follows the documented matrix instruction
  // Binding: frozen RTL 0cb63778; instruction opcode -> fetched_instruction[5:0] == 0x07
  // Scope: first fetch after reset/idle; first real output while STEP holds; no latency bound.
  // transpose mode -> u_dut.decode_stage_op[133]==1'b0
  // per-head mode -> u_dut.decode_stage_op[132]==1'b0
  property relation_m_mv__decode_modes;
    logic [31:0] word;
    @(posedge clk)
      (rst
       ##1 (!rst && !u_dut.fetched_instruction_valid && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && !(u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9))))[*1:$]
       ##1 (!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid && u_dut.fetched_instruction_addr==0 && u_dut.fetched_instruction[5:0]==6'h07, word=u_dut.fetched_instruction)
       ##1 ((!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid) && !(u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9))))[*0:$]
       ##1 ((!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid) && (u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9)))))
      |-> (u_dut.decode_stage_op[133]==1'b0 && u_dut.decode_stage_op[132]==1'b0);
  endproperty

  // M_MV__decode_modes: Transpose/per-head mode follows the documented matrix instruction
  // Source: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#m_mv
  // Numeric encoding/timing: frozen RTL 0cb63778.
  m_mv__decode_modes: assert property (relation_m_mv__decode_modes);

  // Manual: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#m_mv
  // Requirement: Emit the documented instruction class to the required execution unit
  // Binding: frozen RTL 0cb63778; instruction opcode -> fetched_instruction[5:0] == 0x07
  // Scope: first fetch after reset/idle; first real output while STEP holds; no latency bound.
  // matrix command -> u_dut.decode_stage_op[154:151]==4'h1
  // vector element command -> u_dut.decode_stage_op[150:147]==4'h0
  // vector reduction command -> u_dut.decode_stage_op[146:144]==3'h0
  // scalar FP/storage command -> u_dut.decode_stage_op[143:140]==4'h0
  // control command -> u_dut.decode_stage_op[139:137]==3'h0
  // HBM command -> u_dut.decode_stage_op[136:134]==3'h0
  // integer/address command -> u_dut.assigned_int_op==4'h8
  property relation_m_mv__decode_destination;
    logic [31:0] word;
    @(posedge clk)
      (rst
       ##1 (!rst && !u_dut.fetched_instruction_valid && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && !(u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9))))[*1:$]
       ##1 (!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid && u_dut.fetched_instruction_addr==0 && u_dut.fetched_instruction[5:0]==6'h07, word=u_dut.fetched_instruction)
       ##1 ((!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid) && !(u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9))))[*0:$]
       ##1 ((!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid) && (u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9)))))
      |-> (u_dut.decode_stage_op[154:151]==4'h1 && u_dut.decode_stage_op[150:147]==4'h0 && u_dut.decode_stage_op[146:144]==3'h0 && u_dut.decode_stage_op[143:140]==4'h0 && u_dut.decode_stage_op[139:137]==3'h0 && u_dut.decode_stage_op[136:134]==3'h0 && u_dut.assigned_int_op==4'h8);
  endproperty

  // M_MV__decode_destination: Emit the documented instruction class to the required execution unit
  // Source: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#m_mv
  // Numeric encoding/timing: frozen RTL 0cb63778.
  m_mv__decode_destination: assert property (relation_m_mv__decode_destination);

  // Manual: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#m_mv
  // Requirement: Deliver each documented register/immediate field to the consumer interface
  // Binding: frozen RTL 0cb63778; instruction opcode -> fetched_instruction[5:0] == 0x07
  // Scope: first fetch after reset/idle; first real output while STEP holds; no latency bound.
  // GP destination/address register -> u_dut.s_rd==word[9:6]
  // GP source 1 -> u_dut.s_rs1==word[13:10]
  // GP source 2 -> u_dut.s_rs2==word[17:14]
  property relation_m_mv__decode_operands;
    logic [31:0] word;
    @(posedge clk)
      (rst
       ##1 (!rst && !u_dut.fetched_instruction_valid && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && !(u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9))))[*1:$]
       ##1 (!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid && u_dut.fetched_instruction_addr==0 && u_dut.fetched_instruction[5:0]==6'h07, word=u_dut.fetched_instruction)
       ##1 ((!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid) && !(u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9))))[*0:$]
       ##1 ((!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid) && (u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9)))))
      |-> (u_dut.s_rd==word[9:6] && u_dut.s_rs1==word[13:10] && u_dut.s_rs2==word[17:14]);
  endproperty

  // M_MV__decode_operands: Deliver each documented register/immediate field to the consumer interface
  // Source: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#m_mv
  // Numeric encoding/timing: frozen RTL 0cb63778.
  m_mv__decode_operands: assert property (relation_m_mv__decode_operands);

  // Manual: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#m_tmv
  // Requirement: Transpose/per-head mode follows the documented matrix instruction
  // Binding: frozen RTL 0cb63778; instruction opcode -> fetched_instruction[5:0] == 0x08
  // Scope: first fetch after reset/idle; first real output while STEP holds; no latency bound.
  // transpose mode -> u_dut.decode_stage_op[133]==1'b1
  // per-head mode -> u_dut.decode_stage_op[132]==1'b0
  property relation_m_tmv__decode_modes;
    logic [31:0] word;
    @(posedge clk)
      (rst
       ##1 (!rst && !u_dut.fetched_instruction_valid && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && !(u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9))))[*1:$]
       ##1 (!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid && u_dut.fetched_instruction_addr==0 && u_dut.fetched_instruction[5:0]==6'h08, word=u_dut.fetched_instruction)
       ##1 ((!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid) && !(u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9))))[*0:$]
       ##1 ((!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid) && (u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9)))))
      |-> (u_dut.decode_stage_op[133]==1'b1 && u_dut.decode_stage_op[132]==1'b0);
  endproperty

  // M_TMV__decode_modes: Transpose/per-head mode follows the documented matrix instruction
  // Source: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#m_tmv
  // Numeric encoding/timing: frozen RTL 0cb63778.
  m_tmv__decode_modes: assert property (relation_m_tmv__decode_modes);

  // Manual: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#m_tmv
  // Requirement: Emit the documented instruction class to the required execution unit
  // Binding: frozen RTL 0cb63778; instruction opcode -> fetched_instruction[5:0] == 0x08
  // Scope: first fetch after reset/idle; first real output while STEP holds; no latency bound.
  // matrix command -> u_dut.decode_stage_op[154:151]==4'h1
  // vector element command -> u_dut.decode_stage_op[150:147]==4'h0
  // vector reduction command -> u_dut.decode_stage_op[146:144]==3'h0
  // scalar FP/storage command -> u_dut.decode_stage_op[143:140]==4'h0
  // control command -> u_dut.decode_stage_op[139:137]==3'h0
  // HBM command -> u_dut.decode_stage_op[136:134]==3'h0
  // integer/address command -> u_dut.assigned_int_op==4'h8
  property relation_m_tmv__decode_destination;
    logic [31:0] word;
    @(posedge clk)
      (rst
       ##1 (!rst && !u_dut.fetched_instruction_valid && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && !(u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9))))[*1:$]
       ##1 (!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid && u_dut.fetched_instruction_addr==0 && u_dut.fetched_instruction[5:0]==6'h08, word=u_dut.fetched_instruction)
       ##1 ((!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid) && !(u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9))))[*0:$]
       ##1 ((!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid) && (u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9)))))
      |-> (u_dut.decode_stage_op[154:151]==4'h1 && u_dut.decode_stage_op[150:147]==4'h0 && u_dut.decode_stage_op[146:144]==3'h0 && u_dut.decode_stage_op[143:140]==4'h0 && u_dut.decode_stage_op[139:137]==3'h0 && u_dut.decode_stage_op[136:134]==3'h0 && u_dut.assigned_int_op==4'h8);
  endproperty

  // M_TMV__decode_destination: Emit the documented instruction class to the required execution unit
  // Source: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#m_tmv
  // Numeric encoding/timing: frozen RTL 0cb63778.
  m_tmv__decode_destination: assert property (relation_m_tmv__decode_destination);

  // Manual: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#m_tmv
  // Requirement: Deliver each documented register/immediate field to the consumer interface
  // Binding: frozen RTL 0cb63778; instruction opcode -> fetched_instruction[5:0] == 0x08
  // Scope: first fetch after reset/idle; first real output while STEP holds; no latency bound.
  // GP destination/address register -> u_dut.s_rd==word[9:6]
  // GP source 1 -> u_dut.s_rs1==word[13:10]
  // GP source 2 -> u_dut.s_rs2==word[17:14]
  property relation_m_tmv__decode_operands;
    logic [31:0] word;
    @(posedge clk)
      (rst
       ##1 (!rst && !u_dut.fetched_instruction_valid && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && !(u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9))))[*1:$]
       ##1 (!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid && u_dut.fetched_instruction_addr==0 && u_dut.fetched_instruction[5:0]==6'h08, word=u_dut.fetched_instruction)
       ##1 ((!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid) && !(u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9))))[*0:$]
       ##1 ((!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid) && (u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9)))))
      |-> (u_dut.s_rd==word[9:6] && u_dut.s_rs1==word[13:10] && u_dut.s_rs2==word[17:14]);
  endproperty

  // M_TMV__decode_operands: Deliver each documented register/immediate field to the consumer interface
  // Source: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#m_tmv
  // Numeric encoding/timing: frozen RTL 0cb63778.
  m_tmv__decode_operands: assert property (relation_m_tmv__decode_operands);

  // Manual: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#m_mv_wo
  // Requirement: Transpose/per-head mode follows the documented matrix instruction
  // Binding: frozen RTL 0cb63778; instruction opcode -> fetched_instruction[5:0] == 0x0B
  // Scope: first fetch after reset/idle; first real output while STEP holds; no latency bound.
  // transpose mode -> u_dut.decode_stage_op[133]==1'b0
  // per-head mode -> u_dut.decode_stage_op[132]==1'b0
  property relation_m_mv_wo__decode_modes;
    logic [31:0] word;
    @(posedge clk)
      (rst
       ##1 (!rst && !u_dut.fetched_instruction_valid && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && !(u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9))))[*1:$]
       ##1 (!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid && u_dut.fetched_instruction_addr==0 && u_dut.fetched_instruction[5:0]==6'h0B, word=u_dut.fetched_instruction)
       ##1 ((!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid) && !(u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9))))[*0:$]
       ##1 ((!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid) && (u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9)))))
      |-> (u_dut.decode_stage_op[133]==1'b0 && u_dut.decode_stage_op[132]==1'b0);
  endproperty

  // M_MV_WO__decode_modes: Transpose/per-head mode follows the documented matrix instruction
  // Source: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#m_mv_wo
  // Numeric encoding/timing: frozen RTL 0cb63778.
  m_mv_wo__decode_modes: assert property (relation_m_mv_wo__decode_modes);

  // Manual: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#m_mv_wo
  // Requirement: Emit the documented instruction class to the required execution unit
  // Binding: frozen RTL 0cb63778; instruction opcode -> fetched_instruction[5:0] == 0x0B
  // Scope: first fetch after reset/idle; first real output while STEP holds; no latency bound.
  // matrix command -> u_dut.decode_stage_op[154:151]==4'h3
  // vector element command -> u_dut.decode_stage_op[150:147]==4'h0
  // vector reduction command -> u_dut.decode_stage_op[146:144]==3'h0
  // scalar FP/storage command -> u_dut.decode_stage_op[143:140]==4'h0
  // control command -> u_dut.decode_stage_op[139:137]==3'h0
  // HBM command -> u_dut.decode_stage_op[136:134]==3'h0
  // integer/address command -> u_dut.assigned_int_op==4'h9
  property relation_m_mv_wo__decode_destination;
    logic [31:0] word;
    @(posedge clk)
      (rst
       ##1 (!rst && !u_dut.fetched_instruction_valid && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && !(u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9))))[*1:$]
       ##1 (!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid && u_dut.fetched_instruction_addr==0 && u_dut.fetched_instruction[5:0]==6'h0B, word=u_dut.fetched_instruction)
       ##1 ((!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid) && !(u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9))))[*0:$]
       ##1 ((!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid) && (u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9)))))
      |-> (u_dut.decode_stage_op[154:151]==4'h3 && u_dut.decode_stage_op[150:147]==4'h0 && u_dut.decode_stage_op[146:144]==3'h0 && u_dut.decode_stage_op[143:140]==4'h0 && u_dut.decode_stage_op[139:137]==3'h0 && u_dut.decode_stage_op[136:134]==3'h0 && u_dut.assigned_int_op==4'h9);
  endproperty

  // M_MV_WO__decode_destination: Emit the documented instruction class to the required execution unit
  // Source: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#m_mv_wo
  // Numeric encoding/timing: frozen RTL 0cb63778.
  m_mv_wo__decode_destination: assert property (relation_m_mv_wo__decode_destination);

  // Manual: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#m_mv_wo
  // Requirement: Deliver each documented register/immediate field to the consumer interface
  // Binding: frozen RTL 0cb63778; instruction opcode -> fetched_instruction[5:0] == 0x0B
  // Scope: first fetch after reset/idle; first real output while STEP holds; no latency bound.
  // GP destination/address register -> u_dut.s_rd==word[9:6]
  property relation_m_mv_wo__decode_operands;
    logic [31:0] word;
    @(posedge clk)
      (rst
       ##1 (!rst && !u_dut.fetched_instruction_valid && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && !(u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9))))[*1:$]
       ##1 (!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid && u_dut.fetched_instruction_addr==0 && u_dut.fetched_instruction[5:0]==6'h0B, word=u_dut.fetched_instruction)
       ##1 ((!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid) && !(u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9))))[*0:$]
       ##1 ((!rst && !(u_dut.pipeline_stall || u_dut.system_break || u_dut.v_elem_busy || u_dut.v_drain_settle) && u_dut.fetched_instruction_valid) && (u_dut.decoder_op_fresh && !(u_dut.decode_stage_op[154:134]==0 && (u_dut.assigned_int_op==0 || u_dut.assigned_int_op==4'h9)))))
      |-> (u_dut.s_rd==word[9:6]);
  endproperty

  // M_MV_WO__decode_operands: Deliver each documented register/immediate field to the consumer interface
  // Source: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#m_mv_wo
  // Numeric encoding/timing: frozen RTL 0cb63778.
  m_mv_wo__decode_operands: assert property (relation_m_mv_wo__decode_operands);

  // M_MM__reserved_zero: Documented placeholder operand is zero for matrix compute instructions
  // Source: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#m_mm
  // Numeric encoding/timing: frozen RTL 0cb63778.
  m_mm__reserved_zero: assume property (@(posedge clk) disable iff (rst) u_dut.fetched_instruction_valid && (u_dut.fetched_instruction[5:0]==6'h01 || u_dut.fetched_instruction[5:0]==6'h02 || u_dut.fetched_instruction[5:0]==6'h03 || u_dut.fetched_instruction[5:0]==6'h04 || u_dut.fetched_instruction[5:0]==6'h07 || u_dut.fetched_instruction[5:0]==6'h08) |-> u_dut.fetched_instruction[9:6]==0);

  // M_MM_WO__reserved_zero: Matrix write-out has a zero middle placeholder
  // Source: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#m_mm_wo
  // Numeric encoding/timing: frozen RTL 0cb63778.
  m_mm_wo__reserved_zero: assume property (@(posedge clk) disable iff (rst) u_dut.fetched_instruction_valid && u_dut.fetched_instruction[5:0]==6'h06 |-> u_dut.fetched_instruction[13:10]==0);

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
