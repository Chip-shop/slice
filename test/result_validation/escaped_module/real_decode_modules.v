// Real module names, ports, cells and wire shapes copied verbatim from frozen Coral
// benchmark/coral-npu/netlist/design.v:325869-325998 (6c35725).
module \rvv_backend_decode_unit$RvvCore.backend.u_decode_de1.DECODE_UNIT[0].u_decode_unit (inst_valid, inst, lcmd_valid, lcmd);
  wire _00_;
  wire _01_;
  wire _02_;
  wire _03_;
  wire _04_;
  wire _05_;
  wire [136:0] _06_;
  wire _07_;
  wire [136:0] _08_;
  wire _09_;
  wire [136:0] _10_;
  wire _11_;
  wire _12_;
  wire _13_;
  wire _14_;
  wire _15_;
  input [88:0] inst;
  wire [88:0] inst;
  input inst_valid;
  wire inst_valid;
  output [136:0] lcmd;
  wire [136:0] lcmd;
  wire [136:0] lcmd_ari;
  wire [136:0] lcmd_lsu;
  output lcmd_valid;
  wire lcmd_valid;
  wire lcmd_valid_ari;
  wire lcmd_valid_lsu;
  wire valid_ari;
  wire valid_lsu;
  assign _00_ = ! inst[88:87];
  assign _01_ = inst_valid & _05_;
  assign _02_ = inst[88:87] == 2'h1;
  assign _03_ = _00_ | _02_;
  assign _04_ = inst_valid & _03_;
  assign _05_ = inst[88:87] == 2'h2;
  assign _08_ = _09_ ? lcmd_ari : 137'h00000000000000000000000000000000000;
  assign _10_ = _11_ ? lcmd_lsu : _08_;
  assign _12_ = _13_ ? lcmd_valid_ari : 1'h0;
  assign _14_ = _15_ ? lcmd_valid_lsu : _12_;
  \rvv_backend_decode_unit_ari$RvvCore.backend.u_decode_de1.DECODE_UNIT[0].u_decode_unit.u_ari_decode  u_ari_decode (
    .inst(inst),
    .inst_valid(valid_ari),
    .lcmd(lcmd_ari),
    .lcmd_valid(lcmd_valid_ari)
  );
  \rvv_backend_decode_unit_lsu$RvvCore.backend.u_decode_de1.DECODE_UNIT[0].u_decode_unit.u_lsu_decode  u_lsu_decode (
    .inst(inst),
    .inst_valid(valid_lsu),
    .lcmd(lcmd_lsu),
    .lcmd_valid(lcmd_valid_lsu)
  );
  assign valid_lsu = _04_;
  assign valid_ari = _01_;
  assign lcmd_valid = _07_;
  assign lcmd = _06_;
  assign _06_ = _10_;
  assign _07_ = _14_;
  assign _09_ = _01_;
  assign _11_ = _04_;
  assign _13_ = _01_;
  assign _15_ = _04_;
endmodule

module \rvv_backend_decode_unit$RvvCore.backend.u_decode_de1.DECODE_UNIT[1].u_decode_unit (inst_valid, inst, lcmd_valid, lcmd);
  wire _00_;
  wire _01_;
  wire _02_;
  wire _03_;
  wire _04_;
  wire _05_;
  wire [136:0] _06_;
  wire _07_;
  wire [136:0] _08_;
  wire _09_;
  wire [136:0] _10_;
  wire _11_;
  wire _12_;
  wire _13_;
  wire _14_;
  wire _15_;
  input [88:0] inst;
  wire [88:0] inst;
  input inst_valid;
  wire inst_valid;
  output [136:0] lcmd;
  wire [136:0] lcmd;
  wire [136:0] lcmd_ari;
  wire [136:0] lcmd_lsu;
  output lcmd_valid;
  wire lcmd_valid;
  wire lcmd_valid_ari;
  wire lcmd_valid_lsu;
  wire valid_ari;
  wire valid_lsu;
  assign _00_ = ! inst[88:87];
  assign _01_ = inst_valid & _05_;
  assign _02_ = inst[88:87] == 2'h1;
  assign _03_ = _00_ | _02_;
  assign _04_ = inst_valid & _03_;
  assign _05_ = inst[88:87] == 2'h2;
  assign _08_ = _09_ ? lcmd_ari : 137'h00000000000000000000000000000000000;
  assign _10_ = _11_ ? lcmd_lsu : _08_;
  assign _12_ = _13_ ? lcmd_valid_ari : 1'h0;
  assign _14_ = _15_ ? lcmd_valid_lsu : _12_;
  \rvv_backend_decode_unit_ari$RvvCore.backend.u_decode_de1.DECODE_UNIT[1].u_decode_unit.u_ari_decode  u_ari_decode (
    .inst(inst),
    .inst_valid(valid_ari),
    .lcmd(lcmd_ari),
    .lcmd_valid(lcmd_valid_ari)
  );
  \rvv_backend_decode_unit_lsu$RvvCore.backend.u_decode_de1.DECODE_UNIT[1].u_decode_unit.u_lsu_decode  u_lsu_decode (
    .inst(inst),
    .inst_valid(valid_lsu),
    .lcmd(lcmd_lsu),
    .lcmd_valid(lcmd_valid_lsu)
  );
  assign valid_lsu = _04_;
  assign valid_ari = _01_;
  assign lcmd_valid = _07_;
  assign lcmd = _06_;
  assign _06_ = _10_;
  assign _07_ = _14_;
  assign _09_ = _01_;
  assign _11_ = _04_;
  assign _13_ = _01_;
  assign _15_ = _04_;
endmodule
