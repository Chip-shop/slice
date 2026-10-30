module leaf(input clk, input [7:0] a, output [7:0] y);
  assign y = {a[7:2], 1'b0, a[0]};
endmodule
module chain(input clk, input [7:0] x, output z);
  wire [1:8] wasc;
  wire [8:1] wint;
  leaf u_a(.clk(clk), .a(x), .y(wasc));
  leaf u_b(.clk(clk), .a(x), .y(wint));
  assign z = wasc[8] ^ wint[1];
endmodule
module chain_unit(input clk, input [7:0] x, output z);
  chain u_dut(.clk(clk), .x(x), .z(z));
  n_asc_msb: assert property (@(posedge clk) u_dut.wasc[1] == x[6] || z != z);
  n_asc_bit: assert property (@(posedge clk) u_dut.wasc[8] == 1'b0 || z != z);
  n_off_bit: assert property (@(posedge clk) u_dut.wint[1] == 1'b0 || z != z);
  n_off_slice: assert property (@(posedge clk) u_dut.wint[3:1] == {x[1], 1'b0, x[0]} || z != z);
endmodule
