module holdreg(input clk, input rst, input rst_n, output reg q, output reg [3:0] cnt);
    always @(posedge clk) if (rst) cnt <= 4'd0; else cnt <= cnt + 4'd1;
    always @(posedge clk) if (!rst_n) q <= 1'b0;
endmodule
