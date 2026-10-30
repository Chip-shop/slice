// Whole-design oracle for n_rng, read by yosys-slang (independent of hw-cbmc):
// the same check as an immediate assertion from the second cycle on.
module stage1(input clk, input logic [3:0][7:0] data_in, output logic [3:0][7:0] data_out);
  always_ff @(posedge clk) data_out <= data_in;
endmodule
module packed_range_unit(input clk, input [31:0] din, output [31:0] dout);
  logic [3:0][7:0] di, dq;
  assign di = din;
  stage1 u_dut(.clk(clk), .data_in(di), .data_out(dq));
  assign dout = dq;
  reg f = 1'b0; reg [1:0] pd;
  always @(posedge clk) begin f <= 1'b1; pd <= di[0][2:1]; end
  always @* if (f) n_rng: assert(dq[2:1] == pd);
endmodule
