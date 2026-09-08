// TEST DATA -- GENERATED, do not edit. The propagation test version
// of test/tools/sva/sequence_ops.sv.
//
// The same properties, written one level up, so that stage 3 of the
// support table has a real cross-level landing to measure: source
// entry `top.<label>', source instance `top', target instance
// `top.u_sequence_ops', one binding hop between them. A property written in
// the module it is about lands on itself, and a self-landing is not
// propagation.
//
// command: python3 scripts/sva_xfer.py --family test/tools/sva/sequence_ops.sv --out test/tools/sva/xfer
// source:  test/tools/sva/sequence_ops.sv
// sha256:  bfc994e302abb609d8172d8d6a35e7c15a872599d72b547cec0614683bc61202
// carried: no declarations to carry

// Everything the source file declared above the module -- a
// package, a typedef, an import -- travels with it: the asserts
// name it, and a file that dropped it would not elaborate.
// Sequence operators. `throughout` and `within` are common in handshake
// specifications, so their status matters more than the others.

// The family module, with its assertions removed and nothing else
// changed. It is what `top' instantiates.
module sequence_ops(input clk, input rst_n, input logic a, b, c, d,
                    input logic [3:0] v);
endmodule

module top(input clk, input rst_n, input logic a, b, c, d,
                    input logic [3:0] v);
  s_and:        assert property (@(posedge clk) (a ##1 b) and (c ##1 d));
  s_or:         assert property (@(posedge clk) (a ##1 b) or (c ##1 d));
  s_intersect:  assert property (@(posedge clk) (a ##1 b) intersect (c ##1 d));
  s_within:     assert property (@(posedge clk) (a ##1 b) within (c ##1 d ##1 c));
  s_throughout: assert property (@(posedge clk) a throughout (b ##1 c));
  s_firstmatch: assert property (@(posedge clk) first_match(a ##[1:3] b));
  s_impl_thr:   assert property (@(posedge clk) a |-> b throughout (c ##1 d));

  sequence_ops u_sequence_ops(.clk(clk), .rst_n(rst_n), .a(a), .b(b), .c(c), .d(d), .v(v));
endmodule
