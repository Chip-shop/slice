// T-access 访问良构性 —— 形状抄自 msram_req_or_idle。
// 写使能蕴含请求:不得在没有 req 的情况下写。前人基础:SRAM 访问惯例。
module ac_array(input clk, input req, input wen, input [9:0] addr,
                output logic ack);
    always_ff @(posedge clk) ack <= req;
endmodule
module ac_decoder(input clk, input [9:0] addr, output logic [3:0] bank);
    always_comb bank = addr[9:6];
endmodule
module class_access(input clk, input req, input wen, input [9:0] addr,
                    output logic ack, output logic [3:0] bank);
    ac_array   u_arr(.clk(clk), .req(req), .wen(wen), .addr(addr), .ack(ack));
    ac_decoder u_dec(.clk(clk), .addr(addr), .bank(bank));
    // expected: u_arr 上 req/wen 整体绑定 → carried
    //           u_dec 上 req/wen 不到 → 无码,不相关
    p_access: assert property (@(posedge clk) wen |-> req);
endmodule
