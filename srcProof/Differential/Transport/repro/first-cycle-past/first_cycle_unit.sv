// Bug (src/verification/SbyHarness.cpp:207): a plain property that uses $past is
// encoded with guard `veval_started', so it is not checked in the first cycle.
// A concurrent assertion is evaluated at every clock tick, the first included.
module kid(input clk, input [7:0] d, output logic [7:0] q);
  always_ff @(posedge clk) q <= 8'd0;   // no reset: q is free in the first cycle
endmodule
module first_cycle_unit(input clk, input [7:0] d, output [7:0] q);
  kid u_dut(.clk(clk), .d(d), .q(q));
  // FALSE in cycle 0 (the $past disjunct is false for every value).
  n_c0:  assert property (@(posedge clk) q == 8'd0 || $past(d) != $past(d));
  // The same property without $past: refuted, as it should be.
  n_c0b: assert property (@(posedge clk) q == 8'd0);
endmodule
