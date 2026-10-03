// TEST ONLY wrapper over the unchanged specialized Coral module closure.
// p_source is a conversion probe, not an original architecture requirement.
module coral_explicit_case(input clk,input rst_n,input[1:0] req,output[1:0] grant);
 \arb_round_robin$RvvCore.backend.u_arb.arb_alu u_arb
   (.clk(clk),.rst_n(rst_n),.req(req),.grant(grant));
 p_source: assert property(@(posedge clk) disable iff(!rst_n) always (grant!=2'b10));
 p_observed: assert property(@(posedge clk) disable iff(!rst_n)
   !u_arb.priority_reg.e |=>
     (u_arb.priority_reg.q==$past(u_arb.priority_reg.q)));
endmodule
