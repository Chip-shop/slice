module leaf(input clk, input true, input a, output y);
  assign y = a & true;
endmodule
module chain(input clk, input true, input t2, input a, output y);
  leaf u_leaf(.clk(clk), .true(t2), .a(a), .y(y));
endmodule
module true_unit(input clk, input true, input t2, input a, output y);
  chain u_dut(.clk(clk), .true(true), .t2(t2), .a(a), .y(y));
  q_y_needs_t2: assert property (@(posedge clk) y |-> t2);
  p_y_needs_true: assert property (@(posedge clk) y |-> true);
endmodule
