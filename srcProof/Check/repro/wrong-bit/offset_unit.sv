module leaf(input clk, input [7:0] a, output [7:0] y);
  assign y = {a[7:2], 1'b0, a[0]};
endmodule
module chain(input clk, input [7:0] x, output z);
  wire [8:1] wint;
  leaf u_leaf(.clk(clk), .a(x), .y(wint));
  assign z = wint[1];
endmodule
module offset_unit(input clk, input [7:0] x, output z);
  chain u_dut(.clk(clk), .x(x), .z(z));
  q_bit_low: assert property (@(posedge clk) u_dut.wint[2] == 1'b0);
  p_z_low: assert property (@(posedge clk) z == 1'b0);
endmodule
