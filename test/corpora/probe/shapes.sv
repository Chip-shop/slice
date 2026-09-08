// TEST DATA -- probe corpus for the `smt2_convt' reuse investigation
// (SPEC-generation-baseline D1). Not a hardware case and not a benchmark:
// every module is one shape, so the probe can take the `assign' right-hand
// side straight out of the elaborated transition system and hand its
// `exprt' to the converter with the type the frontend gave it.
//
// The shapes are the ones D1 names, in its order.

module s_symbol(input logic x, output logic y);
    assign y = x;
endmodule

module s_const0(output logic y);
    assign y = 1'b0;
endmodule

module s_const1(output logic y);
    assign y = 1'b1;
endmodule

module s_const_wide(output logic [7:0] y);
    assign y = 8'hA5;
endmodule

module s_extract(input logic [7:0] x, output logic [3:0] y);
    assign y = x[7:4];
endmodule

module s_concat(input logic [3:0] x, output logic [7:0] y);
    assign y = {4'b0, x};
endmodule

module s_zext(input logic [3:0] x, output logic [7:0] y);
    assign y = 8'(x);
endmodule

module s_sext(input logic signed [3:0] x, output logic signed [7:0] y);
    assign y = 8'(x);
endmodule

module s_trunc(input logic [7:0] x, output logic [3:0] y);
    assign y = 4'(x);
endmodule

module s_ite1(input logic s, input logic a, input logic b, output logic y);
    assign y = s ? a : b;
endmodule

module s_ite_wide(input logic s, input logic [7:0] a, input logic [7:0] b,
                  output logic [7:0] y);
    assign y = s ? a : b;
endmodule

module s_not(input logic x, output logic y);
    assign y = ~x;
endmodule

module s_eq(input logic [7:0] a, input logic [7:0] b, output logic y);
    assign y = (a == b);
endmodule

module s_neq(input logic [7:0] a, input logic [7:0] b, output logic y);
    assign y = (a != b);
endmodule

module s_and(input logic [7:0] a, input logic [7:0] b, output logic [7:0] y);
    assign y = a & b;
endmodule

module s_or(input logic [7:0] a, input logic [7:0] b, output logic [7:0] y);
    assign y = a | b;
endmodule

// SHAPE PROVENANCE -- the inverted reset connection of
// benchmark/PLENA_systolic/.../scalar_sram.sv:42, `.rst_ni(!rst)', as a
// relation between two signals.
module s_rst_inv(input logic rst, output logic rst_ni);
    assign rst_ni = ~rst;
endmodule

// ---------------------------------------------------------------------------
// THE WRONG VARIANTS. One per shape, same ports, a right-hand side that does
// NOT follow: the wrong offset, the wrong signedness, a missing negation.
// Asserting the shape's relation and the negation of the wrong one has to be
// SATISFIABLE, and the witness is the input that tells them apart. A probe
// where both directions came back the same way would be measuring nothing.
// ---------------------------------------------------------------------------

module w_symbol(input logic x, output logic y);
    assign y = ~x;                      // negated
endmodule

module w_const0(output logic y);
    assign y = 1'b1;                    // the other constant
endmodule

module w_const1(output logic y);
    assign y = 1'b0;
endmodule

module w_const_wide(output logic [7:0] y);
    assign y = 8'h5A;                   // the nibbles swapped
endmodule

module w_extract(input logic [7:0] x, output logic [3:0] y);
    assign y = x[3:0];                  // the wrong offset
endmodule

module w_concat(input logic [3:0] x, output logic [7:0] y);
    assign y = {x, 4'b0};               // the segments swapped
endmodule

module w_zext(input logic [3:0] x, output logic [7:0] y);
    assign y = {{4{x[3]}}, x};          // sign extension where zero was meant
endmodule

module w_sext(input logic signed [3:0] x, output logic signed [7:0] y);
    assign y = signed'({4'b0, x});      // zero extension where sign was meant
endmodule

module w_trunc(input logic [7:0] x, output logic [3:0] y);
    assign y = x[7:4];                  // the wrong end
endmodule

module w_ite1(input logic s, input logic a, input logic b, output logic y);
    assign y = s ? b : a;               // the arms swapped
endmodule

module w_ite_wide(input logic s, input logic [7:0] a, input logic [7:0] b,
                  output logic [7:0] y);
    assign y = s ? b : a;
endmodule

module w_not(input logic x, output logic y);
    assign y = x;                       // the negation dropped
endmodule

module w_eq(input logic [7:0] a, input logic [7:0] b, output logic y);
    assign y = (a != b);
endmodule

module w_neq(input logic [7:0] a, input logic [7:0] b, output logic y);
    assign y = (a == b);
endmodule

module w_and(input logic [7:0] a, input logic [7:0] b, output logic [7:0] y);
    assign y = a | b;
endmodule

module w_or(input logic [7:0] a, input logic [7:0] b, output logic [7:0] y);
    assign y = a & b;
endmodule

module w_rst_inv(input logic rst, output logic rst_ni);
    assign rst_ni = rst;                // the inversion dropped
endmodule
