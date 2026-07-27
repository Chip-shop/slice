// Repetition. The goto and non-consecutive forms are the ones most likely to
// fall outside the fragment.
module repetition(input clk, input rst_n, input logic a, b, c, d,
                  input logic [3:0] v);
  r_consec:     assert property (@(posedge clk) a[*3]);
  r_range:      assert property (@(posedge clk) a[*1:3]);
  r_unbounded:  assert property (@(posedge clk) a[*1:$]);
  r_zero:       assert property (@(posedge clk) a[*0:2] ##1 b);
  r_goto:       assert property (@(posedge clk) a[->2]);
  r_nonconsec:  assert property (@(posedge clk) a[=2]);
  r_impl:       assert property (@(posedge clk) a |-> b[*2]);
  r_seq:        assert property (@(posedge clk) (a ##1 b)[*2]);
endmodule
