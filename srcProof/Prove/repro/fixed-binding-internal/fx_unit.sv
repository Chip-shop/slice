// Child with an input tied off by its parent (`en', a constant port binding,
// as in discharge/derived_premise corpora) and an internal constant
// assignment (`k'), the shape srcProof/Transport hazard 3 names.
module leaf(input clk, input en, input a, output y);
    wire k;
    assign k = 1'b0;
    assign y = (a & en) | k;
endmodule
module chain(input clk, input a, output y);
    leaf u_l(.clk(clk), .en(1'b1), .a(a), .y(y));
endmodule
module fx_unit(input clk, input a, output y);
    chain u_dut(.clk(clk), .a(a), .y(y));
    p_y_is_a: assert property (@(posedge clk) y == a);
endmodule
