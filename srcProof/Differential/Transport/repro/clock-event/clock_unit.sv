// Bug (product text): every printed property is clocked `@(posedge <first
// input of the child whose name starts with clk>)' (ModuleSpec.cpp:1590-1592,
// 1969), whatever clocking event the boundary property was written with. Here
// `@(posedge ca)' (ca drives clk_a), `@(negedge ca)' and `@(posedge d[0])' all
// print as `@(posedge clk_b)'. Invisible to EBMC and to SBY with multiclock off
// (both ignore which clock a flop uses); wrong under real clock semantics.
// Shape: dual-clock write/read domains of a CDC FIFO.
module kid(input clk_b, input clk_a, input [3:0] d, output reg [3:0] qa, output reg [3:0] qb);
  always_ff @(posedge clk_a) qa <= d;
  always_ff @(posedge clk_b) qb <= d;
endmodule
module clock_unit(input cb, input ca, input [3:0] d, output [3:0] qa, output [3:0] qb);
  kid u_dut(.clk_b(cb), .clk_a(ca), .d(d), .qa(qa), .qb(qb));
  t_a: assert property (@(posedge ca) ##1 qa == $past(d));
  t_n: assert property (@(negedge ca) ##1 qa == $past(qa));
  t_g: assert property (@(posedge d[0]) ##1 qa == $past(qa));
endmodule
