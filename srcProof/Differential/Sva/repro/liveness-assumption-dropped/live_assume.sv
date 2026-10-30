// Under the implicit always, env_live says `a' holds infinitely often and
// env_stop says once c holds, a never holds again. Together they exclude
// every trace on which c is ever 1, so never_c HOLDS under the written
// assumptions (no admitted infinite trace has c = 1).
module top(input clk, input a, input c);
  env_live: assume property (@(posedge clk) s_eventually a);
  env_stop: assume property (@(posedge clk) c |-> always !a);
  never_c:  assert property (@(posedge clk) !c);
endmodule
