// T16 sourced partial_unit copy; top renamed and relational type probe added.
// Known answers for the bit-select REBASE, and for where it stops being
// printable (PLAN-2-tool T2).
//
// Two real binding shapes, both copied, neither invented.
//
// ONE RUN AT A NONZERO OFFSET -- `u_lane2'.
// From benchmark/PLENA_systolic/rtl/src/src/basic_components/systolic_gemm_mx/
// rtl/mx_mini_systolic_array.sv, the PE array:
//
//     input logic [BLOCK_DIM-1:0][MX_T_MANT_WIDTH+MX_T_EXP_WIDTH:0]
//         in_top_element;
//     ...
//     mx_default_pe pe ( .in_top_element (vert_transfer_elem[i][j]), ... );
//
// A packed two-dimensional bundle flattens to one wide vector, and each PE
// receives one lane of it: a single contiguous run starting at a multiple of
// the lane width. `in_top_element' is [31:0] at the systolic boundary and the
// array is four lanes wide, so lane 2 is bits [23:16]. That offset is the
// whole point -- a rebaser that forgets the shift, or applies it twice, is
// exactly as wrong as one that never ran, and both produce a property that
// compiles.
//
// MORE THAN ONE RUN -- `u_exp'.
// From benchmark/PLENA_full/netlist/design.v:660085, instance
// `fp_adder_inst':
//
//     .exp_a({ signed_exp_a[6], signed_exp_a }),
//
// which is what Yosys emits for the RTL's `.exp_a(signed_exp_a)'
// (fp_cp_adder.sv:112) where the port is one bit wider and signed
// (fp_adder.sv:25). A sign extension, so BIT 6 ARRIVES TWICE -- once as port
// bit 6 and once as port bit 7. The monitor is still certified over such a
// binding, because the rebaser only ever rewrites a read that lies inside one
// run. The printed property is not: "the" select is not determined when a bit
// has two homes, so this landing stays a comment and the comment prints the
// runs.
//
// EXPECTED, hand-computed from the runs and written down before measuring:
//
//   p_lane_high  in_top_element[23:20] -> u_lane2.elem[7:4]
//                run is portLo 0, sigLo 16, width 8; 20 - 16 = 4
//   p_lane_low   in_top_element[19:16] -> u_lane2.elem[3:0]
//                16 - 16 = 0
//   p_exp        two runs, so no property is printed; the comment names
//                them.
//
// Checked by src/artifacts/test_monitor_proof.cpp, testRebasePrintsTheRightBits.

// One lane of the bundle.
module lane(input clk, input [7:0] elem, output logic o);
    always_ff @(posedge clk) o <= |elem;
endmodule

// The adder's exponent port: one bit wider than what is handed to it.
module exp_add(input clk, input signed [7:0] exp_a, output logic o);
    always_ff @(posedge clk) o <= exp_a[7];
endmodule

module signed_layout_unit(input clk,
                    input [31:0] in_top_element,
                    input signed [6:0] signed_exp_a,
                    output logic o_lane,
                    output logic o_exp);

    // Lane 2 of a four-lane bundle: one run, offset 16.
    lane u_lane2(.clk(clk), .elem(in_top_element[23:16]), .o(o_lane));

    // The sign extension, written the way the netlist writes it. Left
    // explicit rather than as an implicit widening, because the netlist IS
    // the tool's input and this is the expression sigma will hold.
    exp_add u_exp(.clk(clk), .exp_a({signed_exp_a[6], signed_exp_a}),
                  .o(o_exp));

    // Inside lane 2's run, at offset 4 within it. A rebaser that drops the
    // shift prints elem[3:0] here and is caught.
    p_lane_high: assert property (@(posedge clk)
        in_top_element[23:20] != 4'hF);

    // Inside lane 2's run, at offset 0 within it. A rebaser that shifts
    // twice prints elem[7:4] here and is caught. Together the two pin the
    // affine map, not just that some shift happened.
    p_lane_low: assert property (@(posedge clk)
        in_top_element[19:16] != 4'h0);

    // Inside the sign-extended binding: bits [3:0] lie in the lower run
    // alone, so the MONITOR carries. The printed form does not.
    p_exp: assert property (@(posedge clk)
        signed_exp_a[3:0] != 4'h5);

    // Test-only relational type probe, not an architecture promise.
    p_signed: assert property (@(posedge clk) signed_exp_a < 7'sd0);
    // Nontransparent explicit signed cast must not be erased during printing.
    p_cast: assert property (@(posedge clk) $signed(signed_exp_a[3:0]) < 4'sd0);
endmodule
