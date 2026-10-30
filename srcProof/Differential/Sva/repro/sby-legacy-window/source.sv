module child(input clk, input ib, input ia, output b, output a);
  assign b = ib; assign a = ia;
endmodule
module top(input clk, input ib, input ia);
  wire b, a;
  child u_c(.clk(clk), .ib(ib), .ia(ia), .b(b), .a(a));
  n2: assert property (@(posedge clk) nexttime [2] b);
  o2: assert property (@(posedge clk) !a or nexttime [2] b);
endmodule
