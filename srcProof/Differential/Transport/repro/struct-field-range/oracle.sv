// Whole-design oracle, read by yosys-slang (independent of hw-cbmc): the
// properties of field_unit.sv as immediate assertions.
// Bug (product text): a select on a member of an internal packed struct whose
// field is declared with a non-zero offset ([8:1], [3:1]) is printed with
// zero-based indices (`u_dut.q.bits[2 - 1]', `u_dut.q.bits[7:5]') and is read
// with the field's DECLARED range. Same class as srcProof/Transport B5: the
// size cast in ModuleSpec.cpp `bare' fires only when the select's source is a
// symbol. `veval check' refuses these targets (no observation binding for a
// member); the `veval transport' product is wrong.
// Shape: struct-typed pipeline registers read as `inst_q[i].bits[7:5]' in
// benchmark/coral-npu/rtl/src/hdl/verilog/rvv/design/RvvFrontEnd.sv.
module kid(input clk, input [11:0] a, output z);
  typedef struct packed { logic [3:1] op; logic v; logic [8:1] bits; } inst_t;
  inst_t q;
  assign q = a;
  assign z = ^a;
endmodule
module field_unit(input clk, input [11:0] a, output z);
  kid u_dut(.clk(clk), .a(a), .z(z));
  always @* t_fb: assert(u_dut.q.bits[2] == a[1] || z != z);
  always @* t_fs: assert(u_dut.q.bits[8:6] == a[7:5] || z != z);
  always @* t_fo: assert(u_dut.q.op[3] == a[11] || z != z);
  // FALSE: bits[3] is a[2]. The product prints u_dut.q.bits[3 - 1] (declared bit 2,
  // a[1]) and proves it.
  always @* n_fb: assert(u_dut.q.bits[3] == a[1] || z != z);
endmodule
