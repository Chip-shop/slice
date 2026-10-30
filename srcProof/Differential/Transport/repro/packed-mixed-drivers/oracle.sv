// Whole-design oracle, read by yosys-slang (independent of hw-cbmc): the
// properties of mixed_unit.sv as immediate assertions.
// Bug (vendored hw-cbmc front end, silent mis-model): when one element of a
// packed array is driven by a continuous assignment and another by an
// always_comb block, the always_comb result is computed into `stage_aux*'
// wires and never connected to the variable, so `stage[1]' is unconstrained
// (`ebmc --show-trans': `stage_aux1 == (stage WITH 1:=stage[0])', nothing
// drives stage). `veval evaluate' then refutes a true property, monolithic and
// transported alike. Yosys and slang accept and model the design.
// Shape: benchmark/coral-npu/rtl/src/hdl/verilog/rvv/common/barrel_shifter.sv
// (`assign stage[0] = din;' plus always_comb writes to stage[j+1]).
module mixed_unit(input clk, input [7:0] din, input s, output [7:0] dout);
  logic [1:0][7:0] stage;
  assign stage[0] = din;
  always_comb begin
    if (s) stage[1] = {stage[0][6:0], 1'b0};
    else stage[1] = stage[0];
  end
  assign dout = stage[1];
  // TRUE.
  always @* t_p: assert(!s -> dout == din);
endmodule
