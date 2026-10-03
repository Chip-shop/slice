// TEST ONLY: active include/define configuration changes the actual raw R.
`include <packing.svh>
module include_field_pack(input[1:0] x,output[3:0] y);
 generate if (`FIELD_SWAP) begin
  assign y={1'b0,x[0],x[1],1'b1};
 end else begin
  assign y={1'b0,x[1],x[0],1'b1};
 end endgenerate
endmodule
module include_field_sink(input clk,input[3:0] d,output logic o);
 always @(posedge clk) o<=^d;
endmodule
module include_field_case(input clk,input[1:0] x,output o);
 wire[3:0] y;
 include_field_pack u_pack(.x(x),.y(y));
 include_field_sink u_sink(.clk(clk),.d(y),.o(o));
 p_data: assert property (@(posedge clk) x!=2'b01);
endmodule
