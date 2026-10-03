// TEST ONLY source sentences, before implementation. Hardware in coral_modules.v
// is the original specialized Coral arb_alu + priority_reg, REQ_NUM=2.
// Fixed source boundary: current grant; projection may stop at that symbol.
// No promise of architectural legitimacy or hardware satisfaction is made.
module coral_field_case(input clk, input rst_n, input [1:0] req,
                        output [1:0] grant);
  \arb_round_robin$RvvCore.backend.u_arb.arb_alu u_arb
    (.clk(clk), .rst_n(rst_n), .req(req), .grant(grant));
  p_reorder: assert property (@(posedge clk) disable iff (!rst_n)
                             grant != 2'b10);
  p_reorder_delay: assert property (@(posedge clk) disable iff (!rst_n)
                           (grant == 2'b10) |=> (grant != 2'b01));
endmodule
