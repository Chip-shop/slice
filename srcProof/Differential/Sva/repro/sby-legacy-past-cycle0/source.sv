// `!$past(a) |-> b': both of veval's monitor encodings take $past before
// the first tick as 0 (SvaMonitor.cpp, matching EBMC instrument_past), so
// the attempt at cycle 0 requires b(0). The forced trace has b(0)=0.
module child(input clk, input ib, input ia, output b, output a);
  assign b = ib; assign a = ia;
endmodule
module top(input clk, input ib, input ia);
  wire b, a;
  child u_c(.clk(clk), .ib(ib), .ia(ia), .b(b), .a(a));
  pp: assert property (@(posedge clk) !$past(a) |-> b);
  // forcing for the monolithic run: b low only at cycle 0, a always low
  reg [3:0] tcnt = 0;
  always @(posedge clk) if (tcnt != 4'd15) tcnt <= tcnt + 1;
  f1: assume property (@(posedge clk) ib == (tcnt != 4'd0));
  f2: assume property (@(posedge clk) !ia);
endmodule
