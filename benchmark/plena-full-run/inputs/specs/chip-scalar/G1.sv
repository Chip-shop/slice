// Three properties stated on the whole chip (2026-11-15): S_ADD_INT (bug P5, the motivating example of the paper),
// S_LUI_INT (bug P6) and gp0 (bug P7). Authored AFTER the outcomes of the scalar-unit properties of these bugs were
// known (PLENA issues #76, #77, #69); they are not part of the 198 properties of the evaluation.
// The S_ADD_INT property is unchanged since its run of 2026-11-15 (experiment/plena-chip-scalar-1115).
// Scope: only signals declared in the chip top (u_dut.x). No name inside a child instance.
// Wrapper (ports and instance) copied from plena_isa_chip_matrix.sv of manual-rules-1108-v7/nondecoder.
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

  // S_ADD_INT__chip_result: gp_reg<rd> = gp_reg<rs1> + gp_reg<rs2>, observed on the register read-out of the chip
  // Source: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#s_add_int
  // Numeric encoding/timing: frozen RTL 0cb63778.
  //   assigned_int_op: ADD_INT 4'h1, MUL_INT 4'h4, PASS_ADDR 4'h8 (src/definitions/operation.svh:72-79).
  //   A PASS_ADDR issued in cycle t puts gp_reg<rs1> and gp_reg<rs2> on gp_out_1 and gp_out_2 in cycle t+2
  //   (src/scalar_machine/rtl/scalar_machine.sv:376-385). An ADD issued in cycle t writes gp_reg<rd> at the end of t+2.
  //   The chip top has no signal for a register value other than gp_out_1/2/3, so the two operands and the
  //   result are read out with PASS_ADDR.
  property relation_s_add_int__chip_result;
    @(posedge clk) disable iff (rst)
    // t: read gp_reg<rs1> and gp_reg<rs2> out; the instruction before is not a MUL (two cycles, may still write)
    ($past(u_dut.assigned_int_op)!=4'h4 && u_dut.assigned_int_op==4'h8)
    // t+1: any instruction whose destination is neither of these two registers
    ##1 (u_dut.s_rd!=$past(u_dut.s_rs1) && u_dut.s_rd!=$past(u_dut.s_rs2))
    // t+2: S_ADD_INT on the same two registers; the destination is not gp0
    ##1 (u_dut.assigned_int_op==4'h1 && u_dut.s_rs1==$past(u_dut.s_rs1,2) && u_dut.s_rs2==$past(u_dut.s_rs2,2) && u_dut.s_rd!=4'h0)
    // t+3: read gp_reg<rd> out
    ##1 (u_dut.assigned_int_op==4'h8 && u_dut.s_rs1==$past(u_dut.s_rd))
    // t+5: the value read out is the sum of the two values read out in t+2
    |-> ##2 (u_dut.gp_out_1==$past(u_dut.gp_out_1,3) + $past(u_dut.gp_out_2,3));
  endproperty
  s_add_int__chip_result: assert property (relation_s_add_int__chip_result);

  // S_LUI_INT__chip_result: gp_reg<rd> = imm << 12, observed on the register read-out of the chip (bug P6)
  // Source: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#s_lui_int
  // Numeric encoding/timing: frozen RTL 0cb63778 (LUI_INT 4'h5, MUL_INT 4'h4, PASS_ADDR 4'h8).
  //   An S_LUI_INT issued in cycle t writes gp_reg<rd> at the end of t+2; a PASS_ADDR issued in t+1 on the same
  //   register shows the value on gp_out_1 in cycle t+3. s_imm is 22 bits wide, as imm_in of the scalar unit.
  property relation_s_lui_int__chip_result;
    @(posedge clk) disable iff (rst)
    // t: S_LUI_INT; the instruction before is not a MUL (two cycles, may still write); the destination is not gp0
    ($past(u_dut.assigned_int_op)!=4'h4 && u_dut.assigned_int_op==4'h5 && u_dut.s_rd!=4'h0)
    // t+1: read gp_reg<rd> out
    ##1 (u_dut.assigned_int_op==4'h8 && u_dut.s_rs1==$past(u_dut.s_rd))
    // t+3: the value read out is imm << 12
    |-> ##2 (u_dut.gp_out_1==({10'b0,$past(u_dut.s_imm,3)} << 12));
  endproperty
  s_lui_int__chip_result: assert property (relation_s_lui_int__chip_result);

  // GP0__chip_zero: gp0 is always 0, observed on the register read-out of the chip (bug P7)
  // Source: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html (registers: "gp0 is always 0")
  // Numeric encoding/timing: frozen RTL 0cb63778 (PASS_ADDR 4'h8). A PASS_ADDR issued in cycle t shows
  //   gp_reg<rs1> on gp_out_1 in cycle t+2.
  gp0__chip_zero: assert property (@(posedge clk) disable iff (rst)
    (u_dut.assigned_int_op==4'h8 && u_dut.s_rs1==4'h0) |-> ##2 (u_dut.gp_out_1==32'h0));

  // Environment: power-on reset, the same contract as the other PLENA specifications.
  reset_contract_power_on: assume property (@(posedge clk) rst);

endmodule
