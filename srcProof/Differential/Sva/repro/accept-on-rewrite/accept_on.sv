// accept_on(r) P must accept an attempt when r holds at ANY cycle of the
// attempt's evaluation (1800-2017 16.12.14, Annex F.5: w |= accept_on(b) P
// iff w |= P or some i has w^i |= b and w^{0,i-1} T^omega |= P).
// Trace (forced by the counter, no free inputs):
//   cycle   0 1 2 3 ...
//   a       1 0 0 0
//   b       0 0 0 0
//   r       0 1 0 0
// Attempt 0: a(0)=1, b(1)=0 would fail `a |=> b' at cycle 1, but r(1)=1
// arrives during the attempt, so it is accepted. Every other attempt is
// vacuous (a=0). The property HOLDS.
module top(input clk);
  reg [3:0] cnt = 0;
  always @(posedge clk) if (cnt != 4'd15) cnt <= cnt + 1;
  wire a = (cnt == 4'd0);
  wire b = 1'b0;
  wire r = (cnt == 4'd1);
  p_accept: assert property (@(posedge clk) accept_on(r) (a |=> b));
  p_sync:   assert property (@(posedge clk) sync_accept_on(r) (a |=> b));
endmodule
