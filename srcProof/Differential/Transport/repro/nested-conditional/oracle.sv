// Whole-design oracle, read by yosys-slang (independent of hw-cbmc): the
// properties of nested_if_unit.sv as immediate assertions.
// Bug (vendored printer, expr2verilog.cpp convert_if): a conditional whose
// CONDITION is itself a conditional is printed without brackets, so
// `((c ? s0 : s1) ? a : b)' reads `c ? s0 : (s1 ? a : b)' (?: groups to the right).
// The operands are also bracketed by op0's precedence only.
module kid(input clk, input [3:0] a, input [3:0] b, input [1:0] s, input c, output [3:0] y);
  reg [3:0] r; always_ff @(posedge clk) r <= a ^ b; assign y = r;
endmodule
module nested_if_unit(input clk, input [3:0] a, input [3:0] b, input [1:0] s, input c, output [3:0] y);
  kid u_dut(.clk(clk), .a(a), .b(b), .s(s), .c(c), .y(y));
  // FALSE: with c=1, s[0]=1 the left side is a and the right side is 1.
  always @* n_if: assert(((c ? s[0] : s[1]) ? a : b) == (c ? {3'b000, s[0]} : (s[1] ? a : b)) || y != y);
  // TRUE.
  always @* t_if: assert(((c ? s[0] : s[1]) ? a : b) == (c ? (s[0] ? a : b) : (s[1] ? a : b)) || y != y);
endmodule
