// A child whose structure depends on a type parameter, which the instance
// harness cannot express (InstanceHarness passes integer parameters only).
module stage #(parameter type T = logic) (input logic clk, input T d, output T q);
  always_ff @(posedge clk) q <= d;
endmodule
module mm_top(input logic clk, input logic [3:0] d, output logic [3:0] q);
  stage #(.T(logic [3:0])) u_stage(.clk(clk), .d(d), .q(q));
  p_follow: assert property (@(posedge clk) q == $past(d));
endmodule
