// Source: PLENA_full/spec/plena_spec.sv:2433-2435 rc_m_ele_d_after_a.
// Original rst |=> (!d_valid until (a_valid && a_ready)) unchanged except
// boundary qualification and test assertion role; no disable-iff added.
module weak_until_source(input clk, input free_d_valid);
  weak_until_driver u_dut(.clk(clk), .free_d_valid(free_d_valid));
  p_source_until: assert property (@(posedge clk)
      u_dut.rst |=> (!u_dut.m_out_element_d_valid_i until
          (u_dut.m_out_element_a_valid_o && u_dut.m_out_element_a_ready_i)));
endmodule
