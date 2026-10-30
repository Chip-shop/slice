// Bug: a select on an element of an internal unpacked array whose element
// vector is declared with a non-zero offset ([8:1]) or ascending ([0:7]) range
// is printed with zero-based indices, but the product reads u_dut.<array>[k]
// with its DECLARED range. Sibling of srcProof/Transport B5 (ModuleSpec.cpp
// `bare' inserts its size cast only when the select's source is a symbol).
// Shape: unpacked register file as in test/corpora/array-observation/array-design.sv.
module kid(input clk, input [7:0] a, output z);
  logic [8:1] m1 [0:3];
  logic [0:7] m2 [0:3];
  always_comb for (int i = 0; i < 4; i++) begin m1[i] = a ^ i[7:0]; m2[i] = a ^ i[7:0]; end
  assign z = ^a;
endmodule
module elem_unit(input clk, input [7:0] a, output z);
  kid u_dut(.clk(clk), .a(a), .z(z));
  // m2[1] = a ^ 1; declared bit 0 of a [0:7] vector is its MSB, a[7]. FALSE.
  n_asc: assert property (@(posedge clk) u_dut.m2[1][0] == !a[0] || z != z);
  // m1[1] = a ^ 1; declared bit 2 of [8:1] is zero-based bit 1, a[1]. FALSE.
  n_off: assert property (@(posedge clk) u_dut.m1[1][2] == !a[1] || z != z);
  // TRUE: declared bit 1 of [8:1] is the LSB, !a[0].
  t_off: assert property (@(posedge clk) u_dut.m1[1][1] == !a[0] || z != z);
  // TRUE: declared bit 7 of [0:7] is the LSB, !a[0].
  t_asc: assert property (@(posedge clk) u_dut.m2[1][7] == !a[0] || z != z);
endmodule
