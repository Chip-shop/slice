// Test-only nested signed nonzero hold over the T19 sourced PE register variant.
module nested_range_spec(input clk, rst, en, input signed [3:0] d, output o);
 nested_range_design u_dut(.clk(clk), .rst(rst), .en(en), .d(d), .o(o));
 p_hold: assert property (@(posedge clk) disable iff(rst)
   !en |=> u_dut.group.leaf.q == $past(u_dut.group.leaf.q));
endmodule
