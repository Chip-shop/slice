// reject_on(r) P must reject an attempt when r holds at ANY cycle of the
// attempt's evaluation (1800-2017 16.12.14, Annex F.5: w |= reject_on(b) P
// iff w |= P and every i with w^i |= b has w^{0,i-1} BOTTOM^omega |= P).
// Trace (forced by the counter, no free inputs):
//   cycle   0 1 2 3 ...
//   a       1 0 0 0
//   b       1 0 0 0
//   c       0 1 0 0
//   r       0 1 0 0
// Attempt 0: a(0)=1 starts `reject_on(r) (b ##1 c)' at cycle 0; the
// sequence is still being evaluated at cycle 1 when r(1)=1, so the
// attempt is REJECTED: the property FAILS at cycle 1. Every other attempt
// is vacuous (a=0).
module top(input clk);
  reg [3:0] cnt = 0;
  always @(posedge clk) if (cnt != 4'd15) cnt <= cnt + 1;
  wire a = (cnt == 4'd0);
  wire b = (cnt == 4'd0);
  wire c = (cnt == 4'd1);
  wire r = (cnt == 4'd1);
  p_reject: assert property (@(posedge clk) a |-> reject_on(r) (b ##1 c));
  p_sync:   assert property (@(posedge clk) a |-> sync_reject_on(r) (b ##1 c));
endmodule
