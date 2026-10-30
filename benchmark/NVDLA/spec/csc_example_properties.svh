  // This example reuses the documented ping-pong configuration promise
  // from nvdla_spec.sv, with CSC itself as the design under study. Its reset
  // is the CSC input reset, not the whole-chip external reset. This context
  // must not be reported as a whole-NVDLA proof.
  // entry_class:           environment-fact
  // environment_fact:      reset-contract
  // reset_port:            nvdla_core_rstn
  // reset_polarity:        active-low
  // reset_style:           asynchronous
  // evidence_origin:       external-document
  // evidence_locator:      https://nvdla.org/hw/v1/integration_guide.html, Clock and reset interface
  // evidence_independence: true
  reset_contract_power_on: assume property (@(posedge nvdla_core_clk) !nvdla_core_rstn);

  // semantic_class:        configuration-lock
  // semantic_domain:       software-configuration
  // evidence_origin:       external-document
  // evidence_locator:      https://nvdla.org/hw/v1/hwarch.html, Ping-pong Synchronization Mechanism
  // evidence_independence: true
  // Software writes to an enabled configuration group are discarded.
  csc_bank0_configuration_locked: assert property (@(posedge nvdla_core_clk) disable iff (!nvdla_core_rstn)
      u_dut.u_regfile.reg2dp_d0_op_en |=>
      $stable({u_dut.u_regfile.reg2dp_d0_datain_width_ext,
               u_dut.u_regfile.reg2dp_d0_datain_height_ext,
               u_dut.u_regfile.reg2dp_d0_rls_slices,
               u_dut.u_regfile.reg2dp_d0_data_bank}));
