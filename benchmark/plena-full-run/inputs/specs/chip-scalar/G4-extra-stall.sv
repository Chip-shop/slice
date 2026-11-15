// Correction 2 (2026-11-15): constrain only the history prefix since reset.
// Chip input contract: decoder never emits ST_IN_FP (B) or MV_FP (C).
// pipeline_control.sv:89-94,176 blocks a following compute (1..7) or LD_OUT_FP (9)
// while fp_stall_req is high or the preceding operation is a compute.
// The existing sequence, including its three-sample LOAD drain, is unchanged.
// No assume added; FP references remain RTL-derived and N=8-specific where noted.
// G4-extra: FP register side effects
// ISA: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html
// Timing/fields: frozen RTL 0cb63778, scalar_machine.sv:87-281,310-459.
// Initial reset is the only assume. All protocol restrictions are antecedents.
// A non-target register is selected by a read address, not fixed to an index;
// the property therefore applies to every distinct register selected this way.
// These are observable architectural effects, not equivalences to hidden wires.
module plena_isa_chip_fp_preserve(input logic clk, input logic rst, output logic system_break, input logic instr_mem_tl_a_ready_i, output logic instr_mem_tl_a_valid_o, output logic [179:0] instr_mem_tl_a_o, output logic instr_mem_tl_b_ready_o, input logic instr_mem_tl_b_valid_i, input logic [142:0] instr_mem_tl_b_i, input logic instr_mem_tl_c_ready_i, output logic instr_mem_tl_c_valid_o, output logic [175:0] instr_mem_tl_c_o, output logic instr_mem_tl_d_ready_o, input logic instr_mem_tl_d_valid_i, input logic [49:0] instr_mem_tl_d_i, input logic instr_mem_tl_e_ready_i, output logic instr_mem_tl_e_valid_o, output logic instr_mem_tl_e_o, input logic m_out_element_a_ready_i, output logic m_out_element_a_valid_o, output logic [215:0] m_out_element_a_o, output logic m_out_element_b_ready_o, input logic m_out_element_b_valid_i, input logic [142:0] m_out_element_b_i, input logic m_out_element_c_ready_i, output logic m_out_element_c_valid_o, output logic [207:0] m_out_element_c_o, output logic m_out_element_d_ready_o, input logic m_out_element_d_valid_i, input logic [81:0] m_out_element_d_i, input logic m_out_element_e_ready_i, output logic m_out_element_e_valid_o, output logic m_out_element_e_o, input logic m_out_scale_a_ready_i, output logic m_out_scale_a_valid_o, output logic [152:0] m_out_scale_a_o, output logic m_out_scale_b_ready_o, input logic m_out_scale_b_valid_i, input logic [142:0] m_out_scale_b_i, input logic m_out_scale_c_ready_i, output logic m_out_scale_c_valid_o, output logic [151:0] m_out_scale_c_o, output logic m_out_scale_d_ready_o, input logic m_out_scale_d_valid_i, input logic [25:0] m_out_scale_d_i, input logic m_out_scale_e_ready_i, output logic m_out_scale_e_valid_o, output logic m_out_scale_e_o, input logic v_out_element_a_ready_i, output logic v_out_element_a_valid_o, output logic [215:0] v_out_element_a_o, output logic v_out_element_b_ready_o, input logic v_out_element_b_valid_i, input logic [142:0] v_out_element_b_i, input logic v_out_element_c_ready_i, output logic v_out_element_c_valid_o, output logic [207:0] v_out_element_c_o, output logic v_out_element_d_ready_o, input logic v_out_element_d_valid_i, input logic [81:0] v_out_element_d_i, input logic v_out_element_e_ready_i, output logic v_out_element_e_valid_o, output logic v_out_element_e_o, input logic v_out_scale_a_ready_i, output logic v_out_scale_a_valid_o, output logic [152:0] v_out_scale_a_o, output logic v_out_scale_b_ready_o, input logic v_out_scale_b_valid_i, input logic [142:0] v_out_scale_b_i, input logic v_out_scale_c_ready_i, output logic v_out_scale_c_valid_o, output logic [151:0] v_out_scale_c_o, output logic v_out_scale_d_ready_o, input logic v_out_scale_d_valid_i, input logic [25:0] v_out_scale_d_i, input logic v_out_scale_e_ready_i, output logic v_out_scale_e_valid_o, output logic v_out_scale_e_o, output logic [95:0] debug_vsram_data, input logic debug_vsram_en, input logic [31:0] debug_row);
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


// S_ADD_FP: only fpd may change; another selected FP register r != fpd is preserved.
// Replaces plena_isa_scalar.s_add_fp__fp_destination. This rule has no FP numerical reference function.
// Read r at c0/c1; issue c2; read r at c11/c12; compare c13.
  property relation_s_add_fp__chip_other_register;
    @(posedge clk) disable iff (rst)
    ($past(rst) && ((u_dut.exe_stage_op[143:140]!=4'hb && u_dut.exe_stage_op[143:140]!=4'hc) && !((u_dut.stall_req_from_fp || $past((u_dut.exe_stage_op[143:140]>=4'h1 && u_dut.exe_stage_op[143:140]<=4'h7))) && ((u_dut.exe_stage_op[143:140]>=4'h1 && u_dut.exe_stage_op[143:140]<=4'h7) || u_dut.exe_stage_op[143:140]==4'h9))))
    ##1 ((u_dut.exe_stage_op[143:140]!=4'hb && u_dut.exe_stage_op[143:140]!=4'hc) && !((u_dut.stall_req_from_fp || $past((u_dut.exe_stage_op[143:140]>=4'h1 && u_dut.exe_stage_op[143:140]<=4'h7))) && ((u_dut.exe_stage_op[143:140]>=4'h1 && u_dut.exe_stage_op[143:140]<=4'h7) || u_dut.exe_stage_op[143:140]==4'h9)))[*0:$]
    ##1 (u_dut.exe_stage_op[143:140]==4'h0 && !u_dut.v_s_out_valid)
    ##1 (u_dut.exe_stage_op[143:140]==4'h0 && !u_dut.v_s_out_valid)
    ##1 (u_dut.exe_stage_op[143:140]==4'h0 && !u_dut.v_s_out_valid)
    ##1 (u_dut.exe_stage_op[143:140]==4'h9 && !u_dut.v_s_out_valid && !u_dut.stall_req_from_fp && !u_dut.fp_sram_stall_req)
    ##1 (u_dut.exe_stage_op[143:140]==4'h9 && !u_dut.v_s_out_valid && u_dut.exe_stage_op[127:125]==$past(u_dut.exe_stage_op[127:125]))
    ##1 (u_dut.exe_stage_op[143:140]==4'h1 && u_dut.exe_stage_op[124:122]!=$past(u_dut.exe_stage_op[127:125],2) && !u_dut.v_s_out_valid && !u_dut.stall_req_from_fp)
    ##1 (u_dut.exe_stage_op[143:140]==4'h0 && !u_dut.v_s_out_valid && $stable(u_dut.exe_stage_op[130:128]) && $stable(u_dut.exe_stage_op[127:125]))
    ##1 (u_dut.exe_stage_op[143:140]==4'h0 && !u_dut.v_s_out_valid && $stable(u_dut.exe_stage_op[130:128]) && $stable(u_dut.exe_stage_op[127:125]))
    ##1 (u_dut.exe_stage_op[143:140]==4'h0 && !u_dut.v_s_out_valid && $stable(u_dut.exe_stage_op[130:128]) && $stable(u_dut.exe_stage_op[127:125]))
    ##1 (u_dut.exe_stage_op[143:140]==4'h0 && !u_dut.v_s_out_valid && $stable(u_dut.exe_stage_op[130:128]) && $stable(u_dut.exe_stage_op[127:125]))
    ##1 (u_dut.exe_stage_op[143:140]==4'h0 && !u_dut.v_s_out_valid && $stable(u_dut.exe_stage_op[130:128]) && $stable(u_dut.exe_stage_op[127:125]))
    ##1 (u_dut.exe_stage_op[143:140]==4'h0 && !u_dut.v_s_out_valid && $stable(u_dut.exe_stage_op[130:128]) && $stable(u_dut.exe_stage_op[127:125]))
    ##1 (u_dut.exe_stage_op[143:140]==4'h0 && !u_dut.v_s_out_valid && $stable(u_dut.exe_stage_op[130:128]) && $stable(u_dut.exe_stage_op[127:125]))
    ##1 (u_dut.exe_stage_op[143:140]==4'h0 && !u_dut.v_s_out_valid && $stable(u_dut.exe_stage_op[130:128]) && $stable(u_dut.exe_stage_op[127:125]))
    ##1 (u_dut.exe_stage_op[143:140]==4'h9 && !u_dut.v_s_out_valid && u_dut.exe_stage_op[127:125]==$past(u_dut.exe_stage_op[127:125],11))
    ##1 (u_dut.exe_stage_op[143:140]==4'h9 && !u_dut.v_s_out_valid && u_dut.exe_stage_op[127:125]==$past(u_dut.exe_stage_op[127:125]))
    |=> (u_dut.fp_s_in==$past(u_dut.fp_s_in,11));
  endproperty
  s_add_fp__chip_other_register: assert property (relation_s_add_fp__chip_other_register);

// S_SUB_FP: only fpd may change; another selected FP register r != fpd is preserved.
// Replaces plena_isa_scalar.s_sub_fp__fp_destination. This rule has no FP numerical reference function.
// Read r at c0/c1; issue c2; read r at c11/c12; compare c13.
  property relation_s_sub_fp__chip_other_register;
    @(posedge clk) disable iff (rst)
    ($past(rst) && ((u_dut.exe_stage_op[143:140]!=4'hb && u_dut.exe_stage_op[143:140]!=4'hc) && !((u_dut.stall_req_from_fp || $past((u_dut.exe_stage_op[143:140]>=4'h1 && u_dut.exe_stage_op[143:140]<=4'h7))) && ((u_dut.exe_stage_op[143:140]>=4'h1 && u_dut.exe_stage_op[143:140]<=4'h7) || u_dut.exe_stage_op[143:140]==4'h9))))
    ##1 ((u_dut.exe_stage_op[143:140]!=4'hb && u_dut.exe_stage_op[143:140]!=4'hc) && !((u_dut.stall_req_from_fp || $past((u_dut.exe_stage_op[143:140]>=4'h1 && u_dut.exe_stage_op[143:140]<=4'h7))) && ((u_dut.exe_stage_op[143:140]>=4'h1 && u_dut.exe_stage_op[143:140]<=4'h7) || u_dut.exe_stage_op[143:140]==4'h9)))[*0:$]
    ##1 (u_dut.exe_stage_op[143:140]==4'h0 && !u_dut.v_s_out_valid)
    ##1 (u_dut.exe_stage_op[143:140]==4'h0 && !u_dut.v_s_out_valid)
    ##1 (u_dut.exe_stage_op[143:140]==4'h0 && !u_dut.v_s_out_valid)
    ##1 (u_dut.exe_stage_op[143:140]==4'h9 && !u_dut.v_s_out_valid && !u_dut.stall_req_from_fp && !u_dut.fp_sram_stall_req)
    ##1 (u_dut.exe_stage_op[143:140]==4'h9 && !u_dut.v_s_out_valid && u_dut.exe_stage_op[127:125]==$past(u_dut.exe_stage_op[127:125]))
    ##1 (u_dut.exe_stage_op[143:140]==4'h2 && u_dut.exe_stage_op[124:122]!=$past(u_dut.exe_stage_op[127:125],2) && !u_dut.v_s_out_valid && !u_dut.stall_req_from_fp)
    ##1 (u_dut.exe_stage_op[143:140]==4'h0 && !u_dut.v_s_out_valid && $stable(u_dut.exe_stage_op[130:128]) && $stable(u_dut.exe_stage_op[127:125]))
    ##1 (u_dut.exe_stage_op[143:140]==4'h0 && !u_dut.v_s_out_valid && $stable(u_dut.exe_stage_op[130:128]) && $stable(u_dut.exe_stage_op[127:125]))
    ##1 (u_dut.exe_stage_op[143:140]==4'h0 && !u_dut.v_s_out_valid && $stable(u_dut.exe_stage_op[130:128]) && $stable(u_dut.exe_stage_op[127:125]))
    ##1 (u_dut.exe_stage_op[143:140]==4'h0 && !u_dut.v_s_out_valid && $stable(u_dut.exe_stage_op[130:128]) && $stable(u_dut.exe_stage_op[127:125]))
    ##1 (u_dut.exe_stage_op[143:140]==4'h0 && !u_dut.v_s_out_valid && $stable(u_dut.exe_stage_op[130:128]) && $stable(u_dut.exe_stage_op[127:125]))
    ##1 (u_dut.exe_stage_op[143:140]==4'h0 && !u_dut.v_s_out_valid && $stable(u_dut.exe_stage_op[130:128]) && $stable(u_dut.exe_stage_op[127:125]))
    ##1 (u_dut.exe_stage_op[143:140]==4'h0 && !u_dut.v_s_out_valid && $stable(u_dut.exe_stage_op[130:128]) && $stable(u_dut.exe_stage_op[127:125]))
    ##1 (u_dut.exe_stage_op[143:140]==4'h0 && !u_dut.v_s_out_valid && $stable(u_dut.exe_stage_op[130:128]) && $stable(u_dut.exe_stage_op[127:125]))
    ##1 (u_dut.exe_stage_op[143:140]==4'h9 && !u_dut.v_s_out_valid && u_dut.exe_stage_op[127:125]==$past(u_dut.exe_stage_op[127:125],11))
    ##1 (u_dut.exe_stage_op[143:140]==4'h9 && !u_dut.v_s_out_valid && u_dut.exe_stage_op[127:125]==$past(u_dut.exe_stage_op[127:125]))
    |=> (u_dut.fp_s_in==$past(u_dut.fp_s_in,11));
  endproperty
  s_sub_fp__chip_other_register: assert property (relation_s_sub_fp__chip_other_register);

// S_MAX_FP: only fpd may change; another selected FP register r != fpd is preserved.
// Replaces plena_isa_scalar.s_max_fp__fp_destination. This rule has no FP numerical reference function.
// Read r at c0/c1; issue c2; read r at c5/c6; compare c7.
  property relation_s_max_fp__chip_other_register;
    @(posedge clk) disable iff (rst)
    ($past(rst) && ((u_dut.exe_stage_op[143:140]!=4'hb && u_dut.exe_stage_op[143:140]!=4'hc) && !((u_dut.stall_req_from_fp || $past((u_dut.exe_stage_op[143:140]>=4'h1 && u_dut.exe_stage_op[143:140]<=4'h7))) && ((u_dut.exe_stage_op[143:140]>=4'h1 && u_dut.exe_stage_op[143:140]<=4'h7) || u_dut.exe_stage_op[143:140]==4'h9))))
    ##1 ((u_dut.exe_stage_op[143:140]!=4'hb && u_dut.exe_stage_op[143:140]!=4'hc) && !((u_dut.stall_req_from_fp || $past((u_dut.exe_stage_op[143:140]>=4'h1 && u_dut.exe_stage_op[143:140]<=4'h7))) && ((u_dut.exe_stage_op[143:140]>=4'h1 && u_dut.exe_stage_op[143:140]<=4'h7) || u_dut.exe_stage_op[143:140]==4'h9)))[*0:$]
    ##1 (u_dut.exe_stage_op[143:140]==4'h0 && !u_dut.v_s_out_valid)
    ##1 (u_dut.exe_stage_op[143:140]==4'h0 && !u_dut.v_s_out_valid)
    ##1 (u_dut.exe_stage_op[143:140]==4'h0 && !u_dut.v_s_out_valid)
    ##1 (u_dut.exe_stage_op[143:140]==4'h9 && !u_dut.v_s_out_valid && !u_dut.stall_req_from_fp && !u_dut.fp_sram_stall_req)
    ##1 (u_dut.exe_stage_op[143:140]==4'h9 && !u_dut.v_s_out_valid && u_dut.exe_stage_op[127:125]==$past(u_dut.exe_stage_op[127:125]))
    ##1 (u_dut.exe_stage_op[143:140]==4'h3 && u_dut.exe_stage_op[124:122]!=$past(u_dut.exe_stage_op[127:125],2) && !u_dut.v_s_out_valid && !u_dut.stall_req_from_fp)
    ##1 (u_dut.exe_stage_op[143:140]==4'h0 && !u_dut.v_s_out_valid && $stable(u_dut.exe_stage_op[130:128]) && $stable(u_dut.exe_stage_op[127:125]))
    ##1 (u_dut.exe_stage_op[143:140]==4'h0 && !u_dut.v_s_out_valid && $stable(u_dut.exe_stage_op[130:128]) && $stable(u_dut.exe_stage_op[127:125]))
    ##1 (u_dut.exe_stage_op[143:140]==4'h9 && !u_dut.v_s_out_valid && u_dut.exe_stage_op[127:125]==$past(u_dut.exe_stage_op[127:125],5))
    ##1 (u_dut.exe_stage_op[143:140]==4'h9 && !u_dut.v_s_out_valid && u_dut.exe_stage_op[127:125]==$past(u_dut.exe_stage_op[127:125]))
    |=> (u_dut.fp_s_in==$past(u_dut.fp_s_in,5));
  endproperty
  s_max_fp__chip_other_register: assert property (relation_s_max_fp__chip_other_register);

// S_MUL_FP: only fpd may change; another selected FP register r != fpd is preserved.
// Replaces plena_isa_scalar.s_mul_fp__fp_destination. This rule has no FP numerical reference function.
// Read r at c0/c1; issue c2; read r at c9/c10; compare c11.
  property relation_s_mul_fp__chip_other_register;
    @(posedge clk) disable iff (rst)
    ($past(rst) && ((u_dut.exe_stage_op[143:140]!=4'hb && u_dut.exe_stage_op[143:140]!=4'hc) && !((u_dut.stall_req_from_fp || $past((u_dut.exe_stage_op[143:140]>=4'h1 && u_dut.exe_stage_op[143:140]<=4'h7))) && ((u_dut.exe_stage_op[143:140]>=4'h1 && u_dut.exe_stage_op[143:140]<=4'h7) || u_dut.exe_stage_op[143:140]==4'h9))))
    ##1 ((u_dut.exe_stage_op[143:140]!=4'hb && u_dut.exe_stage_op[143:140]!=4'hc) && !((u_dut.stall_req_from_fp || $past((u_dut.exe_stage_op[143:140]>=4'h1 && u_dut.exe_stage_op[143:140]<=4'h7))) && ((u_dut.exe_stage_op[143:140]>=4'h1 && u_dut.exe_stage_op[143:140]<=4'h7) || u_dut.exe_stage_op[143:140]==4'h9)))[*0:$]
    ##1 (u_dut.exe_stage_op[143:140]==4'h0 && !u_dut.v_s_out_valid)
    ##1 (u_dut.exe_stage_op[143:140]==4'h0 && !u_dut.v_s_out_valid)
    ##1 (u_dut.exe_stage_op[143:140]==4'h0 && !u_dut.v_s_out_valid)
    ##1 (u_dut.exe_stage_op[143:140]==4'h9 && !u_dut.v_s_out_valid && !u_dut.stall_req_from_fp && !u_dut.fp_sram_stall_req)
    ##1 (u_dut.exe_stage_op[143:140]==4'h9 && !u_dut.v_s_out_valid && u_dut.exe_stage_op[127:125]==$past(u_dut.exe_stage_op[127:125]))
    ##1 (u_dut.exe_stage_op[143:140]==4'h4 && u_dut.exe_stage_op[124:122]!=$past(u_dut.exe_stage_op[127:125],2) && !u_dut.v_s_out_valid && !u_dut.stall_req_from_fp)
    ##1 (u_dut.exe_stage_op[143:140]==4'h0 && !u_dut.v_s_out_valid && $stable(u_dut.exe_stage_op[130:128]) && $stable(u_dut.exe_stage_op[127:125]))
    ##1 (u_dut.exe_stage_op[143:140]==4'h0 && !u_dut.v_s_out_valid && $stable(u_dut.exe_stage_op[130:128]) && $stable(u_dut.exe_stage_op[127:125]))
    ##1 (u_dut.exe_stage_op[143:140]==4'h0 && !u_dut.v_s_out_valid && $stable(u_dut.exe_stage_op[130:128]) && $stable(u_dut.exe_stage_op[127:125]))
    ##1 (u_dut.exe_stage_op[143:140]==4'h0 && !u_dut.v_s_out_valid && $stable(u_dut.exe_stage_op[130:128]) && $stable(u_dut.exe_stage_op[127:125]))
    ##1 (u_dut.exe_stage_op[143:140]==4'h0 && !u_dut.v_s_out_valid && $stable(u_dut.exe_stage_op[130:128]) && $stable(u_dut.exe_stage_op[127:125]))
    ##1 (u_dut.exe_stage_op[143:140]==4'h0 && !u_dut.v_s_out_valid && $stable(u_dut.exe_stage_op[130:128]) && $stable(u_dut.exe_stage_op[127:125]))
    ##1 (u_dut.exe_stage_op[143:140]==4'h9 && !u_dut.v_s_out_valid && u_dut.exe_stage_op[127:125]==$past(u_dut.exe_stage_op[127:125],9))
    ##1 (u_dut.exe_stage_op[143:140]==4'h9 && !u_dut.v_s_out_valid && u_dut.exe_stage_op[127:125]==$past(u_dut.exe_stage_op[127:125]))
    |=> (u_dut.fp_s_in==$past(u_dut.fp_s_in,9));
  endproperty
  s_mul_fp__chip_other_register: assert property (relation_s_mul_fp__chip_other_register);

// S_EXP_FP: only fpd may change; another selected FP register r != fpd is preserved.
// Replaces plena_isa_scalar.s_exp_fp__fp_destination. This rule has no FP numerical reference function.
// Read r at c0/c1; issue c2; read r at c22/c23; compare c24.
  property relation_s_exp_fp__chip_other_register;
    @(posedge clk) disable iff (rst)
    ($past(rst) && ((u_dut.exe_stage_op[143:140]!=4'hb && u_dut.exe_stage_op[143:140]!=4'hc) && !((u_dut.stall_req_from_fp || $past((u_dut.exe_stage_op[143:140]>=4'h1 && u_dut.exe_stage_op[143:140]<=4'h7))) && ((u_dut.exe_stage_op[143:140]>=4'h1 && u_dut.exe_stage_op[143:140]<=4'h7) || u_dut.exe_stage_op[143:140]==4'h9))))
    ##1 ((u_dut.exe_stage_op[143:140]!=4'hb && u_dut.exe_stage_op[143:140]!=4'hc) && !((u_dut.stall_req_from_fp || $past((u_dut.exe_stage_op[143:140]>=4'h1 && u_dut.exe_stage_op[143:140]<=4'h7))) && ((u_dut.exe_stage_op[143:140]>=4'h1 && u_dut.exe_stage_op[143:140]<=4'h7) || u_dut.exe_stage_op[143:140]==4'h9)))[*0:$]
    ##1 (u_dut.exe_stage_op[143:140]==4'h0 && !u_dut.v_s_out_valid)
    ##1 (u_dut.exe_stage_op[143:140]==4'h0 && !u_dut.v_s_out_valid)
    ##1 (u_dut.exe_stage_op[143:140]==4'h0 && !u_dut.v_s_out_valid)
    ##1 (u_dut.exe_stage_op[143:140]==4'h9 && !u_dut.v_s_out_valid && !u_dut.stall_req_from_fp && !u_dut.fp_sram_stall_req)
    ##1 (u_dut.exe_stage_op[143:140]==4'h9 && !u_dut.v_s_out_valid && u_dut.exe_stage_op[127:125]==$past(u_dut.exe_stage_op[127:125]))
    ##1 (u_dut.exe_stage_op[143:140]==4'h5 && u_dut.exe_stage_op[124:122]!=$past(u_dut.exe_stage_op[127:125],2) && !u_dut.v_s_out_valid && !u_dut.stall_req_from_fp)
    ##1 (u_dut.exe_stage_op[143:140]==4'h0 && !u_dut.v_s_out_valid && $stable(u_dut.exe_stage_op[130:128]) && $stable(u_dut.exe_stage_op[127:125]))
    ##1 (u_dut.exe_stage_op[143:140]==4'h0 && !u_dut.v_s_out_valid && $stable(u_dut.exe_stage_op[130:128]) && $stable(u_dut.exe_stage_op[127:125]))
    ##1 (u_dut.exe_stage_op[143:140]==4'h0 && !u_dut.v_s_out_valid && $stable(u_dut.exe_stage_op[130:128]) && $stable(u_dut.exe_stage_op[127:125]))
    ##1 (u_dut.exe_stage_op[143:140]==4'h0 && !u_dut.v_s_out_valid && $stable(u_dut.exe_stage_op[130:128]) && $stable(u_dut.exe_stage_op[127:125]))
    ##1 (u_dut.exe_stage_op[143:140]==4'h0 && !u_dut.v_s_out_valid && $stable(u_dut.exe_stage_op[130:128]) && $stable(u_dut.exe_stage_op[127:125]))
    ##1 (u_dut.exe_stage_op[143:140]==4'h0 && !u_dut.v_s_out_valid && $stable(u_dut.exe_stage_op[130:128]) && $stable(u_dut.exe_stage_op[127:125]))
    ##1 (u_dut.exe_stage_op[143:140]==4'h0 && !u_dut.v_s_out_valid && $stable(u_dut.exe_stage_op[130:128]) && $stable(u_dut.exe_stage_op[127:125]))
    ##1 (u_dut.exe_stage_op[143:140]==4'h0 && !u_dut.v_s_out_valid && $stable(u_dut.exe_stage_op[130:128]) && $stable(u_dut.exe_stage_op[127:125]))
    ##1 (u_dut.exe_stage_op[143:140]==4'h0 && !u_dut.v_s_out_valid && $stable(u_dut.exe_stage_op[130:128]) && $stable(u_dut.exe_stage_op[127:125]))
    ##1 (u_dut.exe_stage_op[143:140]==4'h0 && !u_dut.v_s_out_valid && $stable(u_dut.exe_stage_op[130:128]) && $stable(u_dut.exe_stage_op[127:125]))
    ##1 (u_dut.exe_stage_op[143:140]==4'h0 && !u_dut.v_s_out_valid && $stable(u_dut.exe_stage_op[130:128]) && $stable(u_dut.exe_stage_op[127:125]))
    ##1 (u_dut.exe_stage_op[143:140]==4'h0 && !u_dut.v_s_out_valid && $stable(u_dut.exe_stage_op[130:128]) && $stable(u_dut.exe_stage_op[127:125]))
    ##1 (u_dut.exe_stage_op[143:140]==4'h0 && !u_dut.v_s_out_valid && $stable(u_dut.exe_stage_op[130:128]) && $stable(u_dut.exe_stage_op[127:125]))
    ##1 (u_dut.exe_stage_op[143:140]==4'h0 && !u_dut.v_s_out_valid && $stable(u_dut.exe_stage_op[130:128]) && $stable(u_dut.exe_stage_op[127:125]))
    ##1 (u_dut.exe_stage_op[143:140]==4'h0 && !u_dut.v_s_out_valid && $stable(u_dut.exe_stage_op[130:128]) && $stable(u_dut.exe_stage_op[127:125]))
    ##1 (u_dut.exe_stage_op[143:140]==4'h0 && !u_dut.v_s_out_valid && $stable(u_dut.exe_stage_op[130:128]) && $stable(u_dut.exe_stage_op[127:125]))
    ##1 (u_dut.exe_stage_op[143:140]==4'h0 && !u_dut.v_s_out_valid && $stable(u_dut.exe_stage_op[130:128]) && $stable(u_dut.exe_stage_op[127:125]))
    ##1 (u_dut.exe_stage_op[143:140]==4'h0 && !u_dut.v_s_out_valid && $stable(u_dut.exe_stage_op[130:128]) && $stable(u_dut.exe_stage_op[127:125]))
    ##1 (u_dut.exe_stage_op[143:140]==4'h0 && !u_dut.v_s_out_valid && $stable(u_dut.exe_stage_op[130:128]) && $stable(u_dut.exe_stage_op[127:125]))
    ##1 (u_dut.exe_stage_op[143:140]==4'h9 && !u_dut.v_s_out_valid && u_dut.exe_stage_op[127:125]==$past(u_dut.exe_stage_op[127:125],22))
    ##1 (u_dut.exe_stage_op[143:140]==4'h9 && !u_dut.v_s_out_valid && u_dut.exe_stage_op[127:125]==$past(u_dut.exe_stage_op[127:125]))
    |=> (u_dut.fp_s_in==$past(u_dut.fp_s_in,22));
  endproperty
  s_exp_fp__chip_other_register: assert property (relation_s_exp_fp__chip_other_register);

// S_RECI_FP: only fpd may change; another selected FP register r != fpd is preserved.
// Replaces plena_isa_scalar.s_reci_fp__fp_destination. This rule has no FP numerical reference function.
// Read r at c0/c1; issue c2; read r at c11/c12; compare c13.
  property relation_s_reci_fp__chip_other_register;
    @(posedge clk) disable iff (rst)
    ($past(rst) && ((u_dut.exe_stage_op[143:140]!=4'hb && u_dut.exe_stage_op[143:140]!=4'hc) && !((u_dut.stall_req_from_fp || $past((u_dut.exe_stage_op[143:140]>=4'h1 && u_dut.exe_stage_op[143:140]<=4'h7))) && ((u_dut.exe_stage_op[143:140]>=4'h1 && u_dut.exe_stage_op[143:140]<=4'h7) || u_dut.exe_stage_op[143:140]==4'h9))))
    ##1 ((u_dut.exe_stage_op[143:140]!=4'hb && u_dut.exe_stage_op[143:140]!=4'hc) && !((u_dut.stall_req_from_fp || $past((u_dut.exe_stage_op[143:140]>=4'h1 && u_dut.exe_stage_op[143:140]<=4'h7))) && ((u_dut.exe_stage_op[143:140]>=4'h1 && u_dut.exe_stage_op[143:140]<=4'h7) || u_dut.exe_stage_op[143:140]==4'h9)))[*0:$]
    ##1 (u_dut.exe_stage_op[143:140]==4'h0 && !u_dut.v_s_out_valid)
    ##1 (u_dut.exe_stage_op[143:140]==4'h0 && !u_dut.v_s_out_valid)
    ##1 (u_dut.exe_stage_op[143:140]==4'h0 && !u_dut.v_s_out_valid)
    ##1 (u_dut.exe_stage_op[143:140]==4'h9 && !u_dut.v_s_out_valid && !u_dut.stall_req_from_fp && !u_dut.fp_sram_stall_req)
    ##1 (u_dut.exe_stage_op[143:140]==4'h9 && !u_dut.v_s_out_valid && u_dut.exe_stage_op[127:125]==$past(u_dut.exe_stage_op[127:125]))
    ##1 (u_dut.exe_stage_op[143:140]==4'h6 && u_dut.exe_stage_op[124:122]!=$past(u_dut.exe_stage_op[127:125],2) && !u_dut.v_s_out_valid && !u_dut.stall_req_from_fp)
    ##1 (u_dut.exe_stage_op[143:140]==4'h0 && !u_dut.v_s_out_valid && $stable(u_dut.exe_stage_op[130:128]) && $stable(u_dut.exe_stage_op[127:125]))
    ##1 (u_dut.exe_stage_op[143:140]==4'h0 && !u_dut.v_s_out_valid && $stable(u_dut.exe_stage_op[130:128]) && $stable(u_dut.exe_stage_op[127:125]))
    ##1 (u_dut.exe_stage_op[143:140]==4'h0 && !u_dut.v_s_out_valid && $stable(u_dut.exe_stage_op[130:128]) && $stable(u_dut.exe_stage_op[127:125]))
    ##1 (u_dut.exe_stage_op[143:140]==4'h0 && !u_dut.v_s_out_valid && $stable(u_dut.exe_stage_op[130:128]) && $stable(u_dut.exe_stage_op[127:125]))
    ##1 (u_dut.exe_stage_op[143:140]==4'h0 && !u_dut.v_s_out_valid && $stable(u_dut.exe_stage_op[130:128]) && $stable(u_dut.exe_stage_op[127:125]))
    ##1 (u_dut.exe_stage_op[143:140]==4'h0 && !u_dut.v_s_out_valid && $stable(u_dut.exe_stage_op[130:128]) && $stable(u_dut.exe_stage_op[127:125]))
    ##1 (u_dut.exe_stage_op[143:140]==4'h0 && !u_dut.v_s_out_valid && $stable(u_dut.exe_stage_op[130:128]) && $stable(u_dut.exe_stage_op[127:125]))
    ##1 (u_dut.exe_stage_op[143:140]==4'h0 && !u_dut.v_s_out_valid && $stable(u_dut.exe_stage_op[130:128]) && $stable(u_dut.exe_stage_op[127:125]))
    ##1 (u_dut.exe_stage_op[143:140]==4'h9 && !u_dut.v_s_out_valid && u_dut.exe_stage_op[127:125]==$past(u_dut.exe_stage_op[127:125],11))
    ##1 (u_dut.exe_stage_op[143:140]==4'h9 && !u_dut.v_s_out_valid && u_dut.exe_stage_op[127:125]==$past(u_dut.exe_stage_op[127:125]))
    |=> (u_dut.fp_s_in==$past(u_dut.fp_s_in,11));
  endproperty
  s_reci_fp__chip_other_register: assert property (relation_s_reci_fp__chip_other_register);

// S_SQRT_FP: only fpd may change; another selected FP register r != fpd is preserved.
// Replaces plena_isa_scalar.s_sqrt_fp__fp_destination. This rule has no FP numerical reference function.
// Read r at c0/c1; issue c2; read r at c7/c8; compare c9.
  property relation_s_sqrt_fp__chip_other_register;
    @(posedge clk) disable iff (rst)
    ($past(rst) && ((u_dut.exe_stage_op[143:140]!=4'hb && u_dut.exe_stage_op[143:140]!=4'hc) && !((u_dut.stall_req_from_fp || $past((u_dut.exe_stage_op[143:140]>=4'h1 && u_dut.exe_stage_op[143:140]<=4'h7))) && ((u_dut.exe_stage_op[143:140]>=4'h1 && u_dut.exe_stage_op[143:140]<=4'h7) || u_dut.exe_stage_op[143:140]==4'h9))))
    ##1 ((u_dut.exe_stage_op[143:140]!=4'hb && u_dut.exe_stage_op[143:140]!=4'hc) && !((u_dut.stall_req_from_fp || $past((u_dut.exe_stage_op[143:140]>=4'h1 && u_dut.exe_stage_op[143:140]<=4'h7))) && ((u_dut.exe_stage_op[143:140]>=4'h1 && u_dut.exe_stage_op[143:140]<=4'h7) || u_dut.exe_stage_op[143:140]==4'h9)))[*0:$]
    ##1 (u_dut.exe_stage_op[143:140]==4'h0 && !u_dut.v_s_out_valid)
    ##1 (u_dut.exe_stage_op[143:140]==4'h0 && !u_dut.v_s_out_valid)
    ##1 (u_dut.exe_stage_op[143:140]==4'h0 && !u_dut.v_s_out_valid)
    ##1 (u_dut.exe_stage_op[143:140]==4'h9 && !u_dut.v_s_out_valid && !u_dut.stall_req_from_fp && !u_dut.fp_sram_stall_req)
    ##1 (u_dut.exe_stage_op[143:140]==4'h9 && !u_dut.v_s_out_valid && u_dut.exe_stage_op[127:125]==$past(u_dut.exe_stage_op[127:125]))
    ##1 (u_dut.exe_stage_op[143:140]==4'h7 && u_dut.exe_stage_op[124:122]!=$past(u_dut.exe_stage_op[127:125],2) && !u_dut.v_s_out_valid && !u_dut.stall_req_from_fp)
    ##1 (u_dut.exe_stage_op[143:140]==4'h0 && !u_dut.v_s_out_valid && $stable(u_dut.exe_stage_op[130:128]) && $stable(u_dut.exe_stage_op[127:125]))
    ##1 (u_dut.exe_stage_op[143:140]==4'h0 && !u_dut.v_s_out_valid && $stable(u_dut.exe_stage_op[130:128]) && $stable(u_dut.exe_stage_op[127:125]))
    ##1 (u_dut.exe_stage_op[143:140]==4'h0 && !u_dut.v_s_out_valid && $stable(u_dut.exe_stage_op[130:128]) && $stable(u_dut.exe_stage_op[127:125]))
    ##1 (u_dut.exe_stage_op[143:140]==4'h0 && !u_dut.v_s_out_valid && $stable(u_dut.exe_stage_op[130:128]) && $stable(u_dut.exe_stage_op[127:125]))
    ##1 (u_dut.exe_stage_op[143:140]==4'h9 && !u_dut.v_s_out_valid && u_dut.exe_stage_op[127:125]==$past(u_dut.exe_stage_op[127:125],7))
    ##1 (u_dut.exe_stage_op[143:140]==4'h9 && !u_dut.v_s_out_valid && u_dut.exe_stage_op[127:125]==$past(u_dut.exe_stage_op[127:125]))
    |=> (u_dut.fp_s_in==$past(u_dut.fp_s_in,7));
  endproperty
  s_sqrt_fp__chip_other_register: assert property (relation_s_sqrt_fp__chip_other_register);

// S_LD_FP: only fpd may change; another selected FP register r != fpd is preserved.
// Replaces plena_isa_scalar.s_ld_fp__fp_load_writeback. This rule has no FP numerical reference function.
// Read r at c0/c1; issue c2; read r at c6/c7; compare c8.
  property relation_s_ld_fp__chip_other_register;
    @(posedge clk) disable iff (rst)
    ($past(rst) && ((u_dut.exe_stage_op[143:140]!=4'hb && u_dut.exe_stage_op[143:140]!=4'hc) && !((u_dut.stall_req_from_fp || $past((u_dut.exe_stage_op[143:140]>=4'h1 && u_dut.exe_stage_op[143:140]<=4'h7))) && ((u_dut.exe_stage_op[143:140]>=4'h1 && u_dut.exe_stage_op[143:140]<=4'h7) || u_dut.exe_stage_op[143:140]==4'h9))))
    ##1 ((u_dut.exe_stage_op[143:140]!=4'hb && u_dut.exe_stage_op[143:140]!=4'hc) && !((u_dut.stall_req_from_fp || $past((u_dut.exe_stage_op[143:140]>=4'h1 && u_dut.exe_stage_op[143:140]<=4'h7))) && ((u_dut.exe_stage_op[143:140]>=4'h1 && u_dut.exe_stage_op[143:140]<=4'h7) || u_dut.exe_stage_op[143:140]==4'h9)))[*0:$]
    ##1 (u_dut.exe_stage_op[143:140]==4'h0 && !u_dut.v_s_out_valid)
    ##1 (u_dut.exe_stage_op[143:140]==4'h0 && !u_dut.v_s_out_valid)
    ##1 (u_dut.exe_stage_op[143:140]==4'h0 && !u_dut.v_s_out_valid)
    ##1 (u_dut.exe_stage_op[143:140]==4'h9 && !u_dut.v_s_out_valid && !u_dut.stall_req_from_fp && !u_dut.fp_sram_stall_req)
    ##1 (u_dut.exe_stage_op[143:140]==4'h9 && !u_dut.v_s_out_valid && u_dut.exe_stage_op[127:125]==$past(u_dut.exe_stage_op[127:125]))
    ##1 (u_dut.exe_stage_op[143:140]==4'h8 && u_dut.exe_stage_op[124:122]!=$past(u_dut.exe_stage_op[127:125],2) && !u_dut.v_s_out_valid && !u_dut.stall_req_from_fp)
    ##1 (u_dut.exe_stage_op[143:140]==4'h0 && !u_dut.v_s_out_valid && $stable(u_dut.exe_stage_op[130:128]) && $stable(u_dut.exe_stage_op[127:125]))
    ##1 (u_dut.exe_stage_op[143:140]==4'h0 && !u_dut.v_s_out_valid && $stable(u_dut.exe_stage_op[130:128]) && $stable(u_dut.exe_stage_op[127:125]))
    ##1 (u_dut.exe_stage_op[143:140]==4'h0 && !u_dut.v_s_out_valid && $stable(u_dut.exe_stage_op[130:128]) && $stable(u_dut.exe_stage_op[127:125]))
    ##1 (u_dut.exe_stage_op[143:140]==4'h9 && !u_dut.v_s_out_valid && u_dut.exe_stage_op[127:125]==$past(u_dut.exe_stage_op[127:125],6))
    ##1 (u_dut.exe_stage_op[143:140]==4'h9 && !u_dut.v_s_out_valid && u_dut.exe_stage_op[127:125]==$past(u_dut.exe_stage_op[127:125]))
    |=> (u_dut.fp_s_in==$past(u_dut.fp_s_in,6));
  endproperty
  s_ld_fp__chip_other_register: assert property (relation_s_ld_fp__chip_other_register);

// S_ST_FP: STORE does not write any FP register. No SRAM contents are observed.
// Candidate replacement of fp_store_source; mapping awaits the storage-category decision.
  property relation_s_st_fp__chip_registers_unchanged;
    @(posedge clk) disable iff (rst)
    ($past(rst) && ((u_dut.exe_stage_op[143:140]!=4'hb && u_dut.exe_stage_op[143:140]!=4'hc) && !((u_dut.stall_req_from_fp || $past((u_dut.exe_stage_op[143:140]>=4'h1 && u_dut.exe_stage_op[143:140]<=4'h7))) && ((u_dut.exe_stage_op[143:140]>=4'h1 && u_dut.exe_stage_op[143:140]<=4'h7) || u_dut.exe_stage_op[143:140]==4'h9))))
    ##1 ((u_dut.exe_stage_op[143:140]!=4'hb && u_dut.exe_stage_op[143:140]!=4'hc) && !((u_dut.stall_req_from_fp || $past((u_dut.exe_stage_op[143:140]>=4'h1 && u_dut.exe_stage_op[143:140]<=4'h7))) && ((u_dut.exe_stage_op[143:140]>=4'h1 && u_dut.exe_stage_op[143:140]<=4'h7) || u_dut.exe_stage_op[143:140]==4'h9)))[*0:$]
    ##1 (u_dut.exe_stage_op[143:140]==4'h0 && !u_dut.v_s_out_valid)
    ##1 (u_dut.exe_stage_op[143:140]==4'h0 && !u_dut.v_s_out_valid)
    ##1 (u_dut.exe_stage_op[143:140]==4'h0 && !u_dut.v_s_out_valid)
    ##1 (u_dut.exe_stage_op[143:140]==4'h9 && !u_dut.v_s_out_valid && !u_dut.stall_req_from_fp && !u_dut.fp_sram_stall_req)
    ##1 (u_dut.exe_stage_op[143:140]==4'h9 && !u_dut.v_s_out_valid && u_dut.exe_stage_op[127:125]==$past(u_dut.exe_stage_op[127:125]))
    ##1 (u_dut.exe_stage_op[143:140]==4'ha && !u_dut.v_s_out_valid)
    ##1 (u_dut.exe_stage_op[143:140]==4'h0 && !u_dut.v_s_out_valid)
    ##1 (u_dut.exe_stage_op[143:140]==4'h0 && !u_dut.v_s_out_valid)
    ##1 (u_dut.exe_stage_op[143:140]==4'h0 && !u_dut.v_s_out_valid)
    ##1 (u_dut.exe_stage_op[143:140]==4'h9 && !u_dut.v_s_out_valid && u_dut.exe_stage_op[127:125]==$past(u_dut.exe_stage_op[127:125],6))
    ##1 (u_dut.exe_stage_op[143:140]==4'h9 && !u_dut.v_s_out_valid && u_dut.exe_stage_op[127:125]==$past(u_dut.exe_stage_op[127:125]))
    |=> (u_dut.fp_s_in==$past(u_dut.fp_s_in,6));
  endproperty
  s_st_fp__chip_registers_unchanged: assert property (relation_s_st_fp__chip_registers_unchanged);

  reset_contract_power_on: assume property (@(posedge clk) rst);
endmodule
