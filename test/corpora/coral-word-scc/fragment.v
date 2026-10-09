// SHAPE PROVENANCE: frozen Coral netlist (6c35725), not invented RTL.
// Four full adder modules: benchmark/coral-npu/netlist/design.v:5832-5962.
// Carry selector functions/equations: 612400-612463; instances: 614556-614583.
// Carry binding: 614811 and 614829-614832. Text below is copied verbatim.
// Only the enclosing fragment declaration exposes the original cone inputs and
// output; declarations retain original widths. No source assumption is added.
module \adder$RvvCore.backend.u_pmtrdt.gen_pmtrdt_unit[0].u_pmtrdt_unit0.genblk1.u_rdt.gen_viota_res[0].u_adder (cin, sum, cout, a, b);
  wire [8:0] _00_;
  wire [8:0] _01_;
  wire [8:0] _02_;
  wire [8:0] _03_;
  wire [8:0] _04_;
  wire [8:0] _05_;
  wire [8:0] _06_;
  wire [8:0] _07_;
  input [31:0] a;
  wire [31:0] a;
  input [31:0] b;
  wire [31:0] b;
  input [3:0] cin;
  wire [3:0] cin;
  output [3:0] cout;
  wire [3:0] cout;
  output [31:0] sum;
  wire [31:0] sum;
  assign _00_ = { 1'h0, a[7:0] } + { 1'h0, b[7:0] };
  assign _01_ = _07_ + { 8'h00, cin[2] };
  assign _02_ = { 1'h0, a[31:24] } + { 1'h0, b[31:24] };
  assign _03_ = _02_ + { 8'h00, cin[3] };
  assign _04_ = _00_ + { 8'h00, cin[0] };
  assign _05_ = { 1'h0, a[15:8] } + { 1'h0, b[15:8] };
  assign _06_ = _05_ + { 8'h00, cin[1] };
  assign _07_ = { 1'h0, a[23:16] } + { 1'h0, b[23:16] };
  assign { cout[0], sum[7:0] } = _04_;
  assign { cout[1], sum[15:8] } = _06_;
  assign { cout[2], sum[23:16] } = _01_;
  assign { cout[3], sum[31:24] } = _03_;
endmodule

module \adder$RvvCore.backend.u_pmtrdt.gen_pmtrdt_unit[0].u_pmtrdt_unit0.genblk1.u_rdt.gen_viota_res[1].u_adder (cin, sum, cout, a, b);
  wire [8:0] _00_;
  wire [8:0] _01_;
  wire [8:0] _02_;
  wire [8:0] _03_;
  wire [8:0] _04_;
  wire [8:0] _05_;
  wire [8:0] _06_;
  wire [8:0] _07_;
  input [31:0] a;
  wire [31:0] a;
  input [31:0] b;
  wire [31:0] b;
  input [3:0] cin;
  wire [3:0] cin;
  output [3:0] cout;
  wire [3:0] cout;
  output [31:0] sum;
  wire [31:0] sum;
  assign _00_ = { 1'h0, a[7:0] } + { 1'h0, b[7:0] };
  assign _01_ = _07_ + { 8'h00, cin[2] };
  assign _02_ = { 1'h0, a[31:24] } + { 1'h0, b[31:24] };
  assign _03_ = _02_ + { 8'h00, cin[3] };
  assign _04_ = _00_ + { 8'h00, cin[0] };
  assign _05_ = { 1'h0, a[15:8] } + { 1'h0, b[15:8] };
  assign _06_ = _05_ + { 8'h00, cin[1] };
  assign _07_ = { 1'h0, a[23:16] } + { 1'h0, b[23:16] };
  assign { cout[0], sum[7:0] } = _04_;
  assign { cout[1], sum[15:8] } = _06_;
  assign { cout[2], sum[23:16] } = _01_;
  assign { cout[3], sum[31:24] } = _03_;
endmodule

module \adder$RvvCore.backend.u_pmtrdt.gen_pmtrdt_unit[0].u_pmtrdt_unit0.genblk1.u_rdt.gen_viota_res[2].u_adder (cin, sum, cout, a, b);
  wire [8:0] _00_;
  wire [8:0] _01_;
  wire [8:0] _02_;
  wire [8:0] _03_;
  wire [8:0] _04_;
  wire [8:0] _05_;
  wire [8:0] _06_;
  wire [8:0] _07_;
  input [31:0] a;
  wire [31:0] a;
  input [31:0] b;
  wire [31:0] b;
  input [3:0] cin;
  wire [3:0] cin;
  output [3:0] cout;
  wire [3:0] cout;
  output [31:0] sum;
  wire [31:0] sum;
  assign _00_ = { 1'h0, a[7:0] } + { 1'h0, b[7:0] };
  assign _01_ = _07_ + { 8'h00, cin[2] };
  assign _02_ = { 1'h0, a[31:24] } + { 1'h0, b[31:24] };
  assign _03_ = _02_ + { 8'h00, cin[3] };
  assign _04_ = _00_ + { 8'h00, cin[0] };
  assign _05_ = { 1'h0, a[15:8] } + { 1'h0, b[15:8] };
  assign _06_ = _05_ + { 8'h00, cin[1] };
  assign _07_ = { 1'h0, a[23:16] } + { 1'h0, b[23:16] };
  assign { cout[0], sum[7:0] } = _04_;
  assign { cout[1], sum[15:8] } = _06_;
  assign { cout[2], sum[23:16] } = _01_;
  assign { cout[3], sum[31:24] } = _03_;
endmodule

module \adder$RvvCore.backend.u_pmtrdt.gen_pmtrdt_unit[0].u_pmtrdt_unit0.genblk1.u_rdt.gen_viota_res[3].u_adder (cin, sum, cout, a, b);
  wire [8:0] _00_;
  wire [8:0] _01_;
  wire [8:0] _02_;
  wire [8:0] _03_;
  wire [8:0] _04_;
  wire [8:0] _05_;
  wire [8:0] _06_;
  wire [8:0] _07_;
  input [31:0] a;
  wire [31:0] a;
  input [31:0] b;
  wire [31:0] b;
  input [3:0] cin;
  wire [3:0] cin;
  output [3:0] cout;
  wire [3:0] cout;
  output [31:0] sum;
  wire [31:0] sum;
  assign _00_ = { 1'h0, a[7:0] } + { 1'h0, b[7:0] };
  assign _01_ = _07_ + { 8'h00, cin[2] };
  assign _02_ = { 1'h0, a[31:24] } + { 1'h0, b[31:24] };
  assign _03_ = _02_ + { 8'h00, cin[3] };
  assign _04_ = _00_ + { 8'h00, cin[0] };
  assign _05_ = { 1'h0, a[15:8] } + { 1'h0, b[15:8] };
  assign _06_ = _05_ + { 8'h00, cin[1] };
  assign _07_ = { 1'h0, a[23:16] } + { 1'h0, b[23:16] };
  assign { cout[0], sum[7:0] } = _04_;
  assign { cout[1], sum[15:8] } = _06_;
  assign { cout[2], sum[23:16] } = _01_;
  assign { cout[3], sum[31:24] } = _03_;
endmodule
module coral_carry_fragment(input [31:0] viota_src1,
    input [127:0] viota_src2, input [17:0] alu_ctrl,
    output [127:0] viota_dst);
  wire [15:0] viota_cin, viota_cout;
  wire [2:0] _0320_, _0321_, _0322_, _0323_;
  wire [2:0] _0385_, _0388_, _0391_, _0394_;
  wire _0386_, _0387_, _0389_, _0390_, _0392_, _0393_, _0395_, _0396_;
  function [2:0] _2119_;
    input [2:0] a;
    input [5:0] b;
    input [1:0] s;
    casez (s) // synopsys parallel_case
      2'b?1:
        _2119_ = b[2:0];
      2'b1?:
        _2119_ = b[5:3];
      default:
        _2119_ = a;
    endcase
  endfunction
  assign _0385_ = _2119_(3'h0, { viota_cout[14:12], viota_cout[14], 1'h0, viota_cout[12] }, { _0387_, _0386_ });
  assign _0386_ = alu_ctrl[7:5] == 3'h3;
  assign _0387_ = alu_ctrl[7:5] == 3'h4;
  function [2:0] _2122_;
    input [2:0] a;
    input [5:0] b;
    input [1:0] s;
    casez (s) // synopsys parallel_case
      2'b?1:
        _2122_ = b[2:0];
      2'b1?:
        _2122_ = b[5:3];
      default:
        _2122_ = a;
    endcase
  endfunction
  assign _0388_ = _2122_(3'h0, { viota_cout[10:8], viota_cout[10], 1'h0, viota_cout[8] }, { _0390_, _0389_ });
  assign _0389_ = alu_ctrl[7:5] == 3'h3;
  assign _0390_ = alu_ctrl[7:5] == 3'h4;
  function [2:0] _2125_;
    input [2:0] a;
    input [5:0] b;
    input [1:0] s;
    casez (s) // synopsys parallel_case
      2'b?1:
        _2125_ = b[2:0];
      2'b1?:
        _2125_ = b[5:3];
      default:
        _2125_ = a;
    endcase
  endfunction
  assign _0391_ = _2125_(3'h0, { viota_cout[6:4], viota_cout[6], 1'h0, viota_cout[4] }, { _0393_, _0392_ });
  assign _0392_ = alu_ctrl[7:5] == 3'h3;
  assign _0393_ = alu_ctrl[7:5] == 3'h4;
  function [2:0] _2128_;
    input [2:0] a;
    input [5:0] b;
    input [1:0] s;
    casez (s) // synopsys parallel_case
      2'b?1:
        _2128_ = b[2:0];
      2'b1?:
        _2128_ = b[5:3];
      default:
        _2128_ = a;
    endcase
  endfunction
  assign _0394_ = _2128_(3'h0, { viota_cout[2:0], viota_cout[2], 1'h0, viota_cout[0] }, { _0396_, _0395_ });
  assign _0395_ = alu_ctrl[7:5] == 3'h3;
  assign _0396_ = alu_ctrl[7:5] == 3'h4;
  \adder$RvvCore.backend.u_pmtrdt.gen_pmtrdt_unit[0].u_pmtrdt_unit0.genblk1.u_rdt.gen_viota_res[0].u_adder  \gen_viota_res[0].u_adder  (
    .a(viota_src1),
    .b(viota_src2[31:0]),
    .cin(viota_cin[3:0]),
    .cout(viota_cout[3:0]),
    .sum(viota_dst[31:0])
  );
  \adder$RvvCore.backend.u_pmtrdt.gen_pmtrdt_unit[0].u_pmtrdt_unit0.genblk1.u_rdt.gen_viota_res[1].u_adder  \gen_viota_res[1].u_adder  (
    .a(viota_src1),
    .b(viota_src2[63:32]),
    .cin(viota_cin[7:4]),
    .cout(viota_cout[7:4]),
    .sum(viota_dst[63:32])
  );
  \adder$RvvCore.backend.u_pmtrdt.gen_pmtrdt_unit[0].u_pmtrdt_unit0.genblk1.u_rdt.gen_viota_res[2].u_adder  \gen_viota_res[2].u_adder  (
    .a(viota_src1),
    .b(viota_src2[95:64]),
    .cin(viota_cin[11:8]),
    .cout(viota_cout[11:8]),
    .sum(viota_dst[95:64])
  );
  \adder$RvvCore.backend.u_pmtrdt.gen_pmtrdt_unit[0].u_pmtrdt_unit0.genblk1.u_rdt.gen_viota_res[3].u_adder  \gen_viota_res[3].u_adder  (
    .a(viota_src1),
    .b(viota_src2[127:96]),
    .cin(viota_cin[15:12]),
    .cout(viota_cout[15:12]),
    .sum(viota_dst[127:96])
  );
  assign viota_cin = { _0321_, 1'h0, _0320_, 1'h0, _0323_, 1'h0, _0322_, 1'h0 };
  assign _0321_ = _0385_;
  assign _0320_ = _0388_;
  assign _0323_ = _0391_;
  assign _0322_ = _0394_;
endmodule
