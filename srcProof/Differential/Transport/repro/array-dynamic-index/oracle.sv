// Whole-design oracle, read by yosys-slang (independent of hw-cbmc): the
// properties of dyn_unit.sv as immediate assertions.
// Bug (product text): a VARIABLE index into an internal unpacked array declared
// descending ([3:0]) or with an offset ([4:7]) is printed in zero-based form
// (`u_dut.md[2'b00 + 2'b00 - 2'b01 - i]', `u_dut.mo[3'b100 + 3'(i) - 3'b100]')
// and read in declared coordinates. src/frontend/ExpressionPrinter.cpp
// staticArrayElement re-forms the declared index for CONSTANT indices only.
// Shape: register-file read `rf[raddr]' as in test/corpora/array-observation/array-design.sv.
module kid(input clk, input [7:0] a, input [1:0] i, output z);
  logic [7:0] md [3:0];
  logic [7:0] mo [4:7];
  always_comb for (int k = 0; k < 4; k++) begin md[k] = a ^ k[7:0]; mo[k+4] = a ^ k[7:0]; end
  assign z = ^a;
endmodule
module dyn_unit(input clk, input [7:0] a, input [1:0] i, output z);
  kid u_dut(.clk(clk), .a(a), .i(i), .z(z));
  always @* t_md: assert(u_dut.md[i] == (a ^ {6'b0, i}) || z != z);
  always @* t_mo: assert(u_dut.mo[3'd4 + i] == (a ^ {6'b0, i}) || z != z);
  // FALSE (for i = 0 the left side is a, the right side a ^ 3).
  always @* n_md: assert(u_dut.md[i] == (a ^ {6'b0, ~i}) || z != z);
endmodule
