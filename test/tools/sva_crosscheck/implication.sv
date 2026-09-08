// Cross-check designs for implication, delay and `disable iff'.
//
// The second crosscheck family. Its job is the one `sequence_ops.sv'
// states: conversion is not correctness, so each property here has a
// verdict decidable by hand, and two independent implementations -- EBMC's
// word-level sequence semantics and our automaton path -- are asked for it.
//
// THE DESIGN. `cnt' counts 0,1,2,3 and wraps, starting at 0.
//
//     t      0  1  2  3  4  5  6  7
//     cnt    0  1  2  3  0  1  2  3
//     a      1  0  0  0  1  0  0  0
//     b      0  0  1  0  0  0  1  0
//     hold   1  1  1  0  1  1  1  0
//     rst_n  0  1  1  1  0  1  1  1
//     one    1  1  1  1  1  1  1  1
//
// THE HAND VERDICTS, computed from that table before anything was run.
// `ok_' must hold; `bad_' must not, and the tick its violation is decided
// at is named. The tick is the LOGICAL one -- the cycle the property is
// settled at -- not a trace length and not an engine step.
//
//   ok_impl_now      a |-> one            a is high only at t=0, one is 1
//                                         there. Never violated.
//   bad_impl_now     a |-> b              t=0: a is high, b is 0.
//                                         VIOLATED AT t=0.
//   ok_impl_2        a |-> ##2 b          a at t=0, b at t=2. Holds.
//   bad_impl_1       a |-> ##1 b          t=0 -> t=1, b is 0.
//                                         VIOLATED AT t=1.
//   bad_impl_3       a |-> ##3 b          t=0 -> t=3, b is 0.
//                                         VIOLATED AT t=3.
//   ok_nonoverlap    a |=> !a             a at t=0, a low at t=1. Holds.
//   bad_nonoverlap   a |=> a              t=0 -> t=1, a is 0.
//                                         VIOLATED AT t=1.
//   ok_range         a |-> ##[1:3] b      a at t=0, b at t=2, inside 1..3.
//   bad_range        a |-> ##[3:3] b      t=0 -> t=3, b is 0.
//                                         VIOLATED AT t=3.
//   ok_disable       disable iff (!rst_n) (a |-> b)
//                                         a is high only at t=0 and rst_n
//                                         is low there, so every cycle the
//                                         antecedent fires is disabled.
//   bad_disable      disable iff (!rst_n) (hold |-> b)
//                                         t=1: rst_n is high, hold is high,
//                                         b is 0. VIOLATED AT t=1.
//
// THE SAME VERDICTS, in one line each, so the table can read them and
// compare, which leaves a reader free to check the table. `hold' means no
// violation exists;
// `refuted at t=N' names the LOGICAL cycle the violation is settled at, and
// the table checks it by finding the smallest bound at which each
// implementation flips -- which is a recovered tick, not a trace length.
//
// :hand-verdicts:
//   ok_impl_now     hold
//   bad_impl_now    refuted at t=0
//   ok_impl_2       hold
//   bad_impl_1      refuted at t=1
//   bad_impl_3      refuted at t=3
//   ok_nonoverlap   hold
//   bad_nonoverlap  refuted at t=1
//   ok_range        hold
//   bad_range       refuted at t=3
//   ok_disable      hold
//   bad_disable     refuted at t=1
// :end:
//
// The parent/child split is `sequence_ops.sv's and is not decoration:
// `veval prove' transports each obligation to the child and discharges it
// there, so its answer comes down a different route from EBMC's, which
// stays at `top'.

module ticker(
  input clk,
  output logic a,      // high one cycle in four, at cnt==0
  output logic b,      // high one cycle in four, at cnt==2
  output logic hold,   // low one cycle in four, at cnt==3
  output logic rst_n,  // LOW at cnt==0, high otherwise
  output logic one     // constant 1
);
  logic [2:0] cnt = 0;
  always_ff @(posedge clk) cnt <= (cnt == 3) ? 0 : cnt + 1;
  assign a     = (cnt == 0);
  assign b     = (cnt == 2);
  assign hold  = (cnt != 3);
  assign rst_n = (cnt != 0);
  assign one   = 1'b1;
endmodule

module top(input clk);
  logic a, b, hold, rst_n, one;
  ticker u_t(.clk(clk), .a(a), .b(b), .hold(hold), .rst_n(rst_n), .one(one));

  // Overlapping implication.
  ok_impl_now:    assert property (@(posedge clk) a |-> one);
  bad_impl_now:   assert property (@(posedge clk) a |-> b);

  // Implication with a fixed delay in the consequent.
  ok_impl_2:      assert property (@(posedge clk) a |-> ##2 b);
  bad_impl_1:     assert property (@(posedge clk) a |-> ##1 b);
  bad_impl_3:     assert property (@(posedge clk) a |-> ##3 b);

  // Non-overlapping implication.
  ok_nonoverlap:  assert property (@(posedge clk) a |=> !a);
  bad_nonoverlap: assert property (@(posedge clk) a |=> a);

  // A range in the consequent.
  ok_range:       assert property (@(posedge clk) a |-> ##[1:3] b);
  bad_range:      assert property (@(posedge clk) a |-> ##[3:3] b);

  // disable iff, which decides whether the antecedent's cycle counts at all.
  ok_disable:     assert property (@(posedge clk)
                    disable iff (!rst_n) (a |-> b));
  bad_disable:    assert property (@(posedge clk)
                    disable iff (!rst_n) (hold |-> b));
endmodule
