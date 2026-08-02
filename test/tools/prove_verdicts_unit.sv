// Known answers for the three `proof:' lines of PLAN-2d D3.
//
// `veval transport --out DIR --prove' writes one of FOUR things on every
// Tier-1 entry (Leiqi, 2026-08-03), and each of the four has to be producible
// on a corpus small enough to check by hand:
//
//   proof: proved (k-induction, k=N)         p_clear_zeroes at u_pe
//   proof: refuted -- counterexample ...     p_stream_sets at u_pe
//   proof: bounded-clean (k=N)               p_clear_zeroes under
//                                            `--engine bounded': the BMC run
//                                            reaches the bound and finds
//                                            nothing, which is neither a
//                                            proof nor nothing
//   proof: unknown (<reason>)                a valve firing
//                                            (`--prove-timeout',
//                                            `--prove-memory'), or an entry
//                                            never attempted -- the two
//                                            assumptions below, and every
//                                            landing on u_dut
//
// THREE LEVELS, because the benchmarks have three (Leiqi, the refinement
// round). `prove_verdicts_unit' is the SPECIFICATION WRAPPER -- the shape
// scripts/spec_skeleton.py generates and every benchmark/*/spec/*.sv has: a
// port list and one instantiation of the design under study. `acc_array' is
// that design; `acc_pe' is the leaf inside it. So the corpus can produce the
// two things a two-level corpus cannot:
//
//   the landing on u_dut IS the whole design, and is not attempted --
//     `unknown (not attempted: whole-design instance; monolithic proof is
//     out of scope)'
//   the landing on u_dut.u_pe is a module strictly inside it, which is the
//     only kind of obligation this tool takes on
//
// and the four verdict lines above are all produced at u_pe, one level below
// the design's own top, exactly as they are in a benchmark.
//
// SHAPE PROVENANCE -- copied, not invented, per Agent.md rule 5. The child is
// the accumulator of benchmark/PLENA_systolic/rtl/src/src/basic_components/
// systolic_gemm_mx/rtl/mx_default_pe.sv, `gen_int_mac':
//
//     assign mult_valid = system_top_valid && system_left_valid;
//     always_ff @(posedge clk) begin
//         if (rst || clear_accumulator) int_acc_reg <= '0;
//         else if (mult_valid)          int_acc_reg <= int_acc_reg + ...;
//     end
//
// -- the same leaf test/tools/assume_unit.sv uses, and for the same reason:
// the reset-or-clear priority arm above a valid-gated arm is why 109 of 109
// systolic landings came back refuted when the module was elaborated with
// free inputs. The accumulator is one bit wide here and the product is
// dropped; the CONTROL shape is verbatim.
//
// WHY A SECOND CORPUS AND NOT assume_unit.sv. Every obligation in that file
// holds: it was built to show that feeding both assumption sources turns a
// refutation into a proof. A `refuted' line cannot be produced from it
// without breaking what it was built to pin. This file adds the one thing it
// deliberately lacks -- a boundary property that is true of the design at the
// boundary and NOT true of the leaf on its own -- which is exactly the case
// the product must be able to report, and report as the module's business
// rather than the tool's.

// The leaf, as in assume_unit.sv: its ports are exactly the signals the
// boundary constraints mention.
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

// THE DESIGN UNDER STUDY, one level above the leaf. Shape copied from
// mx_mini_systolic_array in the same directory as mx_default_pe: a module
// whose own body is the array of PEs and whose ports are handed to them --
// here an array of one, which is the smallest thing that still has an inside.
//
// This is what a benchmark's `u_dut' is, and proving THIS is the monolithic
// proof the tool is measured against rather than work the tool does.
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

// THE SPECIFICATION WRAPPER, as scripts/spec_skeleton.py writes one: the
// design's port list, one instantiation of it, and the properties. Nothing
// else may live here -- a property must be over signals that cross THIS
// boundary, which is what makes what the submodules receive derived rather
// than authored.
module prove_verdicts_unit(input clk,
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

    // The environment, so that the two obligations below are decided by the
    // design rather than by a free reset. Both sources of an assumption are
    // present, as in assume_unit.sv: an author's `assume', and an `assert'
    // that is an environment constraint here by direction.
    a_no_reset: assume property (@(posedge clk) !rst);

    p_clear_not_streaming: assert property (@(posedge clk)
        system_top_valid |-> !clear_accumulator);

    // PROVED. The clear arm has priority over the accumulate arm, so a
    // cleared accumulator reads zero on the next cycle whatever else is
    // asserted. True of the leaf standing alone, and true without a bound --
    // one step of induction reaches it, which is what makes `proved' the
    // right word.
    p_clear_zeroes: assert property (@(posedge clk)
        clear_accumulator |=> !acc_out);

    // REFUTED, and the refutation is about the DESIGN, not about the harness.
    // The boundary states that a streaming cycle sets the accumulator; the
    // leaf sets it to `elem', which the boundary says nothing about, so a
    // cycle with elem = 0 breaks it in one step. This is what an
    // under-specified boundary property looks like from below, and reporting
    // it is the point of the line: the counterexample is a fact about the
    // module, and the product must say so rather than quietly downgrade to
    // `unknown'.
    p_stream_sets: assert property (@(posedge clk)
        system_top_valid && system_left_valid |=> acc_out);

endmodule
