// The design's only register toggles on posedge clk. Properties sampled on
// another clock or edge are NOT the same sentence as the posedge-clk one.
//   p_clk2: with clk2 ticking on every second posedge of clk, q is sampled
//           at the same phase each time, so `q |=> !q' FAILS on that
//           clk2 (clk2 is a free input; nothing ties it to clk).
//   p_neg:  sampled at negedge clk.
module child(input clk, output reg q);
  initial q = 1'b0;
  always @(posedge clk) q <= !q;
endmodule
module top(input clk, input clk2, output q);
  child u_c(.clk(clk), .q(q));
  p_clk2: assert property (@(posedge clk2) q |=> !q);
  p_neg:  assert property (@(negedge clk) q |=> !q);
endmodule
