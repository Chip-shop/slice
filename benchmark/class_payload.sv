// T-payload 载荷稳定性 —— 形状抄自 isa_instr_stable。
// VALID 期间且未被接收时,载荷不得改变。用 $stable,故本语料同时钉住
// grammar 对采样值函数的处理。前人基础:AMBA AXI-Stream。
module pl_consumer(input clk, input [7:0] d, output logic o);
    always_ff @(posedge clk) o <= |d;
endmodule
module class_payload(input clk, input v, input rdy, input [7:0] payload,
                     output logic o);
    pl_consumer u_cons(.clk(clk), .d(payload), .o(o));
    // expected: u_cons blocked —— payload 整体绑定进去了,但性质还提到
    // v 与 rdy,它们不到 u_cons。
    //
    // 顺带钉住一个 grammar 事实:**`$stable` 被接受**,这条属性正常转换成
    // 监视器,没有在转换期被拒。载荷稳定性这一类因此是可表达的。
    p_payload: assert property (@(posedge clk)
        v && !rdy |=> $stable(payload));
endmodule
