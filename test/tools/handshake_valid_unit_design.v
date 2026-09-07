// EXTRACTED, NOT AUTHORED: the design modules of
// test/tools/handshake_valid_unit.sv, which carries their SHAPE
// PROVENANCE. sby reads design files with `read_verilog -sv' and no
// `-formal', so the SVA and the RTL have to arrive separately
// (REPORT-lift 0.9).
// cdffr, lines 38-46
module cdffr(input logic clk, input logic rst_n,
             input logic c, input logic e, input logic d,
             output logic q);
    always_ff @(posedge clk) begin
        if (!rst_n)   q <= 1'b0;
        else if (c)   q <= 1'b0;
        else if (e)   q <= d;
    end
endmodule

// handshake_ff, lines 48-58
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

