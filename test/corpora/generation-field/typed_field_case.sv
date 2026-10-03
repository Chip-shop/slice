// TEST ONLY: T17 composition of the generation-baseline zext/sext/trunc
// facilities and Coral fixed-padding/registered-interface shapes. Not chip RTL.
module typed_field_pack(input[6:0] x,input signed[6:0] s,
 output[15:0] zx,output signed[15:0] sx,output[7:0] tx);
 assign zx={8'hA5,8'(x)};
 assign sx={8'h5A,8'(s)};
 assign tx={4'hA,4'(x)};
endmodule
module typed_field_sink #(parameter W=16)(input clk,input[W-1:0] d,output logic o);
 always @(posedge clk) o<=d[W-1];
endmodule
module typed_field_case(input clk,input[6:0] x,input signed[6:0] s,
 output oz,os,ot);
 wire[15:0] zx;wire signed[15:0] sx;wire[7:0] tx;
 typed_field_pack u_pack(.x(x),.s(s),.zx(zx),.sx(sx),.tx(tx));
 typed_field_sink #(.W(16)) u_z(.clk(clk),.d(zx),.o(oz));
 typed_field_sink #(.W(16)) u_s(.clk(clk),.d(sx),.o(os));
 typed_field_sink #(.W(8)) u_t(.clk(clk),.d(tx),.o(ot));
 p_zext: assert property(@(posedge clk) 8'(x)<8'h80);
 p_sext: assert property(@(posedge clk) 8'(s)<8'sd0);
 p_trunc: assert property(@(posedge clk) 4'(x)!=4'hF);
 p_unsigned: assert property(@(posedge clk) $unsigned(s)<7'h40);
 p_missing: assert property(@(posedge clk) x[6:4]!=3'b000);
 p_observed: assert property(@(posedge clk) os |=> !os);
endmodule
