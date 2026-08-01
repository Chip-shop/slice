// T-transaction 事务合法性 —— 形状抄自 fetch_is_read。
// 取指通道发出的必须是读事务:opcode 字段等于 Get。
// 前人基础:TileLink(设计自带 TileLink_Lib);AMBA。
module tx_port(input clk, input [2:0] opcode, output logic active);
    always_ff @(posedge clk) active <= (opcode == 3'd4);
endmodule
module class_transaction(input clk, input valid, input [7:0] a_bits,
                         output logic active);
    // 事务头的高三位是 opcode 字段——切片绑定,是这一类的典型形状
    tx_port u_port(.clk(clk), .opcode(a_bits[7:5]), .active(active));
    // expected: u_port blocked —— a_bits[7:5] 作为切片进去了,性质读的
    // 正是这几位,但 valid 不到子模块。事务合法性这一类的性质总是
    // 「valid 蕴含字段合法」,而 valid 常常留在发起方,故这是该类的
    // 典型传播形态,不是这份语料的巧合。
    p_tx: assert property (@(posedge clk)
        valid |-> a_bits[7:5] == 3'd4);
endmodule
