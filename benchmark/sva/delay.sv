// Cycle delay, including the unbounded form. `##[1:$]` is the interesting
// one: it is where a bounded encoding and an automaton part company.
module delay(input clk, input rst_n, input logic a, b, c, d,
             input logic [3:0] v);
  d_zero:       assert property (@(posedge clk) a ##0 b);
  d_one:        assert property (@(posedge clk) a ##1 b);
  d_three:      assert property (@(posedge clk) a ##3 b);
  d_range:      assert property (@(posedge clk) a ##[1:3] b);
  d_range_zero: assert property (@(posedge clk) a ##[0:2] b);
  d_unbounded:  assert property (@(posedge clk) a ##[1:$] b);
  d_impl_range: assert property (@(posedge clk) a |-> ##[1:3] b);
  d_impl_unb:   assert property (@(posedge clk) a |-> ##[1:$] b);
endmodule
