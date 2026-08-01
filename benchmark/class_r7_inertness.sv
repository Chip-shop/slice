// R7 非法/保留编码行为 —— 形状抄自 isa_undecoded_is_invalid_type。
//
// 一个未译码的操作码必须落到 INVALID 类型,而不是悄悄变成某个有效类型。
// 关键在"惰性":非法编码不得产生副作用。
module r7_exec(input clk, input [1:0] op_type, output logic busy);
    always_ff @(posedge clk) busy <= (op_type != 2'b00);
endmodule
module r7_decoder(input clk, input [5:0] opcode, output logic [1:0] op_type);
    // 只有 6'h01 / 6'h02 是已定义编码,其余一律 INVALID(2'b00)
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
    // expected: u_dec 上 opcode 整体绑定 → carried
    //           u_exe 上 opcode 不到(它只看 op_type)→ 无码,不相关
    p_r7: assert property (@(posedge clk)
        (opcode != 6'h01 && opcode != 6'h02) |-> op_type == 2'b00);
endmodule
