// T16 derived conversion corpus. Fixed member layout from Coral design.v:339733
// {inst[88:21],evstart[6:0],inst[13:0]}, reduced in concat_refused_unit.sv.
// This explicit variant expands the lower run from inst[1:0] to inst[4:0]
// so one source select crosses two carried runs; it is not chip-verbatim.
// Target independent hand answer: inst[6:3] -> {d[9:8],d[4:3]}.
// Whole sink12_outer->sink12 binding checks composition without a second shift.
// Original corpus files/properties are untouched. Added statements are test-only
// conversion probes, not architecture contracts. p_observed is a test-only
// sourced-design observation of the same registered OR sink shape.
module sink12(input clk,input [11:0] d,output logic o);
 always_ff @(posedge clk) o <= |d;
endmodule
module sink12_outer(input clk,input [11:0] d,output o);
 sink12 u_inner(.clk(clk),.d(d),.o(o));
endmodule
module fixed_layout_probes(input clk,input [8:0] inst,input [7:0] evstart,output o);
 sink12_outer u_cross(.clk(clk),.d({inst[8:5],evstart[2:0],inst[4:0]}),.o(o));
 p_cross: assert property (@(posedge clk) inst[6:3] != 4'h5);
 p_both: assert property (@(posedge clk) inst[8:5] != 4'hF && inst[4:0] != 5'h1F);
 p_guard: assert property (@(posedge clk) disable iff (evstart[0]) inst[6:3] != 4'h5);
 p_observed: assert property (@(posedge clk) inst[6:3] != 4'h0 |=> o);
endmodule
