// Sequence operators. `throughout` and `within` are common in handshake
// specifications, so their status matters more than the others.
module sequence_ops(input clk, input rst_n, input logic a, b, c, d,
                    input logic [3:0] v);
  s_and:        assert property (@(posedge clk) (a ##1 b) and (c ##1 d));
  s_or:         assert property (@(posedge clk) (a ##1 b) or (c ##1 d));
  s_intersect:  assert property (@(posedge clk) (a ##1 b) intersect (c ##1 d));
  s_within:     assert property (@(posedge clk) (a ##1 b) within (c ##1 d ##1 c));
  s_throughout: assert property (@(posedge clk) a throughout (b ##1 c));
  s_firstmatch: assert property (@(posedge clk) first_match(a ##[1:3] b));
  s_impl_thr:   assert property (@(posedge clk) a |-> b throughout (c ##1 d));
endmodule
