// T-transaction transaction legality -- shape copied from fetch_is_read.
// What the fetch channel issues must be a read: the opcode field equals
// Get. Prior art: TileLink (the design's own TileLink_Lib); AMBA.
module tx_port(input clk, input [2:0] opcode, output logic active);
    always_ff @(posedge clk) active <= (opcode == 3'd4);
endmodule
module class_transaction(input clk, input valid, input [7:0] a_bits,
                         output logic active);
    // The top three bits of the transaction head are the opcode field --
    // a slice binding, the typical shape of this kind
    tx_port u_port(.clk(clk), .opcode(a_bits[7:5]), .active(active));
    // expected: u_port blocked -- a_bits[7:5] goes in as a slice and the
    // property reads exactly those bits, but valid does not reach the
    // submodule. Transaction-legality properties are always "valid
    // implies the field is legal", and valid usually stays with the
    // issuer, so this is the kind's typical transport shape, not a
    // coincidence of this corpus.
    p_tx: assert property (@(posedge clk)
        valid |-> a_bits[7:5] == 3'd4);
endmodule
