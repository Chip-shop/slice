// Invented minimal reproducer: a real-valued parameter that changes only a
// constant, so the standalone elaboration has the same signal names and types.
module child #(parameter real R = 1.0) (input logic clk, input logic en, output logic [3:0] o);
  assign o = en ? ((R > 2.0) ? 4'h7 : 4'h1) : 4'h0;
endmodule
module top(input logic clk, input logic en, output logic [3:0] o);
  child #(.R(3.5)) u (.clk(clk), .en(en), .o(o));
  p_val: assert property (@(posedge clk) en |-> o == 4'h1);
endmodule
