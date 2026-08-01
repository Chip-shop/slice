// T-access access well-formedness -- shape copied from msram_req_or_idle.
// Write enable implies request: no write without a req. Prior art: SRAM
// access convention.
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
    // expected: u_arr  req/wen bound whole -> carried
    //           u_dec  req/wen do not arrive -> no code, unrelated
    p_access: assert property (@(posedge clk) wen |-> req);
endmodule
