// TEST DATA -- GENERATED, do not edit. The propagation test version
// of test/tools/sva/repetition.sv.
//
// The same properties, written one level up, so that stage 3 of the
// support table has a real cross-level landing to measure: source
// entry `top.<label>', source instance `top', target instance
// `top.u_repetition', one binding hop between them. A property written in
// the module it is about lands on itself, and a self-landing is not
// propagation.
//
// command: python3 scripts/sva_xfer.py --family test/tools/sva/repetition.sv --out test/tools/sva/xfer
// source:  test/tools/sva/repetition.sv
// sha256:  2b1614d59996cdc84d3cb8065df14a4a0966b3729eefd7a8a701e35cccc6d7a3
// carried: no declarations to carry

// Everything the source file declared above the module -- a
// package, a typedef, an import -- travels with it: the asserts
// name it, and a file that dropped it would not elaborate.
// Repetition. The goto and non-consecutive forms are the ones most likely to
// fall outside the fragment.

// The family module, with its assertions removed and nothing else
// changed. It is what `top' instantiates.
module repetition(input clk, input rst_n, input logic a, b, c, d,
                  input logic [3:0] v);
endmodule

module top(input clk, input rst_n, input logic a, b, c, d,
                  input logic [3:0] v);
  r_consec:     assert property (@(posedge clk) a[*3]);
  r_range:      assert property (@(posedge clk) a[*1:3]);
  r_unbounded:  assert property (@(posedge clk) a[*1:$]);
  r_zero:       assert property (@(posedge clk) a[*0:2] ##1 b);
  r_goto:       assert property (@(posedge clk) a[->2]);
  r_nonconsec:  assert property (@(posedge clk) a[=2]);
  r_impl:       assert property (@(posedge clk) a |-> b[*2]);
  r_seq:        assert property (@(posedge clk) (a ##1 b)[*2]);

  repetition u_repetition(.clk(clk), .rst_n(rst_n), .a(a), .b(b), .c(c), .d(d), .v(v));
endmodule
