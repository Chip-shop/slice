// TEST-ONLY declaration variants of the sourced PE12 weight register hold
// shape (pe12-observation-design.v): async reset, conditional sampled update.
// Narrow four-bit signed nonzero/ascending ranges test consumer declarations;
// no new architecture requirement and no change to the original PE12 closure.
module observation_desc(input clk, input rst, input en,
 input signed [3:0] d, output o);
 reg signed [11:8] q;
 always @(posedge clk or posedge rst)
   if (rst) q <= 0; else if (en) q <= d;
 assign o = q[11];
endmodule
module observation_asc(input clk, input rst, input en,
 input signed [3:0] d, output o);
 reg signed [8:11] q;
 always @(posedge clk or posedge rst)
   if (rst) q <= 0; else if (en) q <= d;
 assign o = q[8];
endmodule

// Test-only two-hop container over the same sourced signed/range hold variant.
module typed_range_group(input clk, rst, en, input signed [3:0] d, output o);
 observation_desc leaf(.clk(clk), .rst(rst), .en(en), .d(d), .o(o));
endmodule
module nested_range_design(input clk, rst, en, input signed [3:0] d, output o);
 typed_range_group group(.clk(clk), .rst(rst), .en(en), .d(d), .o(o));
endmodule
