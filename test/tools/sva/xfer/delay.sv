// TEST DATA -- GENERATED, do not edit. The propagation test version
// of test/tools/sva/delay.sv.
//
// The same properties, written one level up, so that stage 3 of the
// support table has a real cross-level landing to measure: source
// entry `top.<label>', source instance `top', target instance
// `top.u_delay', one binding hop between them. A property written in
// the module it is about lands on itself, and a self-landing is not
// propagation.
//
// command: python3 scripts/sva_xfer.py --family test/tools/sva/delay.sv --out test/tools/sva/xfer
// source:  test/tools/sva/delay.sv
// sha256:  9708caf97ce60c47c40145a21dd131d34a49282332ffc671edc8b69e72105619
// carried: no declarations to carry

// Everything the source file declared above the module -- a
// package, a typedef, an import -- travels with it: the asserts
// name it, and a file that dropped it would not elaborate.
// Cycle delay, including the unbounded form. `##[1:$]` is the interesting
// one: it is where a bounded encoding and an automaton part company.

// The family module, with its assertions removed and nothing else
// changed. It is what `top' instantiates.
module delay(input clk, input rst_n, input logic a, b, c, d,
             input logic [3:0] v);
endmodule

module top(input clk, input rst_n, input logic a, b, c, d,
             input logic [3:0] v);
  d_zero:       assert property (@(posedge clk) a ##0 b);
  d_one:        assert property (@(posedge clk) a ##1 b);
  d_three:      assert property (@(posedge clk) a ##3 b);
  d_range:      assert property (@(posedge clk) a ##[1:3] b);
  d_range_zero: assert property (@(posedge clk) a ##[0:2] b);
  d_unbounded:  assert property (@(posedge clk) a ##[1:$] b);
  d_impl_range: assert property (@(posedge clk) a |-> ##[1:3] b);
  d_impl_unb:   assert property (@(posedge clk) a |-> ##[1:$] b);

  delay u_delay(.clk(clk), .rst_n(rst_n), .a(a), .b(b), .c(c), .d(d), .v(v));
endmodule
