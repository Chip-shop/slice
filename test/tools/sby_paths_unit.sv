// Known answers for the sby escalation's PATH handling -- the two defects the
// coral precommit run found (review/bug002.md, 2026-08-09) and that every
// earlier corpus was blind to.
//
// The boundary half; the design is test/tools/sby_paths_design.v, which
// carries the reasoning for its own shape. Driven by test/tools/sby_check.py
// section H, which runs the escalation FROM A DIFFERENT WORKING DIRECTORY AND
// WITH A RELATIVE `--log', because that is the second defect and it cannot be
// reproduced any other way.
//
// WHY A SECOND CORPUS AND NOT MORE OF sby_unit.sv. The two defects are
// path-shaped: they are properties of the module NAME and of the
// INVOCATION, not of any obligation. Adding a second module and a second
// instance to sby_unit.sv would move every count that corpus pins -- its
// landing totals, its discharge summary, its premise-witness count -- to test
// something none of them is about. This file states the path shapes and
// nothing else, and its properties are the smallest pair that can tell two
// instances of one module apart.
//
// THE KNOWN ANSWERS, both at instances of the SAME module and both escalated
// after the in-process attempt is denied its clock:
//
//   p_clear_zeroes_a   at `sby_paths_unit.u_dut.u_pe_a': ESCALATED PROVED.
//                      The clear arm has priority over the accumulate arm, so
//                      a cleared accumulator reads zero next cycle.
//
//   p_stream_sets_b    at `sby_paths_unit.u_dut.u_pe_b': ESCALATED REFUTED,
//                      premise audit passing. The leaf sets the accumulator to
//                      `elem', which the boundary says nothing about.
//
// The two answers are OPPOSITE on purpose. The product file for either
// instance is `acc_SbyPaths_leaf_spec.sv' -- one module name, sanitised, two
// directories -- so a lookup that reached into the wrong directory would find
// a file of exactly the right name and answer the wrong question. Only the
// verdicts can tell that apart, and here they do.
//
// WHAT MUST NOT HAPPEN, in the words the failures used:
//
//   "no product was written for this instance"   the filename was rebuilt as
//                                                `<module>_spec.sv' instead of
//                                                being asked of the writer.
//   a stage returning 125 in milliseconds        the cell path was relative
//                                                and was resolved a second
//                                                time under the cell's own
//                                                directory, so /usr/bin/time
//                                                died before yosys started.
//
// SHAPE PROVENANCE -- copied, not invented, per Agent.md rule 5.
//
//   the leaf and the array   see test/tools/sby_paths_design.v.
//   the reset contract       benchmark/tiny-tpu/spec/tpu_spec.sv:109,
//                            `reset_contract_power_on: assume property
//                            (@(posedge clk) rst);' verbatim.
//   the two obligations      test/tools/prove_verdicts_unit.sv:143-157,
//                            verbatim but for the output each names. They are
//                            already the known-answer pair for `proved' and
//                            `refuted', which is why they are the pair that
//                            can distinguish two instances.

module sby_paths_unit(input  clk,
                      input  rst,
                      input  clear_accumulator,
                      input  system_top_valid,
                      input  system_left_valid,
                      input  elem,
                      output acc_out_a,
                      output acc_out_b);

    sby_paths_array u_dut(.clk(clk),
                          .rst(rst),
                          .clear_accumulator(clear_accumulator),
                          .system_top_valid(system_top_valid),
                          .system_left_valid(system_left_valid),
                          .elem(elem),
                          .acc_out_a(acc_out_a),
                          .acc_out_b(acc_out_b));

    reset_contract_power_on: assume property (@(posedge clk) rst);

    // ESCALATED PROVED, at u_pe_a.
    p_clear_zeroes_a: assert property (@(posedge clk)
        clear_accumulator |=> !acc_out_a);

    // ESCALATED REFUTED, at u_pe_b -- the other instance of the same module.
    p_stream_sets_b: assert property (@(posedge clk)
        system_top_valid && system_left_valid |=> acc_out_b);

endmodule
