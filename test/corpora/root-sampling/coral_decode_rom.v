// SHAPE PROVENANCE: Coral rvv_backend_decode_unit_lsu, DECODE_UNIT[0].
// Declaration, initialization and read expression copied from frozen
// benchmark/coral-npu/netlist/design.v:397659-397671, SHA-256
// 00fb5a8133f0e217f053191826bdecf0160750ba6ac94294ae3ce637e27b03b0.
// The test wrapper exposes the original read index and result as ports.
module coral_decode_rom(input [2:0] emul_vd_nf, output [4:0] _00123_);
  reg [4:0] \$auto$proc_rom.cc:155:do_switch$10858  [7:0];
  initial begin
    \$auto$proc_rom.cc:155:do_switch$10858 [0] = 5'h1f;
    \$auto$proc_rom.cc:155:do_switch$10858 [1] = 5'h1e;
    \$auto$proc_rom.cc:155:do_switch$10858 [2] = 5'h1c;
    \$auto$proc_rom.cc:155:do_switch$10858 [3] = 5'h18;
    \$auto$proc_rom.cc:155:do_switch$10858 [4] = 5'h1d;
    \$auto$proc_rom.cc:155:do_switch$10858 [5] = 5'h1b;
    \$auto$proc_rom.cc:155:do_switch$10858 [6] = 5'h1a;
    \$auto$proc_rom.cc:155:do_switch$10858 [7] = 5'h19;
  end
  assign _00123_ = \$auto$proc_rom.cc:155:do_switch$10858 [emul_vd_nf[2:0]];
endmodule
