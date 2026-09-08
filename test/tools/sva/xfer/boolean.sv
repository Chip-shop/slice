// TEST DATA -- GENERATED, do not edit. The propagation test version
// of test/tools/sva/boolean.sv.
//
// The same properties, written one level up, so that stage 3 of the
// support table has a real cross-level landing to measure: source
// entry `top.<label>', source instance `top', target instance
// `top.u_boolean', one binding hop between them. A property written in
// the module it is about lands on itself, and a self-landing is not
// propagation.
//
// command: python3 scripts/sva_xfer.py --family test/tools/sva/boolean.sv --out test/tools/sva/xfer
// source:  test/tools/sva/boolean.sv
// sha256:  82358e6275609990c25e2233c89eb665e0a5c579645641f3dfb24daaa4e7fda7
// carried: no declarations to carry

// Everything the source file declared above the module -- a
// package, a typedef, an import -- travels with it: the asserts
// name it, and a file that dropped it would not elaborate.
// Plain boolean properties: the floor of the fragment. If any of these fail
// to convert, nothing else will.

// The family module, with its assertions removed and nothing else
// changed. It is what `top' instantiates.
module boolean(input clk, input rst_n, input logic a, b, c, d,
               input logic [3:0] v);
endmodule

module top(input clk, input rst_n, input logic a, b, c, d,
               input logic [3:0] v);
  b_plain:      assert property (@(posedge clk) a);
  b_negation:   assert property (@(posedge clk) not a);
  b_and:        assert property (@(posedge clk) a && b);
  b_or:         assert property (@(posedge clk) a || b);
  b_vector:     assert property (@(posedge clk) v != 4'd0);
  b_always:     assert property (@(posedge clk) always a);
  b_disable:    assert property (@(posedge clk) disable iff (!rst_n) a);
  b_prop_and:   assert property (@(posedge clk) a and b);
  b_prop_or:    assert property (@(posedge clk) a or b);

  boolean u_boolean(.clk(clk), .rst_n(rst_n), .a(a), .b(b), .c(c), .d(d), .v(v));
endmodule
