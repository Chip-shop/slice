// Clock-event products (veval transport --multiclock) on NVIDIA's own RTL.
//
// SHAPE PROVENANCE -- copied, not invented, per Agent.md rule 5.
//
// `NV_NVDLA_CSC_single_reg' and `CKLNQD12' are verbatim from the pinned
// nv_full netlist (nvdla/hw nvdlav1 8e06b1b9d85aab65b40d43d08eec5ea4681ff715,
// built by benchmark/NVDLA/rtl/netlist.sh): CSC's producer-pointer/status
// register and NVIDIA's clock-gating cell (qd captured at negedge CP,
// Q = CP & qd). In the chip the register is clocked by `nvdla_core_clk',
// which reaches it from `dla_core_clk' through whole port bindings only.
//
// The wrapper's platform connections are those of the benchmark source,
// benchmark/NVDLA/spec/nvdla_spec.sv lines 45-51: core and CSB clocks share
// one external clock, and DFT/override inputs are tied to constants.
//
// CONTROLLED COMPOSITION, not NVIDIA RTL: `clock_events_chip' wires one
// register to the core clock directly and a second one through the gate,
// as NVDLA's SLCG-gated datapaths are, and adds one CSB-clocked flop.
//
// KNOWN ANSWERS, computed by hand before any run. reg_rd_data at offset 0
// is {14'h0, status_1, 14'h0, status_0}.
//   p_status_readback        bits [1:0] are status_0: holds at every
//                            instant (combinational). Lands at u_single_reg
//                            and u_dut. PROVED.
//   p_wrong_readback         the same bits against status_1: REFUTED at both;
//                            the root counterexample is a source refutation.
//   p_gated_status_readback  the gated copy: lands at u_gated_reg, whose
//                            clock is the gate's output, a different net from
//                            the source clock -- a clock-event check there is
//                            refused. At u_dut it holds as above. PROVED.
//
// Clock-event products: u_single_reg samples on nvdla_core_clk; the root
// samples on one of dla_core_clk/dla_csb_clk and ties the other to it, and
// ties test_mode and direct_reset_ to their constants, in its connections.
module CKLNQD12(TE, E, CP, Q);
  wire _0_;
  input CP;
  wire CP;
  input E;
  wire E;
  output Q;
  wire Q;
  input TE;
  wire TE;
  reg qd;
  assign Q = CP & qd;
  assign _0_ = TE | E;
  always @(negedge CP)
    qd <= _0_;
endmodule

module NV_NVDLA_CSC_single_reg(reg_rd_data, reg_offset, reg_wr_data, reg_wr_en, nvdla_core_clk, nvdla_core_rstn, producer, consumer, status_0, status_1);
  wire _00_;
  wire _01_;
  wire _02_;
  wire _03_;
  input consumer;
  wire consumer;
  input nvdla_core_clk;
  wire nvdla_core_clk;
  input nvdla_core_rstn;
  wire nvdla_core_rstn;
  wire [31:0] nvdla_csc_s_pointer_0_out;
  wire nvdla_csc_s_pointer_0_wren;
  wire [31:0] nvdla_csc_s_status_0_out;
  output producer;
  reg producer;
  input [11:0] reg_offset;
  wire [11:0] reg_offset;
  wire [11:0] reg_offset_rd_int;
  wire [31:0] reg_offset_wr;
  output [31:0] reg_rd_data;
  wire [31:0] reg_rd_data;
  input [31:0] reg_wr_data;
  wire [31:0] reg_wr_data;
  input reg_wr_en;
  wire reg_wr_en;
  input [1:0] status_0;
  wire [1:0] status_0;
  input [1:0] status_1;
  wire [1:0] status_1;
  assign nvdla_csc_s_pointer_0_wren = _01_ & reg_wr_en;
  assign _01_ = { 20'h00000, reg_offset } == 32'd4;
  always @(posedge nvdla_core_clk, negedge nvdla_core_rstn)
    if (!nvdla_core_rstn) producer <= 1'h0;
    else producer <= _00_;
  assign _00_ = nvdla_csc_s_pointer_0_wren ? reg_wr_data[0] : producer;
  function [31:0] _08_;
    input [31:0] a;
    input [63:0] b;
    input [1:0] s;
    casez (s) // synopsys parallel_case
      2'b?1:
        _08_ = b[31:0];
      2'b1?:
        _08_ = b[63:32];
      default:
        _08_ = a;
    endcase
  endfunction
  assign reg_rd_data = _08_(32'd0, { 15'h0000, consumer, 15'h0000, producer, 14'h0000, status_1, 14'h0000, status_0 }, { _03_, _02_ });
  assign _02_ = ! reg_offset;
  assign _03_ = reg_offset == 12'h004;
  assign reg_offset_wr = { 20'h00000, reg_offset };
  assign reg_offset_rd_int = reg_offset;
  assign nvdla_csc_s_status_0_out = { 14'h0000, status_1, 14'h0000, status_0 };
  assign nvdla_csc_s_pointer_0_out = { 15'h0000, consumer, 15'h0000, producer };
endmodule

module clock_events_chip(
    input dla_core_clk, input dla_csb_clk, input test_mode, input direct_reset_,
    input dla_reset_rstn, input reg_wr_en, input [11:0] reg_offset, input [31:0] reg_wr_data,
    input consumer, input [1:0] status_0, input [1:0] status_1, input gate_en,
    output [31:0] reg_rd_data, output [31:0] gated_rd_data, output producer, output csb_ack);
  wire gated_clk, gated_producer;
  reg csb_q;
  NV_NVDLA_CSC_single_reg u_single_reg(.nvdla_core_clk(dla_core_clk), .nvdla_core_rstn(dla_reset_rstn),
      .reg_wr_en(reg_wr_en), .reg_offset(reg_offset), .reg_wr_data(reg_wr_data), .consumer(consumer),
      .status_0(status_0), .status_1(status_1), .producer(producer), .reg_rd_data(reg_rd_data));
  CKLNQD12 u_gate(.CP(dla_core_clk), .E(gate_en), .TE(test_mode), .Q(gated_clk));
  NV_NVDLA_CSC_single_reg u_gated_reg(.nvdla_core_clk(gated_clk), .nvdla_core_rstn(dla_reset_rstn & direct_reset_),
      .reg_wr_en(reg_wr_en), .reg_offset(reg_offset), .reg_wr_data(reg_wr_data), .consumer(consumer),
      .status_0(status_0), .status_1(status_1), .producer(gated_producer), .reg_rd_data(gated_rd_data));
  always @(posedge dla_csb_clk) csb_q <= reg_wr_en;
  assign csb_ack = csb_q;
endmodule

module clock_events_unit(input clk, input rstn, input wr_en, input [11:0] off, input [31:0] wdat,
                         input cons, input [1:0] st0, input [1:0] st1, input en);
  wire [31:0] rd, gated_rd;
  wire prod, ack;
  clock_events_chip u_dut(
    .dla_core_clk(clk),
    .dla_csb_clk(clk),
    .dla_reset_rstn(rstn),
    .direct_reset_(1'b1),
    .test_mode(1'b0),
    .reg_wr_en(wr_en), .reg_offset(off), .reg_wr_data(wdat), .consumer(cons),
    .status_0(st0), .status_1(st1), .gate_en(en),
    .reg_rd_data(rd), .gated_rd_data(gated_rd), .producer(prod), .csb_ack(ack));

  reset_contract_power_on: assume property (@(posedge clk) !rstn);

  p_status_readback: assert property (@(posedge clk)
      (off == 12'h000) |-> (u_dut.reg_rd_data[1:0] == st0));
  p_wrong_readback: assert property (@(posedge clk)
      (off == 12'h000) |-> (u_dut.reg_rd_data[1:0] == st1));
  p_gated_status_readback: assert property (@(posedge clk)
      (off == 12'h000) |-> (u_dut.gated_rd_data[1:0] == st0));
endmodule
