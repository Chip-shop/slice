// Invented minimal reproducer (no real-RTL source): a width-preserving
// composition of a narrowing and a widening cast. The output's upper nibble
// is always zero, so y == x is FALSE.
module nested_cast(input logic [7:0] x, output logic [7:0] y);
  assign y = 8'(4'(x));
endmodule
// Same defect through a signing cast: y = zero-extended x[3:0].
module unsigned_of_signed(input logic signed [7:0] x, output logic [7:0] y);
  assign y = unsigned'(4'(x));
endmodule
