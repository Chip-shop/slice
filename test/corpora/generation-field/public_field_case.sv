// TEST ONLY layer around unchanged historical public_demo module.
// Consumer is the registered OR shape from concat_refused_unit.sv,
// with an explicit width parameter for a 64-bit sink; not real chip RTL.
module public_field_sink #(parameter W=64)(input clk, input rst_n,
 input [W-1:0] d, output logic observed);
 always @(posedge clk) observed <= |d;
endmodule
module public_field_case(input clk, input rst_n, input [31:0] isa,
 output observed);
 wire [63:0] instr_simd;
 demo_decode u_decode(.isa(isa),.instr_simd(instr_simd));
 public_field_sink #(.W(64)) u_sink(.clk(clk),.rst_n(rst_n),
 .d(instr_simd),.observed(observed));
 p_offset: assert property (@(posedge clk) disable iff(!rst_n) isa[15:12] != 4'hA);
 p_cross: assert property (@(posedge clk) disable iff(!rst_n) isa[13:10] != 4'h5);
endmodule
