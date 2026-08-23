// =============================================================================
// Demo decoder: 32-bit ISA -> 64-bit SIMD
//
// ISA layout (32 bits):
//   [ 3: 0] opcode    - ALU operation
//   [ 7: 4] dst       - destination register index
//   [11: 8] src1      - source 1 register index
//   [15:12] src2      - source 2 register index
//   [31:16] imm       - 16-bit immediate
//
// SIMD layout (64 bits):
//   [ 3: 0] alu_op     = opcode                    (direct copy)
//   [11: 4] dst_addr   = {4'b0, dst}               (zero-extend)
//   [19:12] src1_addr  = {4'b0, src1}              (zero-extend)
//   [27:20] src2_addr  = {4'b0, src2}              (zero-extend)
//   [59:28] imm_value  = {16'b0, imm}              (zero-extend)
//   [63:60] reserved   = 4'b0
// =============================================================================

function automatic logic [63:0] demo_decode(input logic [31:0] isa);
    logic [63:0] instr_simd;

    instr_simd[3:0]   = isa[3:0];
    instr_simd[11:4]  = {4'b0, isa[7:4]};
    instr_simd[19:12] = {4'b0, isa[11:8]};
    instr_simd[27:20] = {4'b0, isa[15:12]};
    instr_simd[59:28] = {16'b0, isa[31:16]};
    instr_simd[63:60] = 4'b0;

    return instr_simd;
endfunction
