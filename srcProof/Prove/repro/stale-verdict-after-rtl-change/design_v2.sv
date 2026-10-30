// Version 2: the mask changed (an RTL edit); x = 5 now gives y = 5.
// Shape: a masked/field-select output as in test/tools/premise_validation_unit.sv
// (pv_leaf drives y from a selected input).
module leaf(input logic clk, input logic [3:0] lo, output logic [3:0] y);
  assign y = lo & 4'd5;
endmodule
module chip(input logic clk, input logic [3:0] x, output logic [3:0] out);
  leaf u_leaf(.clk(clk), .lo(x), .y(out));
endmodule
