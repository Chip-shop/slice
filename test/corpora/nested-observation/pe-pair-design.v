// Verbatim specialized closure from benchmark/tiny-tpu/netlist/design.v; no standalone/default resynthesis.
module \fxp_add$tpu.systolic_inst.pe11.adder (ina, inb, out, overflow);
  wire [16:0] _0_;
  input [15:0] ina;
  wire [15:0] ina;
  wire [15:0] inaz;
  input [15:0] inb;
  wire [15:0] inb;
  wire [15:0] inbz;
  output [15:0] out;
  wire [15:0] out;
  output overflow;
  wire overflow;
  wire [16:0] res;
  assign _0_ = $signed({ inaz[15], inaz }) + $signed({ inbz[15], inbz });
  \fxp_zoom$tpu.systolic_inst.pe11.adder.ina_zoom  ina_zoom (
    .in(ina),
    .out(inaz)
  );
  \fxp_zoom$tpu.systolic_inst.pe11.adder.inb_zoom  inb_zoom (
    .in(inb),
    .out(inbz)
  );
  \fxp_zoom$tpu.systolic_inst.pe11.adder.res_zoom  res_zoom (
    .in(res),
    .out(out),
    .overflow(overflow)
  );
  assign res = _0_;
endmodule

module \fxp_add$tpu.systolic_inst.pe12.adder (ina, inb, out, overflow);
  wire [16:0] _0_;
  input [15:0] ina;
  wire [15:0] ina;
  wire [15:0] inaz;
  input [15:0] inb;
  wire [15:0] inb;
  wire [15:0] inbz;
  output [15:0] out;
  wire [15:0] out;
  output overflow;
  wire overflow;
  wire [16:0] res;
  assign _0_ = $signed({ inaz[15], inaz }) + $signed({ inbz[15], inbz });
  \fxp_zoom$tpu.systolic_inst.pe12.adder.ina_zoom  ina_zoom (
    .in(ina),
    .out(inaz)
  );
  \fxp_zoom$tpu.systolic_inst.pe12.adder.inb_zoom  inb_zoom (
    .in(inb),
    .out(inbz)
  );
  \fxp_zoom$tpu.systolic_inst.pe12.adder.res_zoom  res_zoom (
    .in(res),
    .out(out),
    .overflow(overflow)
  );
  assign res = _0_;
endmodule

module \fxp_mul$tpu.systolic_inst.pe11.mult (ina, inb, out, overflow);
  wire [31:0] _0_;
  input [15:0] ina;
  wire [15:0] ina;
  input [15:0] inb;
  wire [15:0] inb;
  output [15:0] out;
  wire [15:0] out;
  output overflow;
  wire overflow;
  wire [31:0] res;
  assign _0_ = $signed({ ina[15], ina[15], ina[15], ina[15], ina[15], ina[15], ina[15], ina[15], ina[15], ina[15], ina[15], ina[15], ina[15], ina[15], ina[15], ina[15], ina }) * $signed({ inb[15], inb[15], inb[15], inb[15], inb[15], inb[15], inb[15], inb[15], inb[15], inb[15], inb[15], inb[15], inb[15], inb[15], inb[15], inb[15], inb });
  \fxp_zoom$tpu.systolic_inst.pe11.mult.res_zoom  res_zoom (
    .in(res),
    .out(out),
    .overflow(overflow)
  );
  assign res = _0_;
endmodule

module \fxp_mul$tpu.systolic_inst.pe12.mult (ina, inb, out, overflow);
  wire [31:0] _0_;
  input [15:0] ina;
  wire [15:0] ina;
  input [15:0] inb;
  wire [15:0] inb;
  output [15:0] out;
  wire [15:0] out;
  output overflow;
  wire overflow;
  wire [31:0] res;
  assign _0_ = $signed({ ina[15], ina[15], ina[15], ina[15], ina[15], ina[15], ina[15], ina[15], ina[15], ina[15], ina[15], ina[15], ina[15], ina[15], ina[15], ina[15], ina }) * $signed({ inb[15], inb[15], inb[15], inb[15], inb[15], inb[15], inb[15], inb[15], inb[15], inb[15], inb[15], inb[15], inb[15], inb[15], inb[15], inb[15], inb });
  \fxp_zoom$tpu.systolic_inst.pe12.mult.res_zoom  res_zoom (
    .in(res),
    .out(out),
    .overflow(overflow)
  );
  assign res = _0_;
endmodule

module \fxp_zoom$tpu.systolic_inst.pe11.adder.ina_zoom (out, overflow, in);
  wire [31:0] _0_;
  input [15:0] in;
  wire [15:0] in;
  wire [7:0] ini;
  wire [15:0] inr;
  output [15:0] out;
  wire [15:0] out;
  wire [7:0] outf;
  wire [7:0] outi;
  output overflow;
  wire overflow;
  assign _0_ = inr[15] ? 32'd255 : 32'd0;
  assign inr = in;
  assign ini = inr[15:8];
  assign outi = inr[15:8];
  assign outf = inr[7:0];
  assign overflow = 1'h0;
  assign out = { outi, outf };
endmodule

module \fxp_zoom$tpu.systolic_inst.pe11.adder.inb_zoom (out, overflow, in);
  wire [31:0] _0_;
  input [15:0] in;
  wire [15:0] in;
  wire [7:0] ini;
  wire [15:0] inr;
  output [15:0] out;
  wire [15:0] out;
  wire [7:0] outf;
  wire [7:0] outi;
  output overflow;
  wire overflow;
  assign _0_ = inr[15] ? 32'd255 : 32'd0;
  assign inr = in;
  assign ini = inr[15:8];
  assign outi = inr[15:8];
  assign outf = inr[7:0];
  assign overflow = 1'h0;
  assign out = { outi, outf };
endmodule

module \fxp_zoom$tpu.systolic_inst.pe11.adder.res_zoom (out, overflow, in);
  wire _00_;
  wire _01_;
  wire _02_;
  wire _03_;
  wire _04_;
  wire _05_;
  wire [7:0] _06_;
  wire [7:0] _07_;
  wire [7:0] _08_;
  wire [7:0] _09_;
  wire _10_;
  wire _11_;
  wire _12_;
  wire _13_;
  wire _14_;
  wire _15_;
  wire [7:0] _16_;
  wire _17_;
  wire [7:0] _18_;
  wire _19_;
  wire [7:0] _20_;
  wire _21_;
  wire [7:0] _22_;
  wire _23_;
  wire _24_;
  wire _25_;
  wire [7:0] _26_;
  wire _27_;
  wire [7:0] _28_;
  wire _29_;
  input [16:0] in;
  wire [16:0] in;
  wire [8:0] ini;
  wire [16:0] inr;
  output [15:0] out;
  wire [15:0] out;
  wire [7:0] outf;
  wire [7:0] outi;
  output overflow;
  wire overflow;
  assign _00_ = ~ _05_;
  assign _01_ = inr[16] & _00_;
  assign _02_ = ~ inr[16];
  assign _04_ = _02_ & _03_;
  assign _12_ = _13_ ? 1'h1 : 1'h0;
  assign _14_ = _15_ ? 1'hx : _12_;
  assign _16_ = _17_ ? 8'h80 : in[15:8];
  assign _18_ = _19_ ? 8'hxx : _16_;
  assign _20_ = _21_ ? 8'h00 : in[7:0];
  assign _22_ = _23_ ? 8'hxx : _20_;
  assign _24_ = _25_ ? 1'h1 : _10_;
  assign _26_ = _27_ ? 8'hff : _06_;
  assign _28_ = _29_ ? 8'h7f : _08_;
  assign inr = in;
  assign ini = inr[16:8];
  assign outi = _09_;
  assign outf = _07_;
  assign overflow = _11_;
  assign out = { outi, outf };
  assign _13_ = _01_;
  assign _15_ = _04_;
  assign _10_ = _14_;
  assign _17_ = _01_;
  assign _19_ = _04_;
  assign _08_ = _18_;
  assign _21_ = _01_;
  assign _23_ = _04_;
  assign _06_ = _22_;
  assign _25_ = _04_;
  assign _11_ = _24_;
  assign _27_ = _04_;
  assign _07_ = _26_;
  assign _29_ = _04_;
  assign _09_ = _28_;
  assign _03_ = in[15];
  assign _05_ = in[15];
endmodule

module \fxp_zoom$tpu.systolic_inst.pe11.mult.res_zoom (out, overflow, in);
  wire _00_;
  wire [31:0] _01_;
  wire _02_;
  wire _03_;
  wire _04_;
  wire _05_;
  wire _06_;
  wire _07_;
  wire _08_;
  wire _09_;
  wire _10_;
  wire _11_;
  wire [23:0] _12_;
  wire [7:0] _13_;
  wire [7:0] _14_;
  wire [7:0] _15_;
  wire [7:0] _16_;
  wire _17_;
  wire _18_;
  wire _19_;
  wire _20_;
  wire _21_;
  wire _22_;
  wire [7:0] _23_;
  wire _24_;
  wire [7:0] _25_;
  wire _26_;
  wire [7:0] _27_;
  wire _28_;
  wire [7:0] _29_;
  wire _30_;
  wire _31_;
  wire _32_;
  wire [7:0] _33_;
  wire _34_;
  wire [7:0] _35_;
  wire _36_;
  wire [23:0] _37_;
  wire _38_;
  input [31:0] in;
  wire [31:0] in;
  wire [15:0] ini;
  wire [23:0] inr;
  output [15:0] out;
  wire [15:0] out;
  wire [7:0] outf;
  wire [7:0] outi;
  output overflow;
  wire overflow;
  assign _04_ = ~ in[31];
  assign _01_ = { 8'h00, in[31:8] } + 32'd1;
  assign _02_ = ~ inr[23];
  assign _03_ = | inr[22:15];
  assign _05_ = _02_ & _03_;
  assign _06_ = & inr[22:15];
  assign _07_ = ~ _06_;
  assign _08_ = inr[23] & _07_;
  assign _09_ = & in[30:8];
  assign _10_ = _04_ & _09_;
  assign _11_ = ~ _10_;
  assign _00_ = in[7] & _11_;
  assign _19_ = _20_ ? 1'h1 : 1'h0;
  assign _21_ = _22_ ? 1'hx : _19_;
  assign _23_ = _24_ ? 8'h80 : _12_[15:8];
  assign _25_ = _26_ ? 8'hxx : _23_;
  assign _27_ = _28_ ? 8'h00 : _12_[7:0];
  assign _29_ = _30_ ? 8'hxx : _27_;
  assign _31_ = _32_ ? 1'h1 : _17_;
  assign _33_ = _34_ ? 8'hff : _13_;
  assign _35_ = _36_ ? 8'h7f : _15_;
  assign _37_ = _38_ ? _01_[23:0] : in[31:8];
  assign inr = _12_;
  assign ini = inr[23:8];
  assign outi = _16_;
  assign outf = _14_;
  assign overflow = _18_;
  assign out = { outi, outf };
  assign _20_ = _08_;
  assign _22_ = _05_;
  assign _17_ = _21_;
  assign _24_ = _08_;
  assign _26_ = _05_;
  assign _15_ = _25_;
  assign _28_ = _08_;
  assign _30_ = _05_;
  assign _13_ = _29_;
  assign _32_ = _05_;
  assign _18_ = _31_;
  assign _34_ = _05_;
  assign _14_ = _33_;
  assign _36_ = _05_;
  assign _16_ = _35_;
  assign _38_ = _00_;
  assign _12_ = _37_;
endmodule

module \fxp_zoom$tpu.systolic_inst.pe12.adder.ina_zoom (out, overflow, in);
  wire [31:0] _0_;
  input [15:0] in;
  wire [15:0] in;
  wire [7:0] ini;
  wire [15:0] inr;
  output [15:0] out;
  wire [15:0] out;
  wire [7:0] outf;
  wire [7:0] outi;
  output overflow;
  wire overflow;
  assign _0_ = inr[15] ? 32'd255 : 32'd0;
  assign inr = in;
  assign ini = inr[15:8];
  assign outi = inr[15:8];
  assign outf = inr[7:0];
  assign overflow = 1'h0;
  assign out = { outi, outf };
endmodule

module \fxp_zoom$tpu.systolic_inst.pe12.adder.inb_zoom (out, overflow, in);
  wire [31:0] _0_;
  input [15:0] in;
  wire [15:0] in;
  wire [7:0] ini;
  wire [15:0] inr;
  output [15:0] out;
  wire [15:0] out;
  wire [7:0] outf;
  wire [7:0] outi;
  output overflow;
  wire overflow;
  assign _0_ = inr[15] ? 32'd255 : 32'd0;
  assign inr = in;
  assign ini = inr[15:8];
  assign outi = inr[15:8];
  assign outf = inr[7:0];
  assign overflow = 1'h0;
  assign out = { outi, outf };
endmodule

module \fxp_zoom$tpu.systolic_inst.pe12.adder.res_zoom (out, overflow, in);
  wire _00_;
  wire _01_;
  wire _02_;
  wire _03_;
  wire _04_;
  wire _05_;
  wire [7:0] _06_;
  wire [7:0] _07_;
  wire [7:0] _08_;
  wire [7:0] _09_;
  wire _10_;
  wire _11_;
  wire _12_;
  wire _13_;
  wire _14_;
  wire _15_;
  wire [7:0] _16_;
  wire _17_;
  wire [7:0] _18_;
  wire _19_;
  wire [7:0] _20_;
  wire _21_;
  wire [7:0] _22_;
  wire _23_;
  wire _24_;
  wire _25_;
  wire [7:0] _26_;
  wire _27_;
  wire [7:0] _28_;
  wire _29_;
  input [16:0] in;
  wire [16:0] in;
  wire [8:0] ini;
  wire [16:0] inr;
  output [15:0] out;
  wire [15:0] out;
  wire [7:0] outf;
  wire [7:0] outi;
  output overflow;
  wire overflow;
  assign _00_ = ~ _05_;
  assign _01_ = inr[16] & _00_;
  assign _02_ = ~ inr[16];
  assign _04_ = _02_ & _03_;
  assign _12_ = _13_ ? 1'h1 : 1'h0;
  assign _14_ = _15_ ? 1'hx : _12_;
  assign _16_ = _17_ ? 8'h80 : in[15:8];
  assign _18_ = _19_ ? 8'hxx : _16_;
  assign _20_ = _21_ ? 8'h00 : in[7:0];
  assign _22_ = _23_ ? 8'hxx : _20_;
  assign _24_ = _25_ ? 1'h1 : _10_;
  assign _26_ = _27_ ? 8'hff : _06_;
  assign _28_ = _29_ ? 8'h7f : _08_;
  assign inr = in;
  assign ini = inr[16:8];
  assign outi = _09_;
  assign outf = _07_;
  assign overflow = _11_;
  assign out = { outi, outf };
  assign _13_ = _01_;
  assign _15_ = _04_;
  assign _10_ = _14_;
  assign _17_ = _01_;
  assign _19_ = _04_;
  assign _08_ = _18_;
  assign _21_ = _01_;
  assign _23_ = _04_;
  assign _06_ = _22_;
  assign _25_ = _04_;
  assign _11_ = _24_;
  assign _27_ = _04_;
  assign _07_ = _26_;
  assign _29_ = _04_;
  assign _09_ = _28_;
  assign _03_ = in[15];
  assign _05_ = in[15];
endmodule

module \fxp_zoom$tpu.systolic_inst.pe12.mult.res_zoom (out, overflow, in);
  wire _00_;
  wire [31:0] _01_;
  wire _02_;
  wire _03_;
  wire _04_;
  wire _05_;
  wire _06_;
  wire _07_;
  wire _08_;
  wire _09_;
  wire _10_;
  wire _11_;
  wire [23:0] _12_;
  wire [7:0] _13_;
  wire [7:0] _14_;
  wire [7:0] _15_;
  wire [7:0] _16_;
  wire _17_;
  wire _18_;
  wire _19_;
  wire _20_;
  wire _21_;
  wire _22_;
  wire [7:0] _23_;
  wire _24_;
  wire [7:0] _25_;
  wire _26_;
  wire [7:0] _27_;
  wire _28_;
  wire [7:0] _29_;
  wire _30_;
  wire _31_;
  wire _32_;
  wire [7:0] _33_;
  wire _34_;
  wire [7:0] _35_;
  wire _36_;
  wire [23:0] _37_;
  wire _38_;
  input [31:0] in;
  wire [31:0] in;
  wire [15:0] ini;
  wire [23:0] inr;
  output [15:0] out;
  wire [15:0] out;
  wire [7:0] outf;
  wire [7:0] outi;
  output overflow;
  wire overflow;
  assign _04_ = ~ in[31];
  assign _01_ = { 8'h00, in[31:8] } + 32'd1;
  assign _02_ = ~ inr[23];
  assign _03_ = | inr[22:15];
  assign _05_ = _02_ & _03_;
  assign _06_ = & inr[22:15];
  assign _07_ = ~ _06_;
  assign _08_ = inr[23] & _07_;
  assign _09_ = & in[30:8];
  assign _10_ = _04_ & _09_;
  assign _11_ = ~ _10_;
  assign _00_ = in[7] & _11_;
  assign _19_ = _20_ ? 1'h1 : 1'h0;
  assign _21_ = _22_ ? 1'hx : _19_;
  assign _23_ = _24_ ? 8'h80 : _12_[15:8];
  assign _25_ = _26_ ? 8'hxx : _23_;
  assign _27_ = _28_ ? 8'h00 : _12_[7:0];
  assign _29_ = _30_ ? 8'hxx : _27_;
  assign _31_ = _32_ ? 1'h1 : _17_;
  assign _33_ = _34_ ? 8'hff : _13_;
  assign _35_ = _36_ ? 8'h7f : _15_;
  assign _37_ = _38_ ? _01_[23:0] : in[31:8];
  assign inr = _12_;
  assign ini = inr[23:8];
  assign outi = _16_;
  assign outf = _14_;
  assign overflow = _18_;
  assign out = { outi, outf };
  assign _20_ = _08_;
  assign _22_ = _05_;
  assign _17_ = _21_;
  assign _24_ = _08_;
  assign _26_ = _05_;
  assign _15_ = _25_;
  assign _28_ = _08_;
  assign _30_ = _05_;
  assign _13_ = _29_;
  assign _32_ = _05_;
  assign _18_ = _31_;
  assign _34_ = _05_;
  assign _14_ = _33_;
  assign _36_ = _05_;
  assign _16_ = _35_;
  assign _38_ = _00_;
  assign _12_ = _37_;
endmodule

module \pe$tpu.systolic_inst.pe11 (clk, rst, pe_enabled, pe_psum_in, pe_weight_in, pe_accept_w_in, pe_input_in, pe_valid_in, pe_switch_in, pe_psum_out, pe_weight_out, pe_input_out, pe_valid_out, pe_switch_out, pe_overflow_out);
  wire [15:0] _00_;
  wire [15:0] _01_;
  wire _02_;
  wire _03_;
  wire _04_;
  wire _05_;
  wire [15:0] _06_;
  wire [15:0] _07_;
  wire _08_;
  wire _09_;
  wire [15:0] _10_;
  wire [15:0] _11_;
  wire _12_;
  wire _13_;
  wire [15:0] _14_;
  wire [15:0] _15_;
  wire [15:0] _16_;
  wire _17_;
  wire [15:0] _18_;
  wire _19_;
  wire [15:0] _20_;
  wire _21_;
  wire [15:0] _22_;
  wire _23_;
  wire _24_;
  wire _25_;
  wire _26_;
  wire _27_;
  wire [15:0] _28_;
  wire _29_;
  wire [15:0] _30_;
  wire _31_;
  wire [15:0] _32_;
  wire _33_;
  wire [15:0] _34_;
  wire _35_;
  wire [15:0] _36_;
  wire _37_;
  wire [15:0] _38_;
  wire _39_;
  wire _40_;
  wire _41_;
  wire _42_;
  wire _43_;
  wire _44_;
  wire _45_;
  wire [15:0] _46_;
  wire _47_;
  wire [15:0] _48_;
  wire _49_;
  wire [15:0] _50_;
  wire _51_;
  wire [15:0] _52_;
  wire _53_;
  wire [15:0] _54_;
  wire _55_;
  wire [15:0] _56_;
  wire [15:0] _57_;
  wire [15:0] _58_;
  wire [15:0] _59_;
  wire add_overflow;
  input clk;
  wire clk;
  wire [15:0] mac_out;
  wire [15:0] mult_out;
  wire mult_overflow;
  input pe_accept_w_in;
  wire pe_accept_w_in;
  input pe_enabled;
  wire pe_enabled;
  input [15:0] pe_input_in;
  wire [15:0] pe_input_in;
  output [15:0] pe_input_out;
  reg [15:0] pe_input_out;
  output pe_overflow_out;
  reg pe_overflow_out;
  input [15:0] pe_psum_in;
  wire [15:0] pe_psum_in;
  output [15:0] pe_psum_out;
  reg [15:0] pe_psum_out;
  input pe_switch_in;
  wire pe_switch_in;
  output pe_switch_out;
  reg pe_switch_out;
  input pe_valid_in;
  wire pe_valid_in;
  output pe_valid_out;
  reg pe_valid_out;
  input [15:0] pe_weight_in;
  wire [15:0] pe_weight_in;
  output [15:0] pe_weight_out;
  reg [15:0] pe_weight_out;
  input rst;
  wire rst;
  reg [15:0] weight_reg_active;
  reg [15:0] weight_reg_inactive;
  assign _03_ = _02_ | add_overflow;
  assign _05_ = ! rst;
  assign _04_ = ! pe_enabled;
  assign _02_ = pe_overflow_out | mult_overflow;
  always @(posedge clk, posedge rst)
    if (rst) pe_input_out <= 16'h0000;
    else pe_input_out <= _07_;
  always @(posedge clk, posedge rst)
    if (rst) pe_overflow_out <= 1'h0;
    else pe_overflow_out <= _09_;
  always @(posedge clk, posedge rst)
    if (rst) pe_psum_out <= 16'h0000;
    else pe_psum_out <= _11_;
  always @(posedge clk, posedge rst)
    if (rst) pe_switch_out <= 1'h0;
    else pe_switch_out <= _12_;
  always @(posedge clk, posedge rst)
    if (rst) pe_valid_out <= 1'h0;
    else pe_valid_out <= _13_;
  always @(posedge clk, posedge rst)
    if (rst) pe_weight_out <= 16'h0000;
    else pe_weight_out <= _14_;
  always @(posedge clk, posedge rst)
    if (rst) weight_reg_active <= 16'h0000;
    else weight_reg_active <= _56_;
  always @(posedge clk, posedge rst)
    if (rst) weight_reg_inactive <= 16'h0000;
    else weight_reg_inactive <= _58_;
  assign _16_ = _17_ ? pe_input_in : 16'h0000;
  assign _18_ = pe_enabled ? _16_ : 16'hxxxx;
  assign _20_ = _21_ ? _01_ : 16'h0000;
  assign _22_ = pe_enabled ? _20_ : 16'hxxxx;
  assign _24_ = _25_ ? _03_ : pe_overflow_out;
  assign _26_ = pe_enabled ? _24_ : 1'hx;
  assign _28_ = _29_ ? pe_weight_in : 16'h0000;
  assign _30_ = pe_enabled ? _28_ : 16'hxxxx;
  assign _32_ = _33_ ? pe_weight_in : weight_reg_inactive;
  assign _34_ = pe_enabled ? _32_ : 16'hxxxx;
  assign _36_ = _37_ ? weight_reg_inactive : weight_reg_active;
  assign _38_ = pe_enabled ? _36_ : 16'hxxxx;
  assign _40_ = pe_enabled ? _08_ : 1'h0;
  assign _42_ = pe_enabled ? pe_switch_in : 1'h0;
  assign _44_ = pe_enabled ? pe_valid_in : 1'h0;
  assign _46_ = pe_enabled ? _06_ : 16'h0000;
  assign _48_ = pe_enabled ? _15_ : 16'h0000;
  assign _50_ = pe_enabled ? _10_ : 16'h0000;
  assign _52_ = pe_enabled ? _59_ : 16'h0000;
  assign _54_ = pe_enabled ? _57_ : 16'h0000;
  \fxp_add$tpu.systolic_inst.pe11.adder  adder (
    .ina(mult_out),
    .inb(pe_psum_in),
    .out(_01_),
    .overflow(add_overflow)
  );
  \fxp_mul$tpu.systolic_inst.pe11.mult  mult (
    .ina(pe_input_in),
    .inb(weight_reg_active),
    .out(_00_),
    .overflow(mult_overflow)
  );
  assign mult_out = _00_;
  assign mac_out = _01_;
  assign _17_ = pe_valid_in;
  assign _19_ = _04_;
  assign _06_ = _18_;
  assign _21_ = pe_valid_in;
  assign _23_ = _04_;
  assign _10_ = _22_;
  assign _25_ = pe_valid_in;
  assign _27_ = _04_;
  assign _08_ = _26_;
  assign _29_ = pe_accept_w_in;
  assign _31_ = _04_;
  assign _15_ = _30_;
  assign _33_ = pe_accept_w_in;
  assign _35_ = _04_;
  assign _59_ = _34_;
  assign _37_ = pe_switch_in;
  assign _39_ = _04_;
  assign _57_ = _38_;
  assign _41_ = _04_;
  assign _09_ = _40_;
  assign _43_ = _04_;
  assign _12_ = _42_;
  assign _45_ = _04_;
  assign _13_ = _44_;
  assign _47_ = _04_;
  assign _07_ = _46_;
  assign _49_ = _04_;
  assign _14_ = _48_;
  assign _51_ = _04_;
  assign _11_ = _50_;
  assign _53_ = _04_;
  assign _58_ = _52_;
  assign _55_ = _04_;
  assign _56_ = _54_;
endmodule

module \pe$tpu.systolic_inst.pe12 (clk, rst, pe_enabled, pe_psum_in, pe_weight_in, pe_accept_w_in, pe_input_in, pe_valid_in, pe_switch_in, pe_psum_out, pe_weight_out, pe_input_out, pe_valid_out, pe_switch_out, pe_overflow_out);
  wire [15:0] _00_;
  wire [15:0] _01_;
  wire _02_;
  wire _03_;
  wire _04_;
  wire _05_;
  wire [15:0] _06_;
  wire [15:0] _07_;
  wire _08_;
  wire _09_;
  wire [15:0] _10_;
  wire [15:0] _11_;
  wire _12_;
  wire _13_;
  wire [15:0] _14_;
  wire [15:0] _15_;
  wire [15:0] _16_;
  wire _17_;
  wire [15:0] _18_;
  wire _19_;
  wire [15:0] _20_;
  wire _21_;
  wire [15:0] _22_;
  wire _23_;
  wire _24_;
  wire _25_;
  wire _26_;
  wire _27_;
  wire [15:0] _28_;
  wire _29_;
  wire [15:0] _30_;
  wire _31_;
  wire [15:0] _32_;
  wire _33_;
  wire [15:0] _34_;
  wire _35_;
  wire [15:0] _36_;
  wire _37_;
  wire [15:0] _38_;
  wire _39_;
  wire _40_;
  wire _41_;
  wire _42_;
  wire _43_;
  wire _44_;
  wire _45_;
  wire [15:0] _46_;
  wire _47_;
  wire [15:0] _48_;
  wire _49_;
  wire [15:0] _50_;
  wire _51_;
  wire [15:0] _52_;
  wire _53_;
  wire [15:0] _54_;
  wire _55_;
  wire [15:0] _56_;
  wire [15:0] _57_;
  wire [15:0] _58_;
  wire [15:0] _59_;
  wire add_overflow;
  input clk;
  wire clk;
  wire [15:0] mac_out;
  wire [15:0] mult_out;
  wire mult_overflow;
  input pe_accept_w_in;
  wire pe_accept_w_in;
  input pe_enabled;
  wire pe_enabled;
  input [15:0] pe_input_in;
  wire [15:0] pe_input_in;
  output [15:0] pe_input_out;
  reg [15:0] pe_input_out;
  output pe_overflow_out;
  reg pe_overflow_out;
  input [15:0] pe_psum_in;
  wire [15:0] pe_psum_in;
  output [15:0] pe_psum_out;
  reg [15:0] pe_psum_out;
  input pe_switch_in;
  wire pe_switch_in;
  output pe_switch_out;
  reg pe_switch_out;
  input pe_valid_in;
  wire pe_valid_in;
  output pe_valid_out;
  reg pe_valid_out;
  input [15:0] pe_weight_in;
  wire [15:0] pe_weight_in;
  output [15:0] pe_weight_out;
  reg [15:0] pe_weight_out;
  input rst;
  wire rst;
  reg [15:0] weight_reg_active;
  reg [15:0] weight_reg_inactive;
  assign _03_ = _02_ | add_overflow;
  assign _05_ = ! rst;
  assign _04_ = ! pe_enabled;
  assign _02_ = pe_overflow_out | mult_overflow;
  always @(posedge clk, posedge rst)
    if (rst) pe_input_out <= 16'h0000;
    else pe_input_out <= _07_;
  always @(posedge clk, posedge rst)
    if (rst) pe_overflow_out <= 1'h0;
    else pe_overflow_out <= _09_;
  always @(posedge clk, posedge rst)
    if (rst) pe_psum_out <= 16'h0000;
    else pe_psum_out <= _11_;
  always @(posedge clk, posedge rst)
    if (rst) pe_switch_out <= 1'h0;
    else pe_switch_out <= _12_;
  always @(posedge clk, posedge rst)
    if (rst) pe_valid_out <= 1'h0;
    else pe_valid_out <= _13_;
  always @(posedge clk, posedge rst)
    if (rst) pe_weight_out <= 16'h0000;
    else pe_weight_out <= _14_;
  always @(posedge clk, posedge rst)
    if (rst) weight_reg_active <= 16'h0000;
    else weight_reg_active <= _56_;
  always @(posedge clk, posedge rst)
    if (rst) weight_reg_inactive <= 16'h0000;
    else weight_reg_inactive <= _58_;
  assign _16_ = _17_ ? pe_input_in : 16'h0000;
  assign _18_ = pe_enabled ? _16_ : 16'hxxxx;
  assign _20_ = _21_ ? _01_ : 16'h0000;
  assign _22_ = pe_enabled ? _20_ : 16'hxxxx;
  assign _24_ = _25_ ? _03_ : pe_overflow_out;
  assign _26_ = pe_enabled ? _24_ : 1'hx;
  assign _28_ = _29_ ? pe_weight_in : 16'h0000;
  assign _30_ = pe_enabled ? _28_ : 16'hxxxx;
  assign _32_ = _33_ ? pe_weight_in : weight_reg_inactive;
  assign _34_ = pe_enabled ? _32_ : 16'hxxxx;
  assign _36_ = _37_ ? weight_reg_inactive : weight_reg_active;
  assign _38_ = pe_enabled ? _36_ : 16'hxxxx;
  assign _40_ = pe_enabled ? _08_ : 1'h0;
  assign _42_ = pe_enabled ? pe_switch_in : 1'h0;
  assign _44_ = pe_enabled ? pe_valid_in : 1'h0;
  assign _46_ = pe_enabled ? _06_ : 16'h0000;
  assign _48_ = pe_enabled ? _15_ : 16'h0000;
  assign _50_ = pe_enabled ? _10_ : 16'h0000;
  assign _52_ = pe_enabled ? _59_ : 16'h0000;
  assign _54_ = pe_enabled ? _57_ : 16'h0000;
  \fxp_add$tpu.systolic_inst.pe12.adder  adder (
    .ina(mult_out),
    .inb(pe_psum_in),
    .out(_01_),
    .overflow(add_overflow)
  );
  \fxp_mul$tpu.systolic_inst.pe12.mult  mult (
    .ina(pe_input_in),
    .inb(weight_reg_active),
    .out(_00_),
    .overflow(mult_overflow)
  );
  assign mult_out = _00_;
  assign mac_out = _01_;
  assign _17_ = pe_valid_in;
  assign _19_ = _04_;
  assign _06_ = _18_;
  assign _21_ = pe_valid_in;
  assign _23_ = _04_;
  assign _10_ = _22_;
  assign _25_ = pe_valid_in;
  assign _27_ = _04_;
  assign _08_ = _26_;
  assign _29_ = pe_accept_w_in;
  assign _31_ = _04_;
  assign _15_ = _30_;
  assign _33_ = pe_accept_w_in;
  assign _35_ = _04_;
  assign _59_ = _34_;
  assign _37_ = pe_switch_in;
  assign _39_ = _04_;
  assign _57_ = _38_;
  assign _41_ = _04_;
  assign _09_ = _40_;
  assign _43_ = _04_;
  assign _12_ = _42_;
  assign _45_ = _04_;
  assign _13_ = _44_;
  assign _47_ = _04_;
  assign _07_ = _46_;
  assign _49_ = _04_;
  assign _14_ = _48_;
  assign _51_ = _04_;
  assign _11_ = _50_;
  assign _53_ = _04_;
  assign _58_ = _52_;
  assign _55_ = _04_;
  assign _56_ = _54_;
endmodule

// Test-only observer-consumption probes. PE logic copied verbatim from Tiny specialized PE11/PE12.
// The two-cell container follows original systolic_inst PE sibling hierarchy; not a new architectural contract.
module observer_pair_group(input clk, rst, left_enabled, right_enabled, left_switch, right_switch,
                           input [15:0] left_weight, right_weight,
                           output [15:0] left_passive, right_passive);
  \pe$tpu.systolic_inst.pe11 left (
    .clk(clk), .rst(rst), .pe_enabled(left_enabled),
    .pe_psum_in(16'h0), .pe_weight_in(left_weight), .pe_accept_w_in(1'b1),
    .pe_input_in(16'h0), .pe_valid_in(1'b0), .pe_switch_in(left_switch),
    .pe_weight_out(left_passive));
  \pe$tpu.systolic_inst.pe12 right (
    .clk(clk), .rst(rst), .pe_enabled(right_enabled),
    .pe_psum_in(16'h0), .pe_weight_in(right_weight), .pe_accept_w_in(1'b1),
    .pe_input_in(16'h0), .pe_valid_in(1'b0), .pe_switch_in(right_switch),
    .pe_weight_out(right_passive));
endmodule
module nested_observation_unit(input clk, rst, left_enabled, right_enabled, left_switch, right_switch,
                               input [15:0] left_weight, right_weight);
  wire [15:0] left_passive, right_passive;
  observer_pair_group group(.clk(clk), .rst(rst), .left_enabled(left_enabled), .right_enabled(right_enabled),
    .left_switch(left_switch), .right_switch(right_switch), .left_weight(left_weight), .right_weight(right_weight),
    .left_passive(left_passive), .right_passive(right_passive));
endmodule
