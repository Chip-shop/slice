module consflow_sva_input(input clk, input a, input en, input b);
 p: assert property (@(posedge clk) $past(a, 1, en) |-> b);
endmodule
