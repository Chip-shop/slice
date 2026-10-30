// Wrapper for the free-x model: with y[3:0] a synthesis don't-care when s == 3,
// y[0] == 0 must NOT be provable on the freex output.
// Wrapper: does the freed netlist allow y[0]==1 when s==3? (It should: y[3:0] is a don't-care.)
module chk(input [1:0] s, input [7:0] a, b);
  wire [7:0] y;
  mixed dut(.s(s), .a(a), .b(b), .y(y));
  p_lowbit_zero: assert property (s == 2'd3 |-> y[0] == 1'b0);
endmodule
