// Independent oracle: the identity the symbolic evaluator certifies.
module oracle_top(input logic clk, input logic [7:0] x);
  logic [7:0] y;
  nested_cast u(.x(x), .y(y));
  p_identity: assert property (@(posedge clk) y == x);
endmodule
