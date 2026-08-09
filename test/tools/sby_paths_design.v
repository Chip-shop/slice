// The DESIGN half of the sby escalation PATH corpus
// (test/tools/sby_paths_unit.sv).
//
// This file exists for one reason: to make the two things the escalation has
// to get right about PATHS impossible to get wrong by accident. Both were
// found on coral and neither was visible at unit scale, because every earlier
// corpus happened to have a module name that survives sanitising and a single
// instance of it.
//
//   THE MODULE NAME NEEDS SANITISING. `\acc$SbyPaths.leaf' carries the `$'
//   and the `.' that a specialised netlist name carries -- coral's own leaf is
//   `rvv_backend$RvvCore.backend' -- and the product writer turns that into
//   the filename `acc_SbyPaths_leaf_spec.sv'. A caller that rebuilds the name
//   as `<module>_spec.sv' looks for a file that does not exist and reports
//   `no product was written for this instance' about a file that is sitting
//   there. That is what blocked 229 of coral's 248 escalation candidates.
//
//   THE MODULE HAS TWO INSTANCES. `u_pe_a' and `u_pe_b' are the same module,
//   so their products are two renders of one module name into two directories,
//   and each cell must be built from ITS OWN. They are given properties with
//   OPPOSITE answers -- one proved, one refuted -- so a lookup that returned
//   the other instance's file would not merely be untidy, it would report the
//   wrong verdict, and the corpus would say so.
//
// SHAPE PROVENANCE -- copied, not invented, per Agent.md rule 5. The leaf is
// the accumulator of benchmark/PLENA_systolic/rtl/src/src/basic_components/
// systolic_gemm_mx/rtl/mx_default_pe.sv, `gen_int_mac' -- the same leaf
// test/tools/sby_unit_design.v carries, and taken again here for the same
// reason: its reset-or-clear priority arm above a valid-gated arm makes one
// obligation one-step inductive and the other refutable in one step, which is
// the pair needed to tell two instances apart by their answers. The array of
// two is mx_mini_systolic_array from the same directory, at the width that
// makes the module shared.
//
// The escaped name is the netlist's own spelling, not decoration: the
// benchmark netlists are fully specialised, so every module name carries its
// instance path, and `benchmark/coral-npu/netlist/design.v' is full of them.
// Writing a plain name here would be writing a corpus for a netlist this tool
// never reads.

module \acc$SbyPaths.leaf (input  clk,
                           input  rst,
                           input  clear_accumulator,
                           input  system_top_valid,
                           input  system_left_valid,
                           input  elem,
                           output acc_out);

    wire mult_valid = system_top_valid & system_left_valid;

    reg acc;
    always @(posedge clk) begin
        if (rst | clear_accumulator)
            acc <= 1'b0;
        else if (mult_valid)
            acc <= elem;
    end

    assign acc_out = acc;
endmodule

module sby_paths_array(input  clk,
                       input  rst,
                       input  clear_accumulator,
                       input  system_top_valid,
                       input  system_left_valid,
                       input  elem,
                       output acc_out_a,
                       output acc_out_b);

    \acc$SbyPaths.leaf u_pe_a(.clk(clk),
                              .rst(rst),
                              .clear_accumulator(clear_accumulator),
                              .system_top_valid(system_top_valid),
                              .system_left_valid(system_left_valid),
                              .elem(elem),
                              .acc_out(acc_out_a));

    \acc$SbyPaths.leaf u_pe_b(.clk(clk),
                              .rst(rst),
                              .clear_accumulator(clear_accumulator),
                              .system_top_valid(system_top_valid),
                              .system_left_valid(system_left_valid),
                              .elem(elem),
                              .acc_out(acc_out_b));
endmodule
