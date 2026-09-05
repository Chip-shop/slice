// Known answers for PART ARRIVED -- SPEC-broadcast D6, D7(b).
//
// A property stated at a boundary names several signals. Before D6 the tool
// had two answers for one of them not getting to a child: `full' if every
// signal carried, and `blocked' if any did not -- the same word it uses for
// the 424,376 coral records about instances the property has nothing
// whatever to do with. So a landing that missed by one signal and a landing
// that was never in the neighbourhood read identically, and the ledger could
// not be asked which entries nearly worked.
//
// D6 gives part-arrival its own answer, and this corpus is the smallest
// design that produces all four cases the definition has to separate. Two
// leaves under one wrapper, and one 8-bit word split between them:
//
//     word[3:0] --> u_lane.field_i        the low half, by a slice binding
//     go        --> u_sink.go_i           and nothing else crosses
//
// EVERY ANSWER BELOW IS HAND-COMPUTED FROM THE BINDINGS AND WRITTEN BEFORE
// THE TOOL WAS RUN. test/tools/partial_reach_check.py is the outside view.
//
// ---------------------------------------------------------------------------
// THE FOUR CASES
// ---------------------------------------------------------------------------
//
//  p_word_and_go @ u_lane      PARTIAL, and not a property of u_lane.
//      Names `word[0]' and `go'. `word' arrives as `field_i'; `go' has no
//      binding at u_lane at all. So: arrived = [word], dropped = [go] with
//      reason `no-port-binding'. Not Tier-1 -- a sentence written here would
//      name `go', which u_lane does not have -- so it is a Tier-2 note, and
//      the note says which signal did not carry.
//
//  a_word_and_go @ u_lane      PARTIAL, premise grade REFUSED.
//      The same shape with the author's `assume' keyword. Dropping the `go'
//      atom does not weaken the sentence, it changes its subject, so the
//      tool grants nothing here. This is the case D6 exists to make VISIBLE
//      without making it usable: before D6 it read `blocked', and afterwards
//      it must still grant nothing.
//
//  a_high_bits @ u_lane        PARTIAL, premise grade SOUND-AS-CONSTRAINT.
//      Names `word[7]', which is outside the [3:0] run the binding carries.
//      The binding is clean and carries specific bits; this sentence reads
//      others. That is `WIDTH-TYPE/read-outside', and it is the ONE kind of
//      part-arrival that is still a sound constraint on the child, because
//      the monitor is certified over the carried bits. It is the shape
//      PLENA_full's 72 partials and tiny-tpu's 6 already have.
//
//  p_word_and_go @ u_sink      PARTIAL the other way round.
//      `go' arrives as `go_i'; `word' and `ack' -- u_lane's output, which
//      this property also names -- have no binding at u_sink. The same
//      record with the lists exchanged, which is what makes `arrived' and
//      `dropped' worth writing rather than derivable from the module.
//
// AND THE TWO THAT MUST NOT MOVE:
//
//  p_go_only @ u_sink          FULL. Every signal carried; Tier-1; a
//      property of u_sink. D6 must not touch what already arrived whole.
//  p_go_only @ u_lane          BLOCKED. `go' and `done' are both u_sink's;
//      nothing but the reset gets here, and a reset reaches every instance
//      in any design. Counting it as an arrival would make `partial' mean
//      "this property mentions a reset", true of nearly every record in
//      every ledger.

module lane(input clk,
            input rst,
            input logic [3:0] field_i,
            output logic ack_o);
  always_ff @(posedge clk) ack_o <= rst ? 1'b0 : (field_i != 4'd0);
endmodule

module sink(input clk,
            input rst,
            input logic go_i,
            output logic done_o);
  always_ff @(posedge clk) done_o <= rst ? 1'b0 : go_i;
endmodule

module partial_reach_unit(input clk,
                          input rst,
                          input logic [7:0] word,
                          input logic go,
                          output logic ack,
                          output logic done);

  lane u_lane(.clk(clk), .rst(rst), .field_i(word[3:0]), .ack_o(ack));
  sink u_sink(.clk(clk), .rst(rst), .go_i(go),           .done_o(done));

  // Part arrived, both directions: `word' is u_lane's, `go' is u_sink's.
  p_word_and_go: assert property (@(posedge clk) disable iff (rst)
      (go && word[0]) |=> ack);

  // The same shape the author wrote as an assumption. Grade: refused.
  a_word_and_go: assume property (@(posedge clk) disable iff (rst)
      go |-> word[1]);

  // Outside the carried run. Grade: sound-as-constraint.
  a_high_bits: assume property (@(posedge clk) disable iff (rst)
      !word[7]);

  // The controls: whole at one child, nothing but clk/rst at the other.
  p_go_only: assert property (@(posedge clk) disable iff (rst)
      go |=> done);

endmodule
