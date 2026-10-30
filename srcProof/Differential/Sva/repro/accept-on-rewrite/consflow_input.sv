// The same property through the native SBY compiler (consflow_sva_monitor).
module consflow_sva_input(input clk, input a, input b, input r);
 p: assert property (@(posedge clk) accept_on(r) (a |=> b));
endmodule
