// Named sequences and properties, with arguments and local variables. A
// generated obligation is more readable when it can be factored this way, so
// it matters whether the fragment survives the indirection.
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

  n_sequence:   assert property (@(posedge clk) handshake);
  n_argument:   assert property (@(posedge clk) delayed(a, b, 2));
  n_property:   assert property (responds);
  n_guarded:    assert property (@(posedge clk) guarded(a |=> b));
  n_in_impl:    assert property (@(posedge clk) c |-> handshake);
endmodule
