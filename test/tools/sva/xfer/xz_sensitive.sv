// TEST DATA -- GENERATED, do not edit. The propagation test version
// of test/tools/sva/xz_sensitive.sv.
//
// The same properties, written one level up, so that stage 3 of the
// support table has a real cross-level landing to measure: source
// entry `top.<label>', source instance `top', target instance
// `top.u_xz_sensitive', one binding hop between them. A property written in
// the module it is about lands on itself, and a self-landing is not
// propagation.
//
// command: python3 scripts/sva_xfer.py --family test/tools/sva/xz_sensitive.sv --out test/tools/sva/xfer
// source:  test/tools/sva/xz_sensitive.sv
// sha256:  0b24a5a90c354576b461d811d9b8bb4ae768e215d6ce645ec2c30fffa5314785
// carried: no declarations to carry

// Everything the source file declared above the module -- a
// package, a typedef, an import -- travels with it: the asserts
// name it, and a file that dropped it would not elaborate.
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

// The family module, with its assertions removed and nothing else
// changed. It is what `top' instantiates.
module xz_sensitive(input clk, input [3:0] a, input [3:0] b);

    // Must refuse: four-valued comparisons.

    // Must convert: the ordinary two-valued forms.

endmodule

module top(input clk, input [3:0] a, input [3:0] b);
    xz_case_eq:       assert property (@(posedge clk) a === b);
    xz_case_neq:      assert property (@(posedge clk) a !== b);
    xz_wildcard_eq:   assert property (@(posedge clk) a ==? 4'b0001);
    xz_wildcard_neq:  assert property (@(posedge clk) a !=? 4'b0001);
    ok_eq:            assert property (@(posedge clk) a == b);
    ok_neq:           assert property (@(posedge clk) a != b);
    ok_lt:            assert property (@(posedge clk) a < b);

  xz_sensitive u_xz_sensitive(.clk(clk), .a(a), .b(b));
endmodule
