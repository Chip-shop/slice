// $past(a, 1, en) is the value a had at the most recent earlier clock tick
// at which en held (1800-2017 16.9.3); with en never true it is the initial
// value (0 under the tool's convention). Trace: a = 1, en = 0, b = 0 at
// every cycle. Gated reading: antecedent is always 0, the property HOLDS.
module top(input clk);
  wire a = 1'b1, en = 1'b0, b = 1'b0;
  p_gated: assert property (@(posedge clk) $past(a, 1, en) |-> b);
endmodule
