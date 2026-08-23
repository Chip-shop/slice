// Public semantic-lowering corpus retained after the Python oracle's removal.
// Source shape: lower/benchmark/public/demo/demo_decode.sv before retirement.
// The decoder maps a 32-bit instruction into a 64-bit SIMD representation.

module demo_decode(
    input logic [31:0] isa,
    output logic [63:0] instr_simd
);
    assign instr_simd = {
        4'b0,
        16'b0, isa[31:16],
        4'b0, isa[15:12],
        4'b0, isa[11:8],
        4'b0, isa[7:4],
        isa[3:0]
    };
endmodule
