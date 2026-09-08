// TEST DATA -- GENERATED, do not edit. The propagation test version
// of test/tools/sva/sampled.sv.
//
// The same properties, written one level up, so that stage 3 of the
// support table has a real cross-level landing to measure: source
// entry `top.<label>', source instance `top', target instance
// `top.u_sampled', one binding hop between them. A property written in
// the module it is about lands on itself, and a self-landing is not
// propagation.
//
// command: python3 scripts/sva_xfer.py --family test/tools/sva/sampled.sv --out test/tools/sva/xfer
// source:  test/tools/sva/sampled.sv
// sha256:  09cb345c70189e3abd99c7de39d0522f8803dcf57f6713f0ee9be4d161389715
// carried: no declarations to carry

// Everything the source file declared above the module -- a
// package, a typedef, an import -- travels with it: the asserts
// name it, and a file that dropped it would not elaborate.
// Sampled value functions. These are pervasive in hand-written SVA, and they
// are not temporal operators -- they lower to extra state, so they exercise a
// different part of the frontend than the operators above.

// The family module, with its assertions removed and nothing else
// changed. It is what `top' instantiates.
module sampled(input clk, input rst_n, input logic a, b, c, d,
               input logic [3:0] v);
endmodule

module top(input clk, input rst_n, input logic a, b, c, d,
               input logic [3:0] v);
  v_past:       assert property (@(posedge clk) a |-> $past(b));
  v_past_n:     assert property (@(posedge clk) a |-> $past(b, 2));
  v_rose:       assert property (@(posedge clk) $rose(a) |=> b);
  v_fell:       assert property (@(posedge clk) $fell(a) |=> b);
  v_stable:     assert property (@(posedge clk) a |-> $stable(v));
  v_changed:    assert property (@(posedge clk) a |-> $changed(v));
  v_onehot:     assert property (@(posedge clk) a |-> $onehot(v));
  v_onehot0:    assert property (@(posedge clk) a |-> $onehot0(v));
  v_countones:  assert property (@(posedge clk) a |-> $countones(v) == 2);

  sampled u_sampled(.clk(clk), .rst_n(rst_n), .a(a), .b(b), .c(c), .d(d), .v(v));
endmodule
