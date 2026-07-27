// Implication is the shape almost every real obligation takes.
module implication(input clk, input rst_n, input logic a, b, c, d,
                   input logic [3:0] v);
  i_overlap:    assert property (@(posedge clk) a |-> b);
  i_nonoverlap: assert property (@(posedge clk) a |=> b);
  i_guarded:    assert property (@(posedge clk) disable iff (!rst_n) a |=> b);
  i_chained:    assert property (@(posedge clk) a |-> b |-> c);
  i_conseq_seq: assert property (@(posedge clk) a |-> b ##1 c);
  i_ante_seq:   assert property (@(posedge clk) a ##1 b |-> c);
  i_conseq_neg: assert property (@(posedge clk) a |=> !b);
  i_vector:     assert property (@(posedge clk) (v == 4'hF) |=> a);
endmodule
