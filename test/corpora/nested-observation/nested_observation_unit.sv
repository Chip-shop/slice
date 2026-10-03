// Test-only sourced observer mechanism; actual hardware is in pe-pair-design.v.
module nested_observation_spec(input clk, rst, left_enabled, right_enabled, left_switch, right_switch,
                               input [15:0] left_weight, right_weight);
  nested_observation_unit u_dut(.clk(clk), .rst(rst), .left_enabled(left_enabled), .right_enabled(right_enabled),
    .left_switch(left_switch), .right_switch(right_switch), .left_weight(left_weight), .right_weight(right_weight));
  reset_contract_power_on: assume property (@(posedge clk) rst);
  a_right_identity: assume property (@(posedge clk) u_dut.group.right._04_ == !right_enabled);
  p_internal_identity: assert property (@(posedge clk) u_dut.group.left._04_ == !left_enabled);
  p_wrong_sibling: assert property (@(posedge clk) u_dut.group.left._04_ == !u_dut.group.right.pe_enabled);
  p_input_binding: assert property (@(posedge clk) u_dut.group.left.pe_enabled == left_enabled);
  p_output_capture: assert property (@(posedge clk) disable iff(rst)
    left_enabled |=> u_dut.group.left.pe_switch_out == $past(left_switch));
  p_internal_hold: assert property (@(posedge clk) disable iff(rst)
    (u_dut.group.left.pe_enabled && !left_switch) |=> u_dut.group.left.weight_reg_active == $past(u_dut.group.left.weight_reg_active));
endmodule
