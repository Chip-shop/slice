// R7 illegal/reserved encoding behaviour -- shape copied from
// isa_undecoded_is_invalid_type.
//
// An undecoded opcode must fall to the INVALID type rather than silently
// become some valid one. The point is INERTNESS: an illegal encoding must
// produce no side effect.
module r7_exec(input clk, input [1:0] op_type, output logic busy);
    always_ff @(posedge clk) busy <= (op_type != 2'b00);
endmodule
module r7_decoder(input clk, input [5:0] opcode, output logic [1:0] op_type);
    // Only 6'h01 / 6'h02 are defined encodings; everything else is
    // INVALID (2'b00)
    always_comb
        case (opcode)
            6'h01: op_type = 2'b01;
            6'h02: op_type = 2'b10;
            default: op_type = 2'b00;
        endcase
endmodule
module class_r7_inertness(input clk, input [5:0] opcode, output logic busy);
    logic [1:0] op_type;
    r7_decoder u_dec(.clk(clk), .opcode(opcode), .op_type(op_type));
    r7_exec    u_exe(.clk(clk), .op_type(op_type), .busy(busy));
    // expected: u_dec  opcode bound whole -> carried
    //           u_exe  opcode does not arrive (it sees only op_type)
    //                  -> no code, unrelated
    p_r7: assert property (@(posedge clk)
        (opcode != 6'h01 && opcode != 6'h02) |-> op_type == 2'b00);
endmodule
