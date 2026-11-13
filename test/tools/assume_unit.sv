// Known answers for assume-guarantee at `veval prove' (TODO.md 5).
//
// SHAPE PROVENANCE -- copied, not invented. The child is the accumulator of
// benchmark/PLENA_systolic/rtl/src/src/basic_components/systolic_gemm_mx/rtl/
// mx_default_pe.sv, `gen_int_mac':
//
//     assign mult_valid = system_top_valid && system_left_valid;
//     always_ff @(posedge clk) begin
//         if (rst || clear_accumulator) int_acc_reg <= '0;
//         else if (mult_valid)          int_acc_reg <= int_acc_reg + ...;
//     end
//
// The accumulator is one bit wide here and the product is dropped; the
// CONTROL shape -- a reset-or-clear priority arm above a valid-gated arm --
// is verbatim. That shape is the whole point: it is why 109 of 109 systolic
// landings came back refuted. A module elaborated alone has free inputs, so
// `rst' and `clear_accumulator' are free, and every property about what the
// accumulator holds is refutable in one step by asserting either of them.
//
// The two boundary properties are copied from
// benchmark/PLENA_systolic/spec/systolic_spec.sv:
//
//   sys_no_input_in_reset:  assume property (rst |-> !in_top_v_valid && ...)
//   sys_clear_not_control:  assert property (clear_accumulator |-> !control)
//
// -- an author-written `assume', and an `assert' that is nonetheless an
// environment constraint once it lands on a leaf that only receives both
// signals. Those are the TWO SOURCES an assumption can have, and this corpus
// exists because they must BOTH be fed:
//
//   fed nothing                       refuted (rst and clear both free)
//   fed the author's assume only      refuted (clear still free)
//   fed the direction-derived one only refuted (rst still free)
//   fed both                          proved
//
// Checked by src/artifacts/test_monitor_proof.cpp, testProveFeedsBothAssumeSources.

// The leaf. Its ports are exactly the signals the two constraints mention,
// which is what makes it the module the constraints are FOR.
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

module assume_unit(input clk,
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

    // SOURCE A -- the author wrote `assume'. Monitor::isAssumption, carried
    // to Transport::isAssumption. `rst' is a global name, so this landing is
    // also an environment constraint by direction; that overlap is real and
    // is why source B alone is not enough to identify every assumption.
    a_no_reset: assume property (@(posedge clk) !rst);

    // SOURCE B -- the author wrote `assert', and it is an environment
    // constraint HERE all the same: both signals arrive through inputs of
    // u_pe, so u_pe cannot violate it. Transport::isAssumptionHere.
    // Shape from sys_clear_not_control: clearing and streaming are
    // alternatives, so a design that is streaming is not clearing.
    p_clear_not_streaming: assert property (@(posedge clk)
        system_top_valid |-> !clear_accumulator);

    // THE OBLIGATION. `acc_out' is driven by u_pe, so this is an assertion
    // there rather than an assumption, and it is the only property of the
    // three that `prove' should attempt at u_pe.
    p_accumulate: assert property (@(posedge clk)
        system_top_valid && system_left_valid && elem |=> acc_out);

endmodule
