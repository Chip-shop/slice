// Phase B source: authored before generation and outcomes.
// Scope: only own-DUT inter-module interfaces.
module plena_isa_chip_matrix(input logic clk, input logic rst, output logic system_break, input logic instr_mem_tl_a_ready_i, output logic instr_mem_tl_a_valid_o, output logic [179:0] instr_mem_tl_a_o, output logic instr_mem_tl_b_ready_o, input logic instr_mem_tl_b_valid_i, input logic [142:0] instr_mem_tl_b_i, input logic instr_mem_tl_c_ready_i, output logic instr_mem_tl_c_valid_o, output logic [175:0] instr_mem_tl_c_o, output logic instr_mem_tl_d_ready_o, input logic instr_mem_tl_d_valid_i, input logic [49:0] instr_mem_tl_d_i, input logic instr_mem_tl_e_ready_i, output logic instr_mem_tl_e_valid_o, output logic instr_mem_tl_e_o, input logic m_out_element_a_ready_i, output logic m_out_element_a_valid_o, output logic [215:0] m_out_element_a_o, output logic m_out_element_b_ready_o, input logic m_out_element_b_valid_i, input logic [142:0] m_out_element_b_i, input logic m_out_element_c_ready_i, output logic m_out_element_c_valid_o, output logic [207:0] m_out_element_c_o, output logic m_out_element_d_ready_o, input logic m_out_element_d_valid_i, input logic [81:0] m_out_element_d_i, input logic m_out_element_e_ready_i, output logic m_out_element_e_valid_o, output logic m_out_element_e_o, input logic m_out_scale_a_ready_i, output logic m_out_scale_a_valid_o, output logic [152:0] m_out_scale_a_o, output logic m_out_scale_b_ready_o, input logic m_out_scale_b_valid_i, input logic [142:0] m_out_scale_b_i, input logic m_out_scale_c_ready_i, output logic m_out_scale_c_valid_o, output logic [151:0] m_out_scale_c_o, output logic m_out_scale_d_ready_o, input logic m_out_scale_d_valid_i, input logic [25:0] m_out_scale_d_i, input logic m_out_scale_e_ready_i, output logic m_out_scale_e_valid_o, output logic m_out_scale_e_o, input logic v_out_element_a_ready_i, output logic v_out_element_a_valid_o, output logic [215:0] v_out_element_a_o, output logic v_out_element_b_ready_o, input logic v_out_element_b_valid_i, input logic [142:0] v_out_element_b_i, input logic v_out_element_c_ready_i, output logic v_out_element_c_valid_o, output logic [207:0] v_out_element_c_o, output logic v_out_element_d_ready_o, input logic v_out_element_d_valid_i, input logic [81:0] v_out_element_d_i, input logic v_out_element_e_ready_i, output logic v_out_element_e_valid_o, output logic v_out_element_e_o, input logic v_out_scale_a_ready_i, output logic v_out_scale_a_valid_o, output logic [152:0] v_out_scale_a_o, output logic v_out_scale_b_ready_o, input logic v_out_scale_b_valid_i, input logic [142:0] v_out_scale_b_i, input logic v_out_scale_c_ready_i, output logic v_out_scale_c_valid_o, output logic [151:0] v_out_scale_c_o, output logic v_out_scale_d_ready_o, input logic v_out_scale_d_valid_i, input logic [25:0] v_out_scale_d_i, input logic v_out_scale_e_ready_i, output logic v_out_scale_e_valid_o, output logic v_out_scale_e_o, output logic [95:0] debug_vsram_data, input logic debug_vsram_en, input logic [31:0] debug_row);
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
  // M_MM__read_bases: First vector/matrix requests preserve documented operand order
  // Source: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#m_mm
  // Numeric encoding/timing: frozen RTL 0cb63778.
  m_mm__read_bases: assert property (@(posedge clk) disable iff (rst) (u_dut.exe_stage_op[154:151]==4'h5 && u_dut.exe_stage_op[133]==1'b0 && u_dut.exe_stage_op[132]==1'b0) |=> (u_dut.v_sram_req_a && !u_dut.v_sram_wen_a && u_dut.v_sram_addr_a==$past(u_dut.exe_stage_op[73:42])) ##1 (u_dut.m_sram_req && !u_dut.m_sram_wen && u_dut.m_sram_raddr==$past(u_dut.exe_stage_op[105:74],2)));

  // M_MM__read_orientation: First matrix request has the documented transpose orientation
  // Source: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#m_mm
  // Numeric encoding/timing: frozen RTL 0cb63778.
  m_mm__read_orientation: assert property (@(posedge clk) disable iff (rst) (u_dut.exe_stage_op[154:151]==4'h5 && u_dut.exe_stage_op[133]==1'b0 && u_dut.exe_stage_op[132]==1'b0) |-> ##2 (u_dut.m_sram_req && u_dut.m_sram_transposed_read==1'b0));

  // M_TMM__read_bases: First vector/matrix requests preserve documented operand order
  // Source: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#m_tmm
  // Numeric encoding/timing: frozen RTL 0cb63778.
  m_tmm__read_bases: assert property (@(posedge clk) disable iff (rst) (u_dut.exe_stage_op[154:151]==4'h5 && u_dut.exe_stage_op[133]==1'b1 && u_dut.exe_stage_op[132]==1'b0) |=> (u_dut.v_sram_req_a && !u_dut.v_sram_wen_a && u_dut.v_sram_addr_a==$past(u_dut.exe_stage_op[105:74])) ##1 (u_dut.m_sram_req && !u_dut.m_sram_wen && u_dut.m_sram_raddr==$past(u_dut.exe_stage_op[73:42],2)));

  // M_TMM__read_orientation: First matrix request has the documented transpose orientation
  // Source: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#m_tmm
  // Numeric encoding/timing: frozen RTL 0cb63778.
  m_tmm__read_orientation: assert property (@(posedge clk) disable iff (rst) (u_dut.exe_stage_op[154:151]==4'h5 && u_dut.exe_stage_op[133]==1'b1 && u_dut.exe_stage_op[132]==1'b0) |-> ##2 (u_dut.m_sram_req && u_dut.m_sram_transposed_read==1'b1));

  // M_BMM__read_bases: First vector/matrix requests preserve documented operand order
  // Source: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#m_bmm
  // Numeric encoding/timing: frozen RTL 0cb63778.
  m_bmm__read_bases: assert property (@(posedge clk) disable iff (rst) (u_dut.exe_stage_op[154:151]==4'h5 && u_dut.exe_stage_op[133]==1'b0 && u_dut.exe_stage_op[132]==1'b1) |=> (u_dut.v_sram_req_a && !u_dut.v_sram_wen_a && u_dut.v_sram_addr_a==$past(u_dut.exe_stage_op[73:42])) ##1 (u_dut.m_sram_req && !u_dut.m_sram_wen && u_dut.m_sram_raddr==$past(u_dut.exe_stage_op[105:74],2)));

  // M_BMM__read_orientation: First matrix request has the documented transpose orientation
  // Source: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#m_bmm
  // Numeric encoding/timing: frozen RTL 0cb63778.
  m_bmm__read_orientation: assert property (@(posedge clk) disable iff (rst) (u_dut.exe_stage_op[154:151]==4'h5 && u_dut.exe_stage_op[133]==1'b0 && u_dut.exe_stage_op[132]==1'b1) |-> ##2 (u_dut.m_sram_req && u_dut.m_sram_transposed_read==1'b0));

  // M_BTMM__read_bases: First vector/matrix requests preserve documented operand order
  // Source: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#m_btmm
  // Numeric encoding/timing: frozen RTL 0cb63778.
  m_btmm__read_bases: assert property (@(posedge clk) disable iff (rst) (u_dut.exe_stage_op[154:151]==4'h5 && u_dut.exe_stage_op[133]==1'b1 && u_dut.exe_stage_op[132]==1'b1) |=> (u_dut.v_sram_req_a && !u_dut.v_sram_wen_a && u_dut.v_sram_addr_a==$past(u_dut.exe_stage_op[73:42])) ##1 (u_dut.m_sram_req && !u_dut.m_sram_wen && u_dut.m_sram_raddr==$past(u_dut.exe_stage_op[105:74],2)));

  // M_BTMM__read_orientation: First matrix request has the documented transpose orientation
  // Source: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#m_btmm
  // Numeric encoding/timing: frozen RTL 0cb63778.
  m_btmm__read_orientation: assert property (@(posedge clk) disable iff (rst) (u_dut.exe_stage_op[154:151]==4'h5 && u_dut.exe_stage_op[133]==1'b1 && u_dut.exe_stage_op[132]==1'b1) |-> ##2 (u_dut.m_sram_req && u_dut.m_sram_transposed_read==1'b1));

  // M_MV__read_bases: First vector/matrix requests preserve documented operand order
  // Source: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#m_mv
  // Numeric encoding/timing: frozen RTL 0cb63778.
  m_mv__read_bases: assert property (@(posedge clk) disable iff (rst) (u_dut.exe_stage_op[154:151]==4'h1 && u_dut.exe_stage_op[133]==1'b0 && u_dut.exe_stage_op[132]==1'b0) |=> (u_dut.v_sram_req_a && !u_dut.v_sram_wen_a && u_dut.v_sram_addr_a==$past(u_dut.exe_stage_op[105:74])) ##1 (u_dut.m_sram_req && !u_dut.m_sram_wen && u_dut.m_sram_raddr==$past(u_dut.exe_stage_op[73:42],2)));

  // M_MV__read_orientation: First matrix request has the documented transpose orientation
  // Source: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#m_mv
  // Numeric encoding/timing: frozen RTL 0cb63778.
  m_mv__read_orientation: assert property (@(posedge clk) disable iff (rst) (u_dut.exe_stage_op[154:151]==4'h1 && u_dut.exe_stage_op[133]==1'b0 && u_dut.exe_stage_op[132]==1'b0) |-> ##2 (u_dut.m_sram_req && u_dut.m_sram_transposed_read==1'b0));

  // M_TMV__read_bases: First vector/matrix requests preserve documented operand order
  // Source: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#m_tmv
  // Numeric encoding/timing: frozen RTL 0cb63778.
  m_tmv__read_bases: assert property (@(posedge clk) disable iff (rst) (u_dut.exe_stage_op[154:151]==4'h1 && u_dut.exe_stage_op[133]==1'b1 && u_dut.exe_stage_op[132]==1'b0) |=> (u_dut.v_sram_req_a && !u_dut.v_sram_wen_a && u_dut.v_sram_addr_a==$past(u_dut.exe_stage_op[105:74])) ##1 (u_dut.m_sram_req && !u_dut.m_sram_wen && u_dut.m_sram_raddr==$past(u_dut.exe_stage_op[73:42],2)));

  // M_TMV__read_orientation: First matrix request has the documented transpose orientation
  // Source: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#m_tmv
  // Numeric encoding/timing: frozen RTL 0cb63778.
  m_tmv__read_orientation: assert property (@(posedge clk) disable iff (rst) (u_dut.exe_stage_op[154:151]==4'h1 && u_dut.exe_stage_op[133]==1'b1 && u_dut.exe_stage_op[132]==1'b0) |-> ##2 (u_dut.m_sram_req && u_dut.m_sram_transposed_read==1'b1));

  // 环境：上电复位，与旧 PLENA benchmark 同一契约
  reset_contract_power_on: assume property (@(posedge clk) rst);

endmodule
