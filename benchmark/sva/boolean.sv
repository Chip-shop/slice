// Plain boolean properties: the floor of the fragment. If any of these fail
// to convert, nothing else will.
module boolean(input clk, input rst_n, input logic a, b, c, d,
               input logic [3:0] v);
  b_plain:      assert property (@(posedge clk) a);
  b_negation:   assert property (@(posedge clk) not a);
  b_and:        assert property (@(posedge clk) a && b);
  b_or:         assert property (@(posedge clk) a || b);
  b_vector:     assert property (@(posedge clk) v != 4'd0);
  b_always:     assert property (@(posedge clk) always a);
  b_disable:    assert property (@(posedge clk) disable iff (!rst_n) a);
  b_prop_and:   assert property (@(posedge clk) a and b);
  b_prop_or:    assert property (@(posedge clk) a or b);
endmodule
