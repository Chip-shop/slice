// Controlled language regression, independently supplied by Claude on
// 2026-11-07 from the frozen PLENA named-property lookup failure. The wrapper
// and DUT deliberately use different names; inner_addr is a DUT-local wire.
module dut(input clk, input rst, input logic v, input logic [7:0] addr, output logic [7:0] q);
  logic [7:0] inner_addr;
  assign inner_addr = addr;
  always_ff @(posedge clk) q <= addr;
endmodule
module spec(input clk, input rst, input logic w_valid, input logic [7:0] w_addr);
  logic [7:0] w_q;
  dut u_dut(.clk(clk), .rst(rst), .v(w_valid), .addr(w_addr), .q(w_q));
  property p_local;
    logic [3:0] tag;
    @(posedge clk) disable iff (rst)
      (u_dut.v, tag = u_dut.addr[3:0]) |=> (u_dut.q[3:0] == tag) until (u_dut.v && u_dut.inner_addr[3:0] == tag);
  endproperty
  p_l: assert property (p_local);
endmodule
