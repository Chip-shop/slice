// Premise-tier corpus for checked symbolic-evaluation routes. Each wrapper
// places a source predicate on a decoder input and gives the decoder output
// to a consumer, so the ordinary route is blocked and the symeval route is
// the only way to reach the consumer output.

module symeval_tier_decode(input logic source, output logic translated);
    assign translated = source ? 1'b1 : 1'b0;
endmodule

module symeval_tier_consumer(input logic translated, output logic observed);
    assign observed = translated ? 1'b1 : 1'b0;
endmodule

module symeval_tier_owner_good(output logic mid);
    assign mid = 1'b1;
endmodule

module symeval_tier_owner_bad(output logic mid);
    assign mid = 1'b0;
endmodule

// The owner is true by induction, but its wide, coupled state takes longer
// than the tiny test budget while the decoder theorem stays a one-bit proof
// under the source premise.
module symeval_tier_owner_slow(input logic clk, output logic mid);
    logic [2047:0] state;
    always_ff @(posedge clk)
        state <= {state[2046:0], ^state[2047:1024]};
    initial state = '0;
    assign mid = ~(|state);
endmodule

module symeval_tier_host(input logic clk, input logic raw, output logic observed);
    logic decoded;
    symeval_tier_decode u_decode(.source(raw), .translated(decoded));
    symeval_tier_consumer u_consumer(.translated(decoded), .observed(observed));

    p_host: assume property (@(posedge clk) raw);
endmodule

module symeval_tier_proved(input logic clk, output logic observed);
    logic mid;
    logic decoded;
    symeval_tier_owner_good u_owner(.mid(mid));
    symeval_tier_decode u_decode(.source(mid), .translated(decoded));
    symeval_tier_consumer u_consumer(.translated(decoded), .observed(observed));

    p_proved: assert property (@(posedge clk) mid);
endmodule

module symeval_tier_refuted(input logic clk, output logic observed);
    logic mid;
    logic decoded;
    symeval_tier_owner_bad u_owner(.mid(mid));
    symeval_tier_decode u_decode(.source(mid), .translated(decoded));
    symeval_tier_consumer u_consumer(.translated(decoded), .observed(observed));

    p_refuted: assert property (@(posedge clk) mid);
endmodule

module symeval_tier_unknown(input logic clk, output logic observed);
    logic mid;
    logic decoded;
    symeval_tier_owner_slow u_owner(.clk(clk), .mid(mid));
    symeval_tier_decode u_decode(.source(mid), .translated(decoded));
    symeval_tier_consumer u_consumer(.translated(decoded), .observed(observed));

    p_unknown: assert property (@(posedge clk) mid);
endmodule
