// TEST-ONLY typed declaration probes over the accompanying sourced register
// shape. Known answer: absent an update the original q bits are held; reset
// cancels the attempt. Whole signed q past must remain signed and four bits.
module range_observation_desc(input clk, input rst, input en,
 input signed [3:0] d, output o);
 observation_desc u_dut(.clk(clk), .rst(rst), .en(en), .d(d), .o(o));
 p_hold: assert property (@(posedge clk) disable iff(rst)
   !en |=> u_dut.q == $past(u_dut.q));
endmodule
module range_observation_asc(input clk, input rst, input en,
 input signed [3:0] d, output o);
 observation_asc u_dut(.clk(clk), .rst(rst), .en(en), .d(d), .o(o));
 p_hold: assert property (@(posedge clk) disable iff(rst)
   !en |=> u_dut.q == $past(u_dut.q));
endmodule
