// `x dist {...}' in an assume property constrains x like `x inside {...}'
// (1800-2017 16.14.2: for formal tools a dist in an assumption is read as
// the corresponding inside). Here x may be 0 or 1 and nothing else.
module top(input clk, input [2:0] x);
  env: assume property (@(posedge clk) x dist {0 := 1, 1 := 2});
  // Must HOLD under env: every allowed value is 0 or 1.
  in_set: assert property (@(posedge clk) x == 3'd0 || x == 3'd1);
  // Must FAIL under env: x = 0 is allowed.
  never_zero: assert property (@(posedge clk) x != 3'd0);
endmodule
