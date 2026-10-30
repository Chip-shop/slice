module kid(input clk, input [7:0] d); endmodule
module top(input clk, input sel, input [7:0] s, input [7:0] c);
  logic [7:0] r, n, a1, a2;
  always_ff @(posedge clk) r <= s;
  assign a1 = s + 1;
  assign a2 = a1 ^ c;
  always_ff @(posedge clk) n <= sel ? r : a2;
  kid u(.clk(clk), .d(n));
  p_s: assert property (@(posedge clk) s != 0);
endmodule
