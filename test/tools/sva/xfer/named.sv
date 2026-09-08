// TEST DATA -- GENERATED, do not edit. The propagation test version
// of test/tools/sva/named.sv.
//
// The same properties, written one level up, so that stage 3 of the
// support table has a real cross-level landing to measure: source
// entry `top.<label>', source instance `top', target instance
// `top.u_named', one binding hop between them. A property written in
// the module it is about lands on itself, and a self-landing is not
// propagation.
//
// command: python3 scripts/sva_xfer.py --family test/tools/sva/named.sv --out test/tools/sva/xfer
// source:  test/tools/sva/named.sv
// sha256:  e99550b553f3929707be5049399871bbd1f42f5111580218608ad2ec53bbbbe3
// carried: handshake, delayed, guarded, responds

// Everything the source file declared above the module -- a
// package, a typedef, an import -- travels with it: the asserts
// name it, and a file that dropped it would not elaborate.
// Named sequences and properties, with arguments and local variables. A
// generated obligation is more readable when it can be factored this way, so
// it matters whether the fragment survives the indirection.

// The family module, with its assertions removed and nothing else
// changed. It is what `top' instantiates.
module named(input clk, input rst_n, input logic a, b, c, d,
             input logic [3:0] v);
  sequence handshake;
    a ##1 b;
  endsequence

  sequence delayed(x, y, n);
    x ##n y;
  endsequence

  property guarded(p);
    disable iff (!rst_n) p;
  endproperty

  property responds;
    @(posedge clk) a |=> b;
  endproperty

endmodule

module top(input clk, input rst_n, input logic a, b, c, d,
             input logic [3:0] v);
  sequence handshake;
    a ##1 b;
  endsequence

  sequence delayed(x, y, n);
    x ##n y;
  endsequence

  property guarded(p);
    disable iff (!rst_n) p;
  endproperty

  property responds;
    @(posedge clk) a |=> b;
  endproperty

  n_sequence:   assert property (@(posedge clk) handshake);
  n_argument:   assert property (@(posedge clk) delayed(a, b, 2));
  n_property:   assert property (responds);
  n_guarded:    assert property (@(posedge clk) guarded(a |=> b));
  n_in_impl:    assert property (@(posedge clk) c |-> handshake);

  named u_named(.clk(clk), .rst_n(rst_n), .a(a), .b(b), .c(c), .d(d), .v(v));
endmodule
