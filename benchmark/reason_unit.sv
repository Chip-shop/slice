// Known answers for the attribution codes.
//
// Same discipline as `entailment_unit.sv' and `sva/xz_sensitive.sv': a design
// small enough to reason about by hand, with the expected answer written
// down, so that a criterion cannot drift silently. `scripts/reason_check.py'
// asserts expected == actual for every case here.
//
// Two things are being pinned, and the second is why this file exists.
//
//   1. Each premise of the transport judgment fires on a case that fails it
//      and stays quiet on cases that do not.
//   2. When SEVERAL premises fail at once, ALL of them are recorded and the
//      frozen precedence table -- not the order the tests happen to be
//      written in -- picks the label.
//
// The second point killed an earlier design. That design reported only the
// first failure, with the catch-all tested inside the binding-classification
// stage; `p_aggregate' below fails both that stage and the slice
// side-condition, so the catch-all always won and MULTI-SIGNAL-AGGREGATE
// could not be reported by ANY input whatsoever. It is here as a regression.

module leaf(input clk, input rst, input [3:0] a, output logic o);
    always_ff @(posedge clk) o <= rst ? 1'b0 : |a;
endmodule

// Narrow, so a port can be bound to a contiguous run of one signal with no
// padding at all. Padding a wide port with a constant is a DIFFERENT refusal
// (the aggregate one), which is what the first draft of this file got wrong.
// No reset: with one, the elaborator folds `a' into the output's defining
// expression and the port binding disappears from sigma, leaving nothing to
// attribute.
module leaf_nr(input clk, input [3:0] a, output logic o);
    always_ff @(posedge clk) o <= |a;
endmodule

module leaf2(input clk, input rst, input [1:0] a, output logic o);
    always_ff @(posedge clk) o <= rst ? 1'b0 : |a;
endmodule

module reason_unit(input clk, input rst,
                   input [3:0] wide, input [3:0] other, input idx_sel,
                   output logic out_whole, output logic out_agg,
                   output logic out_const, output logic out_dyn,
                   output logic out_staged);

    // ---- the control: an ordinary whole binding, which must NOT be refused
    // and must NOT acquire any reason code -------------------------------
    leaf u_whole(.clk(clk), .rst(rst), .a(wide), .o(out_whole));

    // expected: CERTIFIED, no codes
    p_whole: assert property (@(posedge clk) disable iff (rst) wide != 4'hF);

    // ---- MULTI-SIGNAL-AGGREGATE masked by COMPUTED-COMB ----------------
    //
    // The port tiles bits from two different signals. That fails the slice
    // side-condition (the binding is not a view of ONE signal) and it also
    // fails the binding classification (the expression is not a symbol or a
    // clean slice of one).
    //
    // expected all_reason_codes: {MULTI-SIGNAL-AGGREGATE, COMPUTED-COMB}
    // expected primary:          MULTI-SIGNAL-AGGREGATE   (rank 6 beats 8)
    //
    // If the primary comes back COMPUTED-COMB, the fallback has been let
    // back inside a stage and is masking again.
    leaf u_agg(.clk(clk), .rst(rst), .a({wide[3:2], other[1:0]}),
               .o(out_agg));

    p_aggregate: assert property (@(posedge clk) disable iff (rst)
        wide[1:0] != 2'b11);

    // ---- CONSTANT: a code that cannot fire, and why that is a finding ---
    //
    // The port is tied to a literal. Spec v3 lists CONSTANT among the reason
    // codes, and the frozen corpus has 836 such bindings -- but no
    // OBSERVATION can ever fail because of one. A reason code answers "why
    // did this signal not carry", and a constant binding mentions no parent
    // signal at all, so no observation can key to it. The tie-off is a fact
    // about the BINDING census, not about any property.
    //
    // expected: `does not reach this instance', no codes -- which is the
    // truth: the property has nothing to say about u_const.
    //
    // Same shape of finding as the RVV audit's register-legality cell: the
    // honest answer is "there cannot be a constraint here", not a forced
    // firing path. Reported to the spec author rather than worked around.
    leaf u_const(.clk(clk), .rst(rst), .a(4'b0101), .o(out_const));

    // ---- READ-OUTSIDE-SLICE --------------------------------------------
    //
    // The port carries bits [1:0] of `wide' exactly -- cleanly, no padding,
    // no second signal. The property reads [3:2], which the port does not
    // have. The binding is entirely legal; it is THIS property that reads out
    // of range, and a property over [1:0] would carry across the same edge.
    //
    // expected primary: WIDTH-TYPE/read-outside
    //   (pending adjudication of the closed-set extension, 讨论.md 2026-08-01)
    //
    // The port must be exactly two bits wide: binding a four-bit port as
    // {2'b00, wide[1:0]} pads with a constant, which is the AGGREGATE
    // refusal, and the run would never be recorded in the first place.
    leaf2 u_slice(.clk(clk), .rst(rst), .a(wide[1:0]), .o(out_dyn));

    p_outside: assert property (@(posedge clk) disable iff (rst)
        wide[3:2] != 2'b11);

    // ---- NO-SAME-CYCLE-WITNESS, upgraded to REGISTERED ------------------
    //
    // The observation reaches this child, but a clock edge later: the port is
    // bound to a register whose input the property names. Reporting it as
    // "does not reach this instance" is what the drift experiment's 25 lost
    // landings did, and that is worse than saying nothing -- it denies a real
    // intent in writing.
    //
    // The failure is not "a register was seen". A port bound to a register's
    // OUTPUT would be a perfectly good same-cycle landing; what cannot be
    // done is to treat its INPUT as a same-cycle rename.
    //
    // expected primary: NO-SAME-CYCLE-WITNESS, with a delayed-path witness
    // naming `staged' and the hop count. The witness must NOT say the two
    // correspond a cycle later: a mux, stall, flush or reset between the
    // stages breaks that, and nothing has looked for one.
    // A child with no reset, so the port binding survives into sigma as a
    // binding. With a reset the elaborator folds the input into the output's
    // defining expression and there is no port binding left to attribute --
    // which is a true observation about `leaf', and the reason this case
    // needs its own child rather than reusing one.
    logic [3:0] staged;
    always_ff @(posedge clk) staged <= wide;
    leaf_nr u_staged(.clk(clk), .a(staged), .o(out_staged));

    // No `disable iff (rst)': this child has no reset port, so the abort
    // condition would itself fail to carry and the observation under test
    // would be masked by a DISABLE-IFF-INCOMPATIBLE on `rst'. Two premises
    // failing at once is the thing this corpus exists to keep honest, but
    // here it would hide the case rather than exercise it.
    p_staged: assert property (@(posedge clk) wide != 4'hE);

endmodule
