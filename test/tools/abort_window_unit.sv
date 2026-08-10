// Known answers for the `disable iff' ABORT WINDOW -- the ASSERT side.
//
// THE DEFECT THIS PINS. `disable iff (C) BODY' aborts an evaluation attempt
// if C holds at ANY cycle the attempt occupies (1800-2017 16.12.1). The
// vendored normaliser rewrites the node to `C or BODY'
// (third_party/hw-cbmc/src/temporal-logic/normalize_property.cpp:112-146),
// and the implicit `always' is wrapped round the result afterwards, so the
// sentence that was compiled read C at the attempt's FIRST cycle and at no
// other:
//
//     G( C(t) or BODY(t) )        instead of        the SVA sentence
//
// The obligations of the rewrite strictly contain the obligations of the SVA,
// so the rewrite is STRONGER -- the defect is under-disabling. On an ASSERT
// that makes proofs safe and REFUTATIONS suspect: the counterexample may
// break only an obligation the rewrite invented. Eight of coral's 44 archived
// refutations and three of PLENA's 116 are of exactly that kind, including
// four of the twelve ruled-GENUINE coral findings' frames.
//
// SIX KNOWN ANSWERS, all landing at `abort_window_unit.u_dut.u_pe'. Two of
// them MOVE at the fix and four of them must not:
//
//   p_stream_sets_acc      MOVES: refuted -> proved. `|=>' under
//                          `disable iff (rst)', the coral `_persists' /
//                          `_stable' shape, on a leaf whose ONLY way to break
//                          it is a reset arriving at the consequent cycle --
//                          strictly inside the window and therefore an abort.
//                          Before the fix the tool returned that trace as a
//                          counterexample; after it, there is nothing left to
//                          refute.
//
//   p_stream_sets_within_three
//                          MOVES: refuted -> proved. The same statement over
//                          PLENA's widest family shape, `|-> ##[1:3]' -- a
//                          four-cycle window, where the defect bites hardest
//                          because three of the four cycles were unguarded.
//                          88 PLENA labels have this shape.
//
//   p_stream_sets_now      IMMUNE, refuted, unchanged. `|->' with a boolean
//                          consequent: the attempt is ONE cycle, so "C at the
//                          first cycle" and "C at any cycle" are the same
//                          predicate and the vendored fold is EXACT. A W=0
//                          refutation must survive the fix untouched -- this
//                          is the half that would catch a correction that
//                          over-disabled.
//
//   p_never_set_while_clearing
//                          IMMUNE, proved, unchanged. The bare-boolean shape
//                          (no implication, no temporal operator), also W=0.
//
//   p_stream_sets_from_past
//                          IMMUNE, refuted, unchanged. The same claim as
//                          p_stream_sets_acc written with `$past' instead of
//                          `|=>': `$past' SAMPLES an earlier value, it does
//                          not widen the attempt, so this one is W=0 and the
//                          fold was exact for it too. The pair
//                          (p_stream_sets_acc, p_stream_sets_from_past) is
//                          the corpus's sharpest statement of the criterion:
//                          same claim, same guard, same design -- and only
//                          the one whose ATTEMPT spans two cycles moves.
//                          Its counterexample says why in one picture: reset
//                          high at cycle 0, low at cycle 1, and the check
//                          fails at cycle 1. The attempt IS cycle 1, the
//                          reset is at cycle 0, and a cycle before the
//                          attempt is outside the abort's reach -- under the
//                          old encoding and the new one alike. `disable iff'
//                          guards the attempt, not the history the attempt
//                          reads.
//
//   p_acc_low_until_stream IMMUNE, proved, unchanged, and still SAFETY.
//                          PLENA's `rc_*' weak-until shape under an abort:
//                          an unbounded window that the automaton-level abort
//                          has to leave alone, and a monitor whose acceptance
//                          class the liveness fail-closed refusal (c5a35dd)
//                          must still read as safety.
//
// WHAT THE FIX IS. The abort is taken back off the vendored fold and
// re-applied at the automaton (src/automaton/BuechiMonitor.cpp): the error
// line gets `&& !C', and the transition relation becomes
// `C ? (the next state is an initial state) : trans' -- so a cycle at which C
// holds does not merely excuse the check, it KILLS the attempt in flight.
// That is exact for a safety body, which is the only kind this tool decides.
//
// SHAPE PROVENANCE -- copied, not invented, per Agent.md rule 5.
//
//   the leaf, the array,   test/tools/prove_verdicts_unit.sv, verbatim
//   the wrapper            (itself copied from benchmark/PLENA_systolic's
//                          mx_default_pe `gen_int_mac': the reset-or-clear
//                          priority arm above a valid-gated arm). The reset
//                          arm having priority is what makes a reset ANYWHERE
//                          in the window able to break a `|=>' obligation,
//                          which is the whole mechanism of the defect.
//   the `disable iff (rst)' guard
//                          benchmark/PLENA_full/spec/plena_spec.sv, which
//                          writes it on 196 of its 227 labels; coral writes
//                          `disable iff (!rstn)' on 104 of 327.
//   p_stream_sets_acc      benchmark/coral-npu/spec/rvvcore_spec.sv's
//                          `rvvcore_lsu_request_persists_0' shape
//                          (`disable iff (!rstn) valid && !ready |=> valid'),
//                          over this corpus's ports -- one of the eight
//                          coral refutations the survey found EXPOSED.
//   p_stream_sets_within_three
//                          benchmark/PLENA_full/spec/plena_spec.sv's `isa_*'
//                          family (`disable iff (rst) ... |-> ##[1:3] ...'),
//                          88 labels, the widest window in the corpus.
//   p_stream_sets_now,     the W=0 shapes the survey names immune: `|->' with
//   p_never_set_while_clearing,  a boolean consequent (coral's
//   p_stream_sets_from_past    `rvvcore_published_vill_zeroes_vtype'), a bare
//                          boolean (coral's
//                          `rvvcore_capacity_within_interface', PLENA's
//                          `wf_*'), and a `$past' reference (coral's
//                          `_payload_stable' family, here without the `|=>'
//                          that family also carries).
//   p_acc_low_until_stream benchmark/PLENA_full/spec/plena_spec.sv:2429-2431
//                          (`rc_instr_d_after_a'), the weak-until shape, via
//                          test/tools/liveness_unit.sv's `p_low_until_stream'
//                          which already ports it to this leaf. The
//                          ANTECEDENT is `clear_accumulator' and not `rst':
//                          `disable iff (rst) (rst |=> ...)' is vacuous in
//                          BOTH semantics -- every attempt it opens is
//                          aborted by its own guard -- and a corpus entry
//                          that pins vacuity pins nothing.
//
// Driven by test/tools/abort_check.py, together with
// test/tools/abort_assume_unit.sv, which is the same defect on the ASSUME
// side.

// The leaf, as in prove_verdicts_unit.sv: its ports are exactly the signals
// the boundary constraints mention.
module abort_pe(input clk,
                input rst,
                input clear_accumulator,
                input system_top_valid,
                input system_left_valid,
                input elem,
                output logic acc_out);

    logic mult_valid;
    assign mult_valid = system_top_valid && system_left_valid;

    logic acc;
    always_ff @(posedge clk) begin
        if (rst || clear_accumulator)
            acc <= 1'b0;
        else if (mult_valid)
            acc <= elem;
    end

    // THE ONE LINE THAT IS NOT VERBATIM, and the corpus turns on it. In
    // prove_verdicts_unit.sv the output is `assign acc_out = acc;'. Here the
    // module is also held QUIET WHILE RESET IS ASSERTED -- the standard "a
    // module in reset offers nothing" idiom, which is what coral's
    // `rvvcore_reset_no_inst_accept' asserts of `inst_ready'
    // (rvvcore_spec.sv:318) and what PLENA's `hs_*' rows assume of their
    // valid outputs.
    //
    // Without it there is nothing for the defect to bite on, which is worth
    // saying out loud: in a purely synchronous leaf a register's value at
    // cycle t+1 is decided by the inputs at cycle t, so a reset arriving at
    // t+1 cannot break a `|=>' obligation opened at t and the rewrite and the
    // SVA agree by accident. The defect needs the guard signal to reach the
    // CONSEQUENT cycle, which is exactly what a reset-gated output does --
    // and it is why the exposed families in the frozen ledgers are the
    // handshake and payload ones, whose outputs are gated this way.
    assign acc_out = rst ? 1'b0 : acc;
endmodule

// THE DESIGN UNDER STUDY, one level above the leaf.
module abort_array(input clk,
                   input rst,
                   input clear_accumulator,
                   input system_top_valid,
                   input system_left_valid,
                   input elem,
                   output logic acc_out);

    abort_pe u_pe(.clk(clk),
                  .rst(rst),
                  .clear_accumulator(clear_accumulator),
                  .system_top_valid(system_top_valid),
                  .system_left_valid(system_left_valid),
                  .elem(elem),
                  .acc_out(acc_out));
endmodule

// THE SPECIFICATION WRAPPER, as scripts/spec_skeleton.py writes one.
module abort_window_unit(input clk,
                         input rst,
                         input clear_accumulator,
                         input system_top_valid,
                         input system_left_valid,
                         input elem,
                         output logic acc_out);

    abort_array u_dut(.clk(clk),
                      .rst(rst),
                      .clear_accumulator(clear_accumulator),
                      .system_top_valid(system_top_valid),
                      .system_left_valid(system_left_valid),
                      .elem(elem),
                      .acc_out(acc_out));

    // THE ENVIRONMENT. `clear_accumulator' is the leaf's OTHER way to zero
    // the accumulator, and it shares the reset arm's priority; assuming it
    // away leaves the reset as the only thing that can break the obligations
    // below, which is what makes the known answers about the abort and not
    // about the clear. W=0 and no `disable iff' of its own, so this
    // assumption is itself immune to the defect: it says exactly the same
    // thing before and after the fix.
    a_no_clear: assume property (@(posedge clk) !clear_accumulator);

    // MOVES: refuted -> proved. The accumulator loads `elem' on a streaming
    // cycle, so the only way to see it low one cycle later is the reset arm
    // firing AT THAT CYCLE -- strictly inside the two-cycle attempt, and
    // therefore an abort. Before the fix the guard was read at the antecedent
    // cycle only and this came back refuted, with a counterexample whose
    // whole content is a reset the property said to ignore.
    p_stream_sets_acc: assert property (@(posedge clk) disable iff (rst)
        system_top_valid && system_left_valid && elem |=> acc_out);

    // MOVES: refuted -> proved. The same claim over a four-cycle window.
    p_stream_sets_within_three: assert property (@(posedge clk) disable iff (rst)
        system_top_valid && system_left_valid && elem |-> ##[1:3] acc_out);

    // IMMUNE, refuted. The accumulator is a register: on the streaming cycle
    // itself it still reads whatever it held, so this is false of the leaf
    // and stays false. W=0 -- the fold was exact -- so the fix must not
    // rescue it.
    p_stream_sets_now: assert property (@(posedge clk) disable iff (rst)
        system_top_valid && system_left_valid |-> acc_out);

    // IMMUNE, proved. The bare-boolean shape, W=0. Stated over the leaf's
    // OUTPUT rather than over two of its inputs, so that it is an obligation
    // on the module and not an environment constraint the direction rule
    // would turn into an `assume-only' landing.
    p_never_set_while_clearing: assert property (@(posedge clk) disable iff (rst)
        !(acc_out && clear_accumulator));

    // IMMUNE. p_stream_sets_acc's claim with `$past' in place of `|=>':
    // one cycle of attempt, not two, so the guard covers all of it either
    // way.
    p_stream_sets_from_past: assert property (@(posedge clk) disable iff (rst)
        $past(system_top_valid && system_left_valid && elem) |-> acc_out);

    // IMMUNE, proved, and still classified SAFETY. A cleared accumulator
    // stays low until a streaming cycle arrives, because only `mult_valid'
    // loads it.
    p_acc_low_until_stream: assert property (@(posedge clk) disable iff (rst)
        clear_accumulator |=> (!acc_out until
                               (system_top_valid && system_left_valid)));

endmodule
