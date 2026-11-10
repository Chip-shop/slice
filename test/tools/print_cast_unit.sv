// Controlled printing probes, not architectural promises.
// Binding shape: one packed lane at a nonzero offset, as in partial_unit.sv
// and PLENA's real systolic-array element connections. Numeric conversions
// exercise the explicit casts used by the Coral full-vector MAC references.
module print_cast_lane(input clk, input [7:0] data, output q);
  assign q = data[0];
endmodule
module print_cast_unit(input clk, input [31:0] bus, output q);
  print_cast_lane u_lane(.clk(clk), .data(bus[15:8]), .q(q));
  p_resize: assert property (@(posedge clk) 16'(bus[15:8]) == 16'd255);
  p_sign_extend: assert property (@(posedge clk) $signed(16'($signed(bus[15:8]))) < 16'sd0);
  p_bool_resize: assert property (@(posedge clk) ~32'(bus[15:8] == 8'hff) == 32'hfffffffe);
endmodule
