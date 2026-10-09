// Known answers for the SBY ESCALATION ENGINE (`--escalate sby', ruled by
// Leiqi 2026-08-08: sby becomes an engine of veval itself, pre-freeze).
//
// 2026-10-09 native-backend update: the historical refusal descriptions below
// document the original acceptance baseline. With explicit --escalate sby,
// unchanged p_hold_two is now proved at both landings; p_stream_eventually
// is refuted at both, with a checked full-state lasso and premise witnesses.
// The in-process safety-only refusal is unchanged. Current expectations live
// in sby_check.py and adapter_sby_check.py; no property below was rewritten.
//
// The BOUNDARY half of a two-file corpus; the design is
// test/tools/sby_unit_design.v, and the split is load-bearing (see that
// file's header). Driven by test/tools/sby_check.py, which runs
//
//   veval transport sby_unit.sv sby_unit_design.v --top sby_unit \
//       --out D --log L --prove --prove-timeout 0.000000001 \
//       --scout-bound 0 --escalate sby
//
// The two tiny valves are the corpus's INSTRUMENT, not a budget. Escalation
// looks at exactly one state -- a landing an engine gave up on -- so the
// corpus has to produce that state on obligations small enough to check by
// hand, and it does it by taking the clock away rather than by inventing a
// hard design. The value is below the poll interval of the isolate's own wait
// loop (evaluate/Isolate.cpp: `wait4' with WNOHANG, then the clock, then a
// 2 ms sleep), so the FIRST check already finds the budget spent and every
// in-process attempt on a DECIDABLE landing ends `unknown (timeout 1e-09s)'
// -- measured deterministic over repeated runs, where 0.001 s was not: a
// safety landing this small is decided in well under a millisecond and would
// win the race. (The liveness landing is refused `unsupported' before any
// attempt, timeout or no timeout -- see p_stream_eventually below.)
// `--scout-bound 0' turns the BMC scout off, because a scout that answers
// first leaves nothing for an escalation to look at.
//
// SIX KNOWN ANSWERS. Five are landings at `sby_unit.u_dut.u_pe' -- the module
// strictly inside the design, which is the only kind of obligation this tool
// takes on -- and the sixth is what an escalated verdict is worth downstream.
//
//   p_clear_zeroes       ESCALATED PROVED. The clear arm has priority over the
//                        accumulate arm, so a cleared accumulator reads zero
//                        on the next cycle whatever else is asserted. Stock
//                        sby closes it by temporal induction on the FIRST rung
//                        of the ladder (`prove' depth 5, k=4). The row becomes
//                        `proved', with `engine = sby-smtbmc-boolector' and
//                        `escalated_from = unknown' in verdicts.json and the
//                        engine named in its `proof:' line.
//
//   p_stream_sets        ESCALATED REFUTED, WITH THE PREMISE AUDIT PASSING.
//                        The boundary says a streaming cycle sets the
//                        accumulator; the leaf sets it to `elem', which the
//                        boundary says nothing about, so a cycle with elem = 0
//                        breaks it in one step. The counterexample is read
//                        back from the VCD and every premise witness must be 1
//                        in every timeframe -- the audit says
//                        `all-premises-hold' -- BEFORE the word `refuted' is
//                        written, and the row points at the trace. This is the
//                        case the soundness rule exists for: a refutation that
//                        violated a premise is WITHHELD instead and the row
//                        stays unknown (pinned on a trace in sby_check.py, not
//                        here -- see below).
//
//   p_hold_two           TRANSLATOR REFUSAL. The product prints this one with
//                        a sequence delay inside a disjunct
//                        (`always [1:1] !acc_out or (##1 !acc_out)'), and
//                        `##' is not in the checked grammar. The cell is
//                        refused BY NAME -- the refusal quotes `##1 !acc_out'
//                        -- and the row stays `unknown' with the refusal on
//                        its line. A translator that approximated here would
//                        answer a question nobody asked, which is why
//                        everything outside the grammar is refused rather than
//                        encoded.
//
//   p_stream_eventually  LIVENESS REFUSAL. `s_eventually' has no safety
//                        encoding at all: its monitor's error line is
//                        constant false, so any safety engine "proves" it
//                        vacuously. Since the in-process fail-closed fix
//                        (docs/PLAN.md `SVA support matrix' item 1) the
//                        proving pass refuses it FIRST -- the row is recorded
//                        `unsupported' (never `unknown', never `proved')
//                        before any engine runs -- and the escalation's rule
//                        1 (only an unknown is looked at) then never sees it,
//                        so no wrapper is written and no solver runs.
//                        SbyEngine.cpp's rule 4 remains as the second lock on
//                        the same door, for any future caller that hands the
//                        escalation an unknown liveness row directly. The
//                        full in-process known answers live in
//                        test/tools/liveness_unit.sv.
//
//   the premise set      Both decided cells stand on the SAME premises the
//                        in-process attempt stood on, or the cell is refused
//                        (M-09). The wrapper carries two witnesses:
//                        `veval_prem_0' for the reset contract and
//                        `veval_prem_1' for the carried assumption.
//
//   the discharge        `p_clear_zeroes' is an ASSERTION at `u_dut.u_pe',
//                        which drives `acc_out', and an ASSUMPTION at
//                        `u_dut.u_sink', which reads it. discharge.json
//                        classifies the assumed landing `proved', pointing at
//                        the sby verdict, and both decided rows get
//                        `premise_tier = unconditional'. THAT IS THE RULING:
//                        an escalated verdict is worth exactly what an
//                        in-process verdict of the same word is worth, and
//                        nothing downstream branches on which engine wrote it.
//
// AND THE PREMISES THEMSELVES:
//
//   reset_contract_power_on   an ACTIVE-HIGH reset, tiny-tpu's polarity
//                             (benchmark/tiny-tpu/spec/tpu_spec.sv:109). The
//                             product carries it as a `premise:' comment only
//                             and the adapter rebuilds it as the
//                             `veval_started' gadget, so this corpus is also
//                             the known answer for the gadget's polarity --
//                             `veval_started || rst', never `|| !rst'.
//   p_clear_not_streaming     an assertion at the boundary that is an
//                             ASSUMPTION at the leaf by direction: every
//                             signal it names arrives through an input.
//
// NOT PINNED HERE, and deliberately: the WITHHELD refutation
// (premise-false-on-trace). No design makes a solver return a counterexample
// that violates an assumption it was given -- the assumption is in the model
// -- so a corpus that produced one would be a corpus with a wrong wrapper.
// The guard is pinned in sby_check.py instead, on counterexample traces in the
// exact form yosys-smtbmc writes (vector values, `b1 <id>', for one-bit
// wires), which is where the reader lives.
//
// ALSO NOT PINNED HERE: the DERIVED premise line. This boundary produces one
// premise line, the reset contract; a CLAMP line
// (`queue_capacity_i <= 4'b1000 (the parent drives it through a clamp)') needs
// the coral shape test/tools/derived_premise_unit.sv already carries, and
// duplicating that design here to re-derive one line of text would be a second
// copy of somebody else's known answer. The line itself is what the adapter
// reads, so its known answers -- the two shapes accepted, the two refused --
// are in sby_check.py against the text coral's own product prints. What IS
// pinned here is that nothing was dropped: every `premise:' line this product
// carries is accounted for in the wrapper.
//
// SHAPE PROVENANCE -- copied, not invented, per Agent.md rule 5.
//
//   the accumulator, the array   see test/tools/sby_unit_design.v.
//   and the sink
//   the reset contract           benchmark/tiny-tpu/spec/tpu_spec.sv:109,
//                                `reset_contract_power_on: assume property
//                                (@(posedge clk) rst);' verbatim -- the
//                                active-high half of the polarity pair
//                                test/tools/reset_contract_unit.sv pins.
//   p_clear_zeroes and           test/tools/prove_verdicts_unit.sv:143-157,
//   p_stream_sets                verbatim. They are already the known-answer
//                                pair for `proved' and `refuted' in-process,
//                                which is exactly why they are the pair here:
//                                the two engines must agree about the design,
//                                and a shape whose answer only one of them has
//                                ever produced could not show that.
//   p_hold_two                   the same obligation as `p_clear_zeroes' with
//                                the second cycle admitted as an alternative
//                                -- the `(a || ##1 a)' shape of
//                                benchmark/coral-npu/rtl/src/hdl/verilog/rvv/
//                                design/RvvFrontEnd.sv:107-110, where an
//                                accept may land on this cycle or the next.
//                                Written for its SHAPE: the grammar has no
//                                spelling for it and must say so.
//   p_stream_eventually          the weakest liveness property statable over
//                                these ports. Written as liveness ON PURPOSE
//                                and no run may DECIDE it (`unsupported' is
//                                its only lawful word); it is here to be
//                                refused, and it is the one entry in this
//                                file that is not a claim about the design.
//
// WHY A NEW CORPUS AND NOT prove_verdicts_unit.sv. That file's obligations are
// decided in-process in milliseconds, so nothing in it is ever `unknown' for
// the reason an escalation answers; it has no reset contract (its `a_no_reset'
// is the opposite arrangement, and the two cannot both hold); and it has no
// consumer instance, so it cannot show what a proof is worth downstream. This
// file keeps its two decidable shapes verbatim and adds exactly what the
// escalation needs to be measured.

module sby_unit(input  clk,
                input  rst,
                input  clear_accumulator,
                input  system_top_valid,
                input  system_left_valid,
                input  elem,
                output acc_out,
                output seen);

    sby_acc_array u_dut(.clk(clk),
                        .rst(rst),
                        .clear_accumulator(clear_accumulator),
                        .system_top_valid(system_top_valid),
                        .system_left_valid(system_left_valid),
                        .elem(elem),
                        .acc_out(acc_out),
                        .seen(seen));

    // THE ENVIRONMENT. The reset contract states, once and at the chip
    // boundary, that reset is asserted at the initial instant -- carried down
    // and fed to every isolated attempt as an initial-state premise, and
    // rebuilt by the escalation as the veval_started gadget.
    reset_contract_power_on: assume property (@(posedge clk) rst);

    // An assertion here, an assumption at the leaf: every signal arrives
    // through one of the leaf's inputs, so it is the environment the boundary
    // guarantees rather than an obligation of the module.
    p_clear_not_streaming: assert property (@(posedge clk)
        system_top_valid |-> !clear_accumulator);

    // ESCALATED PROVED.
    p_clear_zeroes: assert property (@(posedge clk)
        clear_accumulator |=> !acc_out);

    // ESCALATED REFUTED, audit passing.
    p_stream_sets: assert property (@(posedge clk)
        system_top_valid && system_left_valid |=> acc_out);

    // TRANSLATOR REFUSAL: two disjuncts falling due at different offsets.
    p_hold_two: assert property (@(posedge clk)
        clear_accumulator |=> (!acc_out or (##1 !acc_out)));

    // LIVENESS REFUSAL: recorded `unsupported' by the proving pass before
    // any engine runs; the escalation never sees it.
    p_stream_eventually: assert property (@(posedge clk)
        system_top_valid && system_left_valid |-> s_eventually acc_out);

endmodule
