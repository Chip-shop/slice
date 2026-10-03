// TEST ONLY role/consumer variant of signed_layout_unit.sv. Original exponent
// module/sign-extension wiring stays unchanged; source assume is authored here.
module signed_consumption_case(input clk,input signed[6:0] signed_exp_a,output o_exp);
 exp_add u_exp(.clk(clk),.exp_a({signed_exp_a[6],signed_exp_a}),.o(o_exp));
 a_signed: assume property(@(posedge clk) signed_exp_a<7'sd0);
 a_cast: assume property(@(posedge clk) $signed(signed_exp_a[3:0])<4'sd0);
 p_observed: assert property(@(posedge clk) o_exp==$past(u_exp.exp_a[7]));
 p_observed_wire: assert property(@(posedge clk) o_exp==u_exp.o);
endmodule
