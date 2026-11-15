module plena_isa_chip_scalar(input logic clk, input logic rst, output logic system_break, input logic instr_mem_tl_a_ready_i, output logic instr_mem_tl_a_valid_o, output logic [179:0] instr_mem_tl_a_o, output logic instr_mem_tl_b_ready_o, input logic instr_mem_tl_b_valid_i, input logic [142:0] instr_mem_tl_b_i, input logic instr_mem_tl_c_ready_i, output logic instr_mem_tl_c_valid_o, output logic [175:0] instr_mem_tl_c_o, output logic instr_mem_tl_d_ready_o, input logic instr_mem_tl_d_valid_i, input logic [49:0] instr_mem_tl_d_i, input logic instr_mem_tl_e_ready_i, output logic instr_mem_tl_e_valid_o, output logic instr_mem_tl_e_o, input logic m_out_element_a_ready_i, output logic m_out_element_a_valid_o, output logic [215:0] m_out_element_a_o, output logic m_out_element_b_ready_o, input logic m_out_element_b_valid_i, input logic [142:0] m_out_element_b_i, input logic m_out_element_c_ready_i, output logic m_out_element_c_valid_o, output logic [207:0] m_out_element_c_o, output logic m_out_element_d_ready_o, input logic m_out_element_d_valid_i, input logic [81:0] m_out_element_d_i, input logic m_out_element_e_ready_i, output logic m_out_element_e_valid_o, output logic m_out_element_e_o, input logic m_out_scale_a_ready_i, output logic m_out_scale_a_valid_o, output logic [152:0] m_out_scale_a_o, output logic m_out_scale_b_ready_o, input logic m_out_scale_b_valid_i, input logic [142:0] m_out_scale_b_i, input logic m_out_scale_c_ready_i, output logic m_out_scale_c_valid_o, output logic [151:0] m_out_scale_c_o, output logic m_out_scale_d_ready_o, input logic m_out_scale_d_valid_i, input logic [25:0] m_out_scale_d_i, input logic m_out_scale_e_ready_i, output logic m_out_scale_e_valid_o, output logic m_out_scale_e_o, input logic v_out_element_a_ready_i, output logic v_out_element_a_valid_o, output logic [215:0] v_out_element_a_o, output logic v_out_element_b_ready_o, input logic v_out_element_b_valid_i, input logic [142:0] v_out_element_b_i, input logic v_out_element_c_ready_i, output logic v_out_element_c_valid_o, output logic [207:0] v_out_element_c_o, output logic v_out_element_d_ready_o, input logic v_out_element_d_valid_i, input logic [81:0] v_out_element_d_i, input logic v_out_element_e_ready_i, output logic v_out_element_e_valid_o, output logic v_out_element_e_o, input logic v_out_scale_a_ready_i, output logic v_out_scale_a_valid_o, output logic [152:0] v_out_scale_a_o, output logic v_out_scale_b_ready_o, input logic v_out_scale_b_valid_i, input logic [142:0] v_out_scale_b_i, input logic v_out_scale_c_ready_i, output logic v_out_scale_c_valid_o, output logic [151:0] v_out_scale_c_o, output logic v_out_scale_d_ready_o, input logic v_out_scale_d_valid_i, input logic [25:0] v_out_scale_d_i, input logic v_out_scale_e_ready_i, output logic v_out_scale_e_valid_o, output logic v_out_scale_e_o, output logic [95:0] debug_vsram_data, input logic debug_vsram_en, input logic [31:0] debug_row);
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

  // ---------------------------------------------------------------------------------------------------------
  // Second batch (2026-11-15): the other instructions of the integer ALU, in the same style. Timing: frozen RTL
  // 0cb63778, src/scalar_machine/rtl/scalar_machine.sv:343-411 and int_alu.sv. assigned_int_op: ADD_INT 4'h1,
  // ADDI_INT 4'h2, SUB_INT 4'h3, MUL_INT 4'h4, LUI_INT 4'h5, PASS_ADDR 4'h8, LOOP_INIT 4'hc, LOOP_DEC 4'hd,
  // STALL_S_INT 4'h0.
  // ---------------------------------------------------------------------------------------------------------

  // S_ADDI_INT__chip_result: gp_reg<rd> = gp_reg<rs1> + imm
  // Source: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#s_addi_int
  property relation_s_addi_int__chip_result;
    @(posedge clk) disable iff (rst)
    // t: read gp_reg<rs1> out; the instruction before is not a MUL
    ($past(u_dut.assigned_int_op)!=4'h4 && u_dut.assigned_int_op==4'h8)
    // t+1: any instruction whose destination is not this register
    ##1 (u_dut.s_rd!=$past(u_dut.s_rs1))
    // t+2: S_ADDI_INT on the same register; the destination is not gp0
    ##1 (u_dut.assigned_int_op==4'h2 && u_dut.s_rs1==$past(u_dut.s_rs1,2) && u_dut.s_rd!=4'h0)
    // t+3: read gp_reg<rd> out
    ##1 (u_dut.assigned_int_op==4'h8 && u_dut.s_rs1==$past(u_dut.s_rd))
    // t+5: the value read out is the value read out in t+2 plus imm
    |-> ##2 (u_dut.gp_out_1==$past(u_dut.gp_out_1,3) + {10'b0,$past(u_dut.s_imm,3)});
  endproperty
  s_addi_int__chip_result: assert property (relation_s_addi_int__chip_result);

  // S_SUB_INT__chip_result: gp_reg<rd> = gp_reg<rs1> - gp_reg<rs2>
  // Source: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#s_sub_int
  property relation_s_sub_int__chip_result;
    @(posedge clk) disable iff (rst)
    // t: read gp_reg<rs1> and gp_reg<rs2> out; the instruction before is not a MUL
    ($past(u_dut.assigned_int_op)!=4'h4 && u_dut.assigned_int_op==4'h8)
    // t+1: any instruction whose destination is neither of these two registers
    ##1 (u_dut.s_rd!=$past(u_dut.s_rs1) && u_dut.s_rd!=$past(u_dut.s_rs2))
    // t+2: S_SUB_INT on the same two registers; the destination is not gp0
    ##1 (u_dut.assigned_int_op==4'h3 && u_dut.s_rs1==$past(u_dut.s_rs1,2) && u_dut.s_rs2==$past(u_dut.s_rs2,2) && u_dut.s_rd!=4'h0)
    // t+3: read gp_reg<rd> out
    ##1 (u_dut.assigned_int_op==4'h8 && u_dut.s_rs1==$past(u_dut.s_rd))
    // t+5: the value read out is the difference of the two values read out in t+2
    |-> ##2 (u_dut.gp_out_1==$past(u_dut.gp_out_1,3) - $past(u_dut.gp_out_2,3));
  endproperty
  s_sub_int__chip_result: assert property (relation_s_sub_int__chip_result);

  // S_MUL_INT__chip_result: gp_reg<rd> = gp_reg<rs1> * gp_reg<rs2>
  // Source: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#s_mul_int
  // The multiplier takes two cycles and the ALU has one result register, so the slot after the MUL is empty
  // (STALL_S_INT). The product is written at the end of the third cycle after the MUL.
  property relation_s_mul_int__chip_result;
    @(posedge clk) disable iff (rst)
    // t: read gp_reg<rs1> and gp_reg<rs2> out; the instruction before is not a MUL
    ($past(u_dut.assigned_int_op)!=4'h4 && u_dut.assigned_int_op==4'h8)
    // t+1: any instruction that is not a MUL and whose destination is neither of these two registers
    ##1 (u_dut.assigned_int_op!=4'h4 && u_dut.s_rd!=$past(u_dut.s_rs1) && u_dut.s_rd!=$past(u_dut.s_rs2))
    // t+2: S_MUL_INT on the same two registers; the destination is not gp0
    ##1 (u_dut.assigned_int_op==4'h4 && u_dut.s_rs1==$past(u_dut.s_rs1,2) && u_dut.s_rs2==$past(u_dut.s_rs2,2) && u_dut.s_rd!=4'h0)
    // t+3: an empty slot
    ##1 (u_dut.assigned_int_op==4'h0)
    // t+4: read gp_reg<rd> of the MUL out
    ##1 (u_dut.assigned_int_op==4'h8 && u_dut.s_rs1==$past(u_dut.s_rd,2))
    // t+6: the value read out is the product of the two values read out in t+2
    |-> ##2 (u_dut.gp_out_1==$past(u_dut.gp_out_1,4) * $past(u_dut.gp_out_2,4));
  endproperty
  s_mul_int__chip_result: assert property (relation_s_mul_int__chip_result);

  // C_LOOP_START__chip_result: gp_reg<rd> holds the iteration count imm
  // Source: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#c_loop_start
  property relation_c_loop_start__chip_result;
    @(posedge clk) disable iff (rst)
    // t: C_LOOP_START; the instruction before is not a MUL; the destination is not gp0
    ($past(u_dut.assigned_int_op)!=4'h4 && u_dut.assigned_int_op==4'hc && u_dut.s_rd!=4'h0)
    // t+1: read gp_reg<rd> out
    ##1 (u_dut.assigned_int_op==4'h8 && u_dut.s_rs1==$past(u_dut.s_rd))
    // t+3: the value read out is imm
    |-> ##2 (u_dut.gp_out_1=={10'b0,$past(u_dut.s_imm,3)});
  endproperty
  c_loop_start__chip_result: assert property (relation_c_loop_start__chip_result);

  // C_LOOP_END__chip_result: if the loop counter is greater than 0, it is decremented
  // Source: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#c_loop_end
  // The scalar unit reads the counter through rs1 and writes it through rd (as in plena_isa_scalar.sv,
  // c_loop_end__result and c_loop_end__writeback).
  property relation_c_loop_end__chip_result;
    @(posedge clk) disable iff (rst)
    // t: read gp_reg<rs1> out; the instruction before is not a MUL
    ($past(u_dut.assigned_int_op)!=4'h4 && u_dut.assigned_int_op==4'h8)
    // t+1: any instruction whose destination is not this register
    ##1 (u_dut.s_rd!=$past(u_dut.s_rs1))
    // t+2: C_LOOP_END on the same register, whose value (read out in this cycle) is greater than 0
    ##1 (u_dut.assigned_int_op==4'hd && u_dut.s_rs1==$past(u_dut.s_rs1,2) && u_dut.gp_out_1>32'd0 && u_dut.s_rd!=4'h0)
    // t+3: read gp_reg<rd> out
    ##1 (u_dut.assigned_int_op==4'h8 && u_dut.s_rs1==$past(u_dut.s_rd))
    // t+5: the value read out is the value read out in t+2 minus 1
    |-> ##2 (u_dut.gp_out_1==$past(u_dut.gp_out_1,3) - 32'd1);
  endproperty
  c_loop_end__chip_result: assert property (relation_c_loop_end__chip_result);

  // Environment: power-on reset, the same contract as the other PLENA specifications.
  reset_contract_power_on: assume property (@(posedge clk) rst);

endmodule
