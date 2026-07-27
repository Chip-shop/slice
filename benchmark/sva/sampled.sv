// Sampled value functions. These are pervasive in hand-written SVA, and they
// are not temporal operators -- they lower to extra state, so they exercise a
// different part of the frontend than the operators above.
module sampled(input clk, input rst_n, input logic a, b, c, d,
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
endmodule
