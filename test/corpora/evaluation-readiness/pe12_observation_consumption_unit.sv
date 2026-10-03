// TEST-ONLY interface observations over the original specialized Tiny PE12.
// RTL closure: pe12-observation-design.v, extracted verbatim from the original
// benchmark/tiny-tpu/netlist/design.v. No architectural requirement is added.
// Known answers before backend: _04_ is assigned !pe_enabled (true identity);
// comparing _04_ with pe_enabled is false for every defined input (refuted).
// The hold probe copies Tiny's original weight-stable contract at this scope;
// its role here is accurate 16-bit internal $past consumption, no verdict oracle.
module pe12_observation_consumption_unit(
 input clk, input rst, input pe_enabled, input pe_switch_in,
 input pe_accept_w_in, input pe_valid_in, input [15:0] pe_weight_in,
 input [15:0] pe_input_in, output [15:0] pe_psum_out);
 \pe$tpu.systolic_inst.pe12  u_dut(
 .clk(clk), .rst(rst), .pe_enabled(pe_enabled), .pe_switch_in(pe_switch_in),
 .pe_accept_w_in(pe_accept_w_in), .pe_valid_in(pe_valid_in),
 .pe_weight_in(pe_weight_in), .pe_input_in(pe_input_in),
 .pe_psum_in(16'h0000), .pe_psum_out(pe_psum_out));
 // Test-only partial identity premise: leaves pe_enabled=0 branch unrestricted.
 // A free observation therefore cannot prove the full identity target.
 a_internal_when_enabled: assume property (@(posedge clk) pe_enabled |-> u_dut._04_ == 0);
 p_internal_identity: assert property (@(posedge clk) u_dut._04_ == !pe_enabled);
 p_internal_wrong: assert property (@(posedge clk) u_dut._04_ == pe_enabled);
 p_internal_hold: assert property (@(posedge clk) disable iff(rst)
    (pe_enabled && !pe_switch_in) |=> (u_dut.weight_reg_active == $past(u_dut.weight_reg_active)));
endmodule
