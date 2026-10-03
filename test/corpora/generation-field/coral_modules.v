// EXTRACTED MODULE BYTES, apart from this comment and separators.
module \arb_round_robin$RvvCore.backend.u_arb.arb_alu (clk, rst_n, req, grant);
  wire [3:0] _0_;
  wire [3:0] _1_;
  wire [3:0] _2_;
  wire [1:0] _3_;
  wire _4_;
  input clk;
  wire clk;
  output [1:0] grant;
  wire [1:0] grant;
  wire [3:0] grant_tmp;
  wire [1:0] prio;
  wire prio_en;
  wire [1:0] prio_new;
  input [1:0] req;
  wire [1:0] req;
  input rst_n;
  wire rst_n;
  assign _0_ = { req, req } - { 2'h0, prio };
  assign _1_ = ~ _0_;
  assign _2_ = { req, req } & _1_;
  assign _3_ = grant_tmp[3:2] | grant_tmp[1:0];
  assign _4_ = | req;
  \edff$RvvCore.backend.u_arb.arb_alu.priority_reg  priority_reg (
    .clk(clk),
    .d(prio_new),
    .e(prio_en),
    .q(prio),
    .rst_n(rst_n)
  );
  assign grant_tmp = _2_;
  assign grant = _3_;
  assign prio_en = _4_;
  assign prio_new = { grant[0], grant[1] };
endmodule

module \edff$RvvCore.backend.u_arb.arb_alu.priority_reg (clk, rst_n, d, q, e);
  wire _0_;
  wire _1_;
  wire [1:0] _2_;
  wire _3_;
  wire [1:0] _4_;
  input clk;
  wire clk;
  input [1:0] d;
  wire [1:0] d;
  input e;
  wire e;
  output [1:0] q;
  reg [1:0] q;
  input rst_n;
  wire rst_n;
  assign _0_ = ! rst_n;
  always @(posedge clk, negedge rst_n)
    if (!rst_n) q <= 2'h1;
    else q <= _4_;
  assign _2_ = _3_ ? d : q;
  assign _3_ = e;
  assign _4_ = _2_;
  assign _1_ = rst_n;
endmodule
