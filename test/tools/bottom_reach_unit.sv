// Known answers for THE STOP REASONS -- SPEC-broadcast D7(c).
//
// Every entry that does not arrive stops for a reason, and the reason is a
// value from a fixed table (checkpoint 1: the eleven `ReasonCode' values plus
// `no-port-binding'). This corpus produces two of the four capability bottoms
// the paper reports, at both levels the tool states them:
//
//   in `partial[].dropped[].reason'   one signal of an entry that DID partly
//                                     arrive, and
//   in `blocked[].reason'             the whole record, where the highest
//                                     code by PRECEDENCE stands for it.
//
// ---------------------------------------------------------------------------
// THE DESIGN
// ---------------------------------------------------------------------------
//
//     req   --> u_hold.req_i          u_hold: ack_o <= req_i     (a register)
//     ack   --> u_sink.ack_i          u_sink: done_o <= ack_i    (a register)
//     spare --> u_aux.x_i             u_aux is off to one side
//
//   p_abort   @ u_hold   PARTIAL. `req' and `ack' are u_hold's own port and
//                        its output; `flush' is nowhere below the boundary.
//                        A `disable iff' guard the child cannot see is
//                        DISABLE-IFF-INCOMPATIBLE: the abort condition is
//                        part of the sentence's meaning, and a child that
//                        cannot evaluate it cannot be asked the question.
//
//   p_abort   @ u_sink   PARTIAL, and the two codes at once: `flush' is
//                        DISABLE-IFF-INCOMPATIBLE and `req' is
//                        NO-SAME-CYCLE-WITNESS -- it reaches u_sink only
//                        through u_hold's register, a cycle later, and there
//                        is no same-cycle bit-source for it.
//
//   p_abort   @ u_aux    BLOCKED, record reason DISABLE-IFF-INCOMPATIBLE.
//                        Nothing else arrives either, so the highest code by
//                        PRECEDENCE stands for the record.
//
//   p_req_only @ u_hold  FULL. One signal, its own input.
//   p_req_only @ u_sink  BLOCKED, NO-SAME-CYCLE-WITNESS, with `reasons'
//                        carrying REGISTERED beside it: the upgrade stands
//                        ALONGSIDE the base code rather than replacing it.
//   p_req_only @ u_aux   UNTOUCHED. `req' has no binding at u_aux at all --
//                        not a refusal of anything, and the fourth bucket of
//                        `reach.json'.

module hold(input logic clk, input logic req_i, output logic ack_o);
  always_ff @(posedge clk) ack_o <= req_i;
endmodule

module sink(input logic clk, input logic ack_i, output logic done_o);
  always_ff @(posedge clk) done_o <= ack_i;
endmodule

module aux(input logic clk, input logic x_i, output logic y_o);
  always_ff @(posedge clk) y_o <= x_i;
endmodule

module bottom_reach_unit(input logic clk,
                         input logic flush,
                         input logic req,
                         input logic spare,
                         output logic done,
                         output logic spare_o);
  logic ack;

  hold u_hold(.clk(clk), .req_i(req), .ack_o(ack));
  sink u_sink(.clk(clk), .ack_i(ack), .done_o(done));
  aux  u_aux(.clk(clk), .x_i(spare), .y_o(spare_o));

  p_abort:    assert property (@(posedge clk) disable iff (flush) req |=> ack);
  p_req_only: assert property (@(posedge clk) req);
endmodule
