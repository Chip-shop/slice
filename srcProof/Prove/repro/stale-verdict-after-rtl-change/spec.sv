module stale_unit(input logic clk, input logic [3:0] x, output logic [3:0] out);
  chip u_dut(.clk(clk), .x(x), .out(out));
  p_not5: assert property (@(posedge clk) out != 4'd5);
endmodule
