// T-handshake handshake protocol -- shape copied from hs_instr_a (the
// TileLink A channel). VALID, once raised, must not be withdrawn before
// READY arrives. Prior art: AMBA AXI-Stream.
module hs_sink(input clk, input v, output logic r);
    always_ff @(posedge clk) r <= v;
endmodule
module hs_stage(input clk, input v_in, output logic v_out);
    always_ff @(posedge clk) v_out <= v_in;
endmodule
module class_handshake(input clk, input a_valid, output logic a_ready,
                       output logic staged_valid);
    hs_sink  u_sink(.clk(clk), .v(a_valid), .r(a_ready));
    // Registered once before reaching downstream: the most common
    // transport obstacle for the handshake kind
    hs_stage u_stage(.clk(clk), .v_in(a_valid), .v_out(staged_valid));
    // expected: u_sink   carried (a_valid and a_ready are both its ports)
    //           u_stage  blocked -- the initial expectation was carried,
    //           the measurement says refused, because the property names
    //           a_ready and a_ready only goes to u_sink. The comment was
    //           corrected to the measurement, never the other way round.
    //           A handshake property naturally spans requester and
    //           receiver, so a single module cannot hold the whole pair
    //           -- that is this kind's transport signature, not this
    //           corpus's accident.
    p_hs: assert property (@(posedge clk)
        a_valid && !a_ready |=> a_valid);
endmodule
