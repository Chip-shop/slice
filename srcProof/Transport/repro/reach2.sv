module kid(input [3:0] q); endmodule
module top(input [3:0] a, output [3:0] b);
  assign b = a;
  kid u(.q(a));
endmodule
