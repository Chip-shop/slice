// SHAPE PROVENANCE -- copied, not invented, per Agent.md rule 5.
//
// The leaf is `cdffr' of
// benchmark/coral-npu/rtl/src/hdl/verilog/rvv/common/cdffr.sv, verbatim in
// its control:
//
//     always @(posedge clk or negedge rst_n)
//       if (!rst_n)     q <= INIT ;
//       else if (c) q <= INIT;
//       else if (e) q <= d;
//
// The parent is `handshake_ff' of the same directory. Its three combinational
// lines are copied as they stand:
//
//     assign data_en  = invalid & inready;
//     assign valid_en = invalid & inready | outvalid & outready;
//     assign inready  = ~outvalid | outready;
//
// and `valid_en' is what reaches the flop's enable:
//
//     cdffr #(.T(logic)) valid_reg (.q(outvalid), .d(invalid), .c(c),
//                                   .e(valid_en), .clk(clk), .rst_n(rst_n));
//
// DIFFERENCES from the RTL, all narrowing:
//   * T is `logic', which is the parameter handshake_ff already passes for
//     `valid_reg'; the data path (`edff data_reg') is dropped because no
//     property here is about it.
//   * the reset is synchronous. The original is `posedge clk or negedge
//     rst_n'; the tool's clock model is one declared clock, and the reset
//     ARM is what these properties are about, not its asynchrony.
//   * INIT is 0.
//
// WHY THIS SHAPE. `.e(valid_en)' is a COMPUTED port binding: the child's
// enable is an expression of the parent's signals, so a property of the
// child that mentions `e' has no whole-port rename at the parent. That is
// the path-C case.

module cdffr(input logic clk, input logic rst_n,
             input logic c, input logic e, input logic d,
             output logic q);
    always_ff @(posedge clk) begin
        if (!rst_n)   q <= 1'b0;
        else if (c)   q <= 1'b0;
        else if (e)   q <= d;
    end
endmodule

module handshake_ff(input logic clk, input logic rst_n,
                    input logic invalid, input logic outready,
                    input logic c,
                    output logic outvalid, output logic inready);
    logic valid_en;
    assign inready  = ~outvalid | outready;
    assign valid_en = invalid & inready | outvalid & outready;

    cdffr valid_reg(.clk(clk), .rst_n(rst_n), .c(c), .e(valid_en),
                    .d(invalid), .q(outvalid));
endmodule

module handshake_valid_unit(input logic clk, input logic rst_n,
                            input logic invalid, input logic outready,
                            input logic c,
                            output logic outvalid, output logic inready);

    handshake_ff u_dut(.clk(clk), .rst_n(rst_n), .invalid(invalid),
                       .outready(outready), .c(c),
                       .outvalid(outvalid), .inready(inready));

    // THE RESET CONTRACT, in the tool's own channel: the label carries the
    // meaning ("at the initial instant"), the body says what reset asserted
    // looks like. Real for this RTL: cdffr's reset arm is `if (!rst_n)'.
    reset_contract_power_on: assume property (@(posedge clk) !rst_n);

    // NOTHING ELSE IS ASSUMED. Holding `rst_n' high for every cycle would
    // contradict the contract above at the initial instant, and the two
    // assumptions together make the model unsatisfiable -- measured, not
    // guessed. Both properties below are true with `rst_n' free: the reset
    // arm drives `q' to 0, which is what they say.

    // The sink is not accepting. A real environment fact for this block,
    // and the one that matters here: it mentions `outready', which is a
    // port of `handshake_ff' and NOT a port of `cdffr', so it lands at the
    // parent and stops there.
    a_sink_stalled: assume property (@(posedge clk) !outready);

    // KNOWN ANSWER, computed by hand before any run.
    //
    // AT THE PARENT (handshake_ff), PROVED:
    //   inready  = ~outvalid | outready = ~1 | 0 = 0
    //   valid_en = invalid & inready | outvalid & outready
    //            = 0 & 0 | 1 & 0 = 0
    //   so the flop takes neither the clear arm (c is low) nor the enable
    //   arm, and q holds at 1. The antecedent carries `rst_n', so the
    //   initial instant -- where the contract asserts reset and the flop is
    //   driven to 0 -- is outside what the property claims. Measured: with
    //   the guard on the consequent instead, the parent is REFUTED, and the
    //   counterexample is that very cycle.
    //
    // AT THE LEAF (cdffr) ALONE, REFUTED. `e' is a free input there: the
    // parent's `valid_en' does not exist inside the module. With rst_n = 1,
    // c = 0, q = 1, d = 0 and e = 1 the flop takes `q <= d' and q goes to 0,
    // which violates the consequent. The counterexample is a fact about the
    // module standing alone.
    //
    // So this is the pair the acceptance asks for: a local refutation that
    // an independent check one level up does not reproduce, because the
    // parent DRIVES the input the leaf leaves free.
    p_holds_while_stalled: assert property (@(posedge clk)
        (rst_n && !c && outvalid && !invalid) |=> outvalid);

    // KNOWN ANSWER: inready = ~outvalid | outready, so this is immediate at
    // the parent. It does not land on the leaf at all -- `inready' and
    // `outready' are not ports of cdffr.
    p_ready_when_empty: assert property (@(posedge clk)
        (!outvalid) |-> inready);
endmodule
