module child(input clk, output logic signed [7:0] s);
  always_ff @(posedge clk) s <= 8'sd3;
endmodule
module top(input clk, output logic [7:0] y);
  child u(.clk(clk), .s(y));
  p_y: assert property (@(posedge clk) y != 8'h5);
endmodule
