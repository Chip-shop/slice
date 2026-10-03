// TEST ONLY structural variants: Coral prio_new reorder plus fixed padding.
// Source ranges and select answers were frozen before this matrix was run.
// No benchmark module/property is changed. Target interface is normalized
// by the normal product writer; actual DUT range semantics must be checked.
module range_field_sink #(parameter L=0, H=11)(
 input clk,input allow,input[H:L] d,output logic o);
 always @(posedge clk) if(allow) o<=^d;
endmodule
module range_field_sink_asc(input clk,input allow,input[8:19] d,output logic o);
 always @(posedge clk) if(allow) o<=^d;
endmodule
module range_field_desc0_pack(input[7:0] source,output[11:0] bundle);
 assign bundle={3'h5,source[4:3],2'b00,source[2:0],2'b11};
endmodule
module range_field_desc0(input clk,input guard,input[7:0] source,output o);
 wire[11:0] bundle;
 range_field_desc0_pack u_pack(.source(source),.bundle(bundle));
 range_field_sink #(.L(8),.H(19)) u_sink(.clk(clk),.allow(guard),.d(bundle),.o(o));
 p_part: assert property(@(posedge clk) disable iff(!guard) source[4:2]!=3'b000);
 p_plus: assert property(@(posedge clk) guard |=> source[2 +: 3]!=3'b000);
 p_minus: assume property(@(posedge clk) disable iff(!guard) source[4 -: 3]!=3'b111);
 p_order: assert property(@(posedge clk) disable iff(!guard) source[4 -: 3]!=3'b001);
 p_missing: assert property(@(posedge clk) source!=8'h00);
endmodule
module range_field_asc0_pack(input[0:7] source,output[11:0] bundle);
 assign bundle={3'h5,source[3:4],2'b00,source[5:7],2'b11};
endmodule
module range_field_asc0(input clk,input guard,input[0:7] source,output o);
 wire[11:0] bundle;
 range_field_asc0_pack u_pack(.source(source),.bundle(bundle));
 range_field_sink #(.L(8),.H(19)) u_sink(.clk(clk),.allow(guard),.d(bundle),.o(o));
 p_part: assert property(@(posedge clk) disable iff(!guard) source[3:5]!=3'b000);
 p_plus: assert property(@(posedge clk) guard |=> source[3 +: 3]!=3'b000);
 p_minus: assume property(@(posedge clk) disable iff(!guard) source[5 -: 3]!=3'b111);
 p_order: assert property(@(posedge clk) disable iff(!guard) source[5 -: 3]!=3'b001);
 p_missing: assert property(@(posedge clk) source!=8'h00);
endmodule
module range_field_desc8_pack(input[15:8] source,output[11:0] bundle);
 assign bundle={3'h5,source[12:11],2'b00,source[10:8],2'b11};
endmodule
module range_field_desc8(input clk,input guard,input[15:8] source,output o);
 wire[11:0] bundle;
 range_field_desc8_pack u_pack(.source(source),.bundle(bundle));
 range_field_sink #(.L(8),.H(19)) u_sink(.clk(clk),.allow(guard),.d(bundle),.o(o));
 p_part: assert property(@(posedge clk) disable iff(!guard) source[12:10]!=3'b000);
 p_plus: assert property(@(posedge clk) guard |=> source[10 +: 3]!=3'b000);
 p_minus: assume property(@(posedge clk) disable iff(!guard) source[12 -: 3]!=3'b111);
 p_order: assert property(@(posedge clk) disable iff(!guard) source[12 -: 3]!=3'b001);
 p_missing: assert property(@(posedge clk) source!=8'h00);
endmodule
module range_field_asc8_pack(input[8:15] source,output[11:0] bundle);
 assign bundle={3'h5,source[11:12],2'b00,source[13:15],2'b11};
endmodule
module range_field_asc8(input clk,input guard,input[8:15] source,output o);
 wire[11:0] bundle;
 range_field_asc8_pack u_pack(.source(source),.bundle(bundle));
 range_field_sink #(.L(8),.H(19)) u_sink(.clk(clk),.allow(guard),.d(bundle),.o(o));
 p_part: assert property(@(posedge clk) disable iff(!guard) source[11:13]!=3'b000);
 p_plus: assert property(@(posedge clk) guard |=> source[11 +: 3]!=3'b000);
 p_minus: assume property(@(posedge clk) disable iff(!guard) source[13 -: 3]!=3'b111);
 p_order: assert property(@(posedge clk) disable iff(!guard) source[13 -: 3]!=3'b001);
 p_missing: assert property(@(posedge clk) source!=8'h00);
endmodule
module range_field_descneg_pack(input[2:-5] source,output[11:0] bundle);
 assign bundle={3'h5,source[-1:-2],2'b00,source[-3:-5],2'b11};
endmodule
module range_field_descneg(input clk,input guard,input[2:-5] source,output o);
 wire[11:0] bundle;
 range_field_descneg_pack u_pack(.source(source),.bundle(bundle));
 range_field_sink #(.L(8),.H(19)) u_sink(.clk(clk),.allow(guard),.d(bundle),.o(o));
 p_part: assert property(@(posedge clk) disable iff(!guard) source[-1:-3]!=3'b000);
 p_plus: assert property(@(posedge clk) guard |=> source[-3 +: 3]!=3'b000);
 p_minus: assume property(@(posedge clk) disable iff(!guard) source[-1 -: 3]!=3'b111);
 p_order: assert property(@(posedge clk) disable iff(!guard) source[-1 -: 3]!=3'b001);
 p_missing: assert property(@(posedge clk) source!=8'h00);
endmodule
module range_field_ascneg_pack(input[-5:2] source,output[11:0] bundle);
 assign bundle={3'h5,source[-2:-1],2'b00,source[0:2],2'b11};
endmodule
module range_field_ascneg(input clk,input guard,input[-5:2] source,output o);
 wire[11:0] bundle;
 range_field_ascneg_pack u_pack(.source(source),.bundle(bundle));
 range_field_sink #(.L(8),.H(19)) u_sink(.clk(clk),.allow(guard),.d(bundle),.o(o));
 p_part: assert property(@(posedge clk) disable iff(!guard) source[-2:0]!=3'b000);
 p_plus: assert property(@(posedge clk) guard |=> source[-2 +: 3]!=3'b000);
 p_minus: assume property(@(posedge clk) disable iff(!guard) source[0 -: 3]!=3'b111);
 p_order: assert property(@(posedge clk) disable iff(!guard) source[0 -: 3]!=3'b001);
 p_missing: assert property(@(posedge clk) source!=8'h00);
endmodule
module range_field_target_asc_pack(input[15:8] source,output[11:0] bundle);
 assign bundle={3'h5,source[12:11],2'b00,source[10:8],2'b11};
endmodule
module range_field_target_asc(input clk,input guard,input[15:8] source,output o);
 wire[11:0] bundle;
 range_field_target_asc_pack u_pack(.source(source),.bundle(bundle));
 range_field_sink_asc u_sink(.clk(clk),.allow(guard),.d(bundle),.o(o));
 p_part: assert property(@(posedge clk) disable iff(!guard) source[12:10]!=3'b000);
endmodule
