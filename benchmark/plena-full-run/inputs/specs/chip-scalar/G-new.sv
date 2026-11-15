// Five new interface requirements authorized 2026-11-15 after excluding SRAM-content rules.
// These are NEW requirements, not rewrites/equivalences of the five excluded old assertions.
// Encoding/timing: frozen RTL 0cb63778, operation.svh:72-85, scalar_machine.sv:310-425.
// Three initial STALL samples drain earlier integer writeback; no SRAM contents observed.
// c3 PASS -> c5 operands; c5 COMP/PASS2 -> c7 outputs.
// Dependent ADD: c5 and c6 issue, c7/c8 writeback, c8 PASS -> c10 result.
module plena_isa_chip_interface_effects(input logic clk, input logic rst, output logic system_break, input logic instr_mem_tl_a_ready_i, output logic instr_mem_tl_a_valid_o, output logic [179:0] instr_mem_tl_a_o, output logic instr_mem_tl_b_ready_o, input logic instr_mem_tl_b_valid_i, input logic [142:0] instr_mem_tl_b_i, input logic instr_mem_tl_c_ready_i, output logic instr_mem_tl_c_valid_o, output logic [175:0] instr_mem_tl_c_o, output logic instr_mem_tl_d_ready_o, input logic instr_mem_tl_d_valid_i, input logic [49:0] instr_mem_tl_d_i, input logic instr_mem_tl_e_ready_i, output logic instr_mem_tl_e_valid_o, output logic instr_mem_tl_e_o, input logic m_out_element_a_ready_i, output logic m_out_element_a_valid_o, output logic [215:0] m_out_element_a_o, output logic m_out_element_b_ready_o, input logic m_out_element_b_valid_i, input logic [142:0] m_out_element_b_i, input logic m_out_element_c_ready_i, output logic m_out_element_c_valid_o, output logic [207:0] m_out_element_c_o, output logic m_out_element_d_ready_o, input logic m_out_element_d_valid_i, input logic [81:0] m_out_element_d_i, input logic m_out_element_e_ready_i, output logic m_out_element_e_valid_o, output logic m_out_element_e_o, input logic m_out_scale_a_ready_i, output logic m_out_scale_a_valid_o, output logic [152:0] m_out_scale_a_o, output logic m_out_scale_b_ready_o, input logic m_out_scale_b_valid_i, input logic [142:0] m_out_scale_b_i, input logic m_out_scale_c_ready_i, output logic m_out_scale_c_valid_o, output logic [151:0] m_out_scale_c_o, output logic m_out_scale_d_ready_o, input logic m_out_scale_d_valid_i, input logic [25:0] m_out_scale_d_i, input logic m_out_scale_e_ready_i, output logic m_out_scale_e_valid_o, output logic m_out_scale_e_o, input logic v_out_element_a_ready_i, output logic v_out_element_a_valid_o, output logic [215:0] v_out_element_a_o, output logic v_out_element_b_ready_o, input logic v_out_element_b_valid_i, input logic [142:0] v_out_element_b_i, input logic v_out_element_c_ready_i, output logic v_out_element_c_valid_o, output logic [207:0] v_out_element_c_o, output logic v_out_element_d_ready_o, input logic v_out_element_d_valid_i, input logic [81:0] v_out_element_d_i, input logic v_out_element_e_ready_i, output logic v_out_element_e_valid_o, output logic v_out_element_e_o, input logic v_out_scale_a_ready_i, output logic v_out_scale_a_valid_o, output logic [152:0] v_out_scale_a_o, output logic v_out_scale_b_ready_o, input logic v_out_scale_b_valid_i, input logic [142:0] v_out_scale_b_i, input logic v_out_scale_c_ready_i, output logic v_out_scale_c_valid_o, output logic [151:0] v_out_scale_c_o, output logic v_out_scale_d_ready_o, input logic v_out_scale_d_valid_i, input logic [25:0] v_out_scale_d_i, input logic v_out_scale_e_ready_i, output logic v_out_scale_e_valid_o, output logic v_out_scale_e_o, output logic [95:0] debug_vsram_data, input logic debug_vsram_en, input logic [31:0] debug_row);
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


// COMP_ADDR publishes gp[rs1]+zero_extend(imm) to the chip address interface, modulo 2^32.
// Source: manual #s_ld_fp/#s_st_fp: FP_MEM[gp_reg<rs1>+imm]; decoder.sv:635-643.
// Category: Memory accesses. Timing: scalar_machine.sv:395-397; int_alu.sv COMP_ADDR
  property relation_comp_addr__chip_effective_address;
    @(posedge clk) disable iff (rst)
    (u_dut.assigned_int_op==4'h0)
    ##1 (u_dut.assigned_int_op==4'h0)
    ##1 (u_dut.assigned_int_op==4'h0)
    ##1 (u_dut.assigned_int_op==4'h8)
    ##1 (u_dut.assigned_int_op==4'h0)
    ##1 (u_dut.assigned_int_op==4'ha && u_dut.s_rs1==$past(u_dut.s_rs1,2))
    ##1 (u_dut.assigned_int_op==4'h0)
    |=> (u_dut.gp_out_1==$past(u_dut.gp_out_1,2)+{10'b0,$past(u_dut.s_imm,2)});
  endproperty
  comp_addr__chip_effective_address: assert property (relation_comp_addr__chip_effective_address);

// PASS_ADDR_2 reads gp[rs1] and gp[rd], consistent with PASS_ADDR ports 1 and 3.
// Source: scalar_machine.sv:385-394,423-425; RTL comment: port 2 reads rd for PASS_ADDR_2
  property relation_pass_addr_2__chip_reads;
    @(posedge clk) disable iff (rst)
    (u_dut.assigned_int_op==4'h0)
    ##1 (u_dut.assigned_int_op==4'h0)
    ##1 (u_dut.assigned_int_op==4'h0)
    ##1 (u_dut.assigned_int_op==4'h8)
    ##1 (u_dut.assigned_int_op==4'h0)
    ##1 (u_dut.assigned_int_op==4'h9 && u_dut.s_rs1==$past(u_dut.s_rs1,2) && u_dut.s_rd==$past(u_dut.s_rd,2))
    ##1 (u_dut.assigned_int_op==4'h0)
    |=> (u_dut.gp_out_1==$past(u_dut.gp_out_1,2) && u_dut.gp_out_2==$past(u_dut.gp_out_3,2));
  endproperty
  pass_addr_2__chip_reads: assert property (relation_pass_addr_2__chip_reads);

// COMP_ADDR_2 publishes gp[rs1]+zero_extend(imm) on the address output, modulo 2^32.
// Source: manual #s_map_v_fp: Vector_SRAM[gp_reg<rd>] = FP_MEM[gp_reg<rs1>+imm]; decoder.sv:645-652.
// Category: Memory accesses. First output is gp_reg<rs1>+imm; timing: scalar_machine.sv:398-401,423-425.
  property relation_comp_addr_2__chip_address;
    @(posedge clk) disable iff (rst)
    (u_dut.assigned_int_op==4'h0)
    ##1 (u_dut.assigned_int_op==4'h0)
    ##1 (u_dut.assigned_int_op==4'h0)
    ##1 (u_dut.assigned_int_op==4'h8)
    ##1 (u_dut.assigned_int_op==4'h0)
    ##1 (u_dut.assigned_int_op==4'hb && u_dut.s_rs1==$past(u_dut.s_rs1,2) && u_dut.s_rs2==$past(u_dut.s_rs2,2))
    ##1 (u_dut.assigned_int_op==4'h0)
    |=> (u_dut.gp_out_1==$past(u_dut.gp_out_1,2)+{10'b0,$past(u_dut.s_imm,2)});
  endproperty
  comp_addr_2__chip_address: assert property (relation_comp_addr_2__chip_address);

// COMP_ADDR_2 publishes the documented gp[rd] read value on its second output.
// Source: manual #s_map_v_fp: Vector_SRAM[gp_reg<rd>] = FP_MEM[gp_reg<rs1>+imm]; decoder.sv:645-652.
// Category: Memory accesses. Second output is gp_reg<rd>.
  property relation_comp_addr_2__chip_data;
    @(posedge clk) disable iff (rst)
    (u_dut.assigned_int_op==4'h0)
    ##1 (u_dut.assigned_int_op==4'h0)
    ##1 (u_dut.assigned_int_op==4'h0)
    ##1 (u_dut.assigned_int_op==4'h8)
    ##1 (u_dut.assigned_int_op==4'h0)
    ##1 (u_dut.assigned_int_op==4'hb && u_dut.s_rs1==$past(u_dut.s_rs1,2) && u_dut.s_rd==$past(u_dut.s_rd,2))
    ##1 (u_dut.assigned_int_op==4'h0)
    |=> (u_dut.gp_out_2==$past(u_dut.gp_out_3,2));
  endproperty
  comp_addr_2__chip_data: assert property (relation_comp_addr_2__chip_data);

// Two consecutive dependent ADDs implement (a+b)+b; the second consumes the first result through forwarding.
// Source: manual #s_add_int; scalar_machine.sv:310-335 level-1 forwarding,343-389 result/writeback timing
  property relation_s_add_int__chip_dependent_forwarding;
    @(posedge clk) disable iff (rst)
    (u_dut.assigned_int_op==4'h0)
    ##1 (u_dut.assigned_int_op==4'h0)
    ##1 (u_dut.assigned_int_op==4'h0)
    ##1 (u_dut.assigned_int_op==4'h8)
    ##1 (u_dut.assigned_int_op==4'h0)
    ##1 (u_dut.assigned_int_op==4'h1 && u_dut.s_rs1==$past(u_dut.s_rs1,2) && u_dut.s_rs2==$past(u_dut.s_rs2,2) && u_dut.s_rd!=0 && u_dut.s_rd!=u_dut.s_rs2)
    ##1 (u_dut.assigned_int_op==4'h1 && u_dut.s_rs1==$past(u_dut.s_rd) && u_dut.s_rs2==$past(u_dut.s_rs2) && u_dut.s_rd!=0)
    ##1 (u_dut.assigned_int_op==4'h0)
    ##1 (u_dut.assigned_int_op==4'h8 && u_dut.s_rs1==$past(u_dut.s_rd,2))
    ##1 (u_dut.assigned_int_op==4'h0)
    |=> (u_dut.gp_out_1==$past(u_dut.gp_out_1,5)+$past(u_dut.gp_out_2,5)+$past(u_dut.gp_out_2,5));
  endproperty
  s_add_int__chip_dependent_forwarding: assert property (relation_s_add_int__chip_dependent_forwarding);

  reset_contract_power_on: assume property (@(posedge clk) rst);
endmodule
