// The same two properties and the same forced trace, decided by veval's own
// monitor path (veval evaluate). Expected and observed: bounded-clean.
module top(input clk, input b, input a);
  reg [3:0] tcnt = 0;
  always @(posedge clk) if (tcnt != 4'd15) tcnt <= tcnt + 1;
  f_b: assume property (@(posedge clk) b == (tcnt != 4'd1));
  f_a: assume property (@(posedge clk) !a);
  n2: assert property (@(posedge clk) nexttime [2] b);
  o2: assert property (@(posedge clk) !a or nexttime [2] b);
endmodule
