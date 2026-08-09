// Known answers for the LIVENESS FAIL-CLOSED REFUSAL (docs/PLAN.md, `SVA
// support matrix' item 1, 2026-08-08: a property whose monitor is not
// safety-only must be refused, never decided).
//
// THE DEFECT THIS PINS. The monitor automaton is built for the NEGATION of
// the property, and the proving path hands every engine `AG(!error)'. When
// the negation is not co-safety -- Spot's automaton for it has an accepting
// state without an unconditional self-loop, so no finite prefix exhibits a
// violation -- the error line is constant false for the liveness part and the
// obligation collapses to AG(true): every engine "proves" it whatever the
// design does. PLENA's `fetch_progress' (the corpus's one liveness intent)
// was recorded `proved' exactly this way; that verdict is withdrawn, and this
// corpus is what keeps it from coming back.
//
// THREE KNOWN ANSWERS, all landing at `liveness_unit.u_dut.u_pe':
//
//   p_fetch_progress   REFUSED, `unsupported'. The exact corpus shape --
//                      `valid |-> s_eventually ready' -- on a leaf whose
//                      output can stay low forever, so any verdict but a
//                      refusal is wrong: `proved' is the vacuity above, and
//                      no engine can refute it on a finite trace. The row is
//                      `unsupported' in verdicts.json with the liveness
//                      refusal on its line, the run summary counts it, and
//                      it is NEVER `proved' -- by any engine, ever.
//
//   p_low_until_stream DECIDED NORMALLY: `proved'. The weak-until stability
//                      shape of PLENA's rc_* rows -- `rst |=> (!v until
//                      (a && b))' -- which is a SAFETY property: `until'
//                      without an eventuality promises nothing about the
//                      future, its negation is co-safety, and the refusal
//                      must not catch it. This is the regression the new
//                      PLENA payload-stability rows depend on.
//
//   p_clear_zeroes     UNCHANGED: `proved'. The always-style safety property
//                      that is the known `proved' answer of
//                      test/tools/prove_verdicts_unit.sv, verbatim, so a
//                      refusal that overreached into plain safety would fail
//                      here first.
//
// SEMANTIC, NOT KEYWORD, is what the pair (p_fetch_progress,
// p_low_until_stream) checks: both spell a temporal operator a keyword filter
// might flag, and only the one whose NEGATED AUTOMATON needs Buechi
// acceptance (isSafetyOnly() false) is refused. The classifier is
// ltl_to_buechi's is_safety_only over the automaton Spot's ltl2tgba builds,
// not a grep.
//
// SHAPE PROVENANCE -- copied, not invented, per Agent.md rule 5.
//
//   the leaf, the array,       test/tools/prove_verdicts_unit.sv, verbatim
//   a_no_reset,                (itself copied from benchmark/PLENA_systolic's
//   p_clear_zeroes             mx_default_pe accumulator).
//   p_fetch_progress           benchmark/PLENA_full/spec/plena_spec.sv:301-302
//                              (`instr_mem_tl_a_valid_o |-> s_eventually
//                              instr_mem_tl_a_ready_i'), the corpus's one
//                              liveness property, over this corpus's ports.
//                              Written to be REFUSED; like sby_unit.sv's
//                              p_stream_eventually it is not a claim about
//                              the design.
//   p_low_until_stream         benchmark/PLENA_full/spec/plena_spec.sv:2429-
//                              2431 (`rst |=> (!instr_mem_tl_d_valid_i until
//                              (instr_mem_tl_a_valid_o &&
//                              instr_mem_tl_a_ready_i))'), the rc_* weak
//                              until shape, over this corpus's ports -- with
//                              `clear_accumulator' standing where `rst'
//                              stands, since this wrapper's reset is assumed
//                              away as in prove_verdicts_unit.sv. True of the
//                              leaf: a cleared accumulator stays low until a
//                              streaming cycle arrives, because only
//                              `mult_valid' loads it.
//
// Driven by test/tools/liveness_check.py.

module acc_pe(input clk,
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

    assign acc_out = acc;
endmodule

module acc_array(input clk,
                 input rst,
                 input clear_accumulator,
                 input system_top_valid,
                 input system_left_valid,
                 input elem,
                 output logic acc_out);

    acc_pe u_pe(.clk(clk),
                .rst(rst),
                .clear_accumulator(clear_accumulator),
                .system_top_valid(system_top_valid),
                .system_left_valid(system_left_valid),
                .elem(elem),
                .acc_out(acc_out));
endmodule

module liveness_unit(input clk,
                     input rst,
                     input clear_accumulator,
                     input system_top_valid,
                     input system_left_valid,
                     input elem,
                     output logic acc_out);

    acc_array u_dut(.clk(clk),
                    .rst(rst),
                    .clear_accumulator(clear_accumulator),
                    .system_top_valid(system_top_valid),
                    .system_left_valid(system_left_valid),
                    .elem(elem),
                    .acc_out(acc_out));

    // The environment, as in prove_verdicts_unit.sv: reset assumed away so
    // the two safety obligations are decided by the design.
    a_no_reset: assume property (@(posedge clk) !rst);

    // REFUSED: liveness. No finite trace violates it, so no safety monitor
    // can carry it; deciding it at all is the defect.
    p_fetch_progress: assert property (@(posedge clk)
        system_top_valid && system_left_valid |-> s_eventually acc_out);

    // DECIDED NORMALLY: weak until, a safety property. The refusal must let
    // it through -- this is the PLENA rc_* regression.
    p_low_until_stream: assert property (@(posedge clk)
        clear_accumulator |=> (!acc_out until
                               (system_top_valid && system_left_valid)));

    // UNCHANGED: the always-style safety known answer.
    p_clear_zeroes: assert property (@(posedge clk)
        clear_accumulator |=> !acc_out);

endmodule
