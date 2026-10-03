// TEST ONLY role/consumer variant of signed_layout_unit.sv. Original exponent
// module/sign-extension wiring stays unchanged; source assume is authored here.
module signed_delayed_consumption_case(input clk,input signed[6:0] signed_exp_a,output o_exp);
 exp_add u_exp(.clk(clk),.exp_a({signed_exp_a[6],signed_exp_a}),.o(o_exp));
 a_signed: assume property(@(posedge clk) signed_exp_a<7'sd0);
 a_cast: assume property(@(posedge clk) $signed(signed_exp_a[3:0])<4'sd0);
 // TEST ONLY true register observation; future sample avoids undefined initial $past.
 p_observed_next: assert property(@(posedge clk) u_exp.exp_a[7] |=> o_exp);
endmodule
