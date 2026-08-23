// Minimal through-logic corpus. The direct decoder and consumer both expose
// identity cones so the proof obligation is easy to inspect by hand.

module symeval_decode(input logic raw, output logic decoded);
    assign decoded = raw ? 1'b1 : 1'b0;
endmodule

module symeval_consumer(input logic decoded, output logic observed);
    assign observed = decoded ? 1'b1 : 1'b0;
endmodule

module symeval_sequential(input logic clk, input logic raw,
                           output logic delayed);
    always_ff @(posedge clk) delayed <= raw;
endmodule

module symeval_cap(input logic raw, output logic decoded);
    logic padding;
    assign decoded = raw ? 1'b1 : 1'b0;
    assign padding = raw;
endmodule

module symeval_sink(input logic value, output logic observed);
    assign observed = value;
endmodule

module symeval_unit(input logic clk, input logic raw, input logic seq_raw,
                    input logic cap_raw, output logic observed,
                    output logic seq_observed, output logic cap_observed);
    logic decoded;
    logic delayed;
    logic cap_decoded;

    symeval_decode u_decode(.raw(raw), .decoded(decoded));
    symeval_consumer u_consumer(.decoded(decoded), .observed(observed));

    symeval_sequential u_sequential(
        .clk(clk), .raw(seq_raw), .delayed(delayed));
    symeval_sink u_sequential_sink(
        .value(delayed), .observed(seq_observed));

    symeval_cap u_cap(.raw(cap_raw), .decoded(cap_decoded));
    symeval_sink u_cap_sink(
        .value(cap_decoded), .observed(cap_observed));

    p_symeval: assert property (@(posedge clk) raw);
    p_sequential: assert property (@(posedge clk) seq_raw);
    p_cap: assert property (@(posedge clk) cap_raw);
endmodule
