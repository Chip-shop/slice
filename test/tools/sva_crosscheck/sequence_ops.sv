// Cross-check designs for the sequence operators.
//
// Conversion is not correctness: a property that becomes SOME automaton has
// told us nothing about whether it is the right one. Each property here has
// a verdict that is decidable by hand, and `scripts/sva_crosscheck.sh' asks
// two independent implementations for it -- EBMC's word-level sequence
// semantics (trans-word-level/sequence.cpp) and our automaton path
// (SVA -> SERE string -> Spot -> Buechi -> spliced into the child). They
// implement the LRM separately; agreeing on a hand-checkable answer is the
// evidence.
//
// The names carry the expected verdict: `ok_' must hold, `bad_' must not.
// A `bad_' case that passes is the dangerous direction -- a rewrite that
// weakens a property still converts and still proves.
//
// The parent/child split is not decoration. `veval prove' transports each
// obligation to the child and discharges it there, so this exercises the
// whole chain rather than the rewrite alone.

// THE HAND VERDICTS, in one line each, so the table can read them.
// `hold' means no violation exists within the window; `refuted at t=N'
// names the LOGICAL cycle the violation is settled at. `cnt' starts at 0,
// so `a' is high at t=0, `b' at t=2, and `hold' is low at t=3.
//
//   bad_range_1  a |-> (one ##[0:1] b): b is needed at t=0 or t=1 and
//                arrives at t=2, so it is settled at t=1.
//   bad_thr      hold throughout (one ##1 one ##1 one ##1 one): the
//                sequence spans t=0..3 and `hold' is low at t=3.
//   bad_within   (never ##1 one) within ...: `never' is constant 0, so the
//                inner sequence cannot start; settled as soon as the outer
//                one completes, at t=2.
//
// :hand-verdicts:
//   ok_range_2   hold
//   bad_range_1  refuted at t=1
//   ok_range_0   hold
//   ok_thr       hold
//   bad_thr      refuted at t=3
//   ok_within    hold
//   bad_within   refuted at t=2
// :end:

module burst(
  input clk,
  output logic a,     // high one cycle in four
  output logic b,     // high one cycle in four, two after `a'
  output logic hold,  // low one cycle in four
  output logic one,   // constant 1
  output logic never  // constant 0
);
  logic [2:0] cnt = 0;
  always_ff @(posedge clk) cnt <= (cnt == 3) ? 0 : cnt + 1;
  assign a     = (cnt == 0);
  assign b     = (cnt == 2);
  assign hold  = (cnt != 3);
  assign one   = 1'b1;
  assign never = 1'b0;
endmodule

module top(input clk);
  logic a, b, hold, one, never;
  burst u_b(.clk(clk), .a(a), .b(b), .hold(hold), .one(one), .never(never));

  // ## with a range starting at zero. `b' arrives exactly two after `a'.
  ok_range_2:  assert property (@(posedge clk) a |-> (one ##[0:2] b));
  bad_range_1: assert property (@(posedge clk) a |-> (one ##[0:1] b));
  // The zero end of the range is a fusion, not a delay: this must hold
  // because `a' itself is high at the tick `a' is high.
  ok_range_0:  assert property (@(posedge clk) a |-> (one ##[0:2] a));

  // throughout. `hold' is low only at cnt==3, so it survives two ticks from
  // `a' but not four.
  ok_thr:      assert property (@(posedge clk) a |-> hold throughout (one ##1 one));
  bad_thr:     assert property (@(posedge clk)
                                 a |-> hold throughout (one ##1 one ##1 one ##1 one));

  // within. A sequence of constants sits inside a longer one; a sequence
  // that never starts sits inside nothing.
  ok_within:   assert property (@(posedge clk) (one ##1 one) within (one ##1 one ##1 one));
  bad_within:  assert property (@(posedge clk) (never ##1 one) within (one ##1 one ##1 one));
endmodule
