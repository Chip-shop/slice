// A design with a genuine clock-domain crossing, and single-clock controls.
//
// Built BEFORE any cross-clock detection, deliberately. A detector with no
// validated positive case is exactly as unauditable as a name heuristic --
// the ruling treats both as the same red line, and the way past it is to
// construct the evidence rather than to skip the code.
//
// So the first question this file answers is not "does our detector work". It
// is a question about the frontend that nobody here has asked: **how does
// hw-cbmc represent a second clock at all?** The word-level flow may model
// one global step with per-domain enables, it may reject multi-clock designs
// outright, or it may do something else. If it turns out the frontend refuses
// them, that is the answer -- a true "cannot occur here" beats a detector
// that cannot be validated, and it gets documented as such.
//
// Probe it with:
//
//     veval sigma benchmark/crossclock_unit.sv --top crossclock_unit \
//         --show-trans
//
// and read what `next_symbol' conjuncts exist for `slow_q' and `fast_q'.

// Produces a value in the SLOW domain.
module producer(input clk_slow, input [3:0] d, output logic [3:0] q);
    always_ff @(posedge clk_slow) q <= d;
endmodule

// Consumes it in the FAST domain. This is the crossing: `q' is written on one
// clock and read on another, with no synchroniser, which is precisely the
// situation a transport certificate must not be issued for -- the observation
// and the port do not even share a notion of "the same cycle".
module consumer(input clk_fast, input [3:0] a, output logic o);
    always_ff @(posedge clk_fast) o <= |a;
endmodule

module crossclock_unit(
    input clk_slow,
    input clk_fast,
    input [3:0] source,
    output logic crossed,
    output logic same_domain
);

    // ---- the crossing ------------------------------------------------
    logic [3:0] slow_q;
    producer u_prod(.clk_slow(clk_slow), .d(source), .q(slow_q));
    consumer u_cons(.clk_fast(clk_fast), .a(slow_q), .o(crossed));

    // A property named on the slow domain, transported towards a consumer
    // living on the fast one.
    //
    // expected: refused. The base code NO-SAME-CYCLE-WITNESS is correct on
    // its own -- there is no same-cycle bit-source, and that is the whole
    // truth available without clock reasoning. CROSS-CLOCK is an UPGRADE and
    // may only be emitted once the representation probe above shows the
    // frontend records enough to establish it.
    //
    // What must NOT happen is a certified landing: `source' and `u_cons.a'
    // are not the same value at the same instant under any reading.
    xclk_source_bounded: assert property (@(posedge clk_slow) source != 4'hF);

    // ---- the control: identical topology, one clock -------------------
    //
    // Same shape -- a register between the boundary and the child -- but both
    // sides on `clk_slow'. This is an ordinary sequential dependency, and it
    // must come back NO-SAME-CYCLE-WITNESS upgraded to REGISTERED, NOT
    // CROSS-CLOCK. Without this control the detector could report every
    // registered path as a domain crossing and look perfectly healthy.
    logic [3:0] same_q;
    producer u_prod2(.clk_slow(clk_slow), .d(source), .q(same_q));
    consumer u_cons2(.clk_fast(clk_slow), .a(same_q), .o(same_domain));

    xclk_control_bounded: assert property (@(posedge clk_slow) source != 4'hE);

endmodule
