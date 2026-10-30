// Bug: a constant tie-off wider than its port is printed WITHOUT its
// truncation. sigma has `t4 <- cast(43981, unsignedbv[4])'; ModuleSpec.cpp
// designContracts (line ~1009) prints it with plain expr2verilog (no
// prepareTypedPrint), whose convert_typecast ignores casts, giving
//     sigma_tie_N: assume property (@(posedge clk) t4 == 16'hABCD);
// For a 4-bit t4 that is unsatisfiable, so the product's environment is empty
// and every assertion of the module is vacuously proved.
// (prove/Environment.cpp:437 skips exactly this case for its own premises.)
// Shape: literal tie-offs on instance ports, as `.op_mod_i(1'b0)' and
// `.FpFmtConfig(5'b10000)' in benchmark/coral-npu .../rvv_backend_fma.sv; a
// literal wider than its port is what Verilog permits and truncates.
module kid(input clk, input [7:0] a, input [3:0] t4, output [7:0] y);
  reg [7:0] r; always_ff @(posedge clk) r <= a ^ {t4, t4}; assign y = r;
endmodule
module tie_unit(input clk, input [7:0] a, output [7:0] y);
  kid u_dut(.clk(clk), .a(a), .t4(16'hABCD), .y(y));
  // TRUE: t4 is 4'hD.
  t_y: assert property (@(posedge clk) ##1 y == ($past(a) ^ 8'hDD));
  // FALSE.
  n_y: assert property (@(posedge clk) ##1 y == ($past(a) ^ 8'hBB));
endmodule
