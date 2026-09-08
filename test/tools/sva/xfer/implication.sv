// TEST DATA -- GENERATED, do not edit. The propagation test version
// of test/tools/sva/implication.sv.
//
// The same properties, written one level up, so that stage 3 of the
// support table has a real cross-level landing to measure: source
// entry `top.<label>', source instance `top', target instance
// `top.u_implication', one binding hop between them. A property written in
// the module it is about lands on itself, and a self-landing is not
// propagation.
//
// command: python3 scripts/sva_xfer.py --family test/tools/sva/implication.sv --out test/tools/sva/xfer
// source:  test/tools/sva/implication.sv
// sha256:  a1a1c6ff9ee4425357211fbea42ee444d5b7844957ca0a172ad4608bf6747ba1
// carried: no declarations to carry

// Everything the source file declared above the module -- a
// package, a typedef, an import -- travels with it: the asserts
// name it, and a file that dropped it would not elaborate.
// Implication is the shape almost every real obligation takes.

// The family module, with its assertions removed and nothing else
// changed. It is what `top' instantiates.
module implication(input clk, input rst_n, input logic a, b, c, d,
                   input logic [3:0] v);
endmodule

module top(input clk, input rst_n, input logic a, b, c, d,
                   input logic [3:0] v);
  i_overlap:    assert property (@(posedge clk) a |-> b);
  i_nonoverlap: assert property (@(posedge clk) a |=> b);
  i_guarded:    assert property (@(posedge clk) disable iff (!rst_n) a |=> b);
  i_chained:    assert property (@(posedge clk) a |-> b |-> c);
  i_conseq_seq: assert property (@(posedge clk) a |-> b ##1 c);
  i_ante_seq:   assert property (@(posedge clk) a ##1 b |-> c);
  i_conseq_neg: assert property (@(posedge clk) a |=> !b);
  i_vector:     assert property (@(posedge clk) (v == 4'hF) |=> a);

  implication u_implication(.clk(clk), .rst_n(rst_n), .a(a), .b(b), .c(c), .d(d), .v(v));
endmodule
