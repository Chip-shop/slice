module leaf(input clk, input [7:0] a, output z);
  assign z = a[0];
endmodule
module chain_unit(input clk, input [7:0] x, output z);
  wire [1:8] w;
  assign w = {x[7:2], 1'b0, x[0]};
  leaf u_dut(.clk(clk), .a(w), .z(z));
  p_lsb: assert property (@(posedge clk) w[8] == z);
  n_msb: assert property (@(posedge clk) w[1] == z);
endmodule
