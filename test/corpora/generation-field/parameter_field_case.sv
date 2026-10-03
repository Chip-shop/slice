// TEST ONLY parameterized structural composition: historical public_demo
// fixed source+padding layout, Coral sized-padding shape, and the registered
// OR consumer from concat_refused_unit.sv. Not original chip hardware.
module parameter_field_packer #(parameter W=4, parameter PAD=3)
 (input [W-1:0] src, output [W+PAD+7:0] packed_field);
 assign packed_field={8'hA5,src,{PAD{1'b0}}};
endmodule
module parameter_field_sink #(parameter W=15)
 (input clk,input rst_n,input[W-1:0] d,output logic o);
 always @(posedge clk) o<=|d;
endmodule
module parameter_field_case(input clk,input rst_n,
 input [7:0] a,b,output oa,ob);
 wire [14:0] y_a; wire[19:0] y_b;
 parameter_field_packer #(.W(4),.PAD(3)) u_pack_a(.src(a[3:0]),.packed_field(y_a));
 parameter_field_packer #(.W(7),.PAD(5)) u_pack_b(.src(b[6:0]),.packed_field(y_b));
 parameter_field_sink #(.W(15)) u_sink_a(.clk(clk),.rst_n(rst_n),.d(y_a),.o(oa));
 parameter_field_sink #(.W(20)) u_sink_b(.clk(clk),.rst_n(rst_n),.d(y_b),.o(ob));
 p_a: assert property (@(posedge clk) disable iff(!rst_n) a[3:1]!=3'b101);
 p_b: assert property (@(posedge clk) disable iff(!rst_n) b[6:4]!=3'b101);
endmodule
