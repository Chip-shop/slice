// A child with no reset at all, and one with a reset.
module leaf_nr2(input clk, input [3:0] a, output logic o);
    always_ff @(posedge clk) o <= |a;
endmodule
module leaf_r(input clk, input rst, input [3:0] a, output logic o);
    always_ff @(posedge clk) o <= rst ? 1'b0 : |a;
endmodule
module abort_unit(input clk, input rst, input [3:0] wide,
                  output logic o1, output logic o2);
    leaf_nr2 u_nores(.clk(clk), .a(wide), .o(o1));
    leaf_r   u_res(.clk(clk), .rst(rst), .a(wide), .o(o2));
    // expected: DISABLE-IFF-INCOMPATIBLE at u_nores (rst has nowhere to land)
    //           carried at u_res
    p_guarded: assert property (@(posedge clk) disable iff (rst) wide != 4'hF);
endmodule
