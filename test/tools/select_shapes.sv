// What the REAL select shapes actually produce (PLAN-2-tool T6, TODO.md 8).
//
// T6 asked for one corpus each for DYNAMIC-SELECT and WIDTH-TYPE, shapes
// copied from a real netlist, so that "untested" could be replaced by
// "fires". The census came back the other way, and this file records the
// answer it did give rather than the answer that was wanted. Inventing a
// shape to make a code fire is precisely the register_shapes.sv mistake: it
// certifies a detector that finds nothing on real RTL.
//
// THE CENSUS (2026-08-01), over every port binding in all four subjects.
//
//   DYNAMIC-SELECT needs a port bound to a select with a RUNTIME index.
//   There is not one. In the netlists -- which is what the tool consumes --
//   PLENA_full, PLENA_fp_sfu and coral-npu have zero: synthesis lowers a
//   dynamic index into a multiplexer before any port connection. In the RTL
//   sources every index appearing in a port binding is a literal, a
//   parameter, or a genvar: 1041 `[i]', 388 `[j]', 78 `[i+1]', 32
//   `[(i+1)*BLOCK_DIM-1 : i*BLOCK_DIM]', 16 `[sub_sram_index]' (a genvar,
//   biaccess_sram.sv:65), and so on down the tail -- all resolved at
//   elaboration.
//
//   WIDTH-TYPE needs asSlice to refuse a binding that whySliceRefused finds
//   nothing else wrong with, which is the zero-width case. Every real
//   candidate TODO.md 8 names was probed and none reaches it; what they
//   produce is written down below and pinned here.
//
// So both stay unfired, and the reason is a fact about the subjects rather
// than about the detectors. The shapes below are what those bindings DO
// produce, pinned so that a future change to the classifier cannot move them
// silently.

module lane_pe(input clk, input [7:0] d, output logic o);
    always_ff @(posedge clk) o <= |d;
endmodule

module exp_pe(input clk, input signed [7:0] exp_a, output logic o);
    always_ff @(posedge clk) o <= exp_a[7];
endmodule

module select_shapes #(parameter int N = 4, parameter int M = 8)
                     (input clk,
                      // A packed two-dimensional bundle, one lane per PE.
                      input logic [N-1:0][M-1:0] vert,
                      // The same data as one flat vector, taken by part
                      // select.
                      input logic [N*M-1:0] v1_element,
                      // One bit narrower than the port it is handed to.
                      input signed [6:0] signed_exp_a,
                      output logic [N-1:0] o_2d,
                      output logic o_exp);

    generate
        // SHAPE 1 -- mx_mini_systolic_array.sv:
        //     mx_default_pe pe ( .in_top_element (vert_transfer_elem[i][j]) )
        // over `input logic [BLOCK_DIM-1:0][...:0] in_top_element'.
        //
        // MEASURED: COMPUTED-COMB, by the `partial' -> `shape-refused' route.
        // The elaborator gives an ID_index, which asSlice does not read and
        // whySliceRefused calls "not a select". NOT DYNAMIC-SELECT -- the
        // index is a genvar and is constant by then -- and not WIDTH-TYPE.
        for (genvar i = 0; i < N; i++) begin : lanes
            lane_pe u_2d(.clk(clk), .d(vert[i]), .o(o_2d[i]));
        end

        // SHAPE 2 -- mx_systolic_mcu.sv:287:
        //     .data_elem_in (v1_element[i * M +: M])
        //
        // MEASURED: COMPUTED-COMB, by the `computed' route -- the binding is
        // classified Computed rather than Partial, so it never reaches the
        // slice rules at all. Again neither of the two codes T6 asked about.
        for (genvar i = 0; i < N; i++) begin : parts
            lane_pe u_ps(.clk(clk), .d(v1_element[i * M +: M]), .o());
        end
    endgenerate

    // SHAPE 3 -- the implicit widening TODO.md 8 names, in its RTL form:
    // fp_cp_adder.sv:112 `.exp_a(signed_exp_a)' into fp_adder.sv:25's
    // `input logic signed [IN_EXP_WIDTH:0] exp_a', one bit wider.
    //
    // MEASURED: it CARRIES. The elaborator wraps the symbol in a typecast,
    // asSlice strips typecasts, and what is left is a whole symbol. So the
    // implicit extension is not a refusal at all.
    //
    // Worth pinning next to test/tools/partial_unit.sv, which carries the
    // SAME binding as the netlist writes it -- `{signed_exp_a[6],
    // signed_exp_a}' -- where it becomes two runs and the printed form is
    // withheld. Same design intent, two elaborated shapes, two outcomes.
    exp_pe u_exp(.clk(clk), .exp_a(signed_exp_a), .o(o_exp));

    p_lane: assert property (@(posedge clk) vert[2] != 8'hFF);
    p_part: assert property (@(posedge clk) v1_element[23:16] != 8'hFF);
    p_exp:  assert property (@(posedge clk) signed_exp_a[3:0] != 4'h5);

endmodule
