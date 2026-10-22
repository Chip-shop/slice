// The round-trip gate at the proof entries. Wiring only: `tx_port' is copied
// from test/tools/class_transaction.sv (the fetch_is_read shape), `p_observed'
// from test/tools/fixed_layout_probes.sv. The top connects the nine-bit `inst'
// bus to the three-bit `opcode' port, the implicit narrowing shape of
// testRoundTripComposesToTheTop: transport lands the property whole on
// `u_port' and its round trip fails. Composition first used by the 2026-10-22
// repository review (experiment/repository-review-20261022/
// roundtrip-gate-vector.sv), where `prove' and `evaluate' still reported the
// narrowed, vacuous sentence proved while the original is refuted.
module tx_port(input clk, input [2:0] opcode, output logic active);
    always_ff @(posedge clk) active <= (opcode == 3'd4);
endmodule

module top(input clk, input [8:0] inst, output o);
    tx_port u_port(.clk(clk), .opcode(inst), .active(o));
    p_observed: assert property (@(posedge clk) inst[6:3] != 4'h0 |=> o);
endmodule
