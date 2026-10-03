// Test-only observer: independent frozen values from the original enum source.
// This RTL oracle is not used by the runtime constant bridge.
module unit_constant_observer(input clk, input rst,
  input instr_mem_tl_d_valid_i, input [137:0] instr_mem_tl_d_i, output allowed);
  assign allowed = instr_mem_tl_d_i[5:0] <= 6'h34 && instr_mem_tl_d_i[5:0] != 6'h00;
endmodule
