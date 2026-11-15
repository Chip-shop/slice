// G2-extra: integer register side effects
// ISA: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html
// Timing/fields: frozen RTL 0cb63778, scalar_machine.sv:87-281,310-459.
// Initial reset is the only assume. All protocol restrictions are antecedents.
// A non-target register is selected by a read address, not fixed to an index;
// the property therefore applies to every distinct register selected this way.
// These are observable architectural effects, not equivalences to hidden wires.
module plena_isa_chip_int_preserve_g2(input logic clk, input logic rst, output logic system_break, input logic instr_mem_tl_a_ready_i, output logic instr_mem_tl_a_valid_o, output logic [179:0] instr_mem_tl_a_o, output logic instr_mem_tl_b_ready_o, input logic instr_mem_tl_b_valid_i, input logic [142:0] instr_mem_tl_b_i, input logic instr_mem_tl_c_ready_i, output logic instr_mem_tl_c_valid_o, output logic [175:0] instr_mem_tl_c_o, output logic instr_mem_tl_d_ready_o, input logic instr_mem_tl_d_valid_i, input logic [49:0] instr_mem_tl_d_i, input logic instr_mem_tl_e_ready_i, output logic instr_mem_tl_e_valid_o, output logic instr_mem_tl_e_o, input logic m_out_element_a_ready_i, output logic m_out_element_a_valid_o, output logic [215:0] m_out_element_a_o, output logic m_out_element_b_ready_o, input logic m_out_element_b_valid_i, input logic [142:0] m_out_element_b_i, input logic m_out_element_c_ready_i, output logic m_out_element_c_valid_o, output logic [207:0] m_out_element_c_o, output logic m_out_element_d_ready_o, input logic m_out_element_d_valid_i, input logic [81:0] m_out_element_d_i, input logic m_out_element_e_ready_i, output logic m_out_element_e_valid_o, output logic m_out_element_e_o, input logic m_out_scale_a_ready_i, output logic m_out_scale_a_valid_o, output logic [152:0] m_out_scale_a_o, output logic m_out_scale_b_ready_o, input logic m_out_scale_b_valid_i, input logic [142:0] m_out_scale_b_i, input logic m_out_scale_c_ready_i, output logic m_out_scale_c_valid_o, output logic [151:0] m_out_scale_c_o, output logic m_out_scale_d_ready_o, input logic m_out_scale_d_valid_i, input logic [25:0] m_out_scale_d_i, input logic m_out_scale_e_ready_i, output logic m_out_scale_e_valid_o, output logic m_out_scale_e_o, input logic v_out_element_a_ready_i, output logic v_out_element_a_valid_o, output logic [215:0] v_out_element_a_o, output logic v_out_element_b_ready_o, input logic v_out_element_b_valid_i, input logic [142:0] v_out_element_b_i, input logic v_out_element_c_ready_i, output logic v_out_element_c_valid_o, output logic [207:0] v_out_element_c_o, output logic v_out_element_d_ready_o, input logic v_out_element_d_valid_i, input logic [81:0] v_out_element_d_i, input logic v_out_element_e_ready_i, output logic v_out_element_e_valid_o, output logic v_out_element_e_o, input logic v_out_scale_a_ready_i, output logic v_out_scale_a_valid_o, output logic [152:0] v_out_scale_a_o, output logic v_out_scale_b_ready_o, input logic v_out_scale_b_valid_i, input logic [142:0] v_out_scale_b_i, input logic v_out_scale_c_ready_i, output logic v_out_scale_c_valid_o, output logic [151:0] v_out_scale_c_o, output logic v_out_scale_d_ready_o, input logic v_out_scale_d_valid_i, input logic [25:0] v_out_scale_d_i, input logic v_out_scale_e_ready_i, output logic v_out_scale_e_valid_o, output logic v_out_scale_e_o, output logic [95:0] debug_vsram_data, input logic debug_vsram_en, input logic [31:0] debug_row);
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


// S_ADDI_INT: writing rd must preserve another register r != rd. Replaces plena_isa_scalar.s_addi_int__writeback.
// c3 PASS r; c5 execute with rd != r; c9 PASS r; compare c11 with c5.
// LOAD data may be arbitrary: the property checks destination isolation only.
  property relation_s_addi_int__chip_other_register;
    @(posedge clk) disable iff (rst)
    (u_dut.assigned_int_op==4'h0)
    ##1 (u_dut.assigned_int_op==4'h0)
    ##1 (u_dut.assigned_int_op==4'h0)
    ##1 (u_dut.assigned_int_op==4'h8)
    ##1 (u_dut.assigned_int_op==4'h0)
    ##1 (u_dut.assigned_int_op==4'h2 && u_dut.s_rd!=$past(u_dut.s_rs1,2))
    ##1 (u_dut.assigned_int_op==4'h0)
    ##1 (u_dut.assigned_int_op==4'h0)
    ##1 (u_dut.assigned_int_op==4'h0)
    ##1 (u_dut.assigned_int_op==4'h8 && u_dut.s_rs1==$past(u_dut.s_rs1,6))
    ##1 (u_dut.assigned_int_op==4'h0)
    |=> (u_dut.gp_out_1==$past(u_dut.gp_out_1,6));
  endproperty
  s_addi_int__chip_other_register: assert property (relation_s_addi_int__chip_other_register);

// S_SUB_INT: writing rd must preserve another register r != rd. Replaces plena_isa_scalar.s_sub_int__writeback.
// c3 PASS r; c5 execute with rd != r; c9 PASS r; compare c11 with c5.
// LOAD data may be arbitrary: the property checks destination isolation only.
  property relation_s_sub_int__chip_other_register;
    @(posedge clk) disable iff (rst)
    (u_dut.assigned_int_op==4'h0)
    ##1 (u_dut.assigned_int_op==4'h0)
    ##1 (u_dut.assigned_int_op==4'h0)
    ##1 (u_dut.assigned_int_op==4'h8)
    ##1 (u_dut.assigned_int_op==4'h0)
    ##1 (u_dut.assigned_int_op==4'h3 && u_dut.s_rd!=$past(u_dut.s_rs1,2))
    ##1 (u_dut.assigned_int_op==4'h0)
    ##1 (u_dut.assigned_int_op==4'h0)
    ##1 (u_dut.assigned_int_op==4'h0)
    ##1 (u_dut.assigned_int_op==4'h8 && u_dut.s_rs1==$past(u_dut.s_rs1,6))
    ##1 (u_dut.assigned_int_op==4'h0)
    |=> (u_dut.gp_out_1==$past(u_dut.gp_out_1,6));
  endproperty
  s_sub_int__chip_other_register: assert property (relation_s_sub_int__chip_other_register);

// S_MUL_INT: writing rd must preserve another register r != rd. Replaces plena_isa_scalar.s_mul_int__writeback.
// c3 PASS r; c5 execute with rd != r; c9 PASS r; compare c11 with c5.
// LOAD data may be arbitrary: the property checks destination isolation only.
  property relation_s_mul_int__chip_other_register;
    @(posedge clk) disable iff (rst)
    (u_dut.assigned_int_op==4'h0)
    ##1 (u_dut.assigned_int_op==4'h0)
    ##1 (u_dut.assigned_int_op==4'h0)
    ##1 (u_dut.assigned_int_op==4'h8)
    ##1 (u_dut.assigned_int_op==4'h0)
    ##1 (u_dut.assigned_int_op==4'h4 && u_dut.s_rd!=$past(u_dut.s_rs1,2))
    ##1 (u_dut.assigned_int_op==4'h0)
    ##1 (u_dut.assigned_int_op==4'h0)
    ##1 (u_dut.assigned_int_op==4'h0)
    ##1 (u_dut.assigned_int_op==4'h8 && u_dut.s_rs1==$past(u_dut.s_rs1,6))
    ##1 (u_dut.assigned_int_op==4'h0)
    |=> (u_dut.gp_out_1==$past(u_dut.gp_out_1,6));
  endproperty
  s_mul_int__chip_other_register: assert property (relation_s_mul_int__chip_other_register);

// C_LOOP_START: writing rd must preserve another register r != rd. Replaces plena_isa_scalar.c_loop_start__writeback.
// c3 PASS r; c5 execute with rd != r; c9 PASS r; compare c11 with c5.
// LOAD data may be arbitrary: the property checks destination isolation only.
  property relation_c_loop_start__chip_other_register;
    @(posedge clk) disable iff (rst)
    (u_dut.assigned_int_op==4'h0)
    ##1 (u_dut.assigned_int_op==4'h0)
    ##1 (u_dut.assigned_int_op==4'h0)
    ##1 (u_dut.assigned_int_op==4'h8)
    ##1 (u_dut.assigned_int_op==4'h0)
    ##1 (u_dut.assigned_int_op==4'hc && u_dut.s_rd!=$past(u_dut.s_rs1,2))
    ##1 (u_dut.assigned_int_op==4'h0)
    ##1 (u_dut.assigned_int_op==4'h0)
    ##1 (u_dut.assigned_int_op==4'h0)
    ##1 (u_dut.assigned_int_op==4'h8 && u_dut.s_rs1==$past(u_dut.s_rs1,6))
    ##1 (u_dut.assigned_int_op==4'h0)
    |=> (u_dut.gp_out_1==$past(u_dut.gp_out_1,6));
  endproperty
  c_loop_start__chip_other_register: assert property (relation_c_loop_start__chip_other_register);

// C_LOOP_END: writing rd must preserve another register r != rd. Replaces plena_isa_scalar.c_loop_end__writeback.
// c3 PASS r; c5 execute with rd != r; c9 PASS r; compare c11 with c5.
// LOAD data may be arbitrary: the property checks destination isolation only.
  property relation_c_loop_end__chip_other_register;
    @(posedge clk) disable iff (rst)
    (u_dut.assigned_int_op==4'h0)
    ##1 (u_dut.assigned_int_op==4'h0)
    ##1 (u_dut.assigned_int_op==4'h0)
    ##1 (u_dut.assigned_int_op==4'h8)
    ##1 (u_dut.assigned_int_op==4'h0)
    ##1 (u_dut.assigned_int_op==4'hd && u_dut.s_rd!=$past(u_dut.s_rs1,2))
    ##1 (u_dut.assigned_int_op==4'h0)
    ##1 (u_dut.assigned_int_op==4'h0)
    ##1 (u_dut.assigned_int_op==4'h0)
    ##1 (u_dut.assigned_int_op==4'h8 && u_dut.s_rs1==$past(u_dut.s_rs1,6))
    ##1 (u_dut.assigned_int_op==4'h0)
    |=> (u_dut.gp_out_1==$past(u_dut.gp_out_1,6));
  endproperty
  c_loop_end__chip_other_register: assert property (relation_c_loop_end__chip_other_register);

  reset_contract_power_on: assume property (@(posedge clk) rst);
endmodule
