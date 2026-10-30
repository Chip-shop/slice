// Bug (vendored hw-cbmc front end): a part select on the outer dimension of a
// packed multi-dimensional array selects BITS of the flattened vector instead
// of ELEMENTS (1800-2017 7.4.5: `dq[2:1]' of `logic [3:0][7:0] dq' is elements
// 2..1, 16 bits). veval reads the boundary property with hw-cbmc's meaning, so
// `veval evaluate'/`prove' decide a different property and the transported
// copy carries that meaning into the product (`2'(32'({...}) >> 1)').
// Shape: `input T [N-1:0] data_in' of
// benchmark/coral-npu/rtl/src/hdl/verilog/rvv/design/MultiFifo.sv.
module stage1(input clk, input logic [3:0][7:0] data_in, output logic [3:0][7:0] data_out);
  always_ff @(posedge clk) data_out <= data_in;
endmodule
module packed_range_unit(input clk, input [31:0] din, output [31:0] dout);
  logic [3:0][7:0] di, dq;
  assign di = din;
  stage1 u_dut(.clk(clk), .data_in(di), .data_out(dq));
  assign dout = dq;
  // FALSE in SystemVerilog: dq[2:1] is $past(din[23:8]) (16 bits), compared
  // with the 2-bit $past(di[0][2:1]). hw-cbmc reads dq[2:1] as bits 2..1.
  n_rng: assert property (@(posedge clk) ##1 dq[2:1] == $past(di[0][2:1]));
endmodule
