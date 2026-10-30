// Whole-design oracle, read by yosys-slang (independent of hw-cbmc): the
// properties of ashr_unit.sv as immediate assertions.
// Bug (vendored hw-cbmc front end, verilog_typecheck_expr.cpp
// downwards_type_propagation): `>>>' on a signed operand inside an unsigned
// context keeps ID_ashr after the operand is converted to unsigned. By
// 1800-2017 11.8.1 the operand is unsigned there and `>>>' fills with 0; CBMC's
// ashr fills with the MSB. `veval evaluate'/`prove' (and EBMC) decide the
// wrong property; the printed product (`unsigned'(s) >>> 3', read by Yosys)
// does not, so `veval check' and `veval prove' disagree.
// Shape: signed mantissa port of benchmark/PLENA_fp_sfu/.../fp_ieee_partition.sv.
module kid(input clk, input [3:0] a, output logic signed [3:0] s);
  assign s = a;
endmodule
module ashr_unit(input clk, input [3:0] a, output signed [3:0] s);
  kid u_dut(.clk(clk), .a(a), .s(s));
  // FALSE by the LRM: (s >>> 3) is 0 or 1 here (unsigned context), never 4'b1111.
  always @* n_ashr: assert((s >>> 3) == 4'b1111 || s >= 4'sd0);
  // TRUE by the LRM.
  always @* t_ashr: assert((s >>> 3) <= 4'b0001);
endmodule
