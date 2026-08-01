// T-handshake 握手协议 —— 形状抄自 hs_instr_a(TileLink A 通道)。
// VALID 一旦拉起,在 READY 到来之前不得撤销。前人基础:AMBA AXI-Stream。
module hs_sink(input clk, input v, output logic r);
    always_ff @(posedge clk) r <= v;
endmodule
module hs_stage(input clk, input v_in, output logic v_out);
    always_ff @(posedge clk) v_out <= v_in;
endmodule
module class_handshake(input clk, input a_valid, output logic a_ready,
                       output logic staged_valid);
    hs_sink  u_sink(.clk(clk), .v(a_valid), .r(a_ready));
    // 打一拍再给下游:这是握手类最常见的传播障碍
    hs_stage u_stage(.clk(clk), .v_in(a_valid), .v_out(staged_valid));
    // expected: u_sink   carried(a_valid 与 a_ready 都在它的端口上)
    //           u_stage  blocked —— 我起初预期它 carried,实测是拒绝,
    //           原因是性质提到 a_ready,而 a_ready 只去 u_sink。注释按
    //           实测改,不反过来:握手类性质天然横跨请求方与接收方两个
    //           模块,单独一个模块拿不到完整的握手对,这本身就是这一类
    //           在传播上的特征。
    p_hs: assert property (@(posedge clk)
        a_valid && !a_ready |=> a_valid);
endmodule
