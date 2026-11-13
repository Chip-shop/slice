// Known answers for dropped-premise handling (historical embedded checker;
// src/sva/PropertyMonitor.cpp::engineDropsAsAssumption).
//
// WHAT THIS CORPUS IS ABOUT. An engine that quietly declines a premise can
// still answer, and the answer is only half safe. A proof that lost a premise
// had a harder job and stands. A REFUTATION that lost one is a trace the
// premise forbids -- a counterexample of a question nobody asked, printed in
// the same words as a real one. That already cost this project a round: the
// 2026-08-04 decoder counterfactual was invalidated and redone because the
// vendored ebmc reported a `|=>' assumption UNSUPPORTED under k-induction and
// carried on without it.
//
// SHAPE PROVENANCE -- the assumption shape is the one that bit us, copied
// from that round: a non-overlapping implication, `a |=> b'. The obligation
// is the smallest thing that NEEDS it -- a registered copy of `a' compared
// against `b' one cycle later -- so that the property is proved with the
// premise and refutable without it, which is exactly the pair a guard has to
// tell apart. Nothing here is a claim about hardware; it is a claim about
// what an engine does with a sentence.
//
// TWO TOPS, and the second is the control. `dropped_assumption_unit' states
// its premise in the shape the engine throws away; `supported_assumption_unit'
// states one in the shape the engine keeps, over the same kind of signals,
// with an obligation of the same size. A warning on the second, or a guard
// firing on it, is a false positive with a name.
//
// FOUR KNOWN ANSWERS, checked by src/artifacts/test_monitor_proof.cpp.
//
//   1. THE ENGINE DROPS THE SHAPE. Hand `dropped_assumption_unit' to the
//      vendored ebmc AS SVA -- which is what the generated product's own
//      header invites a reader to do -- and k-induction says
//        [.asm_next] always (a |=> b): UNSUPPORTED: unsupported by k-induction
//        [.p_lockstep] always u_lock.ok: INCONCLUSIVE
//      It decided the assertion WITHOUT the premise. `supported_assumption_
//      unit' through the same command says `ASSUMED' and `PROVED'.
//
//   2. VEVAL'S OWN PATH DOES NOT DROP IT. The same question through
//      `veval prove' is proved under k-induction, BDD and new-ic3, because
//      the assumption is spliced in as a monitor automaton and reaches the
//      engine as a transition-system invariant rather than as an SVA property
//      it could decline. This is the adversarial half: the guard must leave
//      every one of those verdicts alone.
//
//   3. THE PRODUCT ROUTE IS WARNED ABOUT. `transport --out' prints one
//      stderr warning naming `asm_next' when it writes that assumption into
//      a product .sv, and none for `asm_now'.
//
//   4. WHEN A PREMISE IS ACTUALLY LOST, THE GUARD FIRES. Two ways, both
//      exercised: `--engine ic3', which refutes this same question while
//      returning no counterexample trace to check it against; and
//      VEVAL_INJECT_DROPPED_PREMISE, which omits the invariant conjunct on
//      purpose so that the witness audit has a real violating trace to catch.
//      Neither may be recorded as `refuted'.

// --- the shape the engine drops ---------------------------------------------

// `q' is `a' one cycle late; `ok' is the obligation's body, and it holds
// exactly when whatever was asserted of `a' last cycle arrived at `b' this
// cycle. Nothing else drives `b', so with no premise at all `ok' is refutable
// in two steps.
module lockstep_child(input clk, input a, input b, output logic ok);
    logic q = 1'b0;
    always_ff @(posedge clk) q <= a;
    assign ok = !q || b;
endmodule

module dropped_assumption_unit(input clk, input a, input b, output logic ok);

    lockstep_child u_lock(.clk(clk), .a(a), .b(b), .ok(ok));

    // THE SHAPE THAT IS DROPPED. Non-overlapping implication: `a' now means
    // `b' next. `always (a |=> b)' has a temporal operator left inside the
    // `always', which is precisely what k_inductiont::supported() refuses and
    // what the BDD engine's `sva_always' test skips.
    asm_next: assume property (@(posedge clk) a |=> b);

    // THE OBLIGATION. About the child's output, so it is an assertion there
    // rather than an assumption, and it is the only one of the two that
    // `prove' attempts at u_lock. Provable from the premise; refutable
    // without it.
    p_lockstep: assert property (@(posedge clk) u_lock.ok);

endmodule

// --- the control: the same job, in a shape the engine keeps -----------------

module passthrough_child(input clk, input a, input b, output logic ok_now);
    assign ok_now = !a || b;
endmodule

module supported_assumption_unit(input clk, input a, input b,
                                 output logic ok_now);

    passthrough_child u_pass(.clk(clk), .a(a), .b(b), .ok_now(ok_now));

    // Overlapping implication. `always (a |-> b)' folds to an `always' over a
    // state predicate with no temporal operator left inside, which both
    // k-induction and the BDD engine accept.
    asm_now: assume property (@(posedge clk) a |-> b);

    p_passthrough: assert property (@(posedge clk) u_pass.ok_now);

endmodule
