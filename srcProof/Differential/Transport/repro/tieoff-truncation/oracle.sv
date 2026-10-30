// Whole-design oracle, read by yosys-slang (independent of hw-cbmc).
module kid(input clk, input [7:0] a, input [3:0] t4, output [7:0] y);
  reg [7:0] r; always_ff @(posedge clk) r <= a ^ {t4, t4}; assign y = r;
endmodule
module tie_unit(input clk, input [7:0] a, output [7:0] y);
  kid u_dut(.clk(clk), .a(a), .t4(16'hABCD), .y(y));
  reg f = 1'b0; reg [7:0] pa;
  always @(posedge clk) begin f <= 1'b1; pa <= a; end
  always @* if (f) t_y: assert(y == (pa ^ 8'hDD));
  always @* if (f) n_y: assert(y == (pa ^ 8'hBB));
endmodule
