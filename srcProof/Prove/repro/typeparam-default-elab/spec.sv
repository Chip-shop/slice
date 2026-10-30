module typeparam_unit(input logic clk, input logic [3:0] a, input logic [3:0] b,
                      output logic z);
  chip u_dut(.clk(clk), .a(a), .b(b), .z(z));
  p_zero_needs_zero_operand: assert property (@(posedge clk)
      z |-> (a == 4'd0 || b == 4'd0));
endmodule
