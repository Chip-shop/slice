// Property-level temporal operators, including the liveness ones. A monitor
// with a liveness part needs more than reachability to discharge, so knowing
// which of these convert tells us which properties stay in the safety world.
module property_ops(input clk, input rst_n, input logic a, b, c, d,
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
endmodule
