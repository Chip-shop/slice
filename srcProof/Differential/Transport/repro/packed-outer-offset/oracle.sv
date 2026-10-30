// Whole-design oracle, read by yosys-slang (independent of hw-cbmc): the
// properties of outer_unit.sv as immediate assertions.
// Bug (vendored hw-cbmc front end): an index into a packed array whose OUTER
// dimension has a non-zero offset ([2:1]) ignores the offset: `pko[1]' is
// read as the element at zero-based 1 (declared 2). EBMC and `veval
// evaluate' prove n_lo and refute t_lo/t_hi. Same family as
// packed-range-select. Shape: packed lanes of MultiFifo.sv with a 1-based
// lane numbering.
module outer_unit(input clk, input [7:0] a, output [7:0] y);
  logic [2:1][3:0] pko;
  assign pko = a;
  assign y = pko;
  always @* t_lo: assert(pko[1] == a[3:0]);
  always @* t_hi: assert(pko[2] == a[7:4]);
  // FALSE: pko[1] is a[3:0].
  always @* n_lo: assert(pko[1] == a[7:4]);
endmodule
