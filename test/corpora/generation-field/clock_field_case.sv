// TEST ONLY: sourced Coral two-bit reorder with scoped sampling negatives.
// Existing named input clock is a decoy: actual writer clk binds other.
module clock_field_pack(input[1:0] x,output[3:0] y);
 assign y={1'b0,x[0],x[1],1'b1};
endmodule
module clock_field_sink(input clk,input alternate,input[3:0] d,output logic o);
 always @(posedge clk) o<=^d;
endmodule
`define PILOT_EVENT @(posedge other)
module clock_field_case(input clk,input other,input guard,input[1:0] x,output o);
 wire[3:0] y;
 clock_field_pack u_pack(.x(x),.y(y));
 clock_field_sink u_sink(.clk(other),.alternate(clk),.d(y),.o(o));
 // decoy comment: @(posedge clk) or @(negedge other)
 p_good: assert property (
   @(posedge other)
   x!=2'b01
 );
 p_wrong_clock: assert property (@(posedge clk) x!=2'b01);
 p_guard_missing: assert property (@(posedge other) disable iff(!guard) x!=2'b01);
 p_negedge: assert property (@(negedge other) x!=2'b01);
 p_macro: assert property (`PILOT_EVENT x!=2'b01);
endmodule
