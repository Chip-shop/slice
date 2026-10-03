// Source: PLENA_full/spec/plena_spec.sv:2433-2435 rc_m_ele_d_after_a.
// CASE4 keeps R absent, permits free D input. The actual weak-until premise
// must constrain D at the first required edge; the Boolean next-edge observer
// is independently refutable when the premise is omitted.
module weak_until_source(input clk, input free_d_valid);
  weak_until_driver u_dut(.clk(clk), .free_d_valid(free_d_valid));
  rc_m_ele_d_after_a: assume property (@(posedge clk)
      u_dut.rst |=> (!u_dut.m_out_element_d_valid_i until
          (u_dut.m_out_element_a_valid_o && u_dut.m_out_element_a_ready_i)));
  p_assume_consumer: assert property (@(posedge clk)
      u_dut.rst |=> !u_dut.m_out_element_d_valid_i);
endmodule
