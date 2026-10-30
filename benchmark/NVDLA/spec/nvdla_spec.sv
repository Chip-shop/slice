// Boundary specification for NVIDIA nvdlav1 nv_full, commit
// 8e06b1b9d85aab65b40d43d08eec5ea4681ff715.
// Promises were recorded from the documents before binding RTL names.
// This is a selected contract suite, not a complete functional specification.
//
// Platform configuration: core and CSB share clk; normal operation (no DFT),
// clock gating enabled, RAM power gating disabled. The RAM contents and
// negative-edge/gated-clock behavior are retained. Verification requires
// the smtbmc-multiclock method; ordinary single-step clock abstraction is
// not valid for this model. CDC between unrelated external clocks is outside
// this declared platform configuration.
// Specification sources:
// https://nvdla.org/hw/v1/hwarch.html
// https://nvdla.org/hw/v1/ias/programming_guide.html
// https://nvdla.org/hw/v1/integration_guide.html

module nvdla_spec(
    input logic clk,
    input logic rstn,
    input logic csb2nvdla_valid,
    input logic [15:0] csb2nvdla_addr,
    input logic [31:0] csb2nvdla_wdat,
    input logic csb2nvdla_write,
    input logic csb2nvdla_nposted,
    input logic nvdla_core2dbb_aw_awready,
    input logic nvdla_core2dbb_w_wready,
    input logic nvdla_core2dbb_b_bvalid,
    input logic [7:0] nvdla_core2dbb_b_bid,
    input logic nvdla_core2dbb_ar_arready,
    input logic nvdla_core2dbb_r_rvalid,
    input logic [7:0] nvdla_core2dbb_r_rid,
    input logic nvdla_core2dbb_r_rlast,
    input logic [511:0] nvdla_core2dbb_r_rdata,
    input logic nvdla_core2cvsram_aw_awready,
    input logic nvdla_core2cvsram_w_wready,
    input logic nvdla_core2cvsram_b_bvalid,
    input logic [7:0] nvdla_core2cvsram_b_bid,
    input logic nvdla_core2cvsram_ar_arready,
    input logic nvdla_core2cvsram_r_rvalid,
    input logic [7:0] nvdla_core2cvsram_r_rid,
    input logic nvdla_core2cvsram_r_rlast,
    input logic [511:0] nvdla_core2cvsram_r_rdata
);

  NV_nvdla u_dut(
    .dla_core_clk(clk),
    .dla_csb_clk(clk),
    .dla_reset_rstn(rstn),
    .global_clk_ovr_on(1'b0),
    .tmc2slcg_disable_clock_gating(1'b0),
    .direct_reset_(1'b1),
    .test_mode(1'b0),
    .csb2nvdla_valid(csb2nvdla_valid),
    .csb2nvdla_addr(csb2nvdla_addr),
    .csb2nvdla_wdat(csb2nvdla_wdat),
    .csb2nvdla_write(csb2nvdla_write),
    .csb2nvdla_nposted(csb2nvdla_nposted),
    .nvdla_core2dbb_aw_awready(nvdla_core2dbb_aw_awready),
    .nvdla_core2dbb_w_wready(nvdla_core2dbb_w_wready),
    .nvdla_core2dbb_b_bvalid(nvdla_core2dbb_b_bvalid),
    .nvdla_core2dbb_b_bid(nvdla_core2dbb_b_bid),
    .nvdla_core2dbb_ar_arready(nvdla_core2dbb_ar_arready),
    .nvdla_core2dbb_r_rvalid(nvdla_core2dbb_r_rvalid),
    .nvdla_core2dbb_r_rid(nvdla_core2dbb_r_rid),
    .nvdla_core2dbb_r_rlast(nvdla_core2dbb_r_rlast),
    .nvdla_core2dbb_r_rdata(nvdla_core2dbb_r_rdata),
    .nvdla_core2cvsram_aw_awready(nvdla_core2cvsram_aw_awready),
    .nvdla_core2cvsram_w_wready(nvdla_core2cvsram_w_wready),
    .nvdla_core2cvsram_b_bvalid(nvdla_core2cvsram_b_bvalid),
    .nvdla_core2cvsram_b_bid(nvdla_core2cvsram_b_bid),
    .nvdla_core2cvsram_ar_arready(nvdla_core2cvsram_ar_arready),
    .nvdla_core2cvsram_r_rvalid(nvdla_core2cvsram_r_rvalid),
    .nvdla_core2cvsram_r_rid(nvdla_core2cvsram_r_rid),
    .nvdla_core2cvsram_r_rlast(nvdla_core2cvsram_r_rlast),
    .nvdla_core2cvsram_r_rdata(nvdla_core2cvsram_r_rdata),
    .nvdla_pwrbus_ram_c_pd(32'b0),
    .nvdla_pwrbus_ram_ma_pd(32'b0),
    .nvdla_pwrbus_ram_mb_pd(32'b0),
    .nvdla_pwrbus_ram_p_pd(32'b0),
    .nvdla_pwrbus_ram_o_pd(32'b0),
    .nvdla_pwrbus_ram_a_pd(32'b0)
  );

  // entry_class:           environment-fact
  // environment_fact:      reset-contract
  // reset_port:            rstn
  // reset_polarity:        active-low
  // reset_style:           asynchronous
  // evidence_origin:       external-document
  // evidence_locator:      integration_guide.html, Clock and reset interface
  // evidence_independence: true
  reset_contract_power_on: assume property (@(posedge clk) !rstn);

  // semantic_class:        encoding-legality
  // semantic_domain:       software-configuration
  // evidence_origin:       external-document
  // evidence_locator:      programming_guide.html, Limitation / CSB_MASTER
  // evidence_independence: true
  // CSB supplies a word address; the forbidden byte range starts at 0x14000.
  csb_legal_address: assume property (@(posedge clk) disable iff (!rstn)
      csb2nvdla_valid |-> csb2nvdla_addr < 16'h5000);

  // semantic_class:        payload-stability
  // semantic_domain:       interface
  // evidence_origin:       external-document
  // evidence_locator:      hwarch.html, Configuration Space Bus / Request channel
  // evidence_independence: true
  csb_request_hold: assume property (@(posedge clk) disable iff (!rstn)
      csb2nvdla_valid && !u_dut.csb2nvdla_ready |=>
      csb2nvdla_valid && $stable({csb2nvdla_addr, csb2nvdla_wdat,
                                csb2nvdla_write, csb2nvdla_nposted}));

  // semantic_class:        payload-stability
  // semantic_domain:       interface
  // evidence_origin:       external-document
  // evidence_locator:      hwarch.html, DBBIF and SRAMIF (AXI4 interfaces)
  // evidence_independence: true
  // The host memory owns R/B; NVDLA owns AW/AR/W. Each channel is one
  // obligation, including its valid and its entire payload, not one per bit.
  dbb_read_response_hold: assume property (@(posedge clk) disable iff (!rstn)
      nvdla_core2dbb_r_rvalid && !u_dut.nvdla_core2dbb_r_rready |=>
      nvdla_core2dbb_r_rvalid && $stable({nvdla_core2dbb_r_rid, nvdla_core2dbb_r_rlast, nvdla_core2dbb_r_rdata}));
  dbb_write_response_hold: assume property (@(posedge clk) disable iff (!rstn)
      nvdla_core2dbb_b_bvalid && !u_dut.nvdla_core2dbb_b_bready |=>
      nvdla_core2dbb_b_bvalid && $stable(nvdla_core2dbb_b_bid));
  dbb_aw_hold: assert property (@(posedge clk) disable iff (!rstn)
      u_dut.nvdla_core2dbb_aw_awvalid && !nvdla_core2dbb_aw_awready |=>
      u_dut.nvdla_core2dbb_aw_awvalid && $stable({u_dut.nvdla_core2dbb_aw_awid, u_dut.nvdla_core2dbb_aw_awlen, u_dut.nvdla_core2dbb_aw_awaddr}));
  dbb_ar_hold: assert property (@(posedge clk) disable iff (!rstn)
      u_dut.nvdla_core2dbb_ar_arvalid && !nvdla_core2dbb_ar_arready |=>
      u_dut.nvdla_core2dbb_ar_arvalid && $stable({u_dut.nvdla_core2dbb_ar_arid, u_dut.nvdla_core2dbb_ar_arlen, u_dut.nvdla_core2dbb_ar_araddr}));
  dbb_w_hold: assert property (@(posedge clk) disable iff (!rstn)
      u_dut.nvdla_core2dbb_w_wvalid && !nvdla_core2dbb_w_wready |=>
      u_dut.nvdla_core2dbb_w_wvalid && $stable({u_dut.nvdla_core2dbb_w_wdata, u_dut.nvdla_core2dbb_w_wstrb, u_dut.nvdla_core2dbb_w_wlast}));

  cvsram_read_response_hold: assume property (@(posedge clk) disable iff (!rstn)
      nvdla_core2cvsram_r_rvalid && !u_dut.nvdla_core2cvsram_r_rready |=>
      nvdla_core2cvsram_r_rvalid && $stable({nvdla_core2cvsram_r_rid, nvdla_core2cvsram_r_rlast, nvdla_core2cvsram_r_rdata}));
  cvsram_write_response_hold: assume property (@(posedge clk) disable iff (!rstn)
      nvdla_core2cvsram_b_bvalid && !u_dut.nvdla_core2cvsram_b_bready |=>
      nvdla_core2cvsram_b_bvalid && $stable(nvdla_core2cvsram_b_bid));
  cvsram_aw_hold: assert property (@(posedge clk) disable iff (!rstn)
      u_dut.nvdla_core2cvsram_aw_awvalid && !nvdla_core2cvsram_aw_awready |=>
      u_dut.nvdla_core2cvsram_aw_awvalid && $stable({u_dut.nvdla_core2cvsram_aw_awid, u_dut.nvdla_core2cvsram_aw_awlen, u_dut.nvdla_core2cvsram_aw_awaddr}));
  cvsram_ar_hold: assert property (@(posedge clk) disable iff (!rstn)
      u_dut.nvdla_core2cvsram_ar_arvalid && !nvdla_core2cvsram_ar_arready |=>
      u_dut.nvdla_core2cvsram_ar_arvalid && $stable({u_dut.nvdla_core2cvsram_ar_arid, u_dut.nvdla_core2cvsram_ar_arlen, u_dut.nvdla_core2cvsram_ar_araddr}));
  cvsram_w_hold: assert property (@(posedge clk) disable iff (!rstn)
      u_dut.nvdla_core2cvsram_w_wvalid && !nvdla_core2cvsram_w_wready |=>
      u_dut.nvdla_core2cvsram_w_wvalid && $stable({u_dut.nvdla_core2cvsram_w_wdata, u_dut.nvdla_core2cvsram_w_wstrb, u_dut.nvdla_core2cvsram_w_wlast}));

  // semantic_class:        alignment
  // semantic_domain:       interface
  // evidence_origin:       external-document
  // evidence_locator:      hwarch.html, Data Backbone Interface / simplifying rules
  // evidence_independence: true
  // nv_full has 512-bit buses: request addresses must be 64-byte aligned.
  dbb_aw_aligned: assert property (@(posedge clk) disable iff (!rstn)
      u_dut.nvdla_core2dbb_aw_awvalid |-> u_dut.nvdla_core2dbb_aw_awaddr[5:0] == 6'b0);
  dbb_ar_aligned: assert property (@(posedge clk) disable iff (!rstn)
      u_dut.nvdla_core2dbb_ar_arvalid |-> u_dut.nvdla_core2dbb_ar_araddr[5:0] == 6'b0);
  cvsram_aw_aligned: assert property (@(posedge clk) disable iff (!rstn)
      u_dut.nvdla_core2cvsram_aw_awvalid |-> u_dut.nvdla_core2cvsram_aw_awaddr[5:0] == 6'b0);
  cvsram_ar_aligned: assert property (@(posedge clk) disable iff (!rstn)
      u_dut.nvdla_core2cvsram_ar_arvalid |-> u_dut.nvdla_core2cvsram_ar_araddr[5:0] == 6'b0);

  // semantic_class:        range
  // semantic_domain:       software-configuration
  // evidence_origin:       external-document
  // evidence_locator:      programming_guide.html, Limitation / Convolution / General
  // evidence_independence: true
  // These constrain software configurations while active; they are not
  // claims that hardware rejects illegal programming. Bank fields encode N-1.
  csc_release_within_height: assume property (@(posedge clk) disable iff (!rstn)
      u_dut.u_partition_c.u_NV_NVDLA_csc.reg2dp_op_en |->
      {1'b0, u_dut.u_partition_c.u_NV_NVDLA_csc.reg2dp_rls_slices} <= u_dut.u_partition_c.u_NV_NVDLA_csc.reg2dp_datain_height_ext);
  csc_compressed_bank_capacity: assume property (@(posedge clk) disable iff (!rstn)
      u_dut.u_partition_c.u_NV_NVDLA_csc.reg2dp_op_en && u_dut.u_partition_c.u_NV_NVDLA_csc.reg2dp_weight_format |->
      ({2'b0, u_dut.u_partition_c.u_NV_NVDLA_csc.reg2dp_data_bank} + 6'd1 +
       {2'b0, u_dut.u_partition_c.u_NV_NVDLA_csc.reg2dp_weight_bank} + 6'd1) < 6'd16);

  // semantic_class:        configuration-stability
  // semantic_domain:       architectural-state
  // evidence_origin:       external-document
  // evidence_locator:      hwarch.html, Ping-pong Synchronization / Implementation
  // evidence_independence: true
  // Enabled groups reject writes, including pending groups. Four public
  // configuration fields are checked together for each physical bank.
  cdma_bank0_configuration_locked: assert property (@(posedge clk) disable iff (!rstn)
      u_dut.u_partition_c.u_NV_NVDLA_cdma.u_regfile.reg2dp_d0_op_en |=>
      $stable({u_dut.u_partition_c.u_NV_NVDLA_cdma.u_regfile.reg2dp_d0_datain_width,
               u_dut.u_partition_c.u_NV_NVDLA_cdma.u_regfile.reg2dp_d0_datain_height,
               u_dut.u_partition_c.u_NV_NVDLA_cdma.u_regfile.reg2dp_d0_datain_channel,
               u_dut.u_partition_c.u_NV_NVDLA_cdma.u_regfile.reg2dp_d0_in_precision}));
  cdma_bank1_configuration_locked: assert property (@(posedge clk) disable iff (!rstn)
      u_dut.u_partition_c.u_NV_NVDLA_cdma.u_regfile.reg2dp_d1_op_en |=>
      $stable({u_dut.u_partition_c.u_NV_NVDLA_cdma.u_regfile.reg2dp_d1_datain_width,
               u_dut.u_partition_c.u_NV_NVDLA_cdma.u_regfile.reg2dp_d1_datain_height,
               u_dut.u_partition_c.u_NV_NVDLA_cdma.u_regfile.reg2dp_d1_datain_channel,
               u_dut.u_partition_c.u_NV_NVDLA_cdma.u_regfile.reg2dp_d1_in_precision}));

  csc_bank0_configuration_locked: assert property (@(posedge clk) disable iff (!rstn)
      u_dut.u_partition_c.u_NV_NVDLA_csc.u_regfile.reg2dp_d0_op_en |=>
      $stable({u_dut.u_partition_c.u_NV_NVDLA_csc.u_regfile.reg2dp_d0_datain_width_ext,
               u_dut.u_partition_c.u_NV_NVDLA_csc.u_regfile.reg2dp_d0_datain_height_ext,
               u_dut.u_partition_c.u_NV_NVDLA_csc.u_regfile.reg2dp_d0_rls_slices,
               u_dut.u_partition_c.u_NV_NVDLA_csc.u_regfile.reg2dp_d0_data_bank}));
  csc_bank1_configuration_locked: assert property (@(posedge clk) disable iff (!rstn)
      u_dut.u_partition_c.u_NV_NVDLA_csc.u_regfile.reg2dp_d1_op_en |=>
      $stable({u_dut.u_partition_c.u_NV_NVDLA_csc.u_regfile.reg2dp_d1_datain_width_ext,
               u_dut.u_partition_c.u_NV_NVDLA_csc.u_regfile.reg2dp_d1_datain_height_ext,
               u_dut.u_partition_c.u_NV_NVDLA_csc.u_regfile.reg2dp_d1_rls_slices,
               u_dut.u_partition_c.u_NV_NVDLA_csc.u_regfile.reg2dp_d1_data_bank}));

  cacc_bank0_configuration_locked: assert property (@(posedge clk) disable iff (!rstn)
      u_dut.u_partition_a.u_NV_NVDLA_cacc.u_regfile.reg2dp_d0_op_en |=>
      $stable({u_dut.u_partition_a.u_NV_NVDLA_cacc.u_regfile.reg2dp_d0_dataout_width,
               u_dut.u_partition_a.u_NV_NVDLA_cacc.u_regfile.reg2dp_d0_dataout_height,
               u_dut.u_partition_a.u_NV_NVDLA_cacc.u_regfile.reg2dp_d0_dataout_channel,
               u_dut.u_partition_a.u_NV_NVDLA_cacc.u_regfile.reg2dp_d0_proc_precision}));
  cacc_bank1_configuration_locked: assert property (@(posedge clk) disable iff (!rstn)
      u_dut.u_partition_a.u_NV_NVDLA_cacc.u_regfile.reg2dp_d1_op_en |=>
      $stable({u_dut.u_partition_a.u_NV_NVDLA_cacc.u_regfile.reg2dp_d1_dataout_width,
               u_dut.u_partition_a.u_NV_NVDLA_cacc.u_regfile.reg2dp_d1_dataout_height,
               u_dut.u_partition_a.u_NV_NVDLA_cacc.u_regfile.reg2dp_d1_dataout_channel,
               u_dut.u_partition_a.u_NV_NVDLA_cacc.u_regfile.reg2dp_d1_proc_precision}));

  sdp_bank0_configuration_locked: assert property (@(posedge clk) disable iff (!rstn)
      u_dut.u_partition_p.u_NV_NVDLA_sdp.u_reg.reg2dp_d0_op_en |=>
      $stable({u_dut.u_partition_p.u_NV_NVDLA_sdp.u_reg.reg2dp_d0_width,
               u_dut.u_partition_p.u_NV_NVDLA_sdp.u_reg.reg2dp_d0_height,
               u_dut.u_partition_p.u_NV_NVDLA_sdp.u_reg.reg2dp_d0_channel,
               u_dut.u_partition_p.u_NV_NVDLA_sdp.u_reg.reg2dp_d0_proc_precision}));
  sdp_bank1_configuration_locked: assert property (@(posedge clk) disable iff (!rstn)
      u_dut.u_partition_p.u_NV_NVDLA_sdp.u_reg.reg2dp_d1_op_en |=>
      $stable({u_dut.u_partition_p.u_NV_NVDLA_sdp.u_reg.reg2dp_d1_width,
               u_dut.u_partition_p.u_NV_NVDLA_sdp.u_reg.reg2dp_d1_height,
               u_dut.u_partition_p.u_NV_NVDLA_sdp.u_reg.reg2dp_d1_channel,
               u_dut.u_partition_p.u_NV_NVDLA_sdp.u_reg.reg2dp_d1_proc_precision}));

  pdp_bank0_configuration_locked: assert property (@(posedge clk) disable iff (!rstn)
      u_dut.u_partition_o.u_NV_NVDLA_pdp.u_reg.reg2dp_d0_op_en |=>
      $stable({u_dut.u_partition_o.u_NV_NVDLA_pdp.u_reg.reg2dp_d0_cube_in_width,
               u_dut.u_partition_o.u_NV_NVDLA_pdp.u_reg.reg2dp_d0_cube_in_height,
               u_dut.u_partition_o.u_NV_NVDLA_pdp.u_reg.reg2dp_d0_cube_in_channel,
               u_dut.u_partition_o.u_NV_NVDLA_pdp.u_reg.reg2dp_d0_kernel_width}));
  pdp_bank1_configuration_locked: assert property (@(posedge clk) disable iff (!rstn)
      u_dut.u_partition_o.u_NV_NVDLA_pdp.u_reg.reg2dp_d1_op_en |=>
      $stable({u_dut.u_partition_o.u_NV_NVDLA_pdp.u_reg.reg2dp_d1_cube_in_width,
               u_dut.u_partition_o.u_NV_NVDLA_pdp.u_reg.reg2dp_d1_cube_in_height,
               u_dut.u_partition_o.u_NV_NVDLA_pdp.u_reg.reg2dp_d1_cube_in_channel,
               u_dut.u_partition_o.u_NV_NVDLA_pdp.u_reg.reg2dp_d1_kernel_width}));

  cdp_bank0_configuration_locked: assert property (@(posedge clk) disable iff (!rstn)
      u_dut.u_partition_o.u_NV_NVDLA_cdp.u_reg.reg2dp_d0_op_en |=>
      $stable({u_dut.u_partition_o.u_NV_NVDLA_cdp.u_reg.reg2dp_d0_datin_offset,
               u_dut.u_partition_o.u_NV_NVDLA_cdp.u_reg.reg2dp_d0_datin_scale,
               u_dut.u_partition_o.u_NV_NVDLA_cdp.u_reg.reg2dp_d0_datout_scale,
               u_dut.u_partition_o.u_NV_NVDLA_cdp.u_reg.reg2dp_d0_normalz_len}));
  cdp_bank1_configuration_locked: assert property (@(posedge clk) disable iff (!rstn)
      u_dut.u_partition_o.u_NV_NVDLA_cdp.u_reg.reg2dp_d1_op_en |=>
      $stable({u_dut.u_partition_o.u_NV_NVDLA_cdp.u_reg.reg2dp_d1_datin_offset,
               u_dut.u_partition_o.u_NV_NVDLA_cdp.u_reg.reg2dp_d1_datin_scale,
               u_dut.u_partition_o.u_NV_NVDLA_cdp.u_reg.reg2dp_d1_datout_scale,
               u_dut.u_partition_o.u_NV_NVDLA_cdp.u_reg.reg2dp_d1_normalz_len}));

  rubik_bank0_configuration_locked: assert property (@(posedge clk) disable iff (!rstn)
      u_dut.u_partition_o.u_NV_NVDLA_rubik.u_regfile.reg2dp_d0_op_en |=>
      $stable({u_dut.u_partition_o.u_NV_NVDLA_rubik.u_regfile.reg2dp_d0_datain_width,
               u_dut.u_partition_o.u_NV_NVDLA_rubik.u_regfile.reg2dp_d0_datain_height,
               u_dut.u_partition_o.u_NV_NVDLA_rubik.u_regfile.reg2dp_d0_datain_channel,
               u_dut.u_partition_o.u_NV_NVDLA_rubik.u_regfile.reg2dp_d0_in_precision}));
  rubik_bank1_configuration_locked: assert property (@(posedge clk) disable iff (!rstn)
      u_dut.u_partition_o.u_NV_NVDLA_rubik.u_regfile.reg2dp_d1_op_en |=>
      $stable({u_dut.u_partition_o.u_NV_NVDLA_rubik.u_regfile.reg2dp_d1_datain_width,
               u_dut.u_partition_o.u_NV_NVDLA_rubik.u_regfile.reg2dp_d1_datain_height,
               u_dut.u_partition_o.u_NV_NVDLA_rubik.u_regfile.reg2dp_d1_datain_channel,
               u_dut.u_partition_o.u_NV_NVDLA_rubik.u_regfile.reg2dp_d1_in_precision}));

  // semantic_class:        state-transition
  // semantic_domain:       architectural-state
  // evidence_origin:       external-document
  // evidence_locator:      hwarch.html, Ping-pong Synchronization / Implementation
  // evidence_independence: true
  // A running or pending enable cannot be cleared by software. Completion
  // belongs to the consumer bank. Neither condition assumes a completion.
  cdma_bank0_enable_until_completion: assert property (@(posedge clk) disable iff (!rstn)
      u_dut.u_partition_c.u_NV_NVDLA_cdma.u_regfile.reg2dp_d0_op_en &&
      !(u_dut.u_partition_c.u_NV_NVDLA_cdma.u_regfile.dp2reg_done && u_dut.u_partition_c.u_NV_NVDLA_cdma.u_regfile.dp2reg_consumer == 1'b0) |=>
      u_dut.u_partition_c.u_NV_NVDLA_cdma.u_regfile.reg2dp_d0_op_en);
  cdma_bank1_enable_until_completion: assert property (@(posedge clk) disable iff (!rstn)
      u_dut.u_partition_c.u_NV_NVDLA_cdma.u_regfile.reg2dp_d1_op_en &&
      !(u_dut.u_partition_c.u_NV_NVDLA_cdma.u_regfile.dp2reg_done && u_dut.u_partition_c.u_NV_NVDLA_cdma.u_regfile.dp2reg_consumer == 1'b1) |=>
      u_dut.u_partition_c.u_NV_NVDLA_cdma.u_regfile.reg2dp_d1_op_en);

  csc_bank0_enable_until_completion: assert property (@(posedge clk) disable iff (!rstn)
      u_dut.u_partition_c.u_NV_NVDLA_csc.u_regfile.reg2dp_d0_op_en &&
      !(u_dut.u_partition_c.u_NV_NVDLA_csc.u_regfile.dp2reg_done && u_dut.u_partition_c.u_NV_NVDLA_csc.u_regfile.dp2reg_consumer == 1'b0) |=>
      u_dut.u_partition_c.u_NV_NVDLA_csc.u_regfile.reg2dp_d0_op_en);
  csc_bank1_enable_until_completion: assert property (@(posedge clk) disable iff (!rstn)
      u_dut.u_partition_c.u_NV_NVDLA_csc.u_regfile.reg2dp_d1_op_en &&
      !(u_dut.u_partition_c.u_NV_NVDLA_csc.u_regfile.dp2reg_done && u_dut.u_partition_c.u_NV_NVDLA_csc.u_regfile.dp2reg_consumer == 1'b1) |=>
      u_dut.u_partition_c.u_NV_NVDLA_csc.u_regfile.reg2dp_d1_op_en);

  cacc_bank0_enable_until_completion: assert property (@(posedge clk) disable iff (!rstn)
      u_dut.u_partition_a.u_NV_NVDLA_cacc.u_regfile.reg2dp_d0_op_en &&
      !(u_dut.u_partition_a.u_NV_NVDLA_cacc.u_regfile.dp2reg_done && u_dut.u_partition_a.u_NV_NVDLA_cacc.u_regfile.dp2reg_consumer == 1'b0) |=>
      u_dut.u_partition_a.u_NV_NVDLA_cacc.u_regfile.reg2dp_d0_op_en);
  cacc_bank1_enable_until_completion: assert property (@(posedge clk) disable iff (!rstn)
      u_dut.u_partition_a.u_NV_NVDLA_cacc.u_regfile.reg2dp_d1_op_en &&
      !(u_dut.u_partition_a.u_NV_NVDLA_cacc.u_regfile.dp2reg_done && u_dut.u_partition_a.u_NV_NVDLA_cacc.u_regfile.dp2reg_consumer == 1'b1) |=>
      u_dut.u_partition_a.u_NV_NVDLA_cacc.u_regfile.reg2dp_d1_op_en);

  sdp_bank0_enable_until_completion: assert property (@(posedge clk) disable iff (!rstn)
      u_dut.u_partition_p.u_NV_NVDLA_sdp.u_reg.reg2dp_d0_op_en &&
      !(u_dut.u_partition_p.u_NV_NVDLA_sdp.u_reg.dp2reg_done && u_dut.u_partition_p.u_NV_NVDLA_sdp.u_reg.dp2reg_consumer == 1'b0) |=>
      u_dut.u_partition_p.u_NV_NVDLA_sdp.u_reg.reg2dp_d0_op_en);
  sdp_bank1_enable_until_completion: assert property (@(posedge clk) disable iff (!rstn)
      u_dut.u_partition_p.u_NV_NVDLA_sdp.u_reg.reg2dp_d1_op_en &&
      !(u_dut.u_partition_p.u_NV_NVDLA_sdp.u_reg.dp2reg_done && u_dut.u_partition_p.u_NV_NVDLA_sdp.u_reg.dp2reg_consumer == 1'b1) |=>
      u_dut.u_partition_p.u_NV_NVDLA_sdp.u_reg.reg2dp_d1_op_en);

  pdp_bank0_enable_until_completion: assert property (@(posedge clk) disable iff (!rstn)
      u_dut.u_partition_o.u_NV_NVDLA_pdp.u_reg.reg2dp_d0_op_en &&
      !(u_dut.u_partition_o.u_NV_NVDLA_pdp.u_reg.dp2reg_done && u_dut.u_partition_o.u_NV_NVDLA_pdp.u_reg.dp2reg_consumer == 1'b0) |=>
      u_dut.u_partition_o.u_NV_NVDLA_pdp.u_reg.reg2dp_d0_op_en);
  pdp_bank1_enable_until_completion: assert property (@(posedge clk) disable iff (!rstn)
      u_dut.u_partition_o.u_NV_NVDLA_pdp.u_reg.reg2dp_d1_op_en &&
      !(u_dut.u_partition_o.u_NV_NVDLA_pdp.u_reg.dp2reg_done && u_dut.u_partition_o.u_NV_NVDLA_pdp.u_reg.dp2reg_consumer == 1'b1) |=>
      u_dut.u_partition_o.u_NV_NVDLA_pdp.u_reg.reg2dp_d1_op_en);

  cdp_bank0_enable_until_completion: assert property (@(posedge clk) disable iff (!rstn)
      u_dut.u_partition_o.u_NV_NVDLA_cdp.u_reg.reg2dp_d0_op_en &&
      !(u_dut.u_partition_o.u_NV_NVDLA_cdp.u_reg.dp2reg_done && u_dut.u_partition_o.u_NV_NVDLA_cdp.u_reg.dp2reg_consumer == 1'b0) |=>
      u_dut.u_partition_o.u_NV_NVDLA_cdp.u_reg.reg2dp_d0_op_en);
  cdp_bank1_enable_until_completion: assert property (@(posedge clk) disable iff (!rstn)
      u_dut.u_partition_o.u_NV_NVDLA_cdp.u_reg.reg2dp_d1_op_en &&
      !(u_dut.u_partition_o.u_NV_NVDLA_cdp.u_reg.dp2reg_done && u_dut.u_partition_o.u_NV_NVDLA_cdp.u_reg.dp2reg_consumer == 1'b1) |=>
      u_dut.u_partition_o.u_NV_NVDLA_cdp.u_reg.reg2dp_d1_op_en);

  rubik_bank0_enable_until_completion: assert property (@(posedge clk) disable iff (!rstn)
      u_dut.u_partition_o.u_NV_NVDLA_rubik.u_regfile.reg2dp_d0_op_en &&
      !(u_dut.u_partition_o.u_NV_NVDLA_rubik.u_regfile.dp2reg_done && u_dut.u_partition_o.u_NV_NVDLA_rubik.u_regfile.dp2reg_consumer == 1'b0) |=>
      u_dut.u_partition_o.u_NV_NVDLA_rubik.u_regfile.reg2dp_d0_op_en);
  rubik_bank1_enable_until_completion: assert property (@(posedge clk) disable iff (!rstn)
      u_dut.u_partition_o.u_NV_NVDLA_rubik.u_regfile.reg2dp_d1_op_en &&
      !(u_dut.u_partition_o.u_NV_NVDLA_rubik.u_regfile.dp2reg_done && u_dut.u_partition_o.u_NV_NVDLA_rubik.u_regfile.dp2reg_consumer == 1'b1) |=>
      u_dut.u_partition_o.u_NV_NVDLA_rubik.u_regfile.reg2dp_d1_op_en);

  // semantic_class:        reset-behaviour
  // semantic_domain:       architectural-state
  // evidence_origin:       external-document
  // evidence_locator:      hwarch.html, Ping-pong Synchronization / Programming sequence step 1
  // evidence_independence: true
  // Check one sampled edge after reset assertion; no fixed deassertion delay
  // is guessed for NVIDIA's internal reset synchronizers.
  cdma_reset_idle: assert property (@(posedge clk)
      !rstn |=> !u_dut.u_partition_c.u_NV_NVDLA_cdma.u_regfile.reg2dp_d0_op_en &&
                 !u_dut.u_partition_c.u_NV_NVDLA_cdma.u_regfile.reg2dp_d1_op_en && !u_dut.u_partition_c.u_NV_NVDLA_cdma.u_regfile.dp2reg_consumer);
  csc_reset_idle: assert property (@(posedge clk)
      !rstn |=> !u_dut.u_partition_c.u_NV_NVDLA_csc.u_regfile.reg2dp_d0_op_en &&
                 !u_dut.u_partition_c.u_NV_NVDLA_csc.u_regfile.reg2dp_d1_op_en && !u_dut.u_partition_c.u_NV_NVDLA_csc.u_regfile.dp2reg_consumer);
  cacc_reset_idle: assert property (@(posedge clk)
      !rstn |=> !u_dut.u_partition_a.u_NV_NVDLA_cacc.u_regfile.reg2dp_d0_op_en &&
                 !u_dut.u_partition_a.u_NV_NVDLA_cacc.u_regfile.reg2dp_d1_op_en && !u_dut.u_partition_a.u_NV_NVDLA_cacc.u_regfile.dp2reg_consumer);
  sdp_reset_idle: assert property (@(posedge clk)
      !rstn |=> !u_dut.u_partition_p.u_NV_NVDLA_sdp.u_reg.reg2dp_d0_op_en &&
                 !u_dut.u_partition_p.u_NV_NVDLA_sdp.u_reg.reg2dp_d1_op_en && !u_dut.u_partition_p.u_NV_NVDLA_sdp.u_reg.dp2reg_consumer);
  pdp_reset_idle: assert property (@(posedge clk)
      !rstn |=> !u_dut.u_partition_o.u_NV_NVDLA_pdp.u_reg.reg2dp_d0_op_en &&
                 !u_dut.u_partition_o.u_NV_NVDLA_pdp.u_reg.reg2dp_d1_op_en && !u_dut.u_partition_o.u_NV_NVDLA_pdp.u_reg.dp2reg_consumer);
  cdp_reset_idle: assert property (@(posedge clk)
      !rstn |=> !u_dut.u_partition_o.u_NV_NVDLA_cdp.u_reg.reg2dp_d0_op_en &&
                 !u_dut.u_partition_o.u_NV_NVDLA_cdp.u_reg.reg2dp_d1_op_en && !u_dut.u_partition_o.u_NV_NVDLA_cdp.u_reg.dp2reg_consumer);
  rubik_reset_idle: assert property (@(posedge clk)
      !rstn |=> !u_dut.u_partition_o.u_NV_NVDLA_rubik.u_regfile.reg2dp_d0_op_en &&
                 !u_dut.u_partition_o.u_NV_NVDLA_rubik.u_regfile.reg2dp_d1_op_en && !u_dut.u_partition_o.u_NV_NVDLA_rubik.u_regfile.dp2reg_consumer);

  // October 30 expansion: 155 additional source obligations.
  // Repeated contracts belong to independent engines/registers.
  // Register readback is a representation check, not a complete
  // arithmetic/data-path functional specification. No per-bit splitting.

  // semantic_class:        state-transition
  // semantic_domain:       architectural-state
  // evidence_origin:       external-document
  // evidence_locator:      hwarch.html, Ping-pong Synchronization / Implementation and programming sequence
  // evidence_independence: true
  // Completion switches the datapath bank and releases its enable.
  cdma_consumer_advances_on_completion: assert property (@(posedge clk) disable iff (!rstn)
      u_dut.u_partition_c.u_NV_NVDLA_cdma.u_regfile.dp2reg_done |=>
      !$stable(u_dut.u_partition_c.u_NV_NVDLA_cdma.u_regfile.dp2reg_consumer));
  cdma_consumer_holds_without_completion: assert property (@(posedge clk) disable iff (!rstn)
      !u_dut.u_partition_c.u_NV_NVDLA_cdma.u_regfile.dp2reg_done |=>
      $stable(u_dut.u_partition_c.u_NV_NVDLA_cdma.u_regfile.dp2reg_consumer));
  cdma_bank0_completion_clears_enable: assert property (@(posedge clk) disable iff (!rstn)
      u_dut.u_partition_c.u_NV_NVDLA_cdma.u_regfile.reg2dp_d0_op_en && u_dut.u_partition_c.u_NV_NVDLA_cdma.u_regfile.dp2reg_done &&
      u_dut.u_partition_c.u_NV_NVDLA_cdma.u_regfile.dp2reg_consumer == 1'b0 |=> !u_dut.u_partition_c.u_NV_NVDLA_cdma.u_regfile.reg2dp_d0_op_en);
  cdma_bank1_completion_clears_enable: assert property (@(posedge clk) disable iff (!rstn)
      u_dut.u_partition_c.u_NV_NVDLA_cdma.u_regfile.reg2dp_d1_op_en && u_dut.u_partition_c.u_NV_NVDLA_cdma.u_regfile.dp2reg_done &&
      u_dut.u_partition_c.u_NV_NVDLA_cdma.u_regfile.dp2reg_consumer == 1'b1 |=> !u_dut.u_partition_c.u_NV_NVDLA_cdma.u_regfile.reg2dp_d1_op_en);

  // semantic_class:        register-readback
  // semantic_domain:       software-interface
  // evidence_origin:       design-declaration
  // evidence_locator:      hwarch.html, CDMA S_STATUS; nvdlav1 cmod/include/arnvdla.h, NVDLA_CDMA_S_STATUS_0
  // evidence_independence: false
  // Byte address 0x05000; check only defined readable bits.
  // Derive idle/running/pending from enables and consumer, not a status alias.
  cdma_s_status_readback: assert property (@(posedge clk) disable iff (!rstn)
      u_dut.u_partition_c.u_NV_NVDLA_cdma.u_regfile.reg_rd_en && u_dut.u_partition_c.u_NV_NVDLA_cdma.u_regfile.reg_offset[11:0] == 12'h000 |->
      (u_dut.u_partition_c.u_NV_NVDLA_cdma.u_regfile.reg_rd_data & 32'h00030003) ==
        {14'd0,
         (u_dut.u_partition_c.u_NV_NVDLA_cdma.u_regfile.reg2dp_d1_op_en ?
           (u_dut.u_partition_c.u_NV_NVDLA_cdma.u_regfile.dp2reg_consumer == 1'b1 ? 2'd1 : 2'd2) : 2'd0),
         14'd0,
         (u_dut.u_partition_c.u_NV_NVDLA_cdma.u_regfile.reg2dp_d0_op_en ?
           (u_dut.u_partition_c.u_NV_NVDLA_cdma.u_regfile.dp2reg_consumer == 1'b0 ? 2'd1 : 2'd2) : 2'd0)});

  // semantic_class:        register-readback
  // semantic_domain:       software-interface
  // evidence_origin:       design-declaration
  // evidence_locator:      hwarch.html, CDMA S_POINTER; nvdlav1 cmod/include/arnvdla.h, NVDLA_CDMA_S_POINTER_0
  // evidence_independence: false
  // Byte address 0x05004; check only defined readable bits.
  cdma_s_pointer_readback: assert property (@(posedge clk) disable iff (!rstn)
      u_dut.u_partition_c.u_NV_NVDLA_cdma.u_regfile.reg_rd_en && u_dut.u_partition_c.u_NV_NVDLA_cdma.u_regfile.reg_offset[11:0] == 12'h004 |->
      (u_dut.u_partition_c.u_NV_NVDLA_cdma.u_regfile.reg_rd_data & 32'h00010001) ==
        {15'd0,
         u_dut.u_partition_c.u_NV_NVDLA_cdma.u_regfile.dp2reg_consumer,
         15'd0,
         u_dut.u_partition_c.u_NV_NVDLA_cdma.u_regfile.reg2dp_producer});

  // semantic_class:        register-readback
  // semantic_domain:       software-interface
  // evidence_origin:       design-declaration
  // evidence_locator:      hwarch.html, CDMA D_OP_ENABLE; nvdlav1 cmod/include/arnvdla.h, NVDLA_CDMA_D_OP_ENABLE_0
  // evidence_independence: false
  // Byte address 0x05010; check only defined readable bits.
  // The CSB producer selects the readable bank, independently of the consumer.
  cdma_d_op_enable_readback: assert property (@(posedge clk) disable iff (!rstn)
      u_dut.u_partition_c.u_NV_NVDLA_cdma.u_regfile.reg_rd_en && u_dut.u_partition_c.u_NV_NVDLA_cdma.u_regfile.reg_offset[11:0] == 12'h010 |->
      (u_dut.u_partition_c.u_NV_NVDLA_cdma.u_regfile.reg_rd_data & 32'h00000001) ==
        {31'd0,
         (u_dut.u_partition_c.u_NV_NVDLA_cdma.u_regfile.reg2dp_producer ?
           u_dut.u_partition_c.u_NV_NVDLA_cdma.u_regfile.reg2dp_d1_op_en : u_dut.u_partition_c.u_NV_NVDLA_cdma.u_regfile.reg2dp_d0_op_en)});

  // semantic_class:        register-readback
  // semantic_domain:       software-interface
  // evidence_origin:       design-declaration
  // evidence_locator:      hwarch.html, CDMA D_DATAIN_SIZE_0; nvdlav1 cmod/include/arnvdla.h, NVDLA_CDMA_D_DATAIN_SIZE_0_0
  // evidence_independence: false
  // Byte address 0x0501c; check only defined readable bits.
  // The CSB producer selects the readable bank, independently of the consumer.
  cdma_d_datain_size_0_readback: assert property (@(posedge clk) disable iff (!rstn)
      u_dut.u_partition_c.u_NV_NVDLA_cdma.u_regfile.reg_rd_en && u_dut.u_partition_c.u_NV_NVDLA_cdma.u_regfile.reg_offset[11:0] == 12'h01c |->
      (u_dut.u_partition_c.u_NV_NVDLA_cdma.u_regfile.reg_rd_data & 32'h1fff1fff) ==
        {3'd0,
         (u_dut.u_partition_c.u_NV_NVDLA_cdma.u_regfile.reg2dp_producer ?
           u_dut.u_partition_c.u_NV_NVDLA_cdma.u_regfile.reg2dp_d1_datain_height : u_dut.u_partition_c.u_NV_NVDLA_cdma.u_regfile.reg2dp_d0_datain_height),
         3'd0,
         (u_dut.u_partition_c.u_NV_NVDLA_cdma.u_regfile.reg2dp_producer ?
           u_dut.u_partition_c.u_NV_NVDLA_cdma.u_regfile.reg2dp_d1_datain_width : u_dut.u_partition_c.u_NV_NVDLA_cdma.u_regfile.reg2dp_d0_datain_width)});

  // semantic_class:        register-readback
  // semantic_domain:       software-interface
  // evidence_origin:       design-declaration
  // evidence_locator:      hwarch.html, CDMA D_DATAIN_SIZE_1; nvdlav1 cmod/include/arnvdla.h, NVDLA_CDMA_D_DATAIN_SIZE_1_0
  // evidence_independence: false
  // Byte address 0x05020; check only defined readable bits.
  // The CSB producer selects the readable bank, independently of the consumer.
  cdma_d_datain_size_1_readback: assert property (@(posedge clk) disable iff (!rstn)
      u_dut.u_partition_c.u_NV_NVDLA_cdma.u_regfile.reg_rd_en && u_dut.u_partition_c.u_NV_NVDLA_cdma.u_regfile.reg_offset[11:0] == 12'h020 |->
      (u_dut.u_partition_c.u_NV_NVDLA_cdma.u_regfile.reg_rd_data & 32'h00001fff) ==
        {19'd0,
         (u_dut.u_partition_c.u_NV_NVDLA_cdma.u_regfile.reg2dp_producer ?
           u_dut.u_partition_c.u_NV_NVDLA_cdma.u_regfile.reg2dp_d1_datain_channel : u_dut.u_partition_c.u_NV_NVDLA_cdma.u_regfile.reg2dp_d0_datain_channel)});

  // semantic_class:        register-readback
  // semantic_domain:       software-interface
  // evidence_origin:       design-declaration
  // evidence_locator:      hwarch.html, CDMA D_DAIN_ADDR_HIGH_0; nvdlav1 cmod/include/arnvdla.h, NVDLA_CDMA_D_DAIN_ADDR_HIGH_0_0
  // evidence_independence: false
  // Byte address 0x05030; check only defined readable bits.
  // The CSB producer selects the readable bank, independently of the consumer.
  cdma_d_dain_addr_high_0_readback: assert property (@(posedge clk) disable iff (!rstn)
      u_dut.u_partition_c.u_NV_NVDLA_cdma.u_regfile.reg_rd_en && u_dut.u_partition_c.u_NV_NVDLA_cdma.u_regfile.reg_offset[11:0] == 12'h030 |->
      (u_dut.u_partition_c.u_NV_NVDLA_cdma.u_regfile.reg_rd_data & 32'hffffffff) ==
        (u_dut.u_partition_c.u_NV_NVDLA_cdma.u_regfile.reg2dp_producer ?
           u_dut.u_partition_c.u_NV_NVDLA_cdma.u_regfile.reg2dp_d1_datain_addr_high_0 : u_dut.u_partition_c.u_NV_NVDLA_cdma.u_regfile.reg2dp_d0_datain_addr_high_0));

  // semantic_class:        register-readback
  // semantic_domain:       software-interface
  // evidence_origin:       design-declaration
  // evidence_locator:      hwarch.html, CDMA D_DAIN_ADDR_LOW_0; nvdlav1 cmod/include/arnvdla.h, NVDLA_CDMA_D_DAIN_ADDR_LOW_0_0
  // evidence_independence: false
  // Byte address 0x05034; check only defined readable bits.
  // The CSB producer selects the readable bank, independently of the consumer.
  cdma_d_dain_addr_low_0_readback: assert property (@(posedge clk) disable iff (!rstn)
      u_dut.u_partition_c.u_NV_NVDLA_cdma.u_regfile.reg_rd_en && u_dut.u_partition_c.u_NV_NVDLA_cdma.u_regfile.reg_offset[11:0] == 12'h034 |->
      (u_dut.u_partition_c.u_NV_NVDLA_cdma.u_regfile.reg_rd_data & 32'hffffffe0) ==
        {(u_dut.u_partition_c.u_NV_NVDLA_cdma.u_regfile.reg2dp_producer ?
           u_dut.u_partition_c.u_NV_NVDLA_cdma.u_regfile.reg2dp_d1_datain_addr_low_0 : u_dut.u_partition_c.u_NV_NVDLA_cdma.u_regfile.reg2dp_d0_datain_addr_low_0),
         5'd0});

  // semantic_class:        register-readback
  // semantic_domain:       software-interface
  // evidence_origin:       design-declaration
  // evidence_locator:      hwarch.html, CDMA D_LINE_STRIDE; nvdlav1 cmod/include/arnvdla.h, NVDLA_CDMA_D_LINE_STRIDE_0
  // evidence_independence: false
  // Byte address 0x05040; check only defined readable bits.
  // The CSB producer selects the readable bank, independently of the consumer.
  cdma_d_line_stride_readback: assert property (@(posedge clk) disable iff (!rstn)
      u_dut.u_partition_c.u_NV_NVDLA_cdma.u_regfile.reg_rd_en && u_dut.u_partition_c.u_NV_NVDLA_cdma.u_regfile.reg_offset[11:0] == 12'h040 |->
      (u_dut.u_partition_c.u_NV_NVDLA_cdma.u_regfile.reg_rd_data & 32'hffffffe0) ==
        {(u_dut.u_partition_c.u_NV_NVDLA_cdma.u_regfile.reg2dp_producer ?
           u_dut.u_partition_c.u_NV_NVDLA_cdma.u_regfile.reg2dp_d1_line_stride : u_dut.u_partition_c.u_NV_NVDLA_cdma.u_regfile.reg2dp_d0_line_stride),
         5'd0});

  // semantic_class:        register-readback
  // semantic_domain:       software-interface
  // evidence_origin:       design-declaration
  // evidence_locator:      hwarch.html, CDMA D_SURF_STRIDE; nvdlav1 cmod/include/arnvdla.h, NVDLA_CDMA_D_SURF_STRIDE_0
  // evidence_independence: false
  // Byte address 0x05048; check only defined readable bits.
  // The CSB producer selects the readable bank, independently of the consumer.
  cdma_d_surf_stride_readback: assert property (@(posedge clk) disable iff (!rstn)
      u_dut.u_partition_c.u_NV_NVDLA_cdma.u_regfile.reg_rd_en && u_dut.u_partition_c.u_NV_NVDLA_cdma.u_regfile.reg_offset[11:0] == 12'h048 |->
      (u_dut.u_partition_c.u_NV_NVDLA_cdma.u_regfile.reg_rd_data & 32'hffffffe0) ==
        {(u_dut.u_partition_c.u_NV_NVDLA_cdma.u_regfile.reg2dp_producer ?
           u_dut.u_partition_c.u_NV_NVDLA_cdma.u_regfile.reg2dp_d1_surf_stride : u_dut.u_partition_c.u_NV_NVDLA_cdma.u_regfile.reg2dp_d0_surf_stride),
         5'd0});

  // semantic_class:        state-transition
  // semantic_domain:       architectural-state
  // evidence_origin:       external-document
  // evidence_locator:      hwarch.html, Ping-pong Synchronization / Implementation and programming sequence
  // evidence_independence: true
  // Completion switches the datapath bank and releases its enable.
  csc_consumer_advances_on_completion: assert property (@(posedge clk) disable iff (!rstn)
      u_dut.u_partition_c.u_NV_NVDLA_csc.u_regfile.dp2reg_done |=>
      !$stable(u_dut.u_partition_c.u_NV_NVDLA_csc.u_regfile.dp2reg_consumer));
  csc_consumer_holds_without_completion: assert property (@(posedge clk) disable iff (!rstn)
      !u_dut.u_partition_c.u_NV_NVDLA_csc.u_regfile.dp2reg_done |=>
      $stable(u_dut.u_partition_c.u_NV_NVDLA_csc.u_regfile.dp2reg_consumer));
  csc_bank0_completion_clears_enable: assert property (@(posedge clk) disable iff (!rstn)
      u_dut.u_partition_c.u_NV_NVDLA_csc.u_regfile.reg2dp_d0_op_en && u_dut.u_partition_c.u_NV_NVDLA_csc.u_regfile.dp2reg_done &&
      u_dut.u_partition_c.u_NV_NVDLA_csc.u_regfile.dp2reg_consumer == 1'b0 |=> !u_dut.u_partition_c.u_NV_NVDLA_csc.u_regfile.reg2dp_d0_op_en);
  csc_bank1_completion_clears_enable: assert property (@(posedge clk) disable iff (!rstn)
      u_dut.u_partition_c.u_NV_NVDLA_csc.u_regfile.reg2dp_d1_op_en && u_dut.u_partition_c.u_NV_NVDLA_csc.u_regfile.dp2reg_done &&
      u_dut.u_partition_c.u_NV_NVDLA_csc.u_regfile.dp2reg_consumer == 1'b1 |=> !u_dut.u_partition_c.u_NV_NVDLA_csc.u_regfile.reg2dp_d1_op_en);

  // semantic_class:        register-readback
  // semantic_domain:       software-interface
  // evidence_origin:       design-declaration
  // evidence_locator:      hwarch.html, CSC S_STATUS; nvdlav1 cmod/include/arnvdla.h, NVDLA_CSC_S_STATUS_0
  // evidence_independence: false
  // Byte address 0x06000; check only defined readable bits.
  // Derive idle/running/pending from enables and consumer, not a status alias.
  csc_s_status_readback: assert property (@(posedge clk) disable iff (!rstn)
      u_dut.u_partition_c.u_NV_NVDLA_csc.u_regfile.reg_rd_en && u_dut.u_partition_c.u_NV_NVDLA_csc.u_regfile.reg_offset[11:0] == 12'h000 |->
      (u_dut.u_partition_c.u_NV_NVDLA_csc.u_regfile.reg_rd_data & 32'h00030003) ==
        {14'd0,
         (u_dut.u_partition_c.u_NV_NVDLA_csc.u_regfile.reg2dp_d1_op_en ?
           (u_dut.u_partition_c.u_NV_NVDLA_csc.u_regfile.dp2reg_consumer == 1'b1 ? 2'd1 : 2'd2) : 2'd0),
         14'd0,
         (u_dut.u_partition_c.u_NV_NVDLA_csc.u_regfile.reg2dp_d0_op_en ?
           (u_dut.u_partition_c.u_NV_NVDLA_csc.u_regfile.dp2reg_consumer == 1'b0 ? 2'd1 : 2'd2) : 2'd0)});

  // semantic_class:        register-readback
  // semantic_domain:       software-interface
  // evidence_origin:       design-declaration
  // evidence_locator:      hwarch.html, CSC S_POINTER; nvdlav1 cmod/include/arnvdla.h, NVDLA_CSC_S_POINTER_0
  // evidence_independence: false
  // Byte address 0x06004; check only defined readable bits.
  csc_s_pointer_readback: assert property (@(posedge clk) disable iff (!rstn)
      u_dut.u_partition_c.u_NV_NVDLA_csc.u_regfile.reg_rd_en && u_dut.u_partition_c.u_NV_NVDLA_csc.u_regfile.reg_offset[11:0] == 12'h004 |->
      (u_dut.u_partition_c.u_NV_NVDLA_csc.u_regfile.reg_rd_data & 32'h00010001) ==
        {15'd0,
         u_dut.u_partition_c.u_NV_NVDLA_csc.u_regfile.dp2reg_consumer,
         15'd0,
         u_dut.u_partition_c.u_NV_NVDLA_csc.u_regfile.reg2dp_producer});

  // semantic_class:        register-readback
  // semantic_domain:       software-interface
  // evidence_origin:       design-declaration
  // evidence_locator:      hwarch.html, CSC D_OP_ENABLE; nvdlav1 cmod/include/arnvdla.h, NVDLA_CSC_D_OP_ENABLE_0
  // evidence_independence: false
  // Byte address 0x06008; check only defined readable bits.
  // The CSB producer selects the readable bank, independently of the consumer.
  csc_d_op_enable_readback: assert property (@(posedge clk) disable iff (!rstn)
      u_dut.u_partition_c.u_NV_NVDLA_csc.u_regfile.reg_rd_en && u_dut.u_partition_c.u_NV_NVDLA_csc.u_regfile.reg_offset[11:0] == 12'h008 |->
      (u_dut.u_partition_c.u_NV_NVDLA_csc.u_regfile.reg_rd_data & 32'h00000001) ==
        {31'd0,
         (u_dut.u_partition_c.u_NV_NVDLA_csc.u_regfile.reg2dp_producer ?
           u_dut.u_partition_c.u_NV_NVDLA_csc.u_regfile.reg2dp_d1_op_en : u_dut.u_partition_c.u_NV_NVDLA_csc.u_regfile.reg2dp_d0_op_en)});

  // semantic_class:        register-readback
  // semantic_domain:       software-interface
  // evidence_origin:       design-declaration
  // evidence_locator:      hwarch.html, CSC D_DATAIN_SIZE_EXT_0; nvdlav1 cmod/include/arnvdla.h, NVDLA_CSC_D_DATAIN_SIZE_EXT_0_0
  // evidence_independence: false
  // Byte address 0x06014; check only defined readable bits.
  // The CSB producer selects the readable bank, independently of the consumer.
  csc_d_datain_size_ext_0_readback: assert property (@(posedge clk) disable iff (!rstn)
      u_dut.u_partition_c.u_NV_NVDLA_csc.u_regfile.reg_rd_en && u_dut.u_partition_c.u_NV_NVDLA_csc.u_regfile.reg_offset[11:0] == 12'h014 |->
      (u_dut.u_partition_c.u_NV_NVDLA_csc.u_regfile.reg_rd_data & 32'h1fff1fff) ==
        {3'd0,
         (u_dut.u_partition_c.u_NV_NVDLA_csc.u_regfile.reg2dp_producer ?
           u_dut.u_partition_c.u_NV_NVDLA_csc.u_regfile.reg2dp_d1_datain_height_ext : u_dut.u_partition_c.u_NV_NVDLA_csc.u_regfile.reg2dp_d0_datain_height_ext),
         3'd0,
         (u_dut.u_partition_c.u_NV_NVDLA_csc.u_regfile.reg2dp_producer ?
           u_dut.u_partition_c.u_NV_NVDLA_csc.u_regfile.reg2dp_d1_datain_width_ext : u_dut.u_partition_c.u_NV_NVDLA_csc.u_regfile.reg2dp_d0_datain_width_ext)});

  // semantic_class:        register-readback
  // semantic_domain:       software-interface
  // evidence_origin:       design-declaration
  // evidence_locator:      hwarch.html, CSC D_DATAIN_SIZE_EXT_1; nvdlav1 cmod/include/arnvdla.h, NVDLA_CSC_D_DATAIN_SIZE_EXT_1_0
  // evidence_independence: false
  // Byte address 0x06018; check only defined readable bits.
  // The CSB producer selects the readable bank, independently of the consumer.
  csc_d_datain_size_ext_1_readback: assert property (@(posedge clk) disable iff (!rstn)
      u_dut.u_partition_c.u_NV_NVDLA_csc.u_regfile.reg_rd_en && u_dut.u_partition_c.u_NV_NVDLA_csc.u_regfile.reg_offset[11:0] == 12'h018 |->
      (u_dut.u_partition_c.u_NV_NVDLA_csc.u_regfile.reg_rd_data & 32'h00001fff) ==
        {19'd0,
         (u_dut.u_partition_c.u_NV_NVDLA_csc.u_regfile.reg2dp_producer ?
           u_dut.u_partition_c.u_NV_NVDLA_csc.u_regfile.reg2dp_d1_datain_channel_ext : u_dut.u_partition_c.u_NV_NVDLA_csc.u_regfile.reg2dp_d0_datain_channel_ext)});

  // semantic_class:        register-readback
  // semantic_domain:       software-interface
  // evidence_origin:       design-declaration
  // evidence_locator:      hwarch.html, CSC D_WEIGHT_SIZE_EXT_0; nvdlav1 cmod/include/arnvdla.h, NVDLA_CSC_D_WEIGHT_SIZE_EXT_0_0
  // evidence_independence: false
  // Byte address 0x0602c; check only defined readable bits.
  // The CSB producer selects the readable bank, independently of the consumer.
  csc_d_weight_size_ext_0_readback: assert property (@(posedge clk) disable iff (!rstn)
      u_dut.u_partition_c.u_NV_NVDLA_csc.u_regfile.reg_rd_en && u_dut.u_partition_c.u_NV_NVDLA_csc.u_regfile.reg_offset[11:0] == 12'h02c |->
      (u_dut.u_partition_c.u_NV_NVDLA_csc.u_regfile.reg_rd_data & 32'h001f001f) ==
        {11'd0,
         (u_dut.u_partition_c.u_NV_NVDLA_csc.u_regfile.reg2dp_producer ?
           u_dut.u_partition_c.u_NV_NVDLA_csc.u_regfile.reg2dp_d1_weight_height_ext : u_dut.u_partition_c.u_NV_NVDLA_csc.u_regfile.reg2dp_d0_weight_height_ext),
         11'd0,
         (u_dut.u_partition_c.u_NV_NVDLA_csc.u_regfile.reg2dp_producer ?
           u_dut.u_partition_c.u_NV_NVDLA_csc.u_regfile.reg2dp_d1_weight_width_ext : u_dut.u_partition_c.u_NV_NVDLA_csc.u_regfile.reg2dp_d0_weight_width_ext)});

  // semantic_class:        register-readback
  // semantic_domain:       software-interface
  // evidence_origin:       design-declaration
  // evidence_locator:      hwarch.html, CSC D_WEIGHT_SIZE_EXT_1; nvdlav1 cmod/include/arnvdla.h, NVDLA_CSC_D_WEIGHT_SIZE_EXT_1_0
  // evidence_independence: false
  // Byte address 0x06030; check only defined readable bits.
  // The CSB producer selects the readable bank, independently of the consumer.
  csc_d_weight_size_ext_1_readback: assert property (@(posedge clk) disable iff (!rstn)
      u_dut.u_partition_c.u_NV_NVDLA_csc.u_regfile.reg_rd_en && u_dut.u_partition_c.u_NV_NVDLA_csc.u_regfile.reg_offset[11:0] == 12'h030 |->
      (u_dut.u_partition_c.u_NV_NVDLA_csc.u_regfile.reg_rd_data & 32'h1fff1fff) ==
        {3'd0,
         (u_dut.u_partition_c.u_NV_NVDLA_csc.u_regfile.reg2dp_producer ?
           u_dut.u_partition_c.u_NV_NVDLA_csc.u_regfile.reg2dp_d1_weight_kernel : u_dut.u_partition_c.u_NV_NVDLA_csc.u_regfile.reg2dp_d0_weight_kernel),
         3'd0,
         (u_dut.u_partition_c.u_NV_NVDLA_csc.u_regfile.reg2dp_producer ?
           u_dut.u_partition_c.u_NV_NVDLA_csc.u_regfile.reg2dp_d1_weight_channel_ext : u_dut.u_partition_c.u_NV_NVDLA_csc.u_regfile.reg2dp_d0_weight_channel_ext)});

  // semantic_class:        register-readback
  // semantic_domain:       software-interface
  // evidence_origin:       design-declaration
  // evidence_locator:      hwarch.html, CSC D_DATAOUT_SIZE_0; nvdlav1 cmod/include/arnvdla.h, NVDLA_CSC_D_DATAOUT_SIZE_0_0
  // evidence_independence: false
  // Byte address 0x0603c; check only defined readable bits.
  // The CSB producer selects the readable bank, independently of the consumer.
  csc_d_dataout_size_0_readback: assert property (@(posedge clk) disable iff (!rstn)
      u_dut.u_partition_c.u_NV_NVDLA_csc.u_regfile.reg_rd_en && u_dut.u_partition_c.u_NV_NVDLA_csc.u_regfile.reg_offset[11:0] == 12'h03c |->
      (u_dut.u_partition_c.u_NV_NVDLA_csc.u_regfile.reg_rd_data & 32'h1fff1fff) ==
        {3'd0,
         (u_dut.u_partition_c.u_NV_NVDLA_csc.u_regfile.reg2dp_producer ?
           u_dut.u_partition_c.u_NV_NVDLA_csc.u_regfile.reg2dp_d1_dataout_height : u_dut.u_partition_c.u_NV_NVDLA_csc.u_regfile.reg2dp_d0_dataout_height),
         3'd0,
         (u_dut.u_partition_c.u_NV_NVDLA_csc.u_regfile.reg2dp_producer ?
           u_dut.u_partition_c.u_NV_NVDLA_csc.u_regfile.reg2dp_d1_dataout_width : u_dut.u_partition_c.u_NV_NVDLA_csc.u_regfile.reg2dp_d0_dataout_width)});

  // semantic_class:        register-readback
  // semantic_domain:       software-interface
  // evidence_origin:       design-declaration
  // evidence_locator:      hwarch.html, CSC D_DATAOUT_SIZE_1; nvdlav1 cmod/include/arnvdla.h, NVDLA_CSC_D_DATAOUT_SIZE_1_0
  // evidence_independence: false
  // Byte address 0x06040; check only defined readable bits.
  // The CSB producer selects the readable bank, independently of the consumer.
  csc_d_dataout_size_1_readback: assert property (@(posedge clk) disable iff (!rstn)
      u_dut.u_partition_c.u_NV_NVDLA_csc.u_regfile.reg_rd_en && u_dut.u_partition_c.u_NV_NVDLA_csc.u_regfile.reg_offset[11:0] == 12'h040 |->
      (u_dut.u_partition_c.u_NV_NVDLA_csc.u_regfile.reg_rd_data & 32'h00001fff) ==
        {19'd0,
         (u_dut.u_partition_c.u_NV_NVDLA_csc.u_regfile.reg2dp_producer ?
           u_dut.u_partition_c.u_NV_NVDLA_csc.u_regfile.reg2dp_d1_dataout_channel : u_dut.u_partition_c.u_NV_NVDLA_csc.u_regfile.reg2dp_d0_dataout_channel)});

  // semantic_class:        configuration-lock
  // semantic_domain:       architectural-state
  // evidence_origin:       external-document
  // evidence_locator:      hwarch.html, Ping-pong Synchronization / Implementation
  // evidence_independence: true
  // Both independently programmable banks reject updates while enabled.
  cmac_a_bank0_configuration_locked: assert property (@(posedge clk) disable iff (!rstn)
      u_dut.u_partition_ma.u_NV_NVDLA_cmac.u_reg.reg2dp_d0_op_en |=>
      $stable({u_dut.u_partition_ma.u_NV_NVDLA_cmac.u_reg.reg2dp_d0_conv_mode,
               u_dut.u_partition_ma.u_NV_NVDLA_cmac.u_reg.reg2dp_d0_proc_precision}));
  cmac_a_bank1_configuration_locked: assert property (@(posedge clk) disable iff (!rstn)
      u_dut.u_partition_ma.u_NV_NVDLA_cmac.u_reg.reg2dp_d1_op_en |=>
      $stable({u_dut.u_partition_ma.u_NV_NVDLA_cmac.u_reg.reg2dp_d1_conv_mode,
               u_dut.u_partition_ma.u_NV_NVDLA_cmac.u_reg.reg2dp_d1_proc_precision}));

  // semantic_class:        state-transition
  // semantic_domain:       architectural-state
  // evidence_origin:       external-document
  // evidence_locator:      hwarch.html, Ping-pong Synchronization / Implementation
  // evidence_independence: true
  cmac_a_bank0_enable_until_completion: assert property (@(posedge clk) disable iff (!rstn)
      u_dut.u_partition_ma.u_NV_NVDLA_cmac.u_reg.reg2dp_d0_op_en &&
      !(u_dut.u_partition_ma.u_NV_NVDLA_cmac.u_reg.dp2reg_done && u_dut.u_partition_ma.u_NV_NVDLA_cmac.u_reg.dp2reg_consumer == 1'b0) |=>
      u_dut.u_partition_ma.u_NV_NVDLA_cmac.u_reg.reg2dp_d0_op_en);
  cmac_a_bank1_enable_until_completion: assert property (@(posedge clk) disable iff (!rstn)
      u_dut.u_partition_ma.u_NV_NVDLA_cmac.u_reg.reg2dp_d1_op_en &&
      !(u_dut.u_partition_ma.u_NV_NVDLA_cmac.u_reg.dp2reg_done && u_dut.u_partition_ma.u_NV_NVDLA_cmac.u_reg.dp2reg_consumer == 1'b1) |=>
      u_dut.u_partition_ma.u_NV_NVDLA_cmac.u_reg.reg2dp_d1_op_en);

  // semantic_class:        reset-behaviour
  // semantic_domain:       architectural-state
  // evidence_origin:       external-document
  // evidence_locator:      hwarch.html, Ping-pong Synchronization / Programming sequence step 1
  // evidence_independence: true
  cmac_a_reset_idle: assert property (@(posedge clk)
      !rstn |=> !u_dut.u_partition_ma.u_NV_NVDLA_cmac.u_reg.reg2dp_d0_op_en &&
                 !u_dut.u_partition_ma.u_NV_NVDLA_cmac.u_reg.reg2dp_d1_op_en && !u_dut.u_partition_ma.u_NV_NVDLA_cmac.u_reg.dp2reg_consumer);

  // semantic_class:        state-transition
  // semantic_domain:       architectural-state
  // evidence_origin:       external-document
  // evidence_locator:      hwarch.html, Ping-pong Synchronization / Implementation and programming sequence
  // evidence_independence: true
  // Completion switches the datapath bank and releases its enable.
  cmac_a_consumer_advances_on_completion: assert property (@(posedge clk) disable iff (!rstn)
      u_dut.u_partition_ma.u_NV_NVDLA_cmac.u_reg.dp2reg_done |=>
      !$stable(u_dut.u_partition_ma.u_NV_NVDLA_cmac.u_reg.dp2reg_consumer));
  cmac_a_consumer_holds_without_completion: assert property (@(posedge clk) disable iff (!rstn)
      !u_dut.u_partition_ma.u_NV_NVDLA_cmac.u_reg.dp2reg_done |=>
      $stable(u_dut.u_partition_ma.u_NV_NVDLA_cmac.u_reg.dp2reg_consumer));
  cmac_a_bank0_completion_clears_enable: assert property (@(posedge clk) disable iff (!rstn)
      u_dut.u_partition_ma.u_NV_NVDLA_cmac.u_reg.reg2dp_d0_op_en && u_dut.u_partition_ma.u_NV_NVDLA_cmac.u_reg.dp2reg_done &&
      u_dut.u_partition_ma.u_NV_NVDLA_cmac.u_reg.dp2reg_consumer == 1'b0 |=> !u_dut.u_partition_ma.u_NV_NVDLA_cmac.u_reg.reg2dp_d0_op_en);
  cmac_a_bank1_completion_clears_enable: assert property (@(posedge clk) disable iff (!rstn)
      u_dut.u_partition_ma.u_NV_NVDLA_cmac.u_reg.reg2dp_d1_op_en && u_dut.u_partition_ma.u_NV_NVDLA_cmac.u_reg.dp2reg_done &&
      u_dut.u_partition_ma.u_NV_NVDLA_cmac.u_reg.dp2reg_consumer == 1'b1 |=> !u_dut.u_partition_ma.u_NV_NVDLA_cmac.u_reg.reg2dp_d1_op_en);

  // semantic_class:        register-readback
  // semantic_domain:       software-interface
  // evidence_origin:       design-declaration
  // evidence_locator:      hwarch.html, CMAC_A S_STATUS; nvdlav1 cmod/include/arnvdla.h, NVDLA_CMAC_A_S_STATUS_0
  // evidence_independence: false
  // Byte address 0x07000; check only defined readable bits.
  // Derive idle/running/pending from enables and consumer, not a status alias.
  cmac_a_s_status_readback: assert property (@(posedge clk) disable iff (!rstn)
      u_dut.u_partition_ma.u_NV_NVDLA_cmac.u_reg.reg_rd_en && u_dut.u_partition_ma.u_NV_NVDLA_cmac.u_reg.reg_offset[11:0] == 12'h000 |->
      (u_dut.u_partition_ma.u_NV_NVDLA_cmac.u_reg.reg_rd_data & 32'h00030003) ==
        {14'd0,
         (u_dut.u_partition_ma.u_NV_NVDLA_cmac.u_reg.reg2dp_d1_op_en ?
           (u_dut.u_partition_ma.u_NV_NVDLA_cmac.u_reg.dp2reg_consumer == 1'b1 ? 2'd1 : 2'd2) : 2'd0),
         14'd0,
         (u_dut.u_partition_ma.u_NV_NVDLA_cmac.u_reg.reg2dp_d0_op_en ?
           (u_dut.u_partition_ma.u_NV_NVDLA_cmac.u_reg.dp2reg_consumer == 1'b0 ? 2'd1 : 2'd2) : 2'd0)});

  // semantic_class:        register-readback
  // semantic_domain:       software-interface
  // evidence_origin:       design-declaration
  // evidence_locator:      hwarch.html, CMAC_A S_POINTER; nvdlav1 cmod/include/arnvdla.h, NVDLA_CMAC_A_S_POINTER_0
  // evidence_independence: false
  // Byte address 0x07004; check only defined readable bits.
  cmac_a_s_pointer_readback: assert property (@(posedge clk) disable iff (!rstn)
      u_dut.u_partition_ma.u_NV_NVDLA_cmac.u_reg.reg_rd_en && u_dut.u_partition_ma.u_NV_NVDLA_cmac.u_reg.reg_offset[11:0] == 12'h004 |->
      (u_dut.u_partition_ma.u_NV_NVDLA_cmac.u_reg.reg_rd_data & 32'h00010001) ==
        {15'd0,
         u_dut.u_partition_ma.u_NV_NVDLA_cmac.u_reg.dp2reg_consumer,
         15'd0,
         u_dut.u_partition_ma.u_NV_NVDLA_cmac.u_reg.reg2dp_producer});

  // semantic_class:        register-readback
  // semantic_domain:       software-interface
  // evidence_origin:       design-declaration
  // evidence_locator:      hwarch.html, CMAC_A D_OP_ENABLE; nvdlav1 cmod/include/arnvdla.h, NVDLA_CMAC_A_D_OP_ENABLE_0
  // evidence_independence: false
  // Byte address 0x07008; check only defined readable bits.
  // The CSB producer selects the readable bank, independently of the consumer.
  cmac_a_d_op_enable_readback: assert property (@(posedge clk) disable iff (!rstn)
      u_dut.u_partition_ma.u_NV_NVDLA_cmac.u_reg.reg_rd_en && u_dut.u_partition_ma.u_NV_NVDLA_cmac.u_reg.reg_offset[11:0] == 12'h008 |->
      (u_dut.u_partition_ma.u_NV_NVDLA_cmac.u_reg.reg_rd_data & 32'h00000001) ==
        {31'd0,
         (u_dut.u_partition_ma.u_NV_NVDLA_cmac.u_reg.reg2dp_producer ?
           u_dut.u_partition_ma.u_NV_NVDLA_cmac.u_reg.reg2dp_d1_op_en : u_dut.u_partition_ma.u_NV_NVDLA_cmac.u_reg.reg2dp_d0_op_en)});

  // semantic_class:        register-readback
  // semantic_domain:       software-interface
  // evidence_origin:       design-declaration
  // evidence_locator:      hwarch.html, CMAC_A D_MISC_CFG; nvdlav1 cmod/include/arnvdla.h, NVDLA_CMAC_A_D_MISC_CFG_0
  // evidence_independence: false
  // Byte address 0x0700c; check only defined readable bits.
  // The CSB producer selects the readable bank, independently of the consumer.
  cmac_a_d_misc_cfg_readback: assert property (@(posedge clk) disable iff (!rstn)
      u_dut.u_partition_ma.u_NV_NVDLA_cmac.u_reg.reg_rd_en && u_dut.u_partition_ma.u_NV_NVDLA_cmac.u_reg.reg_offset[11:0] == 12'h00c |->
      (u_dut.u_partition_ma.u_NV_NVDLA_cmac.u_reg.reg_rd_data & 32'h00003001) ==
        {18'd0,
         (u_dut.u_partition_ma.u_NV_NVDLA_cmac.u_reg.reg2dp_producer ?
           u_dut.u_partition_ma.u_NV_NVDLA_cmac.u_reg.reg2dp_d1_proc_precision : u_dut.u_partition_ma.u_NV_NVDLA_cmac.u_reg.reg2dp_d0_proc_precision),
         11'd0,
         (u_dut.u_partition_ma.u_NV_NVDLA_cmac.u_reg.reg2dp_producer ?
           u_dut.u_partition_ma.u_NV_NVDLA_cmac.u_reg.reg2dp_d1_conv_mode : u_dut.u_partition_ma.u_NV_NVDLA_cmac.u_reg.reg2dp_d0_conv_mode)});

  // semantic_class:        configuration-lock
  // semantic_domain:       architectural-state
  // evidence_origin:       external-document
  // evidence_locator:      hwarch.html, Ping-pong Synchronization / Implementation
  // evidence_independence: true
  // Both independently programmable banks reject updates while enabled.
  cmac_b_bank0_configuration_locked: assert property (@(posedge clk) disable iff (!rstn)
      u_dut.u_partition_mb.u_NV_NVDLA_cmac.u_reg.reg2dp_d0_op_en |=>
      $stable({u_dut.u_partition_mb.u_NV_NVDLA_cmac.u_reg.reg2dp_d0_conv_mode,
               u_dut.u_partition_mb.u_NV_NVDLA_cmac.u_reg.reg2dp_d0_proc_precision}));
  cmac_b_bank1_configuration_locked: assert property (@(posedge clk) disable iff (!rstn)
      u_dut.u_partition_mb.u_NV_NVDLA_cmac.u_reg.reg2dp_d1_op_en |=>
      $stable({u_dut.u_partition_mb.u_NV_NVDLA_cmac.u_reg.reg2dp_d1_conv_mode,
               u_dut.u_partition_mb.u_NV_NVDLA_cmac.u_reg.reg2dp_d1_proc_precision}));

  // semantic_class:        state-transition
  // semantic_domain:       architectural-state
  // evidence_origin:       external-document
  // evidence_locator:      hwarch.html, Ping-pong Synchronization / Implementation
  // evidence_independence: true
  cmac_b_bank0_enable_until_completion: assert property (@(posedge clk) disable iff (!rstn)
      u_dut.u_partition_mb.u_NV_NVDLA_cmac.u_reg.reg2dp_d0_op_en &&
      !(u_dut.u_partition_mb.u_NV_NVDLA_cmac.u_reg.dp2reg_done && u_dut.u_partition_mb.u_NV_NVDLA_cmac.u_reg.dp2reg_consumer == 1'b0) |=>
      u_dut.u_partition_mb.u_NV_NVDLA_cmac.u_reg.reg2dp_d0_op_en);
  cmac_b_bank1_enable_until_completion: assert property (@(posedge clk) disable iff (!rstn)
      u_dut.u_partition_mb.u_NV_NVDLA_cmac.u_reg.reg2dp_d1_op_en &&
      !(u_dut.u_partition_mb.u_NV_NVDLA_cmac.u_reg.dp2reg_done && u_dut.u_partition_mb.u_NV_NVDLA_cmac.u_reg.dp2reg_consumer == 1'b1) |=>
      u_dut.u_partition_mb.u_NV_NVDLA_cmac.u_reg.reg2dp_d1_op_en);

  // semantic_class:        reset-behaviour
  // semantic_domain:       architectural-state
  // evidence_origin:       external-document
  // evidence_locator:      hwarch.html, Ping-pong Synchronization / Programming sequence step 1
  // evidence_independence: true
  cmac_b_reset_idle: assert property (@(posedge clk)
      !rstn |=> !u_dut.u_partition_mb.u_NV_NVDLA_cmac.u_reg.reg2dp_d0_op_en &&
                 !u_dut.u_partition_mb.u_NV_NVDLA_cmac.u_reg.reg2dp_d1_op_en && !u_dut.u_partition_mb.u_NV_NVDLA_cmac.u_reg.dp2reg_consumer);

  // semantic_class:        state-transition
  // semantic_domain:       architectural-state
  // evidence_origin:       external-document
  // evidence_locator:      hwarch.html, Ping-pong Synchronization / Implementation and programming sequence
  // evidence_independence: true
  // Completion switches the datapath bank and releases its enable.
  cmac_b_consumer_advances_on_completion: assert property (@(posedge clk) disable iff (!rstn)
      u_dut.u_partition_mb.u_NV_NVDLA_cmac.u_reg.dp2reg_done |=>
      !$stable(u_dut.u_partition_mb.u_NV_NVDLA_cmac.u_reg.dp2reg_consumer));
  cmac_b_consumer_holds_without_completion: assert property (@(posedge clk) disable iff (!rstn)
      !u_dut.u_partition_mb.u_NV_NVDLA_cmac.u_reg.dp2reg_done |=>
      $stable(u_dut.u_partition_mb.u_NV_NVDLA_cmac.u_reg.dp2reg_consumer));
  cmac_b_bank0_completion_clears_enable: assert property (@(posedge clk) disable iff (!rstn)
      u_dut.u_partition_mb.u_NV_NVDLA_cmac.u_reg.reg2dp_d0_op_en && u_dut.u_partition_mb.u_NV_NVDLA_cmac.u_reg.dp2reg_done &&
      u_dut.u_partition_mb.u_NV_NVDLA_cmac.u_reg.dp2reg_consumer == 1'b0 |=> !u_dut.u_partition_mb.u_NV_NVDLA_cmac.u_reg.reg2dp_d0_op_en);
  cmac_b_bank1_completion_clears_enable: assert property (@(posedge clk) disable iff (!rstn)
      u_dut.u_partition_mb.u_NV_NVDLA_cmac.u_reg.reg2dp_d1_op_en && u_dut.u_partition_mb.u_NV_NVDLA_cmac.u_reg.dp2reg_done &&
      u_dut.u_partition_mb.u_NV_NVDLA_cmac.u_reg.dp2reg_consumer == 1'b1 |=> !u_dut.u_partition_mb.u_NV_NVDLA_cmac.u_reg.reg2dp_d1_op_en);

  // semantic_class:        register-readback
  // semantic_domain:       software-interface
  // evidence_origin:       design-declaration
  // evidence_locator:      hwarch.html, CMAC_B S_STATUS; nvdlav1 cmod/include/arnvdla.h, NVDLA_CMAC_B_S_STATUS_0
  // evidence_independence: false
  // Byte address 0x08000; check only defined readable bits.
  // Derive idle/running/pending from enables and consumer, not a status alias.
  cmac_b_s_status_readback: assert property (@(posedge clk) disable iff (!rstn)
      u_dut.u_partition_mb.u_NV_NVDLA_cmac.u_reg.reg_rd_en && u_dut.u_partition_mb.u_NV_NVDLA_cmac.u_reg.reg_offset[11:0] == 12'h000 |->
      (u_dut.u_partition_mb.u_NV_NVDLA_cmac.u_reg.reg_rd_data & 32'h00030003) ==
        {14'd0,
         (u_dut.u_partition_mb.u_NV_NVDLA_cmac.u_reg.reg2dp_d1_op_en ?
           (u_dut.u_partition_mb.u_NV_NVDLA_cmac.u_reg.dp2reg_consumer == 1'b1 ? 2'd1 : 2'd2) : 2'd0),
         14'd0,
         (u_dut.u_partition_mb.u_NV_NVDLA_cmac.u_reg.reg2dp_d0_op_en ?
           (u_dut.u_partition_mb.u_NV_NVDLA_cmac.u_reg.dp2reg_consumer == 1'b0 ? 2'd1 : 2'd2) : 2'd0)});

  // semantic_class:        register-readback
  // semantic_domain:       software-interface
  // evidence_origin:       design-declaration
  // evidence_locator:      hwarch.html, CMAC_B S_POINTER; nvdlav1 cmod/include/arnvdla.h, NVDLA_CMAC_B_S_POINTER_0
  // evidence_independence: false
  // Byte address 0x08004; check only defined readable bits.
  cmac_b_s_pointer_readback: assert property (@(posedge clk) disable iff (!rstn)
      u_dut.u_partition_mb.u_NV_NVDLA_cmac.u_reg.reg_rd_en && u_dut.u_partition_mb.u_NV_NVDLA_cmac.u_reg.reg_offset[11:0] == 12'h004 |->
      (u_dut.u_partition_mb.u_NV_NVDLA_cmac.u_reg.reg_rd_data & 32'h00010001) ==
        {15'd0,
         u_dut.u_partition_mb.u_NV_NVDLA_cmac.u_reg.dp2reg_consumer,
         15'd0,
         u_dut.u_partition_mb.u_NV_NVDLA_cmac.u_reg.reg2dp_producer});

  // semantic_class:        register-readback
  // semantic_domain:       software-interface
  // evidence_origin:       design-declaration
  // evidence_locator:      hwarch.html, CMAC_B D_OP_ENABLE; nvdlav1 cmod/include/arnvdla.h, NVDLA_CMAC_B_D_OP_ENABLE_0
  // evidence_independence: false
  // Byte address 0x08008; check only defined readable bits.
  // The CSB producer selects the readable bank, independently of the consumer.
  cmac_b_d_op_enable_readback: assert property (@(posedge clk) disable iff (!rstn)
      u_dut.u_partition_mb.u_NV_NVDLA_cmac.u_reg.reg_rd_en && u_dut.u_partition_mb.u_NV_NVDLA_cmac.u_reg.reg_offset[11:0] == 12'h008 |->
      (u_dut.u_partition_mb.u_NV_NVDLA_cmac.u_reg.reg_rd_data & 32'h00000001) ==
        {31'd0,
         (u_dut.u_partition_mb.u_NV_NVDLA_cmac.u_reg.reg2dp_producer ?
           u_dut.u_partition_mb.u_NV_NVDLA_cmac.u_reg.reg2dp_d1_op_en : u_dut.u_partition_mb.u_NV_NVDLA_cmac.u_reg.reg2dp_d0_op_en)});

  // semantic_class:        register-readback
  // semantic_domain:       software-interface
  // evidence_origin:       design-declaration
  // evidence_locator:      hwarch.html, CMAC_B D_MISC_CFG; nvdlav1 cmod/include/arnvdla.h, NVDLA_CMAC_B_D_MISC_CFG_0
  // evidence_independence: false
  // Byte address 0x0800c; check only defined readable bits.
  // The CSB producer selects the readable bank, independently of the consumer.
  cmac_b_d_misc_cfg_readback: assert property (@(posedge clk) disable iff (!rstn)
      u_dut.u_partition_mb.u_NV_NVDLA_cmac.u_reg.reg_rd_en && u_dut.u_partition_mb.u_NV_NVDLA_cmac.u_reg.reg_offset[11:0] == 12'h00c |->
      (u_dut.u_partition_mb.u_NV_NVDLA_cmac.u_reg.reg_rd_data & 32'h00003001) ==
        {18'd0,
         (u_dut.u_partition_mb.u_NV_NVDLA_cmac.u_reg.reg2dp_producer ?
           u_dut.u_partition_mb.u_NV_NVDLA_cmac.u_reg.reg2dp_d1_proc_precision : u_dut.u_partition_mb.u_NV_NVDLA_cmac.u_reg.reg2dp_d0_proc_precision),
         11'd0,
         (u_dut.u_partition_mb.u_NV_NVDLA_cmac.u_reg.reg2dp_producer ?
           u_dut.u_partition_mb.u_NV_NVDLA_cmac.u_reg.reg2dp_d1_conv_mode : u_dut.u_partition_mb.u_NV_NVDLA_cmac.u_reg.reg2dp_d0_conv_mode)});

  // semantic_class:        state-transition
  // semantic_domain:       architectural-state
  // evidence_origin:       external-document
  // evidence_locator:      hwarch.html, Ping-pong Synchronization / Implementation and programming sequence
  // evidence_independence: true
  // Completion switches the datapath bank and releases its enable.
  cacc_consumer_advances_on_completion: assert property (@(posedge clk) disable iff (!rstn)
      u_dut.u_partition_a.u_NV_NVDLA_cacc.u_regfile.dp2reg_done |=>
      !$stable(u_dut.u_partition_a.u_NV_NVDLA_cacc.u_regfile.dp2reg_consumer));
  cacc_consumer_holds_without_completion: assert property (@(posedge clk) disable iff (!rstn)
      !u_dut.u_partition_a.u_NV_NVDLA_cacc.u_regfile.dp2reg_done |=>
      $stable(u_dut.u_partition_a.u_NV_NVDLA_cacc.u_regfile.dp2reg_consumer));
  cacc_bank0_completion_clears_enable: assert property (@(posedge clk) disable iff (!rstn)
      u_dut.u_partition_a.u_NV_NVDLA_cacc.u_regfile.reg2dp_d0_op_en && u_dut.u_partition_a.u_NV_NVDLA_cacc.u_regfile.dp2reg_done &&
      u_dut.u_partition_a.u_NV_NVDLA_cacc.u_regfile.dp2reg_consumer == 1'b0 |=> !u_dut.u_partition_a.u_NV_NVDLA_cacc.u_regfile.reg2dp_d0_op_en);
  cacc_bank1_completion_clears_enable: assert property (@(posedge clk) disable iff (!rstn)
      u_dut.u_partition_a.u_NV_NVDLA_cacc.u_regfile.reg2dp_d1_op_en && u_dut.u_partition_a.u_NV_NVDLA_cacc.u_regfile.dp2reg_done &&
      u_dut.u_partition_a.u_NV_NVDLA_cacc.u_regfile.dp2reg_consumer == 1'b1 |=> !u_dut.u_partition_a.u_NV_NVDLA_cacc.u_regfile.reg2dp_d1_op_en);

  // semantic_class:        register-readback
  // semantic_domain:       software-interface
  // evidence_origin:       design-declaration
  // evidence_locator:      hwarch.html, CACC S_STATUS; nvdlav1 cmod/include/arnvdla.h, NVDLA_CACC_S_STATUS_0
  // evidence_independence: false
  // Byte address 0x09000; check only defined readable bits.
  // Derive idle/running/pending from enables and consumer, not a status alias.
  cacc_s_status_readback: assert property (@(posedge clk) disable iff (!rstn)
      u_dut.u_partition_a.u_NV_NVDLA_cacc.u_regfile.reg_rd_en && u_dut.u_partition_a.u_NV_NVDLA_cacc.u_regfile.reg_offset[11:0] == 12'h000 |->
      (u_dut.u_partition_a.u_NV_NVDLA_cacc.u_regfile.reg_rd_data & 32'h00030003) ==
        {14'd0,
         (u_dut.u_partition_a.u_NV_NVDLA_cacc.u_regfile.reg2dp_d1_op_en ?
           (u_dut.u_partition_a.u_NV_NVDLA_cacc.u_regfile.dp2reg_consumer == 1'b1 ? 2'd1 : 2'd2) : 2'd0),
         14'd0,
         (u_dut.u_partition_a.u_NV_NVDLA_cacc.u_regfile.reg2dp_d0_op_en ?
           (u_dut.u_partition_a.u_NV_NVDLA_cacc.u_regfile.dp2reg_consumer == 1'b0 ? 2'd1 : 2'd2) : 2'd0)});

  // semantic_class:        register-readback
  // semantic_domain:       software-interface
  // evidence_origin:       design-declaration
  // evidence_locator:      hwarch.html, CACC S_POINTER; nvdlav1 cmod/include/arnvdla.h, NVDLA_CACC_S_POINTER_0
  // evidence_independence: false
  // Byte address 0x09004; check only defined readable bits.
  cacc_s_pointer_readback: assert property (@(posedge clk) disable iff (!rstn)
      u_dut.u_partition_a.u_NV_NVDLA_cacc.u_regfile.reg_rd_en && u_dut.u_partition_a.u_NV_NVDLA_cacc.u_regfile.reg_offset[11:0] == 12'h004 |->
      (u_dut.u_partition_a.u_NV_NVDLA_cacc.u_regfile.reg_rd_data & 32'h00010001) ==
        {15'd0,
         u_dut.u_partition_a.u_NV_NVDLA_cacc.u_regfile.dp2reg_consumer,
         15'd0,
         u_dut.u_partition_a.u_NV_NVDLA_cacc.u_regfile.reg2dp_producer});

  // semantic_class:        register-readback
  // semantic_domain:       software-interface
  // evidence_origin:       design-declaration
  // evidence_locator:      hwarch.html, CACC D_OP_ENABLE; nvdlav1 cmod/include/arnvdla.h, NVDLA_CACC_D_OP_ENABLE_0
  // evidence_independence: false
  // Byte address 0x09008; check only defined readable bits.
  // The CSB producer selects the readable bank, independently of the consumer.
  cacc_d_op_enable_readback: assert property (@(posedge clk) disable iff (!rstn)
      u_dut.u_partition_a.u_NV_NVDLA_cacc.u_regfile.reg_rd_en && u_dut.u_partition_a.u_NV_NVDLA_cacc.u_regfile.reg_offset[11:0] == 12'h008 |->
      (u_dut.u_partition_a.u_NV_NVDLA_cacc.u_regfile.reg_rd_data & 32'h00000001) ==
        {31'd0,
         (u_dut.u_partition_a.u_NV_NVDLA_cacc.u_regfile.reg2dp_producer ?
           u_dut.u_partition_a.u_NV_NVDLA_cacc.u_regfile.reg2dp_d1_op_en : u_dut.u_partition_a.u_NV_NVDLA_cacc.u_regfile.reg2dp_d0_op_en)});

  // semantic_class:        register-readback
  // semantic_domain:       software-interface
  // evidence_origin:       design-declaration
  // evidence_locator:      hwarch.html, CACC D_MISC_CFG; nvdlav1 cmod/include/arnvdla.h, NVDLA_CACC_D_MISC_CFG_0
  // evidence_independence: false
  // Byte address 0x0900c; check only defined readable bits.
  // The CSB producer selects the readable bank, independently of the consumer.
  cacc_d_misc_cfg_readback: assert property (@(posedge clk) disable iff (!rstn)
      u_dut.u_partition_a.u_NV_NVDLA_cacc.u_regfile.reg_rd_en && u_dut.u_partition_a.u_NV_NVDLA_cacc.u_regfile.reg_offset[11:0] == 12'h00c |->
      (u_dut.u_partition_a.u_NV_NVDLA_cacc.u_regfile.reg_rd_data & 32'h00003001) ==
        {18'd0,
         (u_dut.u_partition_a.u_NV_NVDLA_cacc.u_regfile.reg2dp_producer ?
           u_dut.u_partition_a.u_NV_NVDLA_cacc.u_regfile.reg2dp_d1_proc_precision : u_dut.u_partition_a.u_NV_NVDLA_cacc.u_regfile.reg2dp_d0_proc_precision),
         11'd0,
         (u_dut.u_partition_a.u_NV_NVDLA_cacc.u_regfile.reg2dp_producer ?
           u_dut.u_partition_a.u_NV_NVDLA_cacc.u_regfile.reg2dp_d1_conv_mode : u_dut.u_partition_a.u_NV_NVDLA_cacc.u_regfile.reg2dp_d0_conv_mode)});

  // semantic_class:        register-readback
  // semantic_domain:       software-interface
  // evidence_origin:       design-declaration
  // evidence_locator:      hwarch.html, CACC D_DATAOUT_SIZE_0; nvdlav1 cmod/include/arnvdla.h, NVDLA_CACC_D_DATAOUT_SIZE_0_0
  // evidence_independence: false
  // Byte address 0x09010; check only defined readable bits.
  // The CSB producer selects the readable bank, independently of the consumer.
  cacc_d_dataout_size_0_readback: assert property (@(posedge clk) disable iff (!rstn)
      u_dut.u_partition_a.u_NV_NVDLA_cacc.u_regfile.reg_rd_en && u_dut.u_partition_a.u_NV_NVDLA_cacc.u_regfile.reg_offset[11:0] == 12'h010 |->
      (u_dut.u_partition_a.u_NV_NVDLA_cacc.u_regfile.reg_rd_data & 32'h1fff1fff) ==
        {3'd0,
         (u_dut.u_partition_a.u_NV_NVDLA_cacc.u_regfile.reg2dp_producer ?
           u_dut.u_partition_a.u_NV_NVDLA_cacc.u_regfile.reg2dp_d1_dataout_height : u_dut.u_partition_a.u_NV_NVDLA_cacc.u_regfile.reg2dp_d0_dataout_height),
         3'd0,
         (u_dut.u_partition_a.u_NV_NVDLA_cacc.u_regfile.reg2dp_producer ?
           u_dut.u_partition_a.u_NV_NVDLA_cacc.u_regfile.reg2dp_d1_dataout_width : u_dut.u_partition_a.u_NV_NVDLA_cacc.u_regfile.reg2dp_d0_dataout_width)});

  // semantic_class:        register-readback
  // semantic_domain:       software-interface
  // evidence_origin:       design-declaration
  // evidence_locator:      hwarch.html, CACC D_DATAOUT_SIZE_1; nvdlav1 cmod/include/arnvdla.h, NVDLA_CACC_D_DATAOUT_SIZE_1_0
  // evidence_independence: false
  // Byte address 0x09014; check only defined readable bits.
  // The CSB producer selects the readable bank, independently of the consumer.
  cacc_d_dataout_size_1_readback: assert property (@(posedge clk) disable iff (!rstn)
      u_dut.u_partition_a.u_NV_NVDLA_cacc.u_regfile.reg_rd_en && u_dut.u_partition_a.u_NV_NVDLA_cacc.u_regfile.reg_offset[11:0] == 12'h014 |->
      (u_dut.u_partition_a.u_NV_NVDLA_cacc.u_regfile.reg_rd_data & 32'h00001fff) ==
        {19'd0,
         (u_dut.u_partition_a.u_NV_NVDLA_cacc.u_regfile.reg2dp_producer ?
           u_dut.u_partition_a.u_NV_NVDLA_cacc.u_regfile.reg2dp_d1_dataout_channel : u_dut.u_partition_a.u_NV_NVDLA_cacc.u_regfile.reg2dp_d0_dataout_channel)});

  // semantic_class:        register-readback
  // semantic_domain:       software-interface
  // evidence_origin:       design-declaration
  // evidence_locator:      hwarch.html, CACC D_CLIP_CFG; nvdlav1 cmod/include/arnvdla.h, NVDLA_CACC_D_CLIP_CFG_0
  // evidence_independence: false
  // Byte address 0x0902c; check only defined readable bits.
  // The CSB producer selects the readable bank, independently of the consumer.
  cacc_d_clip_cfg_readback: assert property (@(posedge clk) disable iff (!rstn)
      u_dut.u_partition_a.u_NV_NVDLA_cacc.u_regfile.reg_rd_en && u_dut.u_partition_a.u_NV_NVDLA_cacc.u_regfile.reg_offset[11:0] == 12'h02c |->
      (u_dut.u_partition_a.u_NV_NVDLA_cacc.u_regfile.reg_rd_data & 32'h0000001f) ==
        {27'd0,
         (u_dut.u_partition_a.u_NV_NVDLA_cacc.u_regfile.reg2dp_producer ?
           u_dut.u_partition_a.u_NV_NVDLA_cacc.u_regfile.reg2dp_d1_clip_truncate : u_dut.u_partition_a.u_NV_NVDLA_cacc.u_regfile.reg2dp_d0_clip_truncate)});

  // semantic_class:        configuration-lock
  // semantic_domain:       architectural-state
  // evidence_origin:       external-document
  // evidence_locator:      hwarch.html, Ping-pong Synchronization / Implementation
  // evidence_independence: true
  // Both independently programmable banks reject updates while enabled.
  sdp_rdma_bank0_configuration_locked: assert property (@(posedge clk) disable iff (!rstn)
      u_dut.u_partition_p.u_NV_NVDLA_sdp.u_rdma.u_reg.reg2dp_d0_op_en |=>
      $stable({u_dut.u_partition_p.u_NV_NVDLA_sdp.u_rdma.u_reg.reg2dp_d0_width,
               u_dut.u_partition_p.u_NV_NVDLA_sdp.u_rdma.u_reg.reg2dp_d0_height,
               u_dut.u_partition_p.u_NV_NVDLA_sdp.u_rdma.u_reg.reg2dp_d0_channel,
               u_dut.u_partition_p.u_NV_NVDLA_sdp.u_rdma.u_reg.reg2dp_d0_in_precision,
               u_dut.u_partition_p.u_NV_NVDLA_sdp.u_rdma.u_reg.reg2dp_d0_proc_precision}));
  sdp_rdma_bank1_configuration_locked: assert property (@(posedge clk) disable iff (!rstn)
      u_dut.u_partition_p.u_NV_NVDLA_sdp.u_rdma.u_reg.reg2dp_d1_op_en |=>
      $stable({u_dut.u_partition_p.u_NV_NVDLA_sdp.u_rdma.u_reg.reg2dp_d1_width,
               u_dut.u_partition_p.u_NV_NVDLA_sdp.u_rdma.u_reg.reg2dp_d1_height,
               u_dut.u_partition_p.u_NV_NVDLA_sdp.u_rdma.u_reg.reg2dp_d1_channel,
               u_dut.u_partition_p.u_NV_NVDLA_sdp.u_rdma.u_reg.reg2dp_d1_in_precision,
               u_dut.u_partition_p.u_NV_NVDLA_sdp.u_rdma.u_reg.reg2dp_d1_proc_precision}));

  // semantic_class:        state-transition
  // semantic_domain:       architectural-state
  // evidence_origin:       external-document
  // evidence_locator:      hwarch.html, Ping-pong Synchronization / Implementation
  // evidence_independence: true
  sdp_rdma_bank0_enable_until_completion: assert property (@(posedge clk) disable iff (!rstn)
      u_dut.u_partition_p.u_NV_NVDLA_sdp.u_rdma.u_reg.reg2dp_d0_op_en &&
      !(u_dut.u_partition_p.u_NV_NVDLA_sdp.u_rdma.u_reg.dp2reg_done && u_dut.u_partition_p.u_NV_NVDLA_sdp.u_rdma.u_reg.dp2reg_consumer == 1'b0) |=>
      u_dut.u_partition_p.u_NV_NVDLA_sdp.u_rdma.u_reg.reg2dp_d0_op_en);
  sdp_rdma_bank1_enable_until_completion: assert property (@(posedge clk) disable iff (!rstn)
      u_dut.u_partition_p.u_NV_NVDLA_sdp.u_rdma.u_reg.reg2dp_d1_op_en &&
      !(u_dut.u_partition_p.u_NV_NVDLA_sdp.u_rdma.u_reg.dp2reg_done && u_dut.u_partition_p.u_NV_NVDLA_sdp.u_rdma.u_reg.dp2reg_consumer == 1'b1) |=>
      u_dut.u_partition_p.u_NV_NVDLA_sdp.u_rdma.u_reg.reg2dp_d1_op_en);

  // semantic_class:        reset-behaviour
  // semantic_domain:       architectural-state
  // evidence_origin:       external-document
  // evidence_locator:      hwarch.html, Ping-pong Synchronization / Programming sequence step 1
  // evidence_independence: true
  sdp_rdma_reset_idle: assert property (@(posedge clk)
      !rstn |=> !u_dut.u_partition_p.u_NV_NVDLA_sdp.u_rdma.u_reg.reg2dp_d0_op_en &&
                 !u_dut.u_partition_p.u_NV_NVDLA_sdp.u_rdma.u_reg.reg2dp_d1_op_en && !u_dut.u_partition_p.u_NV_NVDLA_sdp.u_rdma.u_reg.dp2reg_consumer);

  // semantic_class:        state-transition
  // semantic_domain:       architectural-state
  // evidence_origin:       external-document
  // evidence_locator:      hwarch.html, Ping-pong Synchronization / Implementation and programming sequence
  // evidence_independence: true
  // Completion switches the datapath bank and releases its enable.
  sdp_rdma_consumer_advances_on_completion: assert property (@(posedge clk) disable iff (!rstn)
      u_dut.u_partition_p.u_NV_NVDLA_sdp.u_rdma.u_reg.dp2reg_done |=>
      !$stable(u_dut.u_partition_p.u_NV_NVDLA_sdp.u_rdma.u_reg.dp2reg_consumer));
  sdp_rdma_consumer_holds_without_completion: assert property (@(posedge clk) disable iff (!rstn)
      !u_dut.u_partition_p.u_NV_NVDLA_sdp.u_rdma.u_reg.dp2reg_done |=>
      $stable(u_dut.u_partition_p.u_NV_NVDLA_sdp.u_rdma.u_reg.dp2reg_consumer));
  sdp_rdma_bank0_completion_clears_enable: assert property (@(posedge clk) disable iff (!rstn)
      u_dut.u_partition_p.u_NV_NVDLA_sdp.u_rdma.u_reg.reg2dp_d0_op_en && u_dut.u_partition_p.u_NV_NVDLA_sdp.u_rdma.u_reg.dp2reg_done &&
      u_dut.u_partition_p.u_NV_NVDLA_sdp.u_rdma.u_reg.dp2reg_consumer == 1'b0 |=> !u_dut.u_partition_p.u_NV_NVDLA_sdp.u_rdma.u_reg.reg2dp_d0_op_en);
  sdp_rdma_bank1_completion_clears_enable: assert property (@(posedge clk) disable iff (!rstn)
      u_dut.u_partition_p.u_NV_NVDLA_sdp.u_rdma.u_reg.reg2dp_d1_op_en && u_dut.u_partition_p.u_NV_NVDLA_sdp.u_rdma.u_reg.dp2reg_done &&
      u_dut.u_partition_p.u_NV_NVDLA_sdp.u_rdma.u_reg.dp2reg_consumer == 1'b1 |=> !u_dut.u_partition_p.u_NV_NVDLA_sdp.u_rdma.u_reg.reg2dp_d1_op_en);

  // semantic_class:        register-readback
  // semantic_domain:       software-interface
  // evidence_origin:       design-declaration
  // evidence_locator:      hwarch.html, SDP_RDMA S_STATUS; nvdlav1 cmod/include/arnvdla.h, NVDLA_SDP_RDMA_S_STATUS_0
  // evidence_independence: false
  // Byte address 0x0a000; check only defined readable bits.
  // Derive idle/running/pending from enables and consumer, not a status alias.
  sdp_rdma_s_status_readback: assert property (@(posedge clk) disable iff (!rstn)
      u_dut.u_partition_p.u_NV_NVDLA_sdp.u_rdma.u_reg.reg_rd_en && u_dut.u_partition_p.u_NV_NVDLA_sdp.u_rdma.u_reg.reg_offset[11:0] == 12'h000 |->
      (u_dut.u_partition_p.u_NV_NVDLA_sdp.u_rdma.u_reg.reg_rd_data & 32'h00030003) ==
        {14'd0,
         (u_dut.u_partition_p.u_NV_NVDLA_sdp.u_rdma.u_reg.reg2dp_d1_op_en ?
           (u_dut.u_partition_p.u_NV_NVDLA_sdp.u_rdma.u_reg.dp2reg_consumer == 1'b1 ? 2'd1 : 2'd2) : 2'd0),
         14'd0,
         (u_dut.u_partition_p.u_NV_NVDLA_sdp.u_rdma.u_reg.reg2dp_d0_op_en ?
           (u_dut.u_partition_p.u_NV_NVDLA_sdp.u_rdma.u_reg.dp2reg_consumer == 1'b0 ? 2'd1 : 2'd2) : 2'd0)});

  // semantic_class:        register-readback
  // semantic_domain:       software-interface
  // evidence_origin:       design-declaration
  // evidence_locator:      hwarch.html, SDP_RDMA S_POINTER; nvdlav1 cmod/include/arnvdla.h, NVDLA_SDP_RDMA_S_POINTER_0
  // evidence_independence: false
  // Byte address 0x0a004; check only defined readable bits.
  sdp_rdma_s_pointer_readback: assert property (@(posedge clk) disable iff (!rstn)
      u_dut.u_partition_p.u_NV_NVDLA_sdp.u_rdma.u_reg.reg_rd_en && u_dut.u_partition_p.u_NV_NVDLA_sdp.u_rdma.u_reg.reg_offset[11:0] == 12'h004 |->
      (u_dut.u_partition_p.u_NV_NVDLA_sdp.u_rdma.u_reg.reg_rd_data & 32'h00010001) ==
        {15'd0,
         u_dut.u_partition_p.u_NV_NVDLA_sdp.u_rdma.u_reg.dp2reg_consumer,
         15'd0,
         u_dut.u_partition_p.u_NV_NVDLA_sdp.u_rdma.u_reg.reg2dp_producer});

  // semantic_class:        register-readback
  // semantic_domain:       software-interface
  // evidence_origin:       design-declaration
  // evidence_locator:      hwarch.html, SDP_RDMA D_OP_ENABLE; nvdlav1 cmod/include/arnvdla.h, NVDLA_SDP_RDMA_D_OP_ENABLE_0
  // evidence_independence: false
  // Byte address 0x0a008; check only defined readable bits.
  // The CSB producer selects the readable bank, independently of the consumer.
  sdp_rdma_d_op_enable_readback: assert property (@(posedge clk) disable iff (!rstn)
      u_dut.u_partition_p.u_NV_NVDLA_sdp.u_rdma.u_reg.reg_rd_en && u_dut.u_partition_p.u_NV_NVDLA_sdp.u_rdma.u_reg.reg_offset[11:0] == 12'h008 |->
      (u_dut.u_partition_p.u_NV_NVDLA_sdp.u_rdma.u_reg.reg_rd_data & 32'h00000001) ==
        {31'd0,
         (u_dut.u_partition_p.u_NV_NVDLA_sdp.u_rdma.u_reg.reg2dp_producer ?
           u_dut.u_partition_p.u_NV_NVDLA_sdp.u_rdma.u_reg.reg2dp_d1_op_en : u_dut.u_partition_p.u_NV_NVDLA_sdp.u_rdma.u_reg.reg2dp_d0_op_en)});

  // semantic_class:        register-readback
  // semantic_domain:       software-interface
  // evidence_origin:       design-declaration
  // evidence_locator:      hwarch.html, SDP_RDMA D_DATA_CUBE_WIDTH; nvdlav1 cmod/include/arnvdla.h, NVDLA_SDP_RDMA_D_DATA_CUBE_WIDTH_0
  // evidence_independence: false
  // Byte address 0x0a00c; check only defined readable bits.
  // The CSB producer selects the readable bank, independently of the consumer.
  sdp_rdma_d_data_cube_width_readback: assert property (@(posedge clk) disable iff (!rstn)
      u_dut.u_partition_p.u_NV_NVDLA_sdp.u_rdma.u_reg.reg_rd_en && u_dut.u_partition_p.u_NV_NVDLA_sdp.u_rdma.u_reg.reg_offset[11:0] == 12'h00c |->
      (u_dut.u_partition_p.u_NV_NVDLA_sdp.u_rdma.u_reg.reg_rd_data & 32'h00001fff) ==
        {19'd0,
         (u_dut.u_partition_p.u_NV_NVDLA_sdp.u_rdma.u_reg.reg2dp_producer ?
           u_dut.u_partition_p.u_NV_NVDLA_sdp.u_rdma.u_reg.reg2dp_d1_width : u_dut.u_partition_p.u_NV_NVDLA_sdp.u_rdma.u_reg.reg2dp_d0_width)});

  // semantic_class:        register-readback
  // semantic_domain:       software-interface
  // evidence_origin:       design-declaration
  // evidence_locator:      hwarch.html, SDP_RDMA D_DATA_CUBE_HEIGHT; nvdlav1 cmod/include/arnvdla.h, NVDLA_SDP_RDMA_D_DATA_CUBE_HEIGHT_0
  // evidence_independence: false
  // Byte address 0x0a010; check only defined readable bits.
  // The CSB producer selects the readable bank, independently of the consumer.
  sdp_rdma_d_data_cube_height_readback: assert property (@(posedge clk) disable iff (!rstn)
      u_dut.u_partition_p.u_NV_NVDLA_sdp.u_rdma.u_reg.reg_rd_en && u_dut.u_partition_p.u_NV_NVDLA_sdp.u_rdma.u_reg.reg_offset[11:0] == 12'h010 |->
      (u_dut.u_partition_p.u_NV_NVDLA_sdp.u_rdma.u_reg.reg_rd_data & 32'h00001fff) ==
        {19'd0,
         (u_dut.u_partition_p.u_NV_NVDLA_sdp.u_rdma.u_reg.reg2dp_producer ?
           u_dut.u_partition_p.u_NV_NVDLA_sdp.u_rdma.u_reg.reg2dp_d1_height : u_dut.u_partition_p.u_NV_NVDLA_sdp.u_rdma.u_reg.reg2dp_d0_height)});

  // semantic_class:        register-readback
  // semantic_domain:       software-interface
  // evidence_origin:       design-declaration
  // evidence_locator:      hwarch.html, SDP_RDMA D_DATA_CUBE_CHANNEL; nvdlav1 cmod/include/arnvdla.h, NVDLA_SDP_RDMA_D_DATA_CUBE_CHANNEL_0
  // evidence_independence: false
  // Byte address 0x0a014; check only defined readable bits.
  // The CSB producer selects the readable bank, independently of the consumer.
  sdp_rdma_d_data_cube_channel_readback: assert property (@(posedge clk) disable iff (!rstn)
      u_dut.u_partition_p.u_NV_NVDLA_sdp.u_rdma.u_reg.reg_rd_en && u_dut.u_partition_p.u_NV_NVDLA_sdp.u_rdma.u_reg.reg_offset[11:0] == 12'h014 |->
      (u_dut.u_partition_p.u_NV_NVDLA_sdp.u_rdma.u_reg.reg_rd_data & 32'h00001fff) ==
        {19'd0,
         (u_dut.u_partition_p.u_NV_NVDLA_sdp.u_rdma.u_reg.reg2dp_producer ?
           u_dut.u_partition_p.u_NV_NVDLA_sdp.u_rdma.u_reg.reg2dp_d1_channel : u_dut.u_partition_p.u_NV_NVDLA_sdp.u_rdma.u_reg.reg2dp_d0_channel)});

  // semantic_class:        register-readback
  // semantic_domain:       software-interface
  // evidence_origin:       design-declaration
  // evidence_locator:      hwarch.html, SDP_RDMA D_FEATURE_MODE_CFG; nvdlav1 cmod/include/arnvdla.h, NVDLA_SDP_RDMA_D_FEATURE_MODE_CFG_0
  // evidence_independence: false
  // Byte address 0x0a070; check only defined readable bits.
  // The CSB producer selects the readable bank, independently of the consumer.
  sdp_rdma_d_feature_mode_cfg_readback: assert property (@(posedge clk) disable iff (!rstn)
      u_dut.u_partition_p.u_NV_NVDLA_sdp.u_rdma.u_reg.reg_rd_en && u_dut.u_partition_p.u_NV_NVDLA_sdp.u_rdma.u_reg.reg_offset[11:0] == 12'h070 |->
      (u_dut.u_partition_p.u_NV_NVDLA_sdp.u_rdma.u_reg.reg_rd_data & 32'h00001fff) ==
        {19'd0,
         (u_dut.u_partition_p.u_NV_NVDLA_sdp.u_rdma.u_reg.reg2dp_producer ?
           u_dut.u_partition_p.u_NV_NVDLA_sdp.u_rdma.u_reg.reg2dp_d1_batch_number : u_dut.u_partition_p.u_NV_NVDLA_sdp.u_rdma.u_reg.reg2dp_d0_batch_number),
         (u_dut.u_partition_p.u_NV_NVDLA_sdp.u_rdma.u_reg.reg2dp_producer ?
           u_dut.u_partition_p.u_NV_NVDLA_sdp.u_rdma.u_reg.reg2dp_d1_out_precision : u_dut.u_partition_p.u_NV_NVDLA_sdp.u_rdma.u_reg.reg2dp_d0_out_precision),
         (u_dut.u_partition_p.u_NV_NVDLA_sdp.u_rdma.u_reg.reg2dp_producer ?
           u_dut.u_partition_p.u_NV_NVDLA_sdp.u_rdma.u_reg.reg2dp_d1_proc_precision : u_dut.u_partition_p.u_NV_NVDLA_sdp.u_rdma.u_reg.reg2dp_d0_proc_precision),
         (u_dut.u_partition_p.u_NV_NVDLA_sdp.u_rdma.u_reg.reg2dp_producer ?
           u_dut.u_partition_p.u_NV_NVDLA_sdp.u_rdma.u_reg.reg2dp_d1_in_precision : u_dut.u_partition_p.u_NV_NVDLA_sdp.u_rdma.u_reg.reg2dp_d0_in_precision),
         (u_dut.u_partition_p.u_NV_NVDLA_sdp.u_rdma.u_reg.reg2dp_producer ?
           u_dut.u_partition_p.u_NV_NVDLA_sdp.u_rdma.u_reg.reg2dp_d1_winograd : u_dut.u_partition_p.u_NV_NVDLA_sdp.u_rdma.u_reg.reg2dp_d0_winograd),
         (u_dut.u_partition_p.u_NV_NVDLA_sdp.u_rdma.u_reg.reg2dp_producer ?
           u_dut.u_partition_p.u_NV_NVDLA_sdp.u_rdma.u_reg.reg2dp_d1_flying_mode : u_dut.u_partition_p.u_NV_NVDLA_sdp.u_rdma.u_reg.reg2dp_d0_flying_mode)});

  // semantic_class:        state-transition
  // semantic_domain:       architectural-state
  // evidence_origin:       external-document
  // evidence_locator:      hwarch.html, Ping-pong Synchronization / Implementation and programming sequence
  // evidence_independence: true
  // Completion switches the datapath bank and releases its enable.
  sdp_consumer_advances_on_completion: assert property (@(posedge clk) disable iff (!rstn)
      u_dut.u_partition_p.u_NV_NVDLA_sdp.u_reg.dp2reg_done |=>
      !$stable(u_dut.u_partition_p.u_NV_NVDLA_sdp.u_reg.dp2reg_consumer));
  sdp_consumer_holds_without_completion: assert property (@(posedge clk) disable iff (!rstn)
      !u_dut.u_partition_p.u_NV_NVDLA_sdp.u_reg.dp2reg_done |=>
      $stable(u_dut.u_partition_p.u_NV_NVDLA_sdp.u_reg.dp2reg_consumer));
  sdp_bank0_completion_clears_enable: assert property (@(posedge clk) disable iff (!rstn)
      u_dut.u_partition_p.u_NV_NVDLA_sdp.u_reg.reg2dp_d0_op_en && u_dut.u_partition_p.u_NV_NVDLA_sdp.u_reg.dp2reg_done &&
      u_dut.u_partition_p.u_NV_NVDLA_sdp.u_reg.dp2reg_consumer == 1'b0 |=> !u_dut.u_partition_p.u_NV_NVDLA_sdp.u_reg.reg2dp_d0_op_en);
  sdp_bank1_completion_clears_enable: assert property (@(posedge clk) disable iff (!rstn)
      u_dut.u_partition_p.u_NV_NVDLA_sdp.u_reg.reg2dp_d1_op_en && u_dut.u_partition_p.u_NV_NVDLA_sdp.u_reg.dp2reg_done &&
      u_dut.u_partition_p.u_NV_NVDLA_sdp.u_reg.dp2reg_consumer == 1'b1 |=> !u_dut.u_partition_p.u_NV_NVDLA_sdp.u_reg.reg2dp_d1_op_en);

  // semantic_class:        register-readback
  // semantic_domain:       software-interface
  // evidence_origin:       design-declaration
  // evidence_locator:      hwarch.html, SDP S_STATUS; nvdlav1 cmod/include/arnvdla.h, NVDLA_SDP_S_STATUS_0
  // evidence_independence: false
  // Byte address 0x0b000; check only defined readable bits.
  // Derive idle/running/pending from enables and consumer, not a status alias.
  sdp_s_status_readback: assert property (@(posedge clk) disable iff (!rstn)
      u_dut.u_partition_p.u_NV_NVDLA_sdp.u_reg.reg_rd_en && u_dut.u_partition_p.u_NV_NVDLA_sdp.u_reg.reg_offset[11:0] == 12'h000 |->
      (u_dut.u_partition_p.u_NV_NVDLA_sdp.u_reg.reg_rd_data & 32'h00030003) ==
        {14'd0,
         (u_dut.u_partition_p.u_NV_NVDLA_sdp.u_reg.reg2dp_d1_op_en ?
           (u_dut.u_partition_p.u_NV_NVDLA_sdp.u_reg.dp2reg_consumer == 1'b1 ? 2'd1 : 2'd2) : 2'd0),
         14'd0,
         (u_dut.u_partition_p.u_NV_NVDLA_sdp.u_reg.reg2dp_d0_op_en ?
           (u_dut.u_partition_p.u_NV_NVDLA_sdp.u_reg.dp2reg_consumer == 1'b0 ? 2'd1 : 2'd2) : 2'd0)});

  // semantic_class:        register-readback
  // semantic_domain:       software-interface
  // evidence_origin:       design-declaration
  // evidence_locator:      hwarch.html, SDP S_POINTER; nvdlav1 cmod/include/arnvdla.h, NVDLA_SDP_S_POINTER_0
  // evidence_independence: false
  // Byte address 0x0b004; check only defined readable bits.
  sdp_s_pointer_readback: assert property (@(posedge clk) disable iff (!rstn)
      u_dut.u_partition_p.u_NV_NVDLA_sdp.u_reg.reg_rd_en && u_dut.u_partition_p.u_NV_NVDLA_sdp.u_reg.reg_offset[11:0] == 12'h004 |->
      (u_dut.u_partition_p.u_NV_NVDLA_sdp.u_reg.reg_rd_data & 32'h00010001) ==
        {15'd0,
         u_dut.u_partition_p.u_NV_NVDLA_sdp.u_reg.dp2reg_consumer,
         15'd0,
         u_dut.u_partition_p.u_NV_NVDLA_sdp.u_reg.reg2dp_producer});

  // semantic_class:        register-readback
  // semantic_domain:       software-interface
  // evidence_origin:       design-declaration
  // evidence_locator:      hwarch.html, SDP D_OP_ENABLE; nvdlav1 cmod/include/arnvdla.h, NVDLA_SDP_D_OP_ENABLE_0
  // evidence_independence: false
  // Byte address 0x0b038; check only defined readable bits.
  // The CSB producer selects the readable bank, independently of the consumer.
  sdp_d_op_enable_readback: assert property (@(posedge clk) disable iff (!rstn)
      u_dut.u_partition_p.u_NV_NVDLA_sdp.u_reg.reg_rd_en && u_dut.u_partition_p.u_NV_NVDLA_sdp.u_reg.reg_offset[11:0] == 12'h038 |->
      (u_dut.u_partition_p.u_NV_NVDLA_sdp.u_reg.reg_rd_data & 32'h00000001) ==
        {31'd0,
         (u_dut.u_partition_p.u_NV_NVDLA_sdp.u_reg.reg2dp_producer ?
           u_dut.u_partition_p.u_NV_NVDLA_sdp.u_reg.reg2dp_d1_op_en : u_dut.u_partition_p.u_NV_NVDLA_sdp.u_reg.reg2dp_d0_op_en)});

  // semantic_class:        register-readback
  // semantic_domain:       software-interface
  // evidence_origin:       design-declaration
  // evidence_locator:      hwarch.html, SDP D_DATA_CUBE_WIDTH; nvdlav1 cmod/include/arnvdla.h, NVDLA_SDP_D_DATA_CUBE_WIDTH_0
  // evidence_independence: false
  // Byte address 0x0b03c; check only defined readable bits.
  // The CSB producer selects the readable bank, independently of the consumer.
  sdp_d_data_cube_width_readback: assert property (@(posedge clk) disable iff (!rstn)
      u_dut.u_partition_p.u_NV_NVDLA_sdp.u_reg.reg_rd_en && u_dut.u_partition_p.u_NV_NVDLA_sdp.u_reg.reg_offset[11:0] == 12'h03c |->
      (u_dut.u_partition_p.u_NV_NVDLA_sdp.u_reg.reg_rd_data & 32'h00001fff) ==
        {19'd0,
         (u_dut.u_partition_p.u_NV_NVDLA_sdp.u_reg.reg2dp_producer ?
           u_dut.u_partition_p.u_NV_NVDLA_sdp.u_reg.reg2dp_d1_width : u_dut.u_partition_p.u_NV_NVDLA_sdp.u_reg.reg2dp_d0_width)});

  // semantic_class:        register-readback
  // semantic_domain:       software-interface
  // evidence_origin:       design-declaration
  // evidence_locator:      hwarch.html, SDP D_DATA_CUBE_HEIGHT; nvdlav1 cmod/include/arnvdla.h, NVDLA_SDP_D_DATA_CUBE_HEIGHT_0
  // evidence_independence: false
  // Byte address 0x0b040; check only defined readable bits.
  // The CSB producer selects the readable bank, independently of the consumer.
  sdp_d_data_cube_height_readback: assert property (@(posedge clk) disable iff (!rstn)
      u_dut.u_partition_p.u_NV_NVDLA_sdp.u_reg.reg_rd_en && u_dut.u_partition_p.u_NV_NVDLA_sdp.u_reg.reg_offset[11:0] == 12'h040 |->
      (u_dut.u_partition_p.u_NV_NVDLA_sdp.u_reg.reg_rd_data & 32'h00001fff) ==
        {19'd0,
         (u_dut.u_partition_p.u_NV_NVDLA_sdp.u_reg.reg2dp_producer ?
           u_dut.u_partition_p.u_NV_NVDLA_sdp.u_reg.reg2dp_d1_height : u_dut.u_partition_p.u_NV_NVDLA_sdp.u_reg.reg2dp_d0_height)});

  // semantic_class:        register-readback
  // semantic_domain:       software-interface
  // evidence_origin:       design-declaration
  // evidence_locator:      hwarch.html, SDP D_DATA_CUBE_CHANNEL; nvdlav1 cmod/include/arnvdla.h, NVDLA_SDP_D_DATA_CUBE_CHANNEL_0
  // evidence_independence: false
  // Byte address 0x0b044; check only defined readable bits.
  // The CSB producer selects the readable bank, independently of the consumer.
  sdp_d_data_cube_channel_readback: assert property (@(posedge clk) disable iff (!rstn)
      u_dut.u_partition_p.u_NV_NVDLA_sdp.u_reg.reg_rd_en && u_dut.u_partition_p.u_NV_NVDLA_sdp.u_reg.reg_offset[11:0] == 12'h044 |->
      (u_dut.u_partition_p.u_NV_NVDLA_sdp.u_reg.reg_rd_data & 32'h00001fff) ==
        {19'd0,
         (u_dut.u_partition_p.u_NV_NVDLA_sdp.u_reg.reg2dp_producer ?
           u_dut.u_partition_p.u_NV_NVDLA_sdp.u_reg.reg2dp_d1_channel : u_dut.u_partition_p.u_NV_NVDLA_sdp.u_reg.reg2dp_d0_channel)});

  // semantic_class:        register-readback
  // semantic_domain:       software-interface
  // evidence_origin:       design-declaration
  // evidence_locator:      hwarch.html, SDP D_FEATURE_MODE_CFG; nvdlav1 cmod/include/arnvdla.h, NVDLA_SDP_D_FEATURE_MODE_CFG_0
  // evidence_independence: false
  // Byte address 0x0b0b0; check only defined readable bits.
  // The CSB producer selects the readable bank, independently of the consumer.
  sdp_d_feature_mode_cfg_readback: assert property (@(posedge clk) disable iff (!rstn)
      u_dut.u_partition_p.u_NV_NVDLA_sdp.u_reg.reg_rd_en && u_dut.u_partition_p.u_NV_NVDLA_sdp.u_reg.reg_offset[11:0] == 12'h0b0 |->
      (u_dut.u_partition_p.u_NV_NVDLA_sdp.u_reg.reg_rd_data & 32'h00001f0f) ==
        {19'd0,
         (u_dut.u_partition_p.u_NV_NVDLA_sdp.u_reg.reg2dp_producer ?
           u_dut.u_partition_p.u_NV_NVDLA_sdp.u_reg.reg2dp_d1_batch_number : u_dut.u_partition_p.u_NV_NVDLA_sdp.u_reg.reg2dp_d0_batch_number),
         4'd0,
         (u_dut.u_partition_p.u_NV_NVDLA_sdp.u_reg.reg2dp_producer ?
           u_dut.u_partition_p.u_NV_NVDLA_sdp.u_reg.reg2dp_d1_nan_to_zero : u_dut.u_partition_p.u_NV_NVDLA_sdp.u_reg.reg2dp_d0_nan_to_zero),
         (u_dut.u_partition_p.u_NV_NVDLA_sdp.u_reg.reg2dp_producer ?
           u_dut.u_partition_p.u_NV_NVDLA_sdp.u_reg.reg2dp_d1_winograd : u_dut.u_partition_p.u_NV_NVDLA_sdp.u_reg.reg2dp_d0_winograd),
         (u_dut.u_partition_p.u_NV_NVDLA_sdp.u_reg.reg2dp_producer ?
           u_dut.u_partition_p.u_NV_NVDLA_sdp.u_reg.reg2dp_d1_output_dst : u_dut.u_partition_p.u_NV_NVDLA_sdp.u_reg.reg2dp_d0_output_dst),
         (u_dut.u_partition_p.u_NV_NVDLA_sdp.u_reg.reg2dp_producer ?
           u_dut.u_partition_p.u_NV_NVDLA_sdp.u_reg.reg2dp_d1_flying_mode : u_dut.u_partition_p.u_NV_NVDLA_sdp.u_reg.reg2dp_d0_flying_mode)});

  // semantic_class:        configuration-lock
  // semantic_domain:       architectural-state
  // evidence_origin:       external-document
  // evidence_locator:      hwarch.html, Ping-pong Synchronization / Implementation
  // evidence_independence: true
  // Both independently programmable banks reject updates while enabled.
  pdp_rdma_bank0_configuration_locked: assert property (@(posedge clk) disable iff (!rstn)
      u_dut.u_partition_o.u_NV_NVDLA_pdp.u_rdma.u_reg.reg2dp_d0_op_en |=>
      $stable({u_dut.u_partition_o.u_NV_NVDLA_pdp.u_rdma.u_reg.reg2dp_d0_cube_in_width,
               u_dut.u_partition_o.u_NV_NVDLA_pdp.u_rdma.u_reg.reg2dp_d0_cube_in_height,
               u_dut.u_partition_o.u_NV_NVDLA_pdp.u_rdma.u_reg.reg2dp_d0_cube_in_channel,
               u_dut.u_partition_o.u_NV_NVDLA_pdp.u_rdma.u_reg.reg2dp_d0_input_data}));
  pdp_rdma_bank1_configuration_locked: assert property (@(posedge clk) disable iff (!rstn)
      u_dut.u_partition_o.u_NV_NVDLA_pdp.u_rdma.u_reg.reg2dp_d1_op_en |=>
      $stable({u_dut.u_partition_o.u_NV_NVDLA_pdp.u_rdma.u_reg.reg2dp_d1_cube_in_width,
               u_dut.u_partition_o.u_NV_NVDLA_pdp.u_rdma.u_reg.reg2dp_d1_cube_in_height,
               u_dut.u_partition_o.u_NV_NVDLA_pdp.u_rdma.u_reg.reg2dp_d1_cube_in_channel,
               u_dut.u_partition_o.u_NV_NVDLA_pdp.u_rdma.u_reg.reg2dp_d1_input_data}));

  // semantic_class:        state-transition
  // semantic_domain:       architectural-state
  // evidence_origin:       external-document
  // evidence_locator:      hwarch.html, Ping-pong Synchronization / Implementation
  // evidence_independence: true
  pdp_rdma_bank0_enable_until_completion: assert property (@(posedge clk) disable iff (!rstn)
      u_dut.u_partition_o.u_NV_NVDLA_pdp.u_rdma.u_reg.reg2dp_d0_op_en &&
      !(u_dut.u_partition_o.u_NV_NVDLA_pdp.u_rdma.u_reg.dp2reg_done && u_dut.u_partition_o.u_NV_NVDLA_pdp.u_rdma.u_reg.dp2reg_consumer == 1'b0) |=>
      u_dut.u_partition_o.u_NV_NVDLA_pdp.u_rdma.u_reg.reg2dp_d0_op_en);
  pdp_rdma_bank1_enable_until_completion: assert property (@(posedge clk) disable iff (!rstn)
      u_dut.u_partition_o.u_NV_NVDLA_pdp.u_rdma.u_reg.reg2dp_d1_op_en &&
      !(u_dut.u_partition_o.u_NV_NVDLA_pdp.u_rdma.u_reg.dp2reg_done && u_dut.u_partition_o.u_NV_NVDLA_pdp.u_rdma.u_reg.dp2reg_consumer == 1'b1) |=>
      u_dut.u_partition_o.u_NV_NVDLA_pdp.u_rdma.u_reg.reg2dp_d1_op_en);

  // semantic_class:        reset-behaviour
  // semantic_domain:       architectural-state
  // evidence_origin:       external-document
  // evidence_locator:      hwarch.html, Ping-pong Synchronization / Programming sequence step 1
  // evidence_independence: true
  pdp_rdma_reset_idle: assert property (@(posedge clk)
      !rstn |=> !u_dut.u_partition_o.u_NV_NVDLA_pdp.u_rdma.u_reg.reg2dp_d0_op_en &&
                 !u_dut.u_partition_o.u_NV_NVDLA_pdp.u_rdma.u_reg.reg2dp_d1_op_en && !u_dut.u_partition_o.u_NV_NVDLA_pdp.u_rdma.u_reg.dp2reg_consumer);

  // semantic_class:        state-transition
  // semantic_domain:       architectural-state
  // evidence_origin:       external-document
  // evidence_locator:      hwarch.html, Ping-pong Synchronization / Implementation and programming sequence
  // evidence_independence: true
  // Completion switches the datapath bank and releases its enable.
  pdp_rdma_consumer_advances_on_completion: assert property (@(posedge clk) disable iff (!rstn)
      u_dut.u_partition_o.u_NV_NVDLA_pdp.u_rdma.u_reg.dp2reg_done |=>
      !$stable(u_dut.u_partition_o.u_NV_NVDLA_pdp.u_rdma.u_reg.dp2reg_consumer));
  pdp_rdma_consumer_holds_without_completion: assert property (@(posedge clk) disable iff (!rstn)
      !u_dut.u_partition_o.u_NV_NVDLA_pdp.u_rdma.u_reg.dp2reg_done |=>
      $stable(u_dut.u_partition_o.u_NV_NVDLA_pdp.u_rdma.u_reg.dp2reg_consumer));
  pdp_rdma_bank0_completion_clears_enable: assert property (@(posedge clk) disable iff (!rstn)
      u_dut.u_partition_o.u_NV_NVDLA_pdp.u_rdma.u_reg.reg2dp_d0_op_en && u_dut.u_partition_o.u_NV_NVDLA_pdp.u_rdma.u_reg.dp2reg_done &&
      u_dut.u_partition_o.u_NV_NVDLA_pdp.u_rdma.u_reg.dp2reg_consumer == 1'b0 |=> !u_dut.u_partition_o.u_NV_NVDLA_pdp.u_rdma.u_reg.reg2dp_d0_op_en);
  pdp_rdma_bank1_completion_clears_enable: assert property (@(posedge clk) disable iff (!rstn)
      u_dut.u_partition_o.u_NV_NVDLA_pdp.u_rdma.u_reg.reg2dp_d1_op_en && u_dut.u_partition_o.u_NV_NVDLA_pdp.u_rdma.u_reg.dp2reg_done &&
      u_dut.u_partition_o.u_NV_NVDLA_pdp.u_rdma.u_reg.dp2reg_consumer == 1'b1 |=> !u_dut.u_partition_o.u_NV_NVDLA_pdp.u_rdma.u_reg.reg2dp_d1_op_en);

  // semantic_class:        register-readback
  // semantic_domain:       software-interface
  // evidence_origin:       design-declaration
  // evidence_locator:      hwarch.html, PDP_RDMA S_STATUS; nvdlav1 cmod/include/arnvdla.h, NVDLA_PDP_RDMA_S_STATUS_0
  // evidence_independence: false
  // Byte address 0x0c000; check only defined readable bits.
  // Derive idle/running/pending from enables and consumer, not a status alias.
  pdp_rdma_s_status_readback: assert property (@(posedge clk) disable iff (!rstn)
      u_dut.u_partition_o.u_NV_NVDLA_pdp.u_rdma.u_reg.reg_rd_en && u_dut.u_partition_o.u_NV_NVDLA_pdp.u_rdma.u_reg.reg_offset[11:0] == 12'h000 |->
      (u_dut.u_partition_o.u_NV_NVDLA_pdp.u_rdma.u_reg.reg_rd_data & 32'h00030003) ==
        {14'd0,
         (u_dut.u_partition_o.u_NV_NVDLA_pdp.u_rdma.u_reg.reg2dp_d1_op_en ?
           (u_dut.u_partition_o.u_NV_NVDLA_pdp.u_rdma.u_reg.dp2reg_consumer == 1'b1 ? 2'd1 : 2'd2) : 2'd0),
         14'd0,
         (u_dut.u_partition_o.u_NV_NVDLA_pdp.u_rdma.u_reg.reg2dp_d0_op_en ?
           (u_dut.u_partition_o.u_NV_NVDLA_pdp.u_rdma.u_reg.dp2reg_consumer == 1'b0 ? 2'd1 : 2'd2) : 2'd0)});

  // semantic_class:        register-readback
  // semantic_domain:       software-interface
  // evidence_origin:       design-declaration
  // evidence_locator:      hwarch.html, PDP_RDMA S_POINTER; nvdlav1 cmod/include/arnvdla.h, NVDLA_PDP_RDMA_S_POINTER_0
  // evidence_independence: false
  // Byte address 0x0c004; check only defined readable bits.
  pdp_rdma_s_pointer_readback: assert property (@(posedge clk) disable iff (!rstn)
      u_dut.u_partition_o.u_NV_NVDLA_pdp.u_rdma.u_reg.reg_rd_en && u_dut.u_partition_o.u_NV_NVDLA_pdp.u_rdma.u_reg.reg_offset[11:0] == 12'h004 |->
      (u_dut.u_partition_o.u_NV_NVDLA_pdp.u_rdma.u_reg.reg_rd_data & 32'h00010001) ==
        {15'd0,
         u_dut.u_partition_o.u_NV_NVDLA_pdp.u_rdma.u_reg.dp2reg_consumer,
         15'd0,
         u_dut.u_partition_o.u_NV_NVDLA_pdp.u_rdma.u_reg.reg2dp_producer});

  // semantic_class:        register-readback
  // semantic_domain:       software-interface
  // evidence_origin:       design-declaration
  // evidence_locator:      hwarch.html, PDP_RDMA D_OP_ENABLE; nvdlav1 cmod/include/arnvdla.h, NVDLA_PDP_RDMA_D_OP_ENABLE_0
  // evidence_independence: false
  // Byte address 0x0c008; check only defined readable bits.
  // The CSB producer selects the readable bank, independently of the consumer.
  pdp_rdma_d_op_enable_readback: assert property (@(posedge clk) disable iff (!rstn)
      u_dut.u_partition_o.u_NV_NVDLA_pdp.u_rdma.u_reg.reg_rd_en && u_dut.u_partition_o.u_NV_NVDLA_pdp.u_rdma.u_reg.reg_offset[11:0] == 12'h008 |->
      (u_dut.u_partition_o.u_NV_NVDLA_pdp.u_rdma.u_reg.reg_rd_data & 32'h00000001) ==
        {31'd0,
         (u_dut.u_partition_o.u_NV_NVDLA_pdp.u_rdma.u_reg.reg2dp_producer ?
           u_dut.u_partition_o.u_NV_NVDLA_pdp.u_rdma.u_reg.reg2dp_d1_op_en : u_dut.u_partition_o.u_NV_NVDLA_pdp.u_rdma.u_reg.reg2dp_d0_op_en)});

  // semantic_class:        register-readback
  // semantic_domain:       software-interface
  // evidence_origin:       design-declaration
  // evidence_locator:      hwarch.html, PDP_RDMA D_DATA_CUBE_IN_WIDTH; nvdlav1 cmod/include/arnvdla.h, NVDLA_PDP_RDMA_D_DATA_CUBE_IN_WIDTH_0
  // evidence_independence: false
  // Byte address 0x0c00c; check only defined readable bits.
  // The CSB producer selects the readable bank, independently of the consumer.
  pdp_rdma_d_data_cube_in_width_readback: assert property (@(posedge clk) disable iff (!rstn)
      u_dut.u_partition_o.u_NV_NVDLA_pdp.u_rdma.u_reg.reg_rd_en && u_dut.u_partition_o.u_NV_NVDLA_pdp.u_rdma.u_reg.reg_offset[11:0] == 12'h00c |->
      (u_dut.u_partition_o.u_NV_NVDLA_pdp.u_rdma.u_reg.reg_rd_data & 32'h00001fff) ==
        {19'd0,
         (u_dut.u_partition_o.u_NV_NVDLA_pdp.u_rdma.u_reg.reg2dp_producer ?
           u_dut.u_partition_o.u_NV_NVDLA_pdp.u_rdma.u_reg.reg2dp_d1_cube_in_width : u_dut.u_partition_o.u_NV_NVDLA_pdp.u_rdma.u_reg.reg2dp_d0_cube_in_width)});

  // semantic_class:        register-readback
  // semantic_domain:       software-interface
  // evidence_origin:       design-declaration
  // evidence_locator:      hwarch.html, PDP_RDMA D_DATA_CUBE_IN_HEIGHT; nvdlav1 cmod/include/arnvdla.h, NVDLA_PDP_RDMA_D_DATA_CUBE_IN_HEIGHT_0
  // evidence_independence: false
  // Byte address 0x0c010; check only defined readable bits.
  // The CSB producer selects the readable bank, independently of the consumer.
  pdp_rdma_d_data_cube_in_height_readback: assert property (@(posedge clk) disable iff (!rstn)
      u_dut.u_partition_o.u_NV_NVDLA_pdp.u_rdma.u_reg.reg_rd_en && u_dut.u_partition_o.u_NV_NVDLA_pdp.u_rdma.u_reg.reg_offset[11:0] == 12'h010 |->
      (u_dut.u_partition_o.u_NV_NVDLA_pdp.u_rdma.u_reg.reg_rd_data & 32'h00001fff) ==
        {19'd0,
         (u_dut.u_partition_o.u_NV_NVDLA_pdp.u_rdma.u_reg.reg2dp_producer ?
           u_dut.u_partition_o.u_NV_NVDLA_pdp.u_rdma.u_reg.reg2dp_d1_cube_in_height : u_dut.u_partition_o.u_NV_NVDLA_pdp.u_rdma.u_reg.reg2dp_d0_cube_in_height)});

  // semantic_class:        register-readback
  // semantic_domain:       software-interface
  // evidence_origin:       design-declaration
  // evidence_locator:      hwarch.html, PDP_RDMA D_DATA_CUBE_IN_CHANNEL; nvdlav1 cmod/include/arnvdla.h, NVDLA_PDP_RDMA_D_DATA_CUBE_IN_CHANNEL_0
  // evidence_independence: false
  // Byte address 0x0c014; check only defined readable bits.
  // The CSB producer selects the readable bank, independently of the consumer.
  pdp_rdma_d_data_cube_in_channel_readback: assert property (@(posedge clk) disable iff (!rstn)
      u_dut.u_partition_o.u_NV_NVDLA_pdp.u_rdma.u_reg.reg_rd_en && u_dut.u_partition_o.u_NV_NVDLA_pdp.u_rdma.u_reg.reg_offset[11:0] == 12'h014 |->
      (u_dut.u_partition_o.u_NV_NVDLA_pdp.u_rdma.u_reg.reg_rd_data & 32'h00001fff) ==
        {19'd0,
         (u_dut.u_partition_o.u_NV_NVDLA_pdp.u_rdma.u_reg.reg2dp_producer ?
           u_dut.u_partition_o.u_NV_NVDLA_pdp.u_rdma.u_reg.reg2dp_d1_cube_in_channel : u_dut.u_partition_o.u_NV_NVDLA_pdp.u_rdma.u_reg.reg2dp_d0_cube_in_channel)});

  // semantic_class:        register-readback
  // semantic_domain:       software-interface
  // evidence_origin:       design-declaration
  // evidence_locator:      hwarch.html, PDP_RDMA D_OPERATION_MODE_CFG; nvdlav1 cmod/include/arnvdla.h, NVDLA_PDP_RDMA_D_OPERATION_MODE_CFG_0
  // evidence_independence: false
  // Byte address 0x0c034; check only defined readable bits.
  // The CSB producer selects the readable bank, independently of the consumer.
  pdp_rdma_d_operation_mode_cfg_readback: assert property (@(posedge clk) disable iff (!rstn)
      u_dut.u_partition_o.u_NV_NVDLA_pdp.u_rdma.u_reg.reg_rd_en && u_dut.u_partition_o.u_NV_NVDLA_pdp.u_rdma.u_reg.reg_offset[11:0] == 12'h034 |->
      (u_dut.u_partition_o.u_NV_NVDLA_pdp.u_rdma.u_reg.reg_rd_data & 32'h000000ff) ==
        {24'd0,
         (u_dut.u_partition_o.u_NV_NVDLA_pdp.u_rdma.u_reg.reg2dp_producer ?
           u_dut.u_partition_o.u_NV_NVDLA_pdp.u_rdma.u_reg.reg2dp_d1_split_num : u_dut.u_partition_o.u_NV_NVDLA_pdp.u_rdma.u_reg.reg2dp_d0_split_num)});

  // semantic_class:        state-transition
  // semantic_domain:       architectural-state
  // evidence_origin:       external-document
  // evidence_locator:      hwarch.html, Ping-pong Synchronization / Implementation and programming sequence
  // evidence_independence: true
  // Completion switches the datapath bank and releases its enable.
  pdp_consumer_advances_on_completion: assert property (@(posedge clk) disable iff (!rstn)
      u_dut.u_partition_o.u_NV_NVDLA_pdp.u_reg.dp2reg_done |=>
      !$stable(u_dut.u_partition_o.u_NV_NVDLA_pdp.u_reg.dp2reg_consumer));
  pdp_consumer_holds_without_completion: assert property (@(posedge clk) disable iff (!rstn)
      !u_dut.u_partition_o.u_NV_NVDLA_pdp.u_reg.dp2reg_done |=>
      $stable(u_dut.u_partition_o.u_NV_NVDLA_pdp.u_reg.dp2reg_consumer));
  pdp_bank0_completion_clears_enable: assert property (@(posedge clk) disable iff (!rstn)
      u_dut.u_partition_o.u_NV_NVDLA_pdp.u_reg.reg2dp_d0_op_en && u_dut.u_partition_o.u_NV_NVDLA_pdp.u_reg.dp2reg_done &&
      u_dut.u_partition_o.u_NV_NVDLA_pdp.u_reg.dp2reg_consumer == 1'b0 |=> !u_dut.u_partition_o.u_NV_NVDLA_pdp.u_reg.reg2dp_d0_op_en);
  pdp_bank1_completion_clears_enable: assert property (@(posedge clk) disable iff (!rstn)
      u_dut.u_partition_o.u_NV_NVDLA_pdp.u_reg.reg2dp_d1_op_en && u_dut.u_partition_o.u_NV_NVDLA_pdp.u_reg.dp2reg_done &&
      u_dut.u_partition_o.u_NV_NVDLA_pdp.u_reg.dp2reg_consumer == 1'b1 |=> !u_dut.u_partition_o.u_NV_NVDLA_pdp.u_reg.reg2dp_d1_op_en);

  // semantic_class:        register-readback
  // semantic_domain:       software-interface
  // evidence_origin:       design-declaration
  // evidence_locator:      hwarch.html, PDP S_STATUS; nvdlav1 cmod/include/arnvdla.h, NVDLA_PDP_S_STATUS_0
  // evidence_independence: false
  // Byte address 0x0d000; check only defined readable bits.
  // Derive idle/running/pending from enables and consumer, not a status alias.
  pdp_s_status_readback: assert property (@(posedge clk) disable iff (!rstn)
      u_dut.u_partition_o.u_NV_NVDLA_pdp.u_reg.reg_rd_en && u_dut.u_partition_o.u_NV_NVDLA_pdp.u_reg.reg_offset[11:0] == 12'h000 |->
      (u_dut.u_partition_o.u_NV_NVDLA_pdp.u_reg.reg_rd_data & 32'h00030003) ==
        {14'd0,
         (u_dut.u_partition_o.u_NV_NVDLA_pdp.u_reg.reg2dp_d1_op_en ?
           (u_dut.u_partition_o.u_NV_NVDLA_pdp.u_reg.dp2reg_consumer == 1'b1 ? 2'd1 : 2'd2) : 2'd0),
         14'd0,
         (u_dut.u_partition_o.u_NV_NVDLA_pdp.u_reg.reg2dp_d0_op_en ?
           (u_dut.u_partition_o.u_NV_NVDLA_pdp.u_reg.dp2reg_consumer == 1'b0 ? 2'd1 : 2'd2) : 2'd0)});

  // semantic_class:        register-readback
  // semantic_domain:       software-interface
  // evidence_origin:       design-declaration
  // evidence_locator:      hwarch.html, PDP S_POINTER; nvdlav1 cmod/include/arnvdla.h, NVDLA_PDP_S_POINTER_0
  // evidence_independence: false
  // Byte address 0x0d004; check only defined readable bits.
  pdp_s_pointer_readback: assert property (@(posedge clk) disable iff (!rstn)
      u_dut.u_partition_o.u_NV_NVDLA_pdp.u_reg.reg_rd_en && u_dut.u_partition_o.u_NV_NVDLA_pdp.u_reg.reg_offset[11:0] == 12'h004 |->
      (u_dut.u_partition_o.u_NV_NVDLA_pdp.u_reg.reg_rd_data & 32'h00010001) ==
        {15'd0,
         u_dut.u_partition_o.u_NV_NVDLA_pdp.u_reg.dp2reg_consumer,
         15'd0,
         u_dut.u_partition_o.u_NV_NVDLA_pdp.u_reg.reg2dp_producer});

  // semantic_class:        register-readback
  // semantic_domain:       software-interface
  // evidence_origin:       design-declaration
  // evidence_locator:      hwarch.html, PDP D_OP_ENABLE; nvdlav1 cmod/include/arnvdla.h, NVDLA_PDP_D_OP_ENABLE_0
  // evidence_independence: false
  // Byte address 0x0d008; check only defined readable bits.
  // The CSB producer selects the readable bank, independently of the consumer.
  pdp_d_op_enable_readback: assert property (@(posedge clk) disable iff (!rstn)
      u_dut.u_partition_o.u_NV_NVDLA_pdp.u_reg.reg_rd_en && u_dut.u_partition_o.u_NV_NVDLA_pdp.u_reg.reg_offset[11:0] == 12'h008 |->
      (u_dut.u_partition_o.u_NV_NVDLA_pdp.u_reg.reg_rd_data & 32'h00000001) ==
        {31'd0,
         (u_dut.u_partition_o.u_NV_NVDLA_pdp.u_reg.reg2dp_producer ?
           u_dut.u_partition_o.u_NV_NVDLA_pdp.u_reg.reg2dp_d1_op_en : u_dut.u_partition_o.u_NV_NVDLA_pdp.u_reg.reg2dp_d0_op_en)});

  // semantic_class:        register-readback
  // semantic_domain:       software-interface
  // evidence_origin:       design-declaration
  // evidence_locator:      hwarch.html, PDP D_DATA_CUBE_IN_WIDTH; nvdlav1 cmod/include/arnvdla.h, NVDLA_PDP_D_DATA_CUBE_IN_WIDTH_0
  // evidence_independence: false
  // Byte address 0x0d00c; check only defined readable bits.
  // The CSB producer selects the readable bank, independently of the consumer.
  pdp_d_data_cube_in_width_readback: assert property (@(posedge clk) disable iff (!rstn)
      u_dut.u_partition_o.u_NV_NVDLA_pdp.u_reg.reg_rd_en && u_dut.u_partition_o.u_NV_NVDLA_pdp.u_reg.reg_offset[11:0] == 12'h00c |->
      (u_dut.u_partition_o.u_NV_NVDLA_pdp.u_reg.reg_rd_data & 32'h00001fff) ==
        {19'd0,
         (u_dut.u_partition_o.u_NV_NVDLA_pdp.u_reg.reg2dp_producer ?
           u_dut.u_partition_o.u_NV_NVDLA_pdp.u_reg.reg2dp_d1_cube_in_width : u_dut.u_partition_o.u_NV_NVDLA_pdp.u_reg.reg2dp_d0_cube_in_width)});

  // semantic_class:        register-readback
  // semantic_domain:       software-interface
  // evidence_origin:       design-declaration
  // evidence_locator:      hwarch.html, PDP D_DATA_CUBE_IN_HEIGHT; nvdlav1 cmod/include/arnvdla.h, NVDLA_PDP_D_DATA_CUBE_IN_HEIGHT_0
  // evidence_independence: false
  // Byte address 0x0d010; check only defined readable bits.
  // The CSB producer selects the readable bank, independently of the consumer.
  pdp_d_data_cube_in_height_readback: assert property (@(posedge clk) disable iff (!rstn)
      u_dut.u_partition_o.u_NV_NVDLA_pdp.u_reg.reg_rd_en && u_dut.u_partition_o.u_NV_NVDLA_pdp.u_reg.reg_offset[11:0] == 12'h010 |->
      (u_dut.u_partition_o.u_NV_NVDLA_pdp.u_reg.reg_rd_data & 32'h00001fff) ==
        {19'd0,
         (u_dut.u_partition_o.u_NV_NVDLA_pdp.u_reg.reg2dp_producer ?
           u_dut.u_partition_o.u_NV_NVDLA_pdp.u_reg.reg2dp_d1_cube_in_height : u_dut.u_partition_o.u_NV_NVDLA_pdp.u_reg.reg2dp_d0_cube_in_height)});

  // semantic_class:        register-readback
  // semantic_domain:       software-interface
  // evidence_origin:       design-declaration
  // evidence_locator:      hwarch.html, PDP D_DATA_CUBE_IN_CHANNEL; nvdlav1 cmod/include/arnvdla.h, NVDLA_PDP_D_DATA_CUBE_IN_CHANNEL_0
  // evidence_independence: false
  // Byte address 0x0d014; check only defined readable bits.
  // The CSB producer selects the readable bank, independently of the consumer.
  pdp_d_data_cube_in_channel_readback: assert property (@(posedge clk) disable iff (!rstn)
      u_dut.u_partition_o.u_NV_NVDLA_pdp.u_reg.reg_rd_en && u_dut.u_partition_o.u_NV_NVDLA_pdp.u_reg.reg_offset[11:0] == 12'h014 |->
      (u_dut.u_partition_o.u_NV_NVDLA_pdp.u_reg.reg_rd_data & 32'h00001fff) ==
        {19'd0,
         (u_dut.u_partition_o.u_NV_NVDLA_pdp.u_reg.reg2dp_producer ?
           u_dut.u_partition_o.u_NV_NVDLA_pdp.u_reg.reg2dp_d1_cube_in_channel : u_dut.u_partition_o.u_NV_NVDLA_pdp.u_reg.reg2dp_d0_cube_in_channel)});

  // semantic_class:        register-readback
  // semantic_domain:       software-interface
  // evidence_origin:       design-declaration
  // evidence_locator:      hwarch.html, PDP D_OPERATION_MODE_CFG; nvdlav1 cmod/include/arnvdla.h, NVDLA_PDP_D_OPERATION_MODE_CFG_0
  // evidence_independence: false
  // Byte address 0x0d024; check only defined readable bits.
  // The CSB producer selects the readable bank, independently of the consumer.
  pdp_d_operation_mode_cfg_readback: assert property (@(posedge clk) disable iff (!rstn)
      u_dut.u_partition_o.u_NV_NVDLA_pdp.u_reg.reg_rd_en && u_dut.u_partition_o.u_NV_NVDLA_pdp.u_reg.reg_offset[11:0] == 12'h024 |->
      (u_dut.u_partition_o.u_NV_NVDLA_pdp.u_reg.reg_rd_data & 32'h0000ff13) ==
        {16'd0,
         (u_dut.u_partition_o.u_NV_NVDLA_pdp.u_reg.reg2dp_producer ?
           u_dut.u_partition_o.u_NV_NVDLA_pdp.u_reg.reg2dp_d1_split_num : u_dut.u_partition_o.u_NV_NVDLA_pdp.u_reg.reg2dp_d0_split_num),
         3'd0,
         (u_dut.u_partition_o.u_NV_NVDLA_pdp.u_reg.reg2dp_producer ?
           u_dut.u_partition_o.u_NV_NVDLA_pdp.u_reg.reg2dp_d1_flying_mode : u_dut.u_partition_o.u_NV_NVDLA_pdp.u_reg.reg2dp_d0_flying_mode),
         2'd0,
         (u_dut.u_partition_o.u_NV_NVDLA_pdp.u_reg.reg2dp_producer ?
           u_dut.u_partition_o.u_NV_NVDLA_pdp.u_reg.reg2dp_d1_pooling_method : u_dut.u_partition_o.u_NV_NVDLA_pdp.u_reg.reg2dp_d0_pooling_method)});

  // semantic_class:        configuration-lock
  // semantic_domain:       architectural-state
  // evidence_origin:       external-document
  // evidence_locator:      hwarch.html, Ping-pong Synchronization / Implementation
  // evidence_independence: true
  // Both independently programmable banks reject updates while enabled.
  cdp_rdma_bank0_configuration_locked: assert property (@(posedge clk) disable iff (!rstn)
      u_dut.u_partition_o.u_NV_NVDLA_cdp.u_rdma.u_reg.reg2dp_d0_op_en |=>
      $stable({u_dut.u_partition_o.u_NV_NVDLA_cdp.u_rdma.u_reg.reg2dp_d0_width,
               u_dut.u_partition_o.u_NV_NVDLA_cdp.u_rdma.u_reg.reg2dp_d0_height,
               u_dut.u_partition_o.u_NV_NVDLA_cdp.u_rdma.u_reg.reg2dp_d0_channel,
               u_dut.u_partition_o.u_NV_NVDLA_cdp.u_rdma.u_reg.reg2dp_d0_input_data}));
  cdp_rdma_bank1_configuration_locked: assert property (@(posedge clk) disable iff (!rstn)
      u_dut.u_partition_o.u_NV_NVDLA_cdp.u_rdma.u_reg.reg2dp_d1_op_en |=>
      $stable({u_dut.u_partition_o.u_NV_NVDLA_cdp.u_rdma.u_reg.reg2dp_d1_width,
               u_dut.u_partition_o.u_NV_NVDLA_cdp.u_rdma.u_reg.reg2dp_d1_height,
               u_dut.u_partition_o.u_NV_NVDLA_cdp.u_rdma.u_reg.reg2dp_d1_channel,
               u_dut.u_partition_o.u_NV_NVDLA_cdp.u_rdma.u_reg.reg2dp_d1_input_data}));

  // semantic_class:        state-transition
  // semantic_domain:       architectural-state
  // evidence_origin:       external-document
  // evidence_locator:      hwarch.html, Ping-pong Synchronization / Implementation
  // evidence_independence: true
  cdp_rdma_bank0_enable_until_completion: assert property (@(posedge clk) disable iff (!rstn)
      u_dut.u_partition_o.u_NV_NVDLA_cdp.u_rdma.u_reg.reg2dp_d0_op_en &&
      !(u_dut.u_partition_o.u_NV_NVDLA_cdp.u_rdma.u_reg.dp2reg_done && u_dut.u_partition_o.u_NV_NVDLA_cdp.u_rdma.u_reg.dp2reg_consumer == 1'b0) |=>
      u_dut.u_partition_o.u_NV_NVDLA_cdp.u_rdma.u_reg.reg2dp_d0_op_en);
  cdp_rdma_bank1_enable_until_completion: assert property (@(posedge clk) disable iff (!rstn)
      u_dut.u_partition_o.u_NV_NVDLA_cdp.u_rdma.u_reg.reg2dp_d1_op_en &&
      !(u_dut.u_partition_o.u_NV_NVDLA_cdp.u_rdma.u_reg.dp2reg_done && u_dut.u_partition_o.u_NV_NVDLA_cdp.u_rdma.u_reg.dp2reg_consumer == 1'b1) |=>
      u_dut.u_partition_o.u_NV_NVDLA_cdp.u_rdma.u_reg.reg2dp_d1_op_en);

  // semantic_class:        reset-behaviour
  // semantic_domain:       architectural-state
  // evidence_origin:       external-document
  // evidence_locator:      hwarch.html, Ping-pong Synchronization / Programming sequence step 1
  // evidence_independence: true
  cdp_rdma_reset_idle: assert property (@(posedge clk)
      !rstn |=> !u_dut.u_partition_o.u_NV_NVDLA_cdp.u_rdma.u_reg.reg2dp_d0_op_en &&
                 !u_dut.u_partition_o.u_NV_NVDLA_cdp.u_rdma.u_reg.reg2dp_d1_op_en && !u_dut.u_partition_o.u_NV_NVDLA_cdp.u_rdma.u_reg.dp2reg_consumer);

  // semantic_class:        state-transition
  // semantic_domain:       architectural-state
  // evidence_origin:       external-document
  // evidence_locator:      hwarch.html, Ping-pong Synchronization / Implementation and programming sequence
  // evidence_independence: true
  // Completion switches the datapath bank and releases its enable.
  cdp_rdma_consumer_advances_on_completion: assert property (@(posedge clk) disable iff (!rstn)
      u_dut.u_partition_o.u_NV_NVDLA_cdp.u_rdma.u_reg.dp2reg_done |=>
      !$stable(u_dut.u_partition_o.u_NV_NVDLA_cdp.u_rdma.u_reg.dp2reg_consumer));
  cdp_rdma_consumer_holds_without_completion: assert property (@(posedge clk) disable iff (!rstn)
      !u_dut.u_partition_o.u_NV_NVDLA_cdp.u_rdma.u_reg.dp2reg_done |=>
      $stable(u_dut.u_partition_o.u_NV_NVDLA_cdp.u_rdma.u_reg.dp2reg_consumer));
  cdp_rdma_bank0_completion_clears_enable: assert property (@(posedge clk) disable iff (!rstn)
      u_dut.u_partition_o.u_NV_NVDLA_cdp.u_rdma.u_reg.reg2dp_d0_op_en && u_dut.u_partition_o.u_NV_NVDLA_cdp.u_rdma.u_reg.dp2reg_done &&
      u_dut.u_partition_o.u_NV_NVDLA_cdp.u_rdma.u_reg.dp2reg_consumer == 1'b0 |=> !u_dut.u_partition_o.u_NV_NVDLA_cdp.u_rdma.u_reg.reg2dp_d0_op_en);
  cdp_rdma_bank1_completion_clears_enable: assert property (@(posedge clk) disable iff (!rstn)
      u_dut.u_partition_o.u_NV_NVDLA_cdp.u_rdma.u_reg.reg2dp_d1_op_en && u_dut.u_partition_o.u_NV_NVDLA_cdp.u_rdma.u_reg.dp2reg_done &&
      u_dut.u_partition_o.u_NV_NVDLA_cdp.u_rdma.u_reg.dp2reg_consumer == 1'b1 |=> !u_dut.u_partition_o.u_NV_NVDLA_cdp.u_rdma.u_reg.reg2dp_d1_op_en);

  // semantic_class:        register-readback
  // semantic_domain:       software-interface
  // evidence_origin:       design-declaration
  // evidence_locator:      hwarch.html, CDP_RDMA S_STATUS; nvdlav1 cmod/include/arnvdla.h, NVDLA_CDP_RDMA_S_STATUS_0
  // evidence_independence: false
  // Byte address 0x0e000; check only defined readable bits.
  // Derive idle/running/pending from enables and consumer, not a status alias.
  cdp_rdma_s_status_readback: assert property (@(posedge clk) disable iff (!rstn)
      u_dut.u_partition_o.u_NV_NVDLA_cdp.u_rdma.u_reg.reg_rd_en && u_dut.u_partition_o.u_NV_NVDLA_cdp.u_rdma.u_reg.reg_offset[11:0] == 12'h000 |->
      (u_dut.u_partition_o.u_NV_NVDLA_cdp.u_rdma.u_reg.reg_rd_data & 32'h00030003) ==
        {14'd0,
         (u_dut.u_partition_o.u_NV_NVDLA_cdp.u_rdma.u_reg.reg2dp_d1_op_en ?
           (u_dut.u_partition_o.u_NV_NVDLA_cdp.u_rdma.u_reg.dp2reg_consumer == 1'b1 ? 2'd1 : 2'd2) : 2'd0),
         14'd0,
         (u_dut.u_partition_o.u_NV_NVDLA_cdp.u_rdma.u_reg.reg2dp_d0_op_en ?
           (u_dut.u_partition_o.u_NV_NVDLA_cdp.u_rdma.u_reg.dp2reg_consumer == 1'b0 ? 2'd1 : 2'd2) : 2'd0)});

  // semantic_class:        register-readback
  // semantic_domain:       software-interface
  // evidence_origin:       design-declaration
  // evidence_locator:      hwarch.html, CDP_RDMA S_POINTER; nvdlav1 cmod/include/arnvdla.h, NVDLA_CDP_RDMA_S_POINTER_0
  // evidence_independence: false
  // Byte address 0x0e004; check only defined readable bits.
  cdp_rdma_s_pointer_readback: assert property (@(posedge clk) disable iff (!rstn)
      u_dut.u_partition_o.u_NV_NVDLA_cdp.u_rdma.u_reg.reg_rd_en && u_dut.u_partition_o.u_NV_NVDLA_cdp.u_rdma.u_reg.reg_offset[11:0] == 12'h004 |->
      (u_dut.u_partition_o.u_NV_NVDLA_cdp.u_rdma.u_reg.reg_rd_data & 32'h00010001) ==
        {15'd0,
         u_dut.u_partition_o.u_NV_NVDLA_cdp.u_rdma.u_reg.dp2reg_consumer,
         15'd0,
         u_dut.u_partition_o.u_NV_NVDLA_cdp.u_rdma.u_reg.reg2dp_producer});

  // semantic_class:        register-readback
  // semantic_domain:       software-interface
  // evidence_origin:       design-declaration
  // evidence_locator:      hwarch.html, CDP_RDMA D_OP_ENABLE; nvdlav1 cmod/include/arnvdla.h, NVDLA_CDP_RDMA_D_OP_ENABLE_0
  // evidence_independence: false
  // Byte address 0x0e008; check only defined readable bits.
  // The CSB producer selects the readable bank, independently of the consumer.
  cdp_rdma_d_op_enable_readback: assert property (@(posedge clk) disable iff (!rstn)
      u_dut.u_partition_o.u_NV_NVDLA_cdp.u_rdma.u_reg.reg_rd_en && u_dut.u_partition_o.u_NV_NVDLA_cdp.u_rdma.u_reg.reg_offset[11:0] == 12'h008 |->
      (u_dut.u_partition_o.u_NV_NVDLA_cdp.u_rdma.u_reg.reg_rd_data & 32'h00000001) ==
        {31'd0,
         (u_dut.u_partition_o.u_NV_NVDLA_cdp.u_rdma.u_reg.reg2dp_producer ?
           u_dut.u_partition_o.u_NV_NVDLA_cdp.u_rdma.u_reg.reg2dp_d1_op_en : u_dut.u_partition_o.u_NV_NVDLA_cdp.u_rdma.u_reg.reg2dp_d0_op_en)});

  // semantic_class:        register-readback
  // semantic_domain:       software-interface
  // evidence_origin:       design-declaration
  // evidence_locator:      hwarch.html, CDP_RDMA D_DATA_CUBE_WIDTH; nvdlav1 cmod/include/arnvdla.h, NVDLA_CDP_RDMA_D_DATA_CUBE_WIDTH_0
  // evidence_independence: false
  // Byte address 0x0e00c; check only defined readable bits.
  // The CSB producer selects the readable bank, independently of the consumer.
  cdp_rdma_d_data_cube_width_readback: assert property (@(posedge clk) disable iff (!rstn)
      u_dut.u_partition_o.u_NV_NVDLA_cdp.u_rdma.u_reg.reg_rd_en && u_dut.u_partition_o.u_NV_NVDLA_cdp.u_rdma.u_reg.reg_offset[11:0] == 12'h00c |->
      (u_dut.u_partition_o.u_NV_NVDLA_cdp.u_rdma.u_reg.reg_rd_data & 32'h00001fff) ==
        {19'd0,
         (u_dut.u_partition_o.u_NV_NVDLA_cdp.u_rdma.u_reg.reg2dp_producer ?
           u_dut.u_partition_o.u_NV_NVDLA_cdp.u_rdma.u_reg.reg2dp_d1_width : u_dut.u_partition_o.u_NV_NVDLA_cdp.u_rdma.u_reg.reg2dp_d0_width)});

  // semantic_class:        register-readback
  // semantic_domain:       software-interface
  // evidence_origin:       design-declaration
  // evidence_locator:      hwarch.html, CDP_RDMA D_DATA_CUBE_HEIGHT; nvdlav1 cmod/include/arnvdla.h, NVDLA_CDP_RDMA_D_DATA_CUBE_HEIGHT_0
  // evidence_independence: false
  // Byte address 0x0e010; check only defined readable bits.
  // The CSB producer selects the readable bank, independently of the consumer.
  cdp_rdma_d_data_cube_height_readback: assert property (@(posedge clk) disable iff (!rstn)
      u_dut.u_partition_o.u_NV_NVDLA_cdp.u_rdma.u_reg.reg_rd_en && u_dut.u_partition_o.u_NV_NVDLA_cdp.u_rdma.u_reg.reg_offset[11:0] == 12'h010 |->
      (u_dut.u_partition_o.u_NV_NVDLA_cdp.u_rdma.u_reg.reg_rd_data & 32'h00001fff) ==
        {19'd0,
         (u_dut.u_partition_o.u_NV_NVDLA_cdp.u_rdma.u_reg.reg2dp_producer ?
           u_dut.u_partition_o.u_NV_NVDLA_cdp.u_rdma.u_reg.reg2dp_d1_height : u_dut.u_partition_o.u_NV_NVDLA_cdp.u_rdma.u_reg.reg2dp_d0_height)});

  // semantic_class:        register-readback
  // semantic_domain:       software-interface
  // evidence_origin:       design-declaration
  // evidence_locator:      hwarch.html, CDP_RDMA D_DATA_CUBE_CHANNEL; nvdlav1 cmod/include/arnvdla.h, NVDLA_CDP_RDMA_D_DATA_CUBE_CHANNEL_0
  // evidence_independence: false
  // Byte address 0x0e014; check only defined readable bits.
  // The CSB producer selects the readable bank, independently of the consumer.
  cdp_rdma_d_data_cube_channel_readback: assert property (@(posedge clk) disable iff (!rstn)
      u_dut.u_partition_o.u_NV_NVDLA_cdp.u_rdma.u_reg.reg_rd_en && u_dut.u_partition_o.u_NV_NVDLA_cdp.u_rdma.u_reg.reg_offset[11:0] == 12'h014 |->
      (u_dut.u_partition_o.u_NV_NVDLA_cdp.u_rdma.u_reg.reg_rd_data & 32'h00001fff) ==
        {19'd0,
         (u_dut.u_partition_o.u_NV_NVDLA_cdp.u_rdma.u_reg.reg2dp_producer ?
           u_dut.u_partition_o.u_NV_NVDLA_cdp.u_rdma.u_reg.reg2dp_d1_channel : u_dut.u_partition_o.u_NV_NVDLA_cdp.u_rdma.u_reg.reg2dp_d0_channel)});

  // semantic_class:        register-readback
  // semantic_domain:       software-interface
  // evidence_origin:       design-declaration
  // evidence_locator:      hwarch.html, CDP_RDMA D_DATA_FORMAT; nvdlav1 cmod/include/arnvdla.h, NVDLA_CDP_RDMA_D_DATA_FORMAT_0
  // evidence_independence: false
  // Byte address 0x0e034; check only defined readable bits.
  // The CSB producer selects the readable bank, independently of the consumer.
  cdp_rdma_d_data_format_readback: assert property (@(posedge clk) disable iff (!rstn)
      u_dut.u_partition_o.u_NV_NVDLA_cdp.u_rdma.u_reg.reg_rd_en && u_dut.u_partition_o.u_NV_NVDLA_cdp.u_rdma.u_reg.reg_offset[11:0] == 12'h034 |->
      (u_dut.u_partition_o.u_NV_NVDLA_cdp.u_rdma.u_reg.reg_rd_data & 32'h00000003) ==
        {30'd0,
         (u_dut.u_partition_o.u_NV_NVDLA_cdp.u_rdma.u_reg.reg2dp_producer ?
           u_dut.u_partition_o.u_NV_NVDLA_cdp.u_rdma.u_reg.reg2dp_d1_input_data : u_dut.u_partition_o.u_NV_NVDLA_cdp.u_rdma.u_reg.reg2dp_d0_input_data)});

  // semantic_class:        state-transition
  // semantic_domain:       architectural-state
  // evidence_origin:       external-document
  // evidence_locator:      hwarch.html, Ping-pong Synchronization / Implementation and programming sequence
  // evidence_independence: true
  // Completion switches the datapath bank and releases its enable.
  cdp_consumer_advances_on_completion: assert property (@(posedge clk) disable iff (!rstn)
      u_dut.u_partition_o.u_NV_NVDLA_cdp.u_reg.dp2reg_done |=>
      !$stable(u_dut.u_partition_o.u_NV_NVDLA_cdp.u_reg.dp2reg_consumer));
  cdp_consumer_holds_without_completion: assert property (@(posedge clk) disable iff (!rstn)
      !u_dut.u_partition_o.u_NV_NVDLA_cdp.u_reg.dp2reg_done |=>
      $stable(u_dut.u_partition_o.u_NV_NVDLA_cdp.u_reg.dp2reg_consumer));
  cdp_bank0_completion_clears_enable: assert property (@(posedge clk) disable iff (!rstn)
      u_dut.u_partition_o.u_NV_NVDLA_cdp.u_reg.reg2dp_d0_op_en && u_dut.u_partition_o.u_NV_NVDLA_cdp.u_reg.dp2reg_done &&
      u_dut.u_partition_o.u_NV_NVDLA_cdp.u_reg.dp2reg_consumer == 1'b0 |=> !u_dut.u_partition_o.u_NV_NVDLA_cdp.u_reg.reg2dp_d0_op_en);
  cdp_bank1_completion_clears_enable: assert property (@(posedge clk) disable iff (!rstn)
      u_dut.u_partition_o.u_NV_NVDLA_cdp.u_reg.reg2dp_d1_op_en && u_dut.u_partition_o.u_NV_NVDLA_cdp.u_reg.dp2reg_done &&
      u_dut.u_partition_o.u_NV_NVDLA_cdp.u_reg.dp2reg_consumer == 1'b1 |=> !u_dut.u_partition_o.u_NV_NVDLA_cdp.u_reg.reg2dp_d1_op_en);

  // semantic_class:        register-readback
  // semantic_domain:       software-interface
  // evidence_origin:       design-declaration
  // evidence_locator:      hwarch.html, CDP S_STATUS; nvdlav1 cmod/include/arnvdla.h, NVDLA_CDP_S_STATUS_0
  // evidence_independence: false
  // Byte address 0x0f000; check only defined readable bits.
  // Derive idle/running/pending from enables and consumer, not a status alias.
  cdp_s_status_readback: assert property (@(posedge clk) disable iff (!rstn)
      u_dut.u_partition_o.u_NV_NVDLA_cdp.u_reg.reg_rd_en && u_dut.u_partition_o.u_NV_NVDLA_cdp.u_reg.reg_offset[11:0] == 12'h000 |->
      (u_dut.u_partition_o.u_NV_NVDLA_cdp.u_reg.reg_rd_data & 32'h00030003) ==
        {14'd0,
         (u_dut.u_partition_o.u_NV_NVDLA_cdp.u_reg.reg2dp_d1_op_en ?
           (u_dut.u_partition_o.u_NV_NVDLA_cdp.u_reg.dp2reg_consumer == 1'b1 ? 2'd1 : 2'd2) : 2'd0),
         14'd0,
         (u_dut.u_partition_o.u_NV_NVDLA_cdp.u_reg.reg2dp_d0_op_en ?
           (u_dut.u_partition_o.u_NV_NVDLA_cdp.u_reg.dp2reg_consumer == 1'b0 ? 2'd1 : 2'd2) : 2'd0)});

  // semantic_class:        register-readback
  // semantic_domain:       software-interface
  // evidence_origin:       design-declaration
  // evidence_locator:      hwarch.html, CDP S_POINTER; nvdlav1 cmod/include/arnvdla.h, NVDLA_CDP_S_POINTER_0
  // evidence_independence: false
  // Byte address 0x0f004; check only defined readable bits.
  cdp_s_pointer_readback: assert property (@(posedge clk) disable iff (!rstn)
      u_dut.u_partition_o.u_NV_NVDLA_cdp.u_reg.reg_rd_en && u_dut.u_partition_o.u_NV_NVDLA_cdp.u_reg.reg_offset[11:0] == 12'h004 |->
      (u_dut.u_partition_o.u_NV_NVDLA_cdp.u_reg.reg_rd_data & 32'h00010001) ==
        {15'd0,
         u_dut.u_partition_o.u_NV_NVDLA_cdp.u_reg.dp2reg_consumer,
         15'd0,
         u_dut.u_partition_o.u_NV_NVDLA_cdp.u_reg.reg2dp_producer});

  // semantic_class:        register-readback
  // semantic_domain:       software-interface
  // evidence_origin:       design-declaration
  // evidence_locator:      hwarch.html, CDP D_OP_ENABLE; nvdlav1 cmod/include/arnvdla.h, NVDLA_CDP_D_OP_ENABLE_0
  // evidence_independence: false
  // Byte address 0x0f048; check only defined readable bits.
  // The CSB producer selects the readable bank, independently of the consumer.
  cdp_d_op_enable_readback: assert property (@(posedge clk) disable iff (!rstn)
      u_dut.u_partition_o.u_NV_NVDLA_cdp.u_reg.reg_rd_en && u_dut.u_partition_o.u_NV_NVDLA_cdp.u_reg.reg_offset[11:0] == 12'h048 |->
      (u_dut.u_partition_o.u_NV_NVDLA_cdp.u_reg.reg_rd_data & 32'h00000001) ==
        {31'd0,
         (u_dut.u_partition_o.u_NV_NVDLA_cdp.u_reg.reg2dp_producer ?
           u_dut.u_partition_o.u_NV_NVDLA_cdp.u_reg.reg2dp_d1_op_en : u_dut.u_partition_o.u_NV_NVDLA_cdp.u_reg.reg2dp_d0_op_en)});

  // semantic_class:        register-readback
  // semantic_domain:       software-interface
  // evidence_origin:       design-declaration
  // evidence_locator:      hwarch.html, CDP D_DATA_FORMAT; nvdlav1 cmod/include/arnvdla.h, NVDLA_CDP_D_DATA_FORMAT_0
  // evidence_independence: false
  // Byte address 0x0f068; check only defined readable bits.
  // The CSB producer selects the readable bank, independently of the consumer.
  cdp_d_data_format_readback: assert property (@(posedge clk) disable iff (!rstn)
      u_dut.u_partition_o.u_NV_NVDLA_cdp.u_reg.reg_rd_en && u_dut.u_partition_o.u_NV_NVDLA_cdp.u_reg.reg_offset[11:0] == 12'h068 |->
      (u_dut.u_partition_o.u_NV_NVDLA_cdp.u_reg.reg_rd_data & 32'h00000003) ==
        {30'd0,
         (u_dut.u_partition_o.u_NV_NVDLA_cdp.u_reg.reg2dp_producer ?
           u_dut.u_partition_o.u_NV_NVDLA_cdp.u_reg.reg2dp_d1_input_data_type : u_dut.u_partition_o.u_NV_NVDLA_cdp.u_reg.reg2dp_d0_input_data_type)});

  // semantic_class:        register-readback
  // semantic_domain:       software-interface
  // evidence_origin:       design-declaration
  // evidence_locator:      hwarch.html, CDP D_DATIN_OFFSET; nvdlav1 cmod/include/arnvdla.h, NVDLA_CDP_D_DATIN_OFFSET_0
  // evidence_independence: false
  // Byte address 0x0f074; check only defined readable bits.
  // The CSB producer selects the readable bank, independently of the consumer.
  cdp_d_datin_offset_readback: assert property (@(posedge clk) disable iff (!rstn)
      u_dut.u_partition_o.u_NV_NVDLA_cdp.u_reg.reg_rd_en && u_dut.u_partition_o.u_NV_NVDLA_cdp.u_reg.reg_offset[11:0] == 12'h074 |->
      (u_dut.u_partition_o.u_NV_NVDLA_cdp.u_reg.reg_rd_data & 32'h0000ffff) ==
        {16'd0,
         (u_dut.u_partition_o.u_NV_NVDLA_cdp.u_reg.reg2dp_producer ?
           u_dut.u_partition_o.u_NV_NVDLA_cdp.u_reg.reg2dp_d1_datin_offset : u_dut.u_partition_o.u_NV_NVDLA_cdp.u_reg.reg2dp_d0_datin_offset)});

  // semantic_class:        register-readback
  // semantic_domain:       software-interface
  // evidence_origin:       design-declaration
  // evidence_locator:      hwarch.html, CDP D_DATIN_SCALE; nvdlav1 cmod/include/arnvdla.h, NVDLA_CDP_D_DATIN_SCALE_0
  // evidence_independence: false
  // Byte address 0x0f078; check only defined readable bits.
  // The CSB producer selects the readable bank, independently of the consumer.
  cdp_d_datin_scale_readback: assert property (@(posedge clk) disable iff (!rstn)
      u_dut.u_partition_o.u_NV_NVDLA_cdp.u_reg.reg_rd_en && u_dut.u_partition_o.u_NV_NVDLA_cdp.u_reg.reg_offset[11:0] == 12'h078 |->
      (u_dut.u_partition_o.u_NV_NVDLA_cdp.u_reg.reg_rd_data & 32'h0000ffff) ==
        {16'd0,
         (u_dut.u_partition_o.u_NV_NVDLA_cdp.u_reg.reg2dp_producer ?
           u_dut.u_partition_o.u_NV_NVDLA_cdp.u_reg.reg2dp_d1_datin_scale : u_dut.u_partition_o.u_NV_NVDLA_cdp.u_reg.reg2dp_d0_datin_scale)});

  // semantic_class:        register-readback
  // semantic_domain:       software-interface
  // evidence_origin:       design-declaration
  // evidence_locator:      hwarch.html, CDP D_DATIN_SHIFTER; nvdlav1 cmod/include/arnvdla.h, NVDLA_CDP_D_DATIN_SHIFTER_0
  // evidence_independence: false
  // Byte address 0x0f07c; check only defined readable bits.
  // The CSB producer selects the readable bank, independently of the consumer.
  cdp_d_datin_shifter_readback: assert property (@(posedge clk) disable iff (!rstn)
      u_dut.u_partition_o.u_NV_NVDLA_cdp.u_reg.reg_rd_en && u_dut.u_partition_o.u_NV_NVDLA_cdp.u_reg.reg_offset[11:0] == 12'h07c |->
      (u_dut.u_partition_o.u_NV_NVDLA_cdp.u_reg.reg_rd_data & 32'h0000001f) ==
        {27'd0,
         (u_dut.u_partition_o.u_NV_NVDLA_cdp.u_reg.reg2dp_producer ?
           u_dut.u_partition_o.u_NV_NVDLA_cdp.u_reg.reg2dp_d1_datin_shifter : u_dut.u_partition_o.u_NV_NVDLA_cdp.u_reg.reg2dp_d0_datin_shifter)});

  // semantic_class:        state-transition
  // semantic_domain:       architectural-state
  // evidence_origin:       external-document
  // evidence_locator:      hwarch.html, Ping-pong Synchronization / Implementation and programming sequence
  // evidence_independence: true
  // Completion switches the datapath bank and releases its enable.
  rubik_consumer_advances_on_completion: assert property (@(posedge clk) disable iff (!rstn)
      u_dut.u_partition_o.u_NV_NVDLA_rubik.u_regfile.dp2reg_done |=>
      !$stable(u_dut.u_partition_o.u_NV_NVDLA_rubik.u_regfile.dp2reg_consumer));
  rubik_consumer_holds_without_completion: assert property (@(posedge clk) disable iff (!rstn)
      !u_dut.u_partition_o.u_NV_NVDLA_rubik.u_regfile.dp2reg_done |=>
      $stable(u_dut.u_partition_o.u_NV_NVDLA_rubik.u_regfile.dp2reg_consumer));
  rubik_bank0_completion_clears_enable: assert property (@(posedge clk) disable iff (!rstn)
      u_dut.u_partition_o.u_NV_NVDLA_rubik.u_regfile.reg2dp_d0_op_en && u_dut.u_partition_o.u_NV_NVDLA_rubik.u_regfile.dp2reg_done &&
      u_dut.u_partition_o.u_NV_NVDLA_rubik.u_regfile.dp2reg_consumer == 1'b0 |=> !u_dut.u_partition_o.u_NV_NVDLA_rubik.u_regfile.reg2dp_d0_op_en);
  rubik_bank1_completion_clears_enable: assert property (@(posedge clk) disable iff (!rstn)
      u_dut.u_partition_o.u_NV_NVDLA_rubik.u_regfile.reg2dp_d1_op_en && u_dut.u_partition_o.u_NV_NVDLA_rubik.u_regfile.dp2reg_done &&
      u_dut.u_partition_o.u_NV_NVDLA_rubik.u_regfile.dp2reg_consumer == 1'b1 |=> !u_dut.u_partition_o.u_NV_NVDLA_rubik.u_regfile.reg2dp_d1_op_en);

  // semantic_class:        register-readback
  // semantic_domain:       software-interface
  // evidence_origin:       design-declaration
  // evidence_locator:      hwarch.html, RBK S_STATUS; nvdlav1 cmod/include/arnvdla.h, NVDLA_RBK_S_STATUS_0
  // evidence_independence: false
  // Byte address 0x10000; check only defined readable bits.
  // Derive idle/running/pending from enables and consumer, not a status alias.
  rubik_s_status_readback: assert property (@(posedge clk) disable iff (!rstn)
      u_dut.u_partition_o.u_NV_NVDLA_rubik.u_regfile.reg_rd_en && u_dut.u_partition_o.u_NV_NVDLA_rubik.u_regfile.reg_offset[11:0] == 12'h000 |->
      (u_dut.u_partition_o.u_NV_NVDLA_rubik.u_regfile.reg_rd_data & 32'h00030003) ==
        {14'd0,
         (u_dut.u_partition_o.u_NV_NVDLA_rubik.u_regfile.reg2dp_d1_op_en ?
           (u_dut.u_partition_o.u_NV_NVDLA_rubik.u_regfile.dp2reg_consumer == 1'b1 ? 2'd1 : 2'd2) : 2'd0),
         14'd0,
         (u_dut.u_partition_o.u_NV_NVDLA_rubik.u_regfile.reg2dp_d0_op_en ?
           (u_dut.u_partition_o.u_NV_NVDLA_rubik.u_regfile.dp2reg_consumer == 1'b0 ? 2'd1 : 2'd2) : 2'd0)});

  // semantic_class:        register-readback
  // semantic_domain:       software-interface
  // evidence_origin:       design-declaration
  // evidence_locator:      hwarch.html, RBK S_POINTER; nvdlav1 cmod/include/arnvdla.h, NVDLA_RBK_S_POINTER_0
  // evidence_independence: false
  // Byte address 0x10004; check only defined readable bits.
  rubik_s_pointer_readback: assert property (@(posedge clk) disable iff (!rstn)
      u_dut.u_partition_o.u_NV_NVDLA_rubik.u_regfile.reg_rd_en && u_dut.u_partition_o.u_NV_NVDLA_rubik.u_regfile.reg_offset[11:0] == 12'h004 |->
      (u_dut.u_partition_o.u_NV_NVDLA_rubik.u_regfile.reg_rd_data & 32'h00010001) ==
        {15'd0,
         u_dut.u_partition_o.u_NV_NVDLA_rubik.u_regfile.dp2reg_consumer,
         15'd0,
         u_dut.u_partition_o.u_NV_NVDLA_rubik.u_regfile.reg2dp_producer});

  // semantic_class:        register-readback
  // semantic_domain:       software-interface
  // evidence_origin:       design-declaration
  // evidence_locator:      hwarch.html, RBK D_OP_ENABLE; nvdlav1 cmod/include/arnvdla.h, NVDLA_RBK_D_OP_ENABLE_0
  // evidence_independence: false
  // Byte address 0x10008; check only defined readable bits.
  // The CSB producer selects the readable bank, independently of the consumer.
  rubik_d_op_enable_readback: assert property (@(posedge clk) disable iff (!rstn)
      u_dut.u_partition_o.u_NV_NVDLA_rubik.u_regfile.reg_rd_en && u_dut.u_partition_o.u_NV_NVDLA_rubik.u_regfile.reg_offset[11:0] == 12'h008 |->
      (u_dut.u_partition_o.u_NV_NVDLA_rubik.u_regfile.reg_rd_data & 32'h00000001) ==
        {31'd0,
         (u_dut.u_partition_o.u_NV_NVDLA_rubik.u_regfile.reg2dp_producer ?
           u_dut.u_partition_o.u_NV_NVDLA_rubik.u_regfile.reg2dp_d1_op_en : u_dut.u_partition_o.u_NV_NVDLA_rubik.u_regfile.reg2dp_d0_op_en)});

  // semantic_class:        register-readback
  // semantic_domain:       software-interface
  // evidence_origin:       design-declaration
  // evidence_locator:      hwarch.html, RBK D_DATAIN_SIZE_0; nvdlav1 cmod/include/arnvdla.h, NVDLA_RBK_D_DATAIN_SIZE_0_0
  // evidence_independence: false
  // Byte address 0x10014; check only defined readable bits.
  // The CSB producer selects the readable bank, independently of the consumer.
  rubik_d_datain_size_0_readback: assert property (@(posedge clk) disable iff (!rstn)
      u_dut.u_partition_o.u_NV_NVDLA_rubik.u_regfile.reg_rd_en && u_dut.u_partition_o.u_NV_NVDLA_rubik.u_regfile.reg_offset[11:0] == 12'h014 |->
      (u_dut.u_partition_o.u_NV_NVDLA_rubik.u_regfile.reg_rd_data & 32'h1fff1fff) ==
        {3'd0,
         (u_dut.u_partition_o.u_NV_NVDLA_rubik.u_regfile.reg2dp_producer ?
           u_dut.u_partition_o.u_NV_NVDLA_rubik.u_regfile.reg2dp_d1_datain_height : u_dut.u_partition_o.u_NV_NVDLA_rubik.u_regfile.reg2dp_d0_datain_height),
         3'd0,
         (u_dut.u_partition_o.u_NV_NVDLA_rubik.u_regfile.reg2dp_producer ?
           u_dut.u_partition_o.u_NV_NVDLA_rubik.u_regfile.reg2dp_d1_datain_width : u_dut.u_partition_o.u_NV_NVDLA_rubik.u_regfile.reg2dp_d0_datain_width)});

  // semantic_class:        register-readback
  // semantic_domain:       software-interface
  // evidence_origin:       design-declaration
  // evidence_locator:      hwarch.html, RBK D_DATAIN_SIZE_1; nvdlav1 cmod/include/arnvdla.h, NVDLA_RBK_D_DATAIN_SIZE_1_0
  // evidence_independence: false
  // Byte address 0x10018; check only defined readable bits.
  // The CSB producer selects the readable bank, independently of the consumer.
  rubik_d_datain_size_1_readback: assert property (@(posedge clk) disable iff (!rstn)
      u_dut.u_partition_o.u_NV_NVDLA_rubik.u_regfile.reg_rd_en && u_dut.u_partition_o.u_NV_NVDLA_rubik.u_regfile.reg_offset[11:0] == 12'h018 |->
      (u_dut.u_partition_o.u_NV_NVDLA_rubik.u_regfile.reg_rd_data & 32'h00001fff) ==
        {19'd0,
         (u_dut.u_partition_o.u_NV_NVDLA_rubik.u_regfile.reg2dp_producer ?
           u_dut.u_partition_o.u_NV_NVDLA_rubik.u_regfile.reg2dp_d1_datain_channel : u_dut.u_partition_o.u_NV_NVDLA_rubik.u_regfile.reg2dp_d0_datain_channel)});

  // semantic_class:        register-readback
  // semantic_domain:       software-interface
  // evidence_origin:       design-declaration
  // evidence_locator:      hwarch.html, RBK D_DAIN_ADDR_LOW; nvdlav1 cmod/include/arnvdla.h, NVDLA_RBK_D_DAIN_ADDR_LOW_0
  // evidence_independence: false
  // Byte address 0x10020; check only defined readable bits.
  // The CSB producer selects the readable bank, independently of the consumer.
  rubik_d_dain_addr_low_readback: assert property (@(posedge clk) disable iff (!rstn)
      u_dut.u_partition_o.u_NV_NVDLA_rubik.u_regfile.reg_rd_en && u_dut.u_partition_o.u_NV_NVDLA_rubik.u_regfile.reg_offset[11:0] == 12'h020 |->
      (u_dut.u_partition_o.u_NV_NVDLA_rubik.u_regfile.reg_rd_data & 32'hffffffe0) ==
        {(u_dut.u_partition_o.u_NV_NVDLA_rubik.u_regfile.reg2dp_producer ?
           u_dut.u_partition_o.u_NV_NVDLA_rubik.u_regfile.reg2dp_d1_dain_addr_low : u_dut.u_partition_o.u_NV_NVDLA_rubik.u_regfile.reg2dp_d0_dain_addr_low),
         5'd0});

  // semantic_class:        register-readback
  // semantic_domain:       software-interface
  // evidence_origin:       design-declaration
  // evidence_locator:      hwarch.html, RBK D_DAOUT_ADDR_LOW; nvdlav1 cmod/include/arnvdla.h, NVDLA_RBK_D_DAOUT_ADDR_LOW_0
  // evidence_independence: false
  // Byte address 0x1003c; check only defined readable bits.
  // The CSB producer selects the readable bank, independently of the consumer.
  rubik_d_daout_addr_low_readback: assert property (@(posedge clk) disable iff (!rstn)
      u_dut.u_partition_o.u_NV_NVDLA_rubik.u_regfile.reg_rd_en && u_dut.u_partition_o.u_NV_NVDLA_rubik.u_regfile.reg_offset[11:0] == 12'h03c |->
      (u_dut.u_partition_o.u_NV_NVDLA_rubik.u_regfile.reg_rd_data & 32'hffffffe0) ==
        {(u_dut.u_partition_o.u_NV_NVDLA_rubik.u_regfile.reg2dp_producer ?
           u_dut.u_partition_o.u_NV_NVDLA_rubik.u_regfile.reg2dp_d1_daout_addr_low : u_dut.u_partition_o.u_NV_NVDLA_rubik.u_regfile.reg2dp_d0_daout_addr_low),
         5'd0});
endmodule
