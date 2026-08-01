// X/Z-sensitive comparisons, which must be REFUSED rather than converted.
//
// This file is the odd one in the corpus: every property in it is expected
// NOT to become a monitor. `a === b' and `a == b' lower to the same
// expression, so a monitor built from the first checks the second, and the
// author who wrote `===' was distinguishing X from 0 and 1. Converting it
// silently is unsound in the quietest possible way -- nothing fails, the
// answer is just about a different property.
//
// The two-valued forms are here as the control. If a change ever makes
// `a == b' refuse as well, the guard has become a blanket ban and the corpus
// says so immediately.
module xz_sensitive(input clk, input [3:0] a, input [3:0] b);

    // Must refuse: four-valued comparisons.
    xz_case_eq:       assert property (@(posedge clk) a === b);
    xz_case_neq:      assert property (@(posedge clk) a !== b);
    xz_wildcard_eq:   assert property (@(posedge clk) a ==? 4'b0001);
    xz_wildcard_neq:  assert property (@(posedge clk) a !=? 4'b0001);

    // Must convert: the ordinary two-valued forms.
    ok_eq:            assert property (@(posedge clk) a == b);
    ok_neq:           assert property (@(posedge clk) a != b);
    ok_lt:            assert property (@(posedge clk) a < b);

endmodule
