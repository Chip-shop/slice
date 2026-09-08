// TEST DATA -- GENERATED, do not edit. The propagation test version
// of test/tools/sva/property_ops.sv.
//
// The same properties, written one level up, so that stage 3 of the
// support table has a real cross-level landing to measure: source
// entry `top.<label>', source instance `top', target instance
// `top.u_property_ops', one binding hop between them. A property written in
// the module it is about lands on itself, and a self-landing is not
// propagation.
//
// command: python3 scripts/sva_xfer.py --family test/tools/sva/property_ops.sv --out test/tools/sva/xfer
// source:  test/tools/sva/property_ops.sv
// sha256:  56a838a3e40237c26c0f4c524a7bf798f007f40a47a74122e56ed4bd174444b8
// carried: no declarations to carry

// Everything the source file declared above the module -- a
// package, a typedef, an import -- travels with it: the asserts
// name it, and a file that dropped it would not elaborate.
// Property-level temporal operators, including the liveness ones. A monitor
// with a liveness part needs more than reachability to discharge, so knowing
// which of these convert tells us which properties stay in the safety world.

// The family module, with its assertions removed and nothing else
// changed. It is what `top' instantiates.
module property_ops(input clk, input rst_n, input logic a, b, c, d,
                    input logic [3:0] v);
endmodule

module top(input clk, input rst_n, input logic a, b, c, d,
                    input logic [3:0] v);
  p_until:      assert property (@(posedge clk) a until b);
  p_s_until:    assert property (@(posedge clk) a s_until b);
  p_until_with: assert property (@(posedge clk) a until_with b);
  p_eventually: assert property (@(posedge clk) s_eventually a);
  p_nexttime:   assert property (@(posedge clk) nexttime a);
  p_s_nexttime: assert property (@(posedge clk) s_nexttime a);
  p_always_rng: assert property (@(posedge clk) always [1:3] a);
  p_ifelse:     assert property (@(posedge clk) if (a) b else c);
  p_impl_live:  assert property (@(posedge clk) a |-> s_eventually b);

  property_ops u_property_ops(.clk(clk), .rst_n(rst_n), .a(a), .b(b), .c(c), .d(d), .v(v));
endmodule
