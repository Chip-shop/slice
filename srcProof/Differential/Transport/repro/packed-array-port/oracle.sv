// Whole-design oracle, read by yosys-slang (independent of hw-cbmc): the
// properties of packed_port_unit.sv as immediate assertions.
// Bug: a port of packed-array type is declared 1 bit wide in the product
// (ModuleSpec.cpp declaredPorts: width stays 1 unless the type is
// unsignedbv/signedbv), so the child is checked with 31 of its 32 input bits
// tied to 0. Shape: `input T [N-1:0] data_in' of
// benchmark/coral-npu/rtl/src/hdl/verilog/rvv/design/MultiFifo.sv (T = logic [7:0], N = 4).
module stage1(input clk, input logic [3:0][7:0] data_in, output logic [3:0][7:0] data_out);
  always_ff @(posedge clk) data_out <= data_in;
endmodule
module packed_port_unit(input clk, input [31:0] din, output [31:0] dout);
  logic [3:0][7:0] di, dq;
  assign di = din;
  stage1 u_dut(.clk(clk), .data_in(di), .data_out(dq));
  assign dout = dq;
  // FALSE: dq takes any value din had.
  always @* n_shift: assert((dq >> 8) == 32'd0);
  // FALSE.
  always @* n_whole: assert(dq < 32'd2);
endmodule
