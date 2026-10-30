module leaf(input clk, input [7:0] a, output [7:0] y);
  assign y = {a[7:2], 1'b0, a[0]};
endmodule
module chain(input clk, input [7:0] x, output z);
  wire [1:8] wint;
  leaf u_leaf(.clk(clk), .a(x), .y(wint));
  assign z = wint[8];
endmodule
module chain_unit(input clk, input [7:0] x, output z);
  chain u_dut(.clk(clk), .x(x), .z(z));
  q_bit: assert property (@(posedge clk) u_dut.wint[7] == 1'b0 || z != z);
  q_msb: assert property (@(posedge clk) u_dut.wint[1] == x[7] || z != z);
  q_slice: assert property (@(posedge clk) u_dut.wint[6:8] == {x[2], 1'b0, x[0]} || z != z);
  q_whole: assert property (@(posedge clk) u_dut.wint == {x[7:2], 1'b0, x[0]} || z != z);
endmodule
