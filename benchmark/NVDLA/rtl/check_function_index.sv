// SHAPE PROVENANCE: NVIDIA nvdla/hw nvdlav1 commit
// 8e06b1b9d85aab65b40d43d08eec5ea4681ff715, nv_full, Yosys output
// for the RAM wrapper's muxed_Data_r0 and muxed_re_r0 assignments.
// The generated _56_ and _58_ function bodies below are unchanged.
// The harness makes two instances and repeats calls with distinct arguments.
// Known answer: complementary selector bits choose precisely one input;
// changing the indexed locality lookup must preserve every connection and
// transported expression, including function variables in both instances.
module nvdla_function_cell(
  input [255:0] a, b, input s,
  output [255:0] y, z, output valid);
  function [255:0] _56_;
    input [255:0] a;
    input [511:0] b;
    input [1:0] s;
    casez (s) // synopsys parallel_case
      2'b?1: _56_ = b[255:0];
      2'b1?: _56_ = b[511:256];
      default: _56_ = a;
    endcase
  endfunction
  function [0:0] _58_;
    input [0:0] a;
    input [1:0] b;
    input [1:0] s;
    casez (s) // synopsys parallel_case
      2'b?1: _58_ = b[0:0];
      2'b1?: _58_ = b[1:1];
      default: _58_ = a;
    endcase
  endfunction
  assign y = _56_(256'bx, {b,a}, {s, !s});
  assign z = _56_(256'bx, {a,b}, {s, !s});
  assign valid = _58_(1'bx, {s,!s}, {s, !s});
endmodule

module nvdla_function_index(input clk, input [255:0] a,b, input s);
  wire [255:0] y0,z0,y1,z1;
  wire v0,v1;
  nvdla_function_cell u_a(a,b,s,y0,z0,v0);
  nvdla_function_cell u_b(b,a,!s,y1,z1,v1);
  p_a: assert property (@(posedge clk) y0 == (s ? b : a));
  p_b: assert property (@(posedge clk) y1 == (s ? b : a));
  p_v: assert property (@(posedge clk) v0 && v1);
endmodule
