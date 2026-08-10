// Known answers for the `disable iff' ABORT WINDOW -- the ASSUME side, where
// the same defect costs a PROOF rather than a refutation.
//
// THE DIRECTION, stated once and used here. The vendored normalisation
// rewrites `disable iff (C) BODY' to `C or BODY', which reads C at the
// attempt's first cycle only; the obligations of the rewrite strictly contain
// the obligations of the SVA sentence, so
//
//     the rewrite is STRONGER than what was written.
//
// On an ASSERT that means proofs carry and REFUTATIONS may be false -- which
// is what test/tools/abort_window_unit.sv pins. On an ASSUME it means the
// opposite. The tool assumes the STRONGER sentence, so it admits FEWER
// environment traces than the specification allows: refutations still carry,
// and PROOFS may rest on having ruled out behaviour the environment is
// actually free to produce. The frozen ledgers put an upper bound on that
// channel -- 6 coral, 2 tiny-tpu and 18 PLENA proved landings carry at least
// one exposed-shape assume in their premise set -- and this corpus is the
// mechanism those numbers are about, at a size that can be read by hand.
//
// ONE CORRECTION FIXES BOTH, and that is the point of having both corpora:
// the fix WEAKENS the property by the same disjunct whichever side it is on,
// so it removes the invented obligation from the assert and the invented
// constraint from the assume in one change, with no case on the kind.
//
// TWO KNOWN ANSWERS, both landing at `abort_assume_unit.u_dut.u_pe':
//
//   a_offer_persists       the ENVIRONMENT, and the whole exhibit. coral's
//                          `rvvcore_inst_offer_persists' shape -- an offer
//                          that has not been taken stays up -- guarded by
//                          `disable iff (rst)', which is exactly how coral
//                          and PLENA write theirs. A reset arriving one cycle
//                          into the handshake window ABORTS this promise: a
//                          host is entitled to drop the offer then, and the
//                          specification says so. The old encoding read the
//                          guard at the first cycle only and therefore
//                          promised more than the specification does.
//                          Lands `assume-only' -- it is discharged where it
//                          is asserted, and it is asserted nowhere here.
//
//   p_no_dropped_offer     MOVES: proved -> refuted. The leaf raises
//                          `dropped' when an offer it latched is no longer
//                          being made. Under the OVER-STRONG assumption that
//                          cannot happen at all, and the tool returned
//                          `proved' -- a proof of something the design does
//                          not have. Under the assumption as written, the
//                          host may drop the offer on the cycle reset
//                          arrives, `dropped' goes high, and the honest
//                          answer is a counterexample. This is a FALSE PROOF
//                          before the fix and a real refutation after it.
//
// WHY THE ASSERTION CARRIES NO `disable iff' OF ITS OWN. It is deliberate and
// it is the one thing in this file that is not copied: an abort on the
// assertion would fire on the very cycle the counterexample needs, the
// assertion would be excused, and the corpus would pin nothing about the
// assumption. coral does write reset-behaviour assertions with no abort for
// the same kind of reason (`rvvcore_reset_no_inst_accept',
// rvvcore_spec.sv:318 -- "a property about reset cannot abort on reset"), so
// the shape is not without precedent; but here the reason is that the
// exhibit is the ASSUMPTION's window and nothing else may move.
//
// SHAPE PROVENANCE -- copied, not invented, per Agent.md rule 5.
//
//   the leaf                benchmark/coral-npu's request/grant handshake as
//                           the boundary states it: `uop_lsu_valid_rvv2lsu &&
//                           !uop_lsu_ready_lsu2rvv' is an offer not yet
//                           taken, and `rvvcore_lsu_request_persists_0' says
//                           it stays up. The leaf here is the CONSUMER of
//                           that promise: it latches the offer it saw and
//                           reports when the offer is gone. The reset arm has
//                           priority over the latch, which is the same
//                           priority structure as PLENA_systolic's
//                           mx_default_pe accumulator that the other unit
//                           corpora copy.
//   a_offer_persists        benchmark/coral-npu/spec/rvvcore_spec.sv's
//                           `rvvcore_inst_offer_persists' (an `assume', `|=>',
//                           under `disable iff (!rstn)') -- one of the three
//                           exposed-shape assumes the survey found carried
//                           into proved landings, over this corpus's ports
//                           and with PLENA's active-high `rst' spelling.
//   p_no_dropped_offer      the consumer-side obligation such a promise
//                           exists to support; the `|=>' shape is coral's
//                           `_persists' family again, which is what makes the
//                           two sentences meet at the same window.
//
// Driven by test/tools/abort_check.py.

// The leaf: it latches the offer it was shown and reports when that offer is
// no longer being made. `req_held' is cleared by reset, exactly as the
// accumulator of the other corpora is.
module abort_req_pe(input clk,
                    input rst,
                    input req,
                    input gnt,
                    output logic dropped);

    logic req_held;
    always_ff @(posedge clk) begin
        if (rst)
            req_held <= 1'b0;
        else
            req_held <= req && !gnt;
    end

    assign dropped = req_held && !req;
endmodule

// THE DESIGN UNDER STUDY, one level above the leaf.
module abort_req_array(input clk,
                       input rst,
                       input req,
                       input gnt,
                       output logic dropped);

    abort_req_pe u_pe(.clk(clk),
                      .rst(rst),
                      .req(req),
                      .gnt(gnt),
                      .dropped(dropped));
endmodule

// THE SPECIFICATION WRAPPER, as scripts/spec_skeleton.py writes one.
module abort_assume_unit(input clk,
                         input rst,
                         input req,
                         input gnt,
                         output logic dropped);

    abort_req_array u_dut(.clk(clk),
                          .rst(rst),
                          .req(req),
                          .gnt(gnt),
                          .dropped(dropped));

    // THE ENVIRONMENT. An offer that has not been taken stays up -- unless
    // reset intervenes, which is what the abort says. The abort must be read
    // at BOTH cycles of this window; read at the first cycle only, it
    // promises the offer survives a reset, which no host owes.
    a_offer_persists: assume property (@(posedge clk) disable iff (rst)
        req && !gnt |=> req);

    // MOVES: proved -> refuted. False before the fix, and the falsehood is
    // the assumption's, not the design's.
    p_no_dropped_offer: assert property (@(posedge clk)
        req && !gnt |=> !dropped);

endmodule
