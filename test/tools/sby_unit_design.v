// The DESIGN half of the sby escalation corpus (test/tools/sby_unit.sv).
//
// A SEPARATE FILE, and that separation is the point rather than tidiness. The
// escalation hands the design to stock yosys, whose Verilog front end cannot
// parse the concurrent SVA a boundary specification is written in; the tool
// therefore passes every input file EXCEPT the one declaring the boundary top
// (main.cpp, sbyOptions). A corpus with the design and the boundary in one
// file cannot exercise that at all -- and neither can a benchmark, where the
// two have always been `spec/*.sv' and `netlist/design.v'.
//
// Verilog-2001 on purpose: read by veval's SystemVerilog front end and by
// yosys, and a shape that both accept without argument keeps the corpus about
// the escalation rather than about two parsers.
//
// SHAPE PROVENANCE -- copied, not invented, per Agent.md rule 5. The leaf is
// the accumulator of benchmark/PLENA_systolic/rtl/src/src/basic_components/
// systolic_gemm_mx/rtl/mx_default_pe.sv, `gen_int_mac':
//
//     assign mult_valid = system_top_valid && system_left_valid;
//     always_ff @(posedge clk) begin
//         if (rst || clear_accumulator) int_acc_reg <= '0;
//         else if (mult_valid)          int_acc_reg <= int_acc_reg + ...;
//     end
//
// -- the same leaf test/tools/assume_unit.sv and test/tools/
// prove_verdicts_unit.sv use, and taken here for the same reason: the
// reset-or-clear priority arm above a valid-gated arm is what makes one
// obligation one-step inductive and the other refutable in one step, which is
// exactly the pair an escalation corpus needs. The accumulator is one bit
// wide here and the product is dropped; the CONTROL shape is verbatim.
//
// The middle level is mx_mini_systolic_array from the same directory: a module
// whose own body is the array of PEs and whose ports are handed to them, here
// an array of one. It exists so the boundary has a whole-design instance
// (`u_dut') distinct from the module the obligations are about (`u_dut.u_pe'),
// which is the three-level shape every benchmark has.

module sby_acc_pe(input  clk,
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

// The consumer, so that one obligation is an ASSERTION at the module that
// drives the signal and an ASSUMPTION at the module that reads it. Without a
// second child nothing in the corpus can show what the ruling requires of an
// escalated verdict downstream: that a landing sby PROVED discharges the same
// property assumed elsewhere, exactly as an in-process proof does.
//
// Shape: benchmark/coral-npu/rtl/src/hdl/verilog/rvv/design/RvvFrontEnd.sv:
// the forwarding assign at :99-100 (`assign queue_capacity_o =
// queue_capacity') gated by the accept term at :108
// (`inst_accepted[i] = (...) && inst_valid_i[i]'). The 4-bit subtraction at
// :102 is DELIBERATELY NOT COPIED, for the reason
// test/tools/derived_premise_unit.sv gives: it is coral's undecided second
// counterexample, and a corpus whose known answer leaned on it would be
// pinning an open question.
module sby_acc_sink(input  clear_accumulator,
                    input  acc_out,
                    output seen);

    assign seen = acc_out & ~clear_accumulator;
endmodule

module sby_acc_array(input  clk,
                     input  rst,
                     input  clear_accumulator,
                     input  system_top_valid,
                     input  system_left_valid,
                     input  elem,
                     output acc_out,
                     output seen);

    wire acc_internal;

    sby_acc_pe u_pe(.clk(clk),
                    .rst(rst),
                    .clear_accumulator(clear_accumulator),
                    .system_top_valid(system_top_valid),
                    .system_left_valid(system_left_valid),
                    .elem(elem),
                    .acc_out(acc_internal));

    sby_acc_sink u_sink(.clear_accumulator(clear_accumulator),
                        .acc_out(acc_internal),
                        .seen(seen));

    assign acc_out = acc_internal;
endmodule
