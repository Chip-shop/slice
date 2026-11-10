// TEST ONLY regression for the PLENA HBM address_mapper history expression.
// Packing is the existing range_field_desc0 shape; the sampled operand and
// depth-two comparison reproduce the 2026-11-04 single-frame SMT crash.
// These assertions exercise transport, not a claim that the free input holds.
module sampled_field_pack(input [7:0] source, output [11:0] bundle);
  assign bundle={3'h5,source[4:3],2'b00,source[2:0],2'b11};
endmodule
module sampled_field_sink(input clk,input [11:0] d,output logic o);
  always @(posedge clk) o<=^d;
endmodule
module sampled_field_case(input clk,input [7:0] source,output o);
  wire [11:0] bundle;
  sampled_field_pack u_pack(.source(source),.bundle(bundle));
  sampled_field_sink u_sink(.clk(clk),.d(bundle),.o(o));
  p_plain: assert property(@(posedge clk) source[4:2]!=3'b000);
  p_history: assert property(@(posedge clk)
      source[4:2]==$past(source[4:2],2));
  p_after: assert property(@(posedge clk) source[4:2]!=3'b111);
endmodule
