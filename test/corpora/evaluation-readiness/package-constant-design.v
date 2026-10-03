// Test-only predicate observer of the exact PLENA package-qualified assume.
// This has no hardware state and is only a consumer mechanism discriminator.
module package_constant_observer(input clk, input rst,
  input m_out_element_d_valid_i, input [146:0] m_out_element_d_i,
  output allowed);
  assign allowed = (m_out_element_d_i[146:144] == tl_pkg::AccessAck) ||
                   (m_out_element_d_i[146:144] == tl_pkg::AccessAckData);
endmodule
