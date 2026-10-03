// Source: PLENA_full/spec/plena_spec.sv data_m_ele_d_is_ul and
// PLENA_full/netlist/tl_pkg.sv. The assume below is the exact transported
// expression from the actual full product (no assumption weakening).
// p_allowed is a test-only consumer discriminator over that same predicate,
// not a newly discovered architecture requirement.
module package_constant_consumption_unit(
  input clk, input rst, input m_out_element_d_valid_i,
  input [146:0] m_out_element_d_i
);
  wire allowed;
  package_constant_observer u_dut(
    .clk(clk), .rst(rst), .m_out_element_d_valid_i(m_out_element_d_valid_i),
    .m_out_element_d_i(m_out_element_d_i), .allowed(allowed));
  data_m_ele_d_is_ul: assume property (@(posedge clk) disable iff (rst) ((m_out_element_d_valid_i) implies (m_out_element_d_i[146:144] == tl_pkg::AccessAck || m_out_element_d_i[146:144] == tl_pkg::AccessAckData)));
  p_allowed: assert property (@(posedge clk) disable iff (rst) (m_out_element_d_valid_i |-> allowed));
endmodule
