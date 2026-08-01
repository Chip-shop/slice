// Two entailment questions with known and OPPOSITE answers, for checking
// `evaluate --entailment'.
//
// Each child receives cmd and drives ack. Neither wires an input back out, so
// cmd is genuinely something that arrives and ack is genuinely something the
// child drives -- a property about ack is one a module-only author could have
// written, a property about cmd is not.
//
//   u_a   ack is cmd delayed.
//         Assuming "ack is always low from cycle 1", cmd must always be low:
//         the module's own logic carries the constraint backwards from its
//         output to its input. The transported property about cmd IS entailed
//         and the check must say so.
//
//   u_b   ack is cmd delayed and gated by reset.
//         "ack is low after reset" is true of the module whatever cmd does --
//         the reset gate establishes it -- so it says nothing about cmd. The
//         transported property about cmd is NOT entailed.
//
// A mode that always answered one way would pass half of this and fail the
// other half.

module kid_a(input clk, input rst, input cmd, output reg ack);
    always @(posedge clk) ack <= cmd;
endmodule

module kid_b(input clk, input rst, input cmd, output reg ack);
    always @(posedge clk) ack <= rst ? 1'b0 : cmd;
endmodule

module ent_unit(input clk, input rst, input go_a, input go_b,
                output a_ack, output b_ack);
    kid_a u_a(.clk(clk), .rst(rst), .cmd(go_a), .ack(a_ack));
    kid_b u_b(.clk(clk), .rst(rst), .cmd(go_b), .ack(b_ack));

    pa_ack: assert property (@(posedge clk) 1'b1 |=> !a_ack);
    pa_cmd: assert property (@(posedge clk) !go_a);

    pb_ack: assert property (@(posedge clk) rst |=> !b_ack);
    pb_cmd: assert property (@(posedge clk) rst |-> !go_b);
endmodule
