// Known answers for the NARROW WHOLE-DESIGN EXCEPTION (PLAN-3a W3, ruling
// D2).
//
// The landing on the specification wrapper's own child IS the whole design,
// and discharging it is the monolithic proof this tool is measured against.
// Skipping it was right for a property that also lands on a module inside;
// it was wrong for a property that lands NOWHERE ELSE, because then the
// property is never asked at all. Ten of coral's fifty-two intents were in
// that position and the campaign recorded them as "not attempted", which
// reads like a result and is not one (report.md, section 11).
//
// So: skip the whole design when the property has at least one Tier-1
// landing elsewhere, and otherwise make one real attempt on the ordinary
// budget. Failing to prove a whole design is the expected outcome and is
// recorded as what it is.
//
// TWO PROPERTIES, one run, and the pair is the known answer:
//
//   p_idle_excludes_request   the observed signal is computed in the DESIGN's
//                             own body and never handed to the leaf, so the
//                             whole design is its only Tier-1 landing: it is
//                             ATTEMPTED, and the line says so
//   p_leaf_clear_zeroes       lands on the leaf as well, so the landing on the
//                             whole design keeps the stated exclusion
//
// SHAPE PROVENANCE -- copied, not invented, per Agent.md rule 5.
//
//   the design-level     benchmark/coral-npu/rtl/src/hdl/verilog/rvv/design/
//   idle term            RvvCore.sv:238-239:
//                            logic rvv_backend_idle;
//                            assign rvv_idle = rvv_backend_idle &&
//                                              (frontend_cmd_valid == 0);
//                        `rvv_idle' is RvvCore's own conjunction of a
//                        submodule's idle with a submodule's request, so no
//                        single child sees it -- which is exactly why coral's
//                        `rvvcore_idle_excludes_lsu_request' and its nine
//                        siblings land only on the whole design.
//   the leaf             benchmark/PLENA_systolic/rtl/src/src/
//                        basic_components/systolic_gemm_mx/rtl/
//                        mx_default_pe.sv, `gen_int_mac':
//                            if (rst || clear_accumulator) int_acc_reg <= '0;
//                            else if (mult_valid) int_acc_reg <= ...;
//                        the same leaf test/tools/prove_verdicts_unit.sv and
//                        test/tools/assume_unit.sv use, and for the same
//                        reason: the clear arm has priority, so the property
//                        about it holds of the leaf alone.

module sole_leaf(input  logic clk,
                 input  logic rst,
                 input  logic clear_accumulator,
                 input  logic mult_valid,
                 input  logic elem,
                 output logic acc_out,
                 output logic leaf_idle);

    logic acc;
    always_ff @(posedge clk) begin
        if (rst || clear_accumulator)
            acc <= 1'b0;
        else if (mult_valid)
            acc <= elem;
    end

    assign acc_out = acc;
    assign leaf_idle = !mult_valid;
endmodule

// THE DESIGN UNDER STUDY. `machine_idle' is its own conjunction, in the shape
// RvvCore.sv:238-239 states it, and the leaf never sees it.
module sole_design(input  logic clk,
                   input  logic rst,
                   input  logic clear_accumulator,
                   input  logic mult_valid,
                   input  logic elem,
                   input  logic request_pending,
                   output logic acc_out,
                   output logic machine_idle);

    logic leaf_idle;

    sole_leaf u_leaf(.clk(clk),
                     .rst(rst),
                     .clear_accumulator(clear_accumulator),
                     .mult_valid(mult_valid),
                     .elem(elem),
                     .acc_out(acc_out),
                     .leaf_idle(leaf_idle));

    // RvvCore.sv:239.
    assign machine_idle = leaf_idle && (request_pending == 0);
endmodule

module whole_design_sole_unit(input  logic clk,
                              input  logic rst,
                              input  logic clear_accumulator,
                              input  logic mult_valid,
                              input  logic elem,
                              input  logic request_pending,
                              output logic acc_out,
                              output logic machine_idle);

    sole_design u_dut(.clk(clk),
                      .rst(rst),
                      .clear_accumulator(clear_accumulator),
                      .mult_valid(mult_valid),
                      .elem(elem),
                      .request_pending(request_pending),
                      .acc_out(acc_out),
                      .machine_idle(machine_idle));

    // =====================================================================
    // execution-state-sequencing
    //
    // semantic_class:        execution-state-sequencing
    // semantic_domain:       interface
    // evidence_origin:       rtl-inferred
    // evidence_locator:      no document supplied
    // evidence_independence: false
    // reference_type:        T-idle
    // =====================================================================

    // THE SOLE LANDING. `machine_idle' is computed in the design's own body,
    // so this reaches the whole design and stops there. True of it: the
    // conjunction has the request as a conjunct.
    p_idle_excludes_request: assert property (@(posedge clk)
        machine_idle |-> !request_pending);

    // =====================================================================
    // storage-discipline
    //
    // semantic_class:        storage-discipline
    // semantic_domain:       datapath
    // evidence_origin:       rtl-inferred
    // evidence_locator:      no document supplied
    // evidence_independence: false
    // reference_type:        T-storage
    // =====================================================================

    // Lands on the leaf as well, so the whole-design landing keeps the
    // stated exclusion and this one is decided where it belongs.
    p_leaf_clear_zeroes: assert property (@(posedge clk)
        clear_accumulator |=> !acc_out);

endmodule
