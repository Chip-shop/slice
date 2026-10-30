// Minimal reproducer: a module with two resets, the contract on the
// active-high `rst' (as PLENA/tiny-tpu state it: plena_spec.sv:172,
// tpu_spec.sv:109) and a second, active-low `rst_n' input (the port name
// PLENA's matrix_collector.sv:20 uses).
module holdreg(input clk, input rst, input rst_n, output reg q, output reg [3:0] cnt);
    always @(posedge clk) if (rst) cnt <= 4'd0; else cnt <= cnt + 4'd1;
    always @(posedge clk) if (!rst_n) q <= 1'b0;
endmodule
module chain(input clk, input rst, input rst_n, output q, output [3:0] cnt);
    holdreg u_h(.clk(clk), .rst(rst), .rst_n(rst_n), .q(q), .cnt(cnt));
endmodule
module rst_unit(input clk, input rst, input rst_n, output q, output [3:0] cnt);
    chain u_dut(.clk(clk), .rst(rst), .rst_n(rst_n), .q(q), .cnt(cnt));
    reset_contract_power_on: assume property (@(posedge clk) rst);
    // FALSE: nothing constrains rst_n, so q keeps its arbitrary initial value.
    p_q_low: assert property (@(posedge clk) 1'b1 |=> !q);
endmodule
