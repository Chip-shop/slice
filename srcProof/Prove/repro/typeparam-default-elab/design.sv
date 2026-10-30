// Shape: PLENA fixed_mult.sv (benchmark/PLENA_fp_sfu/rtl/src/src/basic_components/
// fixed_operation/rtl/fixed_mult.sv): a multiplier whose product width is a
// `parameter type'. Here the product type is overridden at the instance to a
// narrower type, and only an internal net (not a port) depends on it.
module fixed_mult_zero #(
    parameter type TYPE_PRODUCT = logic [7:0]
) (
    input  logic       clk,
    input  logic [3:0] data_a,
    input  logic [3:0] data_b,
    output logic       zero
);
  TYPE_PRODUCT product;
  assign product = data_a * data_b;
  assign zero = (product == '0);
endmodule

module chip(input logic clk, input logic [3:0] a, input logic [3:0] b,
            output logic z);
  fixed_mult_zero #(.TYPE_PRODUCT(logic [3:0])) u_mult(
      .clk(clk), .data_a(a), .data_b(b), .zero(z));
endmodule
