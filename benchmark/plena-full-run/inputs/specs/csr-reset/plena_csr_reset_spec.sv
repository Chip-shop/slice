// Authored from manual and RTL before any lowering or check result.
// N=8; scope: architectural CSR states and public/inter-module reset events.
// Scope: architectural CSR state and own-DUT reset/write interfaces.
module plena_csr_reset_spec(input logic clk, input logic rst, output logic system_break, input logic instr_mem_tl_a_ready_i, output logic instr_mem_tl_a_valid_o, output logic [179:0] instr_mem_tl_a_o, output logic instr_mem_tl_b_ready_o, input logic instr_mem_tl_b_valid_i, input logic [142:0] instr_mem_tl_b_i, input logic instr_mem_tl_c_ready_i, output logic instr_mem_tl_c_valid_o, output logic [175:0] instr_mem_tl_c_o, output logic instr_mem_tl_d_ready_o, input logic instr_mem_tl_d_valid_i, input logic [49:0] instr_mem_tl_d_i, input logic instr_mem_tl_e_ready_i, output logic instr_mem_tl_e_valid_o, output logic instr_mem_tl_e_o, input logic m_out_element_a_ready_i, output logic m_out_element_a_valid_o, output logic [215:0] m_out_element_a_o, output logic m_out_element_b_ready_o, input logic m_out_element_b_valid_i, input logic [142:0] m_out_element_b_i, input logic m_out_element_c_ready_i, output logic m_out_element_c_valid_o, output logic [207:0] m_out_element_c_o, output logic m_out_element_d_ready_o, input logic m_out_element_d_valid_i, input logic [81:0] m_out_element_d_i, input logic m_out_element_e_ready_i, output logic m_out_element_e_valid_o, output logic m_out_element_e_o, input logic m_out_scale_a_ready_i, output logic m_out_scale_a_valid_o, output logic [152:0] m_out_scale_a_o, output logic m_out_scale_b_ready_o, input logic m_out_scale_b_valid_i, input logic [142:0] m_out_scale_b_i, input logic m_out_scale_c_ready_i, output logic m_out_scale_c_valid_o, output logic [151:0] m_out_scale_c_o, output logic m_out_scale_d_ready_o, input logic m_out_scale_d_valid_i, input logic [25:0] m_out_scale_d_i, input logic m_out_scale_e_ready_i, output logic m_out_scale_e_valid_o, output logic m_out_scale_e_o, input logic v_out_element_a_ready_i, output logic v_out_element_a_valid_o, output logic [215:0] v_out_element_a_o, output logic v_out_element_b_ready_o, input logic v_out_element_b_valid_i, input logic [142:0] v_out_element_b_i, input logic v_out_element_c_ready_i, output logic v_out_element_c_valid_o, output logic [207:0] v_out_element_c_o, output logic v_out_element_d_ready_o, input logic v_out_element_d_valid_i, input logic [81:0] v_out_element_d_i, input logic v_out_element_e_ready_i, output logic v_out_element_e_valid_o, output logic v_out_element_e_o, input logic v_out_scale_a_ready_i, output logic v_out_scale_a_valid_o, output logic [152:0] v_out_scale_a_o, output logic v_out_scale_b_ready_o, input logic v_out_scale_b_valid_i, input logic [142:0] v_out_scale_b_i, input logic v_out_scale_c_ready_i, output logic v_out_scale_c_valid_o, output logic [151:0] v_out_scale_c_o, output logic v_out_scale_d_ready_o, input logic v_out_scale_d_valid_i, input logic [25:0] v_out_scale_d_i, input logic v_out_scale_e_ready_i, output logic v_out_scale_e_valid_o, output logic v_out_scale_e_o, output logic [95:0] debug_vsram_data, input logic debug_vsram_en, input logic [31:0] debug_row);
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
  // Requirement: C_SET_ADDR_REG to a0 stores the concatenation of resolved GP rs1 (high) and rs2 (low).
  // Timing source: operation.svh OP_BUNDLE; pipeline_control check_stage_op; hbm_sys.sv mem_stage_op then address_mapper.sv write: two sampled cycles from exe_stage_op.
  csr_c_set_addr_reg_a0: assert property (@(posedge clk) disable iff (rst) (u_dut.exe_stage_op[139:137] == 3'h1 && u_dut.exe_stage_op[109:106] == 4'd0) |-> ##2 (u_dut.hbm_interface_init.address_mapper_inst.hbm_addr[0] == {64'b0, $past(u_dut.exe_stage_op[105:74],2), $past(u_dut.exe_stage_op[73:42],2)}));

  // Manual: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#c_set_addr_reg
  // Requirement: C_SET_ADDR_REG to a1 stores the concatenation of resolved GP rs1 (high) and rs2 (low).
  // Timing source: operation.svh OP_BUNDLE; pipeline_control check_stage_op; hbm_sys.sv mem_stage_op then address_mapper.sv write: two sampled cycles from exe_stage_op.
  csr_c_set_addr_reg_a1: assert property (@(posedge clk) disable iff (rst) (u_dut.exe_stage_op[139:137] == 3'h1 && u_dut.exe_stage_op[109:106] == 4'd1) |-> ##2 (u_dut.hbm_interface_init.address_mapper_inst.hbm_addr[1] == {64'b0, $past(u_dut.exe_stage_op[105:74],2), $past(u_dut.exe_stage_op[73:42],2)}));

  // Manual: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#c_set_addr_reg
  // Requirement: C_SET_ADDR_REG to a2 stores the concatenation of resolved GP rs1 (high) and rs2 (low).
  // Timing source: operation.svh OP_BUNDLE; pipeline_control check_stage_op; hbm_sys.sv mem_stage_op then address_mapper.sv write: two sampled cycles from exe_stage_op.
  csr_c_set_addr_reg_a2: assert property (@(posedge clk) disable iff (rst) (u_dut.exe_stage_op[139:137] == 3'h1 && u_dut.exe_stage_op[109:106] == 4'd2) |-> ##2 (u_dut.hbm_interface_init.address_mapper_inst.hbm_addr[2] == {64'b0, $past(u_dut.exe_stage_op[105:74],2), $past(u_dut.exe_stage_op[73:42],2)}));

  // Manual: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#c_set_addr_reg
  // Requirement: C_SET_ADDR_REG to a3 stores the concatenation of resolved GP rs1 (high) and rs2 (low).
  // Timing source: operation.svh OP_BUNDLE; pipeline_control check_stage_op; hbm_sys.sv mem_stage_op then address_mapper.sv write: two sampled cycles from exe_stage_op.
  csr_c_set_addr_reg_a3: assert property (@(posedge clk) disable iff (rst) (u_dut.exe_stage_op[139:137] == 3'h1 && u_dut.exe_stage_op[109:106] == 4'd3) |-> ##2 (u_dut.hbm_interface_init.address_mapper_inst.hbm_addr[3] == {64'b0, $past(u_dut.exe_stage_op[105:74],2), $past(u_dut.exe_stage_op[73:42],2)}));

  // Manual: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#c_set_addr_reg
  // Requirement: C_SET_ADDR_REG to a4 stores the concatenation of resolved GP rs1 (high) and rs2 (low).
  // Timing source: operation.svh OP_BUNDLE; pipeline_control check_stage_op; hbm_sys.sv mem_stage_op then address_mapper.sv write: two sampled cycles from exe_stage_op.
  csr_c_set_addr_reg_a4: assert property (@(posedge clk) disable iff (rst) (u_dut.exe_stage_op[139:137] == 3'h1 && u_dut.exe_stage_op[109:106] == 4'd4) |-> ##2 (u_dut.hbm_interface_init.address_mapper_inst.hbm_addr[4] == {64'b0, $past(u_dut.exe_stage_op[105:74],2), $past(u_dut.exe_stage_op[73:42],2)}));

  // Manual: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#c_set_addr_reg
  // Requirement: C_SET_ADDR_REG to a5 stores the concatenation of resolved GP rs1 (high) and rs2 (low).
  // Timing source: operation.svh OP_BUNDLE; pipeline_control check_stage_op; hbm_sys.sv mem_stage_op then address_mapper.sv write: two sampled cycles from exe_stage_op.
  csr_c_set_addr_reg_a5: assert property (@(posedge clk) disable iff (rst) (u_dut.exe_stage_op[139:137] == 3'h1 && u_dut.exe_stage_op[109:106] == 4'd5) |-> ##2 (u_dut.hbm_interface_init.address_mapper_inst.hbm_addr[5] == {64'b0, $past(u_dut.exe_stage_op[105:74],2), $past(u_dut.exe_stage_op[73:42],2)}));

  // Manual: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#c_set_addr_reg
  // Requirement: C_SET_ADDR_REG to a6 stores the concatenation of resolved GP rs1 (high) and rs2 (low).
  // Timing source: operation.svh OP_BUNDLE; pipeline_control check_stage_op; hbm_sys.sv mem_stage_op then address_mapper.sv write: two sampled cycles from exe_stage_op.
  csr_c_set_addr_reg_a6: assert property (@(posedge clk) disable iff (rst) (u_dut.exe_stage_op[139:137] == 3'h1 && u_dut.exe_stage_op[109:106] == 4'd6) |-> ##2 (u_dut.hbm_interface_init.address_mapper_inst.hbm_addr[6] == {64'b0, $past(u_dut.exe_stage_op[105:74],2), $past(u_dut.exe_stage_op[73:42],2)}));

  // Manual: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#c_set_addr_reg
  // Requirement: C_SET_ADDR_REG to a7 stores the concatenation of resolved GP rs1 (high) and rs2 (low).
  // Timing source: operation.svh OP_BUNDLE; pipeline_control check_stage_op; hbm_sys.sv mem_stage_op then address_mapper.sv write: two sampled cycles from exe_stage_op.
  csr_c_set_addr_reg_a7: assert property (@(posedge clk) disable iff (rst) (u_dut.exe_stage_op[139:137] == 3'h1 && u_dut.exe_stage_op[109:106] == 4'd7) |-> ##2 (u_dut.hbm_interface_init.address_mapper_inst.hbm_addr[7] == {64'b0, $past(u_dut.exe_stage_op[105:74],2), $past(u_dut.exe_stage_op[73:42],2)}));

  // Manual: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#c_set_scale_reg
  // Requirement: The selected CSR receives the resolved GP[rd] value, not an immediate.
  // Timing source: scalar_machine.sv PASS_ADDR_2 selects rd on GP read port 2; pipeline_control carries it in addr_2; hbm_sys.sv mem_stage_op and CSR flops: two sampled cycles.
  csr_c_set_scale_reg: assert property (@(posedge clk) disable iff (rst) (u_dut.exe_stage_op[139:137] == 3'h3) |-> ##2 (u_dut.hbm_interface_init.stored_scale_offset == $past(u_dut.exe_stage_op[73:42],2)));

  // Manual: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#c_set_stride_reg
  // Requirement: The selected CSR receives the resolved GP[rd] value, not an immediate.
  // Timing source: scalar_machine.sv PASS_ADDR_2 selects rd on GP read port 2; pipeline_control carries it in addr_2; hbm_sys.sv mem_stage_op and CSR flops: two sampled cycles.
  csr_c_set_stride_reg: assert property (@(posedge clk) disable iff (rst) (u_dut.exe_stage_op[139:137] == 3'h2) |-> ##2 (u_dut.hbm_interface_init.stored_stride_size == $past(u_dut.exe_stage_op[73:42],2)));

  // Manual: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html
  // Requirement: Proposed reset contract (not ISA-specified): no request valid on the instruction HBM host channel after a reset edge.
  // Timing source: Synchronous active-high rst; plena.sv TileLink host ports; one-cycle reset-response convention follows Coral reset_no_*.
  reset_no_hbm_request_instruction: assert property (@(posedge clk) rst |=> !instr_mem_tl_a_valid_o);

  // Manual: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html
  // Requirement: Proposed reset contract (not ISA-specified): no request valid on the matrix_element HBM host channel after a reset edge.
  // Timing source: Synchronous active-high rst; plena.sv TileLink host ports; one-cycle reset-response convention follows Coral reset_no_*.
  reset_no_hbm_request_matrix_element: assert property (@(posedge clk) rst |=> !m_out_element_a_valid_o);

  // Manual: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html
  // Requirement: Proposed reset contract (not ISA-specified): no request valid on the matrix_scale HBM host channel after a reset edge.
  // Timing source: Synchronous active-high rst; plena.sv TileLink host ports; one-cycle reset-response convention follows Coral reset_no_*.
  reset_no_hbm_request_matrix_scale: assert property (@(posedge clk) rst |=> !m_out_scale_a_valid_o);

  // Manual: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html
  // Requirement: Proposed reset contract (not ISA-specified): no request valid on the vector_element HBM host channel after a reset edge.
  // Timing source: Synchronous active-high rst; plena.sv TileLink host ports; one-cycle reset-response convention follows Coral reset_no_*.
  reset_no_hbm_request_vector_element: assert property (@(posedge clk) rst |=> !v_out_element_a_valid_o);

  // Manual: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html
  // Requirement: Proposed reset contract (not ISA-specified): no request valid on the vector_scale HBM host channel after a reset edge.
  // Timing source: Synchronous active-high rst; plena.sv TileLink host ports; one-cycle reset-response convention follows Coral reset_no_*.
  reset_no_hbm_request_vector_scale: assert property (@(posedge clk) rst |=> !v_out_scale_a_valid_o);

  // Manual: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html
  // Requirement: Proposed reset contract (not ISA-specified): no valid write transaction to matrix SRAM after a reset edge.
  // Timing source: plena.sv SRAM request/write-enable interfaces; a write requires req && wen; one sampled cycle after synchronous reset.
  reset_no_sram_write_matrix: assert property (@(posedge clk) rst |=> !(u_dut.m_sram_req && u_dut.m_sram_wen));

  // Manual: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html
  // Requirement: Proposed reset contract (not ISA-specified): no valid write transaction to vector_a SRAM after a reset edge.
  // Timing source: plena.sv SRAM request/write-enable interfaces; a write requires req && wen; one sampled cycle after synchronous reset.
  reset_no_sram_write_vector_a: assert property (@(posedge clk) rst |=> !(u_dut.v_sram_req_a_mux && u_dut.v_sram_wen_a_mux));

  // Manual: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html
  // Requirement: Proposed reset contract (not ISA-specified): no valid write transaction to vector_b SRAM after a reset edge.
  // Timing source: plena.sv SRAM request/write-enable interfaces; a write requires req && wen; one sampled cycle after synchronous reset.
  reset_no_sram_write_vector_b: assert property (@(posedge clk) rst |=> !(u_dut.v_sram_req_b && u_dut.v_sram_wen_b));

  // Manual: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html
  // Requirement: Proposed reset contract (not ISA-specified): the integer register-file write port is disabled after a reset edge.
  // Timing source: scalar_machine.sv gp_reg_file/fp_reg_file .we; one-cycle reset-response convention; do not assume external writeback inputs are idle.
  reset_no_regfile_write_integer: assert property (@(posedge clk) rst |=> !u_dut.scalar_machine_init.gp_reg_wen);

  // Manual: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html
  // Requirement: Proposed reset contract (not ISA-specified): the floating_point register-file write port is disabled after a reset edge.
  // Timing source: scalar_machine.sv gp_reg_file/fp_reg_file .we; one-cycle reset-response convention; do not assume external writeback inputs are idle.
  reset_no_regfile_write_floating_point: assert property (@(posedge clk) rst |=> !u_dut.scalar_machine_init.fp_reg_we);

  // Manual: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html
  // Requirement: Proposed reset contract (not ISA-specified): the decoder emits no fresh instruction after a reset edge.
  // Timing source: decoder.sv decode_op_fresh_o is the registered dispatch-valid event; stale bundle payload without a fresh event is not an issue.
  reset_no_decoder_issue: assert property (@(posedge clk) rst |=> !u_dut.decoder_op_fresh);

  // Manual: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html
  // Requirement: Proposed reset contract (not ISA-specified): the HBM address CSR bank remains stable once reset initialization has taken effect.
  // Timing source: address_mapper.sv synchronous reset may initialize the bank on its first edge; two consecutive reset samples precede the compared post-reset state.
  reset_hbm_addr_bank_stable: assert property (@(posedge clk) (rst ##1 rst) |=> $stable({u_dut.hbm_interface_init.address_mapper_inst.hbm_addr[0], u_dut.hbm_interface_init.address_mapper_inst.hbm_addr[1], u_dut.hbm_interface_init.address_mapper_inst.hbm_addr[2], u_dut.hbm_interface_init.address_mapper_inst.hbm_addr[3], u_dut.hbm_interface_init.address_mapper_inst.hbm_addr[4], u_dut.hbm_interface_init.address_mapper_inst.hbm_addr[5], u_dut.hbm_interface_init.address_mapper_inst.hbm_addr[6], u_dut.hbm_interface_init.address_mapper_inst.hbm_addr[7]}));

  // Manual: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html
  // Requirement: Proposed reset contract (not ISA-specified): the CSR remains stable during sustained reset after initialization.
  // Timing source: hbm_sys.sv synchronous CSR reset; first edge may initialize; compare states after two consecutive reset edges.
  reset_scale_reg_stable: assert property (@(posedge clk) (rst ##1 rst) |=> $stable(u_dut.hbm_interface_init.stored_scale_offset));

  // Manual: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html
  // Requirement: Proposed reset contract (not ISA-specified): the CSR remains stable during sustained reset after initialization.
  // Timing source: hbm_sys.sv synchronous CSR reset; first edge may initialize; compare states after two consecutive reset edges.
  reset_stride_reg_stable: assert property (@(posedge clk) (rst ##1 rst) |=> $stable(u_dut.hbm_interface_init.stored_stride_size));

  // Same power-on reset contract as the existing PLENA benchmark.
  // The frozen native flow recognizes this as reset asserted at initial sample.
  reset_contract_power_on: assume property (@(posedge clk) rst);
endmodule
