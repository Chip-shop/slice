// Clock named clk_i (lowRISC convention); one input tied off at the parent.
module leaf(input logic clk_i, input logic [3:0] mode_i, input logic d_i, output logic q_o);
  always_ff @(posedge clk_i) q_o <= (mode_i == 4'b0101) ? d_i : 1'b0;
endmodule
module tie_top(input logic clk_i, input logic d_i, output logic q_o);
  leaf u_leaf(.clk_i(clk_i), .mode_i(4'b0101), .d_i(d_i), .q_o(q_o));
endmodule
