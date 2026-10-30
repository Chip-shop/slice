// Ground truth: the contract as written (rst high at the initial instant),
// nothing about rst_n.
module gt(input clk, input rst, input rst_n);
    wire q; wire [3:0] cnt;
    holdreg u(.clk(clk), .rst(rst), .rst_n(rst_n), .q(q), .cnt(cnt));
    reg started; initial started = 1'b0;
    always @(posedge clk) started <= 1'b1;
    always @* if (!started) assume (rst);
    always @* if (started) assert (!q);
endmodule
