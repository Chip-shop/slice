// Controlled encoding regression, not a paper benchmark.
// Shape provenance: Coral rvv_backend_decode_unit_lsu's proc_rom is a
// read-only initialized memory, even though its source decoder is combinational.
// The second memory deliberately leaves its contents unspecified and has two
// read ports; the third has a real write port. They check modeling boundaries.
module rom_model(
  input clk,
  input [2:0] addr,
  input [2:0] other_addr,
  input write_en,
  input [7:0] data,
  output [15:0] decoded,
  output [7:0] unknown_a,
  output [7:0] unknown_b,
  output [7:0] writable_out
);
  reg [15:0] fixed_rom [0:7];
  initial begin
    fixed_rom[0]=16'h0001; fixed_rom[1]=16'h0023;
    fixed_rom[2]=16'h0456; fixed_rom[3]=16'h0789;
    fixed_rom[4]=16'h0abc; fixed_rom[5]=16'h0def;
    fixed_rom[6]=16'h1357; fixed_rom[7]=16'h2468;
  end
  reg [7:0] unspecified_rom [0:7];
  reg [7:0] writable_memory [0:7];
  assign decoded = fixed_rom[addr];
  assign unknown_a = unspecified_rom[addr];
  assign unknown_b = unspecified_rom[other_addr];
  always @(posedge clk) if (write_en) writable_memory[addr] <= data;
  assign writable_out = writable_memory[addr];
endmodule
