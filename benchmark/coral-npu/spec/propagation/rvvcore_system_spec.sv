// RvvCore system-boundary propagation source; see experiment/propagation-expansion-20261103/coral/README.md.
module rvvcore_system_spec(
    input  logic         clk,
    input  logic         rstn,

    input  logic [6:0]   vstart,
    input  logic [1:0]   vxrm,
    input  logic         vxsat,
    input  logic [2:0]   frm,

    input  logic [3:0]   inst_valid,
    input  logic [235:0] inst_data,
    output logic [3:0]   inst_ready,

    input  logic [7:0]   reg_read_valid,
    input  logic [255:0] reg_read_data,
    input  logic [127:0] freg_read_data,

    output logic [3:0]   reg_write_valid,
    output logic [19:0]  reg_write_addr,
    output logic [127:0] reg_write_data,

    output logic         async_rd_valid,
    output logic [4:0]   async_rd_addr,
    output logic [31:0]  async_rd_data,
    input  logic         async_rd_ready,

    output logic         async_frd_valid,
    output logic [4:0]   async_frd_addr,
    output logic [31:0]  async_frd_data,
    input  logic         async_frd_ready,

    output logic [1:0]   uop_lsu_valid_rvv2lsu,
    output logic [1:0]   uop_lsu_idx_valid_rvv2lsu,
    output logic [9:0]   uop_lsu_idx_addr_rvv2lsu,
    output logic [255:0] uop_lsu_idx_data_rvv2lsu,
    output logic [1:0]   uop_lsu_vregfile_valid_rvv2lsu,
    output logic [9:0]   uop_lsu_vregfile_addr_rvv2lsu,
    output logic [255:0] uop_lsu_vregfile_data_rvv2lsu,
    output logic [1:0]   uop_lsu_v0_valid_rvv2lsu,
    output logic [31:0]  uop_lsu_v0_data_rvv2lsu,
    input  logic [1:0]   uop_lsu_ready_lsu2rvv,

    input  logic [1:0]   uop_lsu_valid_lsu2rvv,
    input  logic [9:0]   uop_lsu_addr_lsu2rvv,
    input  logic [255:0] uop_lsu_wdata_lsu2rvv,
    input  logic [1:0]   uop_lsu_last_lsu2rvv,
    output logic [1:0]   uop_lsu_ready_rvv2lsu,

    output logic         vcsr_valid,
    output logic [29:0]  vector_csr,
    input  logic         vcsr_ready,

    output logic         config_state_valid,
    output logic [29:0]  config_state,

    output logic         rvv_idle,
    output logic [3:0]   queue_capacity,

    output logic [855:0] rd_rob2rt_o,
    output logic [3:0]   rd_valid_rob2rt_o,

    output logic         trap_valid_o,
    output logic [58:0]  trap_data_o,

    output logic         wr_vxsat_valid_o,
    output logic         wr_vxsat_o
);

    RvvCore u_dut(
        .clk(clk),
        .rstn(rstn),
        .vstart(vstart),
        .vxrm(vxrm),
        .vxsat(vxsat),
        .frm(frm),
        .inst_valid(inst_valid),
        .inst_data(inst_data),
        .inst_ready(inst_ready),
        .reg_read_valid(reg_read_valid),
        .reg_read_data(reg_read_data),
        .freg_read_data(freg_read_data),
        .reg_write_valid(reg_write_valid),
        .reg_write_addr(reg_write_addr),
        .reg_write_data(reg_write_data),
        .async_rd_valid(async_rd_valid),
        .async_rd_addr(async_rd_addr),
        .async_rd_data(async_rd_data),
        .async_rd_ready(async_rd_ready),
        .async_frd_valid(async_frd_valid),
        .async_frd_addr(async_frd_addr),
        .async_frd_data(async_frd_data),
        .async_frd_ready(async_frd_ready),
        .uop_lsu_valid_rvv2lsu(uop_lsu_valid_rvv2lsu),
        .uop_lsu_idx_valid_rvv2lsu(uop_lsu_idx_valid_rvv2lsu),
        .uop_lsu_idx_addr_rvv2lsu(uop_lsu_idx_addr_rvv2lsu),
        .uop_lsu_idx_data_rvv2lsu(uop_lsu_idx_data_rvv2lsu),
        .uop_lsu_vregfile_valid_rvv2lsu(uop_lsu_vregfile_valid_rvv2lsu),
        .uop_lsu_vregfile_addr_rvv2lsu(uop_lsu_vregfile_addr_rvv2lsu),
        .uop_lsu_vregfile_data_rvv2lsu(uop_lsu_vregfile_data_rvv2lsu),
        .uop_lsu_v0_valid_rvv2lsu(uop_lsu_v0_valid_rvv2lsu),
        .uop_lsu_v0_data_rvv2lsu(uop_lsu_v0_data_rvv2lsu),
        .uop_lsu_ready_lsu2rvv(uop_lsu_ready_lsu2rvv),
        .uop_lsu_valid_lsu2rvv(uop_lsu_valid_lsu2rvv),
        .uop_lsu_addr_lsu2rvv(uop_lsu_addr_lsu2rvv),
        .uop_lsu_wdata_lsu2rvv(uop_lsu_wdata_lsu2rvv),
        .uop_lsu_last_lsu2rvv(uop_lsu_last_lsu2rvv),
        .uop_lsu_ready_rvv2lsu(uop_lsu_ready_rvv2lsu),
        .vcsr_valid(vcsr_valid),
        .vector_csr(vector_csr),
        .vcsr_ready(vcsr_ready),
        .config_state_valid(config_state_valid),
        .config_state(config_state),
        .rvv_idle(rvv_idle),
        .queue_capacity(queue_capacity),
        .rd_rob2rt_o(rd_rob2rt_o),
        .rd_valid_rob2rt_o(rd_valid_rob2rt_o),
        .trap_valid_o(trap_valid_o),
        .trap_data_o(trap_data_o),
        .wr_vxsat_valid_o(wr_vxsat_valid_o),
        .wr_vxsat_o(wr_vxsat_o)
    );

    // Preserved from rvvcore_spec.sv:305; design-declaration: RvvCore.sv:24 (the port); RvvFrontEnd.sv:326-327
    reset_contract_power_on: assume property (@(posedge clk) !rstn);

    // Preserved from rvvcore_spec.sv:365; io-convention: no document supplied
    // Removed by Leiqi 11-08 review: rvvcore_reset_no_inst_accept; see removal-list.csv.

    // Preserved from rvvcore_spec.sv:368; io-convention: no document supplied
    rvvcore_reset_no_config_writeback: assert property (@(posedge clk) !rstn |=> reg_write_valid == 4'b0000);

    // Preserved from rvvcore_spec.sv:371; io-convention: no document supplied
    rvvcore_reset_no_async_writeback: assert property (@(posedge clk) !rstn |=> !async_rd_valid);

    // Preserved from rvvcore_spec.sv:374; io-convention: no document supplied
    rvvcore_reset_no_trap: assert property (@(posedge clk) !rstn |=> !trap_valid_o);

    // Preserved from rvvcore_spec.sv:377; io-convention: no document supplied
    rvvcore_reset_no_lsu_request: assert property (@(posedge clk) !rstn |=> uop_lsu_valid_rvv2lsu == 2'b00);

    // Preserved from rvvcore_spec.sv:380; io-convention: no document supplied
    rvvcore_reset_no_vcsr_update: assert property (@(posedge clk) !rstn |=> !vcsr_valid);

    // Preserved from rvvcore_spec.sv:383; io-convention: no document supplied
    rvvcore_reset_no_retire: assert property (@(posedge clk) !rstn |=> rd_valid_rob2rt_o == 4'b0000);

    // Preserved from rvvcore_spec.sv:386; io-convention: no document supplied
    rvvcore_reset_no_vxsat_write: assert property (@(posedge clk) !rstn |=> !wr_vxsat_valid_o);

    // Preserved from rvvcore_spec.sv:419; io-convention: no document supplied
    rvvcore_inst_offer_persists: assume property (@(posedge clk) disable iff (!rstn) inst_valid[0] && !inst_ready[0] |=> inst_valid[0]);

    // Preserved from rvvcore_spec.sv:422; io-convention: no document supplied
    rvvcore_vcsr_request_persists: assert property (@(posedge clk) disable iff (!rstn) vcsr_valid && !vcsr_ready |=> vcsr_valid);

    // Preserved from rvvcore_spec.sv:425; io-convention: no document supplied
    rvvcore_async_rd_request_persists: assert property (@(posedge clk) disable iff (!rstn) async_rd_valid && !async_rd_ready |=> async_rd_valid);

    // Preserved from rvvcore_spec.sv:428; io-convention: no document supplied
    rvvcore_lsu_request_persists_0: assert property (@(posedge clk) disable iff (!rstn) uop_lsu_valid_rvv2lsu[0] && !uop_lsu_ready_lsu2rvv[0] |=> uop_lsu_valid_rvv2lsu[0]);

    // Preserved from rvvcore_spec.sv:432; io-convention: no document supplied
    // Reviewed 11-08: FIFO slot 1 shifts to slot 0 after slot 0 is accepted (rvv_backend.sv:703-756)
    rvvcore_lsu_request_persists_1: assert property (@(posedge clk) disable iff (!rstn) uop_lsu_valid_rvv2lsu[1] && !uop_lsu_ready_lsu2rvv[1] |=> uop_lsu_valid_rvv2lsu[0]);

    // Preserved from rvvcore_spec.sv:445; design-declaration: RvvCore.sv:15,90 (parameter N=4; queue_capacity port width $clog2(2*N+1))
    rvvcore_capacity_within_interface: assert property (@(posedge clk) disable iff (!rstn) queue_capacity <= 4'd8);

    // Preserved from rvvcore_spec.sv:466; io-convention: no document supplied
    rvvcore_vcsr_payload_stable: assert property (@(posedge clk) disable iff (!rstn) vcsr_valid && !vcsr_ready |=> $stable(vector_csr));

    // Preserved from rvvcore_spec.sv:469; io-convention: no document supplied
    rvvcore_async_rd_payload_stable: assert property (@(posedge clk) disable iff (!rstn) async_rd_valid && !async_rd_ready |=> $stable(async_rd_addr) && $stable(async_rd_data));

    // Preserved from rvvcore_spec.sv:475; io-convention: no document supplied
    rvvcore_lsu_payload_stable_0: assert property (@(posedge clk) disable iff (!rstn) uop_lsu_valid_rvv2lsu[0] && !uop_lsu_ready_lsu2rvv[0] |=> $stable(uop_lsu_vregfile_addr_rvv2lsu[4:0]) && $stable(uop_lsu_vregfile_data_rvv2lsu[127:0]));

    // Preserved from rvvcore_spec.sv:487; io-convention: no document supplied
    rvvcore_lsu_payload_stable_1: assert property (@(posedge clk) disable iff (!rstn) uop_lsu_valid_rvv2lsu[1] && !uop_lsu_ready_lsu2rvv[1] |=> $stable(uop_lsu_vregfile_addr_rvv2lsu[9:5]) && $stable(uop_lsu_vregfile_data_rvv2lsu[255:128]));

    // Preserved from rvvcore_spec.sv:493; io-convention: no document supplied
    rvvcore_inst_payload_stable: assume property (@(posedge clk) disable iff (!rstn) inst_valid[0] && !inst_ready[0] |=> $stable(inst_data[58:0]));

    // Preserved from rvvcore_spec.sv:520; external-normative-document: RVV v1.0 §5 (LOAD-FP, STORE-FP, OP-V)
    rvvcore_inst_major_opcode_defined: assume property (@(posedge clk) disable iff (!rstn) (!inst_valid[0] || inst_data[26:25] != 2'b11) && (!inst_valid[1] || inst_data[85:84] != 2'b11) && (!inst_valid[2] || inst_data[144:143] != 2'b11) && (!inst_valid[3] || inst_data[203:202] != 2'b11));

    // Preserved from rvvcore_spec.sv:642; external-normative-document: RVV v1.0 §19 (row 010100 x OPIVV is blank)
    rvvcore_inst_no_reserved_opivv: assume property (@(posedge clk) disable iff (!rstn) inst_valid[0] && inst_data[26:25] == 2'b10 && inst_data[7:5] == 3'b000 |-> inst_data[24:19] != 6'b010100);

    // Preserved from rvvcore_spec.sv:649; external-normative-document: RVV v1.0 §19 (row 000010 x OPIVI is blank)
    rvvcore_inst_no_reserved_opivi: assume property (@(posedge clk) disable iff (!rstn) inst_valid[0] && inst_data[26:25] == 2'b10 && inst_data[7:5] == 3'b011 |-> inst_data[24:19] != 6'b000010);

    // Preserved from rvvcore_spec.sv:657; external-normative-document: RVV v1.0 §19 (row 110000 x OPIVX is blank)
    rvvcore_inst_no_reserved_opivx: assume property (@(posedge clk) disable iff (!rstn) inst_valid[0] && inst_data[26:25] == 2'b10 && inst_data[7:5] == 3'b100 |-> inst_data[24:19] != 6'b110000);

    // Preserved from rvvcore_spec.sv:665; external-normative-document: RVV v1.0 §19 (row 001110 x OPMVV is blank)
    rvvcore_inst_no_reserved_opmvv: assume property (@(posedge clk) disable iff (!rstn) inst_valid[0] && inst_data[26:25] == 2'b10 && inst_data[7:5] == 3'b010 |-> inst_data[24:19] != 6'b001110);

    // Preserved from rvvcore_spec.sv:673; external-normative-document: RVV v1.0 §19 (row 000000 x OPMVX is blank)
    rvvcore_inst_no_reserved_opmvx: assume property (@(posedge clk) disable iff (!rstn) inst_valid[0] && inst_data[26:25] == 2'b10 && inst_data[7:5] == 3'b110 |-> inst_data[24:19] != 6'b000000);

    // Preserved from rvvcore_spec.sv:779; external-normative-document: RVV v1.0 §7.3 ("Vector loads and stores are encoded using width values that are not claimed by the standard scalar floating-point loads and stores"); §7.3 Table 13 (vector rows are width 000/101/110/111)
    rvvcore_inst_lsu_width_is_vector: assume property (@(posedge clk) disable iff (!rstn) inst_valid[0] && (inst_data[26:25] == 2'b00 || inst_data[26:25] == 2'b01) |-> inst_data[7:5] == 3'b000 || inst_data[7:5] == 3'b101 || inst_data[7:5] == 3'b110 || inst_data[7:5] == 3'b111);

    // Preserved from rvvcore_spec.sv:790; external-normative-document: RVV v1.0 §7.3 ("The mew bit (inst[28]) when set is expected to be used to encode expanded memory sizes of 128 bits and above, but these encodings are currently reserved"); §7.3 Table 13 (row `Reserved: mew=1')
    rvvcore_inst_lsu_mew_reserved: assume property (@(posedge clk) disable iff (!rstn) inst_valid[0] && (inst_data[26:25] == 2'b00 || inst_data[26:25] == 2'b01) |-> !inst_data[21]);

    // Preserved from rvvcore_spec.sv:805; external-normative-document: RVV v1.0 §7.2 Table 11 lumop ("other encodings reserved"); §7.1 (lumop is insn[24:20] and only under mop=00)
    rvvcore_inst_lumop_defined: assume property (@(posedge clk) disable iff (!rstn) inst_valid[0] && inst_data[26:25] == 2'b00 && inst_data[20:19] == 2'b00 |-> inst_data[17:13] == 5'b00000 || inst_data[17:13] == 5'b01000 || inst_data[17:13] == 5'b01011 || inst_data[17:13] == 5'b10000);

    // Preserved from rvvcore_spec.sv:815; external-normative-document: RVV v1.0 §7.2 Table 12 sumop ("other encodings reserved"); §7.1 (sumop is insn[24:20] and only under mop=00)
    rvvcore_inst_sumop_defined: assume property (@(posedge clk) disable iff (!rstn) inst_valid[0] && inst_data[26:25] == 2'b01 && inst_data[20:19] == 2'b00 |-> inst_data[17:13] == 5'b00000 || inst_data[17:13] == 5'b01000 || inst_data[17:13] == 5'b01011);

    // Preserved from rvvcore_spec.sv:828; external-normative-document: RVV v1.0 §7.9 ("Only NFIELDS values of 1, 2, 4, 8 are supported, with other values reserved"); §7.9 (whole-register figures: mop=00, lumop/sumop=01000)
    rvvcore_inst_whole_reg_nfields: assume property (@(posedge clk) disable iff (!rstn) inst_valid[0] && (inst_data[26:25] == 2'b00 || inst_data[26:25] == 2'b01) && inst_data[20:19] == 2'b00 && inst_data[17:13] == 5'b01000 |-> inst_data[24:22] == 3'b000 || inst_data[24:22] == 3'b001 || inst_data[24:22] == 3'b011 || inst_data[24:22] == 3'b111);

    // Preserved from rvvcore_spec.sv:845; external-normative-document: RVV v1.0 §15.1 ("Vector mask logical instructions are always unmasked, so there are no inactive elements, and the encodings with vm=0 are reserved"); §19 (OPMVV rows 011000-011111)
    rvvcore_inst_mask_logical_unmasked: assume property (@(posedge clk) disable iff (!rstn) inst_valid[0] && inst_data[26:25] == 2'b10 && inst_data[7:5] == 3'b010 && inst_data[24:22] == 3'b011 |-> inst_data[18]);

    // Preserved from rvvcore_spec.sv:858; external-normative-document: RVV v1.0 §16.1 ("The encodings corresponding to the masked versions (vm=0) of vmv.x.s and vmv.s.x are reserved"); §19 Table 20 (VRXUNARY0, vs2=00000), Table 21 (VWXUNARY0, vs1=00000)
    rvvcore_inst_scalar_move_unmasked: assume property (@(posedge clk) disable iff (!rstn) inst_valid[0] && inst_data[26:25] == 2'b10 && inst_data[24:19] == 6'b010000 && ((inst_data[7:5] == 3'b010 && inst_data[12:8] == 5'b00000) || (inst_data[7:5] == 3'b110 && inst_data[17:13] == 5'b00000)) |-> inst_data[18]);

    // Preserved from rvvcore_spec.sv:872; external-normative-document: RVV v1.0 §16.5 ("vcompress is encoded as an unmasked instruction (vm=1). The equivalent masked instruction (vm=0) is reserved"); §19 (OPMVV row 010111)
    rvvcore_inst_vcompress_unmasked: assume property (@(posedge clk) disable iff (!rstn) inst_valid[0] && inst_data[26:25] == 2'b10 && inst_data[7:5] == 3'b010 && inst_data[24:19] == 6'b010111 |-> inst_data[18]);

    // Preserved from rvvcore_spec.sv:883; external-normative-document: RVV v1.0 §16.6 ("The value of NREG must be 1, 2, 4, or 8, and values of simm[4:0] other than 0, 1, 3, and 7 are reserved"); §19 (OPIVI row 100111, vmv<nr>r)
    rvvcore_inst_vmvnr_nreg_defined: assume property (@(posedge clk) disable iff (!rstn) inst_valid[0] && inst_data[26:25] == 2'b10 && inst_data[7:5] == 3'b011 && inst_data[24:19] == 6'b100111 |-> inst_data[12:8] == 5'b00000 || inst_data[12:8] == 5'b00001 || inst_data[12:8] == 5'b00011 || inst_data[12:8] == 5'b00111);

    // Preserved from rvvcore_spec.sv:919; external-normative-document: RVV v1.0 §11.3 ("If the source EEW is not a supported width, or source EMUL would be below the minimum legal LMUL, the instruction encoding is reserved"); §18.2 Table 19 (Zve32x supported EEW 8, 16, 32); §19 Table 22 (VXUNARY0, vs1=00010 vzext.vf8, 00011 vsext.vf8)
    rvvcore_inst_no_vf8_extension: assume property (@(posedge clk) disable iff (!rstn) inst_valid[0] && inst_data[26:25] == 2'b10 && inst_data[7:5] == 3'b010 && inst_data[24:19] == 6'b010010 |-> inst_data[12:8] != 5'b00010 && inst_data[12:8] != 5'b00011);

    // Preserved from rvvcore_spec.sv:978; external-normative-document: RVV v1.0 §5.2 ("if a vector instruction would require greater than 8 vector registers in a group, the instruction encoding is reserved. For example, a widening operation that produces a widened vector register group result when LMUL=8 is reserved as this would imply a result EMUL=16"); §3.4.2 (vlmul encoding, 011=8); §19 (OPMVV/OPMVX rows 110000-111111)
    rvvcore_inst_widening_not_lmul8: assume property (@(posedge clk) disable iff (!rstn) inst_valid[0] && inst_data[26:25] == 2'b10 && (inst_data[7:5] == 3'b010 || inst_data[7:5] == 3'b110) && inst_data[24:23] == 2'b11 && inst_data[24:19] != 6'b111001 && config_state_valid && !config_state[29] |-> config_state[2:0] != 3'b011);

    // Preserved from rvvcore_spec.sv:1067; external-normative-document: RVV v1.0 §5.2 ("The largest vector register group used by an instruction can not be greater than 8 vector registers (i.e., EMUL<=8), and if a vector instruction would require greater than 8 vector registers in a group, the instruction encoding is reserved"); §10.3 (narrowing encodings follow §5.2); §19 (OPIVV/OPIVX/OPIVI rows 101100-101111)
    rvvcore_inst_narrowing_not_lmul8: assume property (@(posedge clk) disable iff (!rstn) inst_valid[0] && inst_data[26:25] == 2'b10 && (inst_data[7:5] == 3'b000 || inst_data[7:5] == 3'b011 || inst_data[7:5] == 3'b100) && inst_data[24:21] == 4'b1011 && config_state_valid && !config_state[29] |-> config_state[2:0] != 3'b011);

    // Preserved from rvvcore_spec.sv:1112; external-normative-document: riscv-unprivileged-20250508 §30.5.2 ("A vector register cannot be used to provide source operands with more than one EEW for a single instruction. An encoding that would result in the same vector register being read with two or more different EEWs, including when the vector register appears at different positions within two or more vector register groups, is reserved"); RVV v1.0 §5.2 (groups start at their lowest-numbered register); §11.2 and §19 (OPMVV rows 110100-110111, the .w forms)
    rvvcore_inst_wv_sources_distinct_eew: assume property (@(posedge clk) disable iff (!rstn) inst_valid[0] && inst_data[26:25] == 2'b10 && inst_data[7:5] == 3'b010 && inst_data[24:21] == 4'b1101 && config_state_valid && !config_state[29] && config_state[2:0] != 3'b100 && config_state[2:0] != 3'b011 |-> (config_state[2:0] == 3'b000) ? (inst_data[12:9] != inst_data[17:14]) : (config_state[2:0] == 3'b001) ? (inst_data[12:10] != inst_data[17:15]) : (config_state[2:0] == 3'b010) ? (inst_data[12:11] != inst_data[17:16]) : (inst_data[12:8] != inst_data[17:13]));

    // Preserved from rvvcore_spec.sv:1133; external-normative-document: riscv-unprivileged-20250508 §30.5.2 ("An encoding that would result in the same vector register being read with two or more different EEWs, including when the vector register appears at different positions within two or more vector register groups, is reserved"); RVV v1.0 §5.2; §11.7 and §12.5 (the narrowing shifts and clips); §19 (OPIVV rows 101100-101111)
    rvvcore_inst_narrowing_sources_distinct_eew: assume property (@(posedge clk) disable iff (!rstn) inst_valid[0] && inst_data[26:25] == 2'b10 && inst_data[7:5] == 3'b000 && inst_data[24:21] == 4'b1011 && config_state_valid && !config_state[29] && config_state[2:0] != 3'b100 && config_state[2:0] != 3'b011 |-> (config_state[2:0] == 3'b000) ? (inst_data[12:9] != inst_data[17:14]) : (config_state[2:0] == 3'b001) ? (inst_data[12:10] != inst_data[17:15]) : (config_state[2:0] == 3'b010) ? (inst_data[12:11] != inst_data[17:16]) : (inst_data[12:8] != inst_data[17:13]));

    // Preserved from rvvcore_spec.sv:1169; external-normative-document: RVV v1.0 §11.3 ("The EEW of the source is 1/2, 1/4, or 1/8 of SEW, while EMUL of the source is (EEW/SEW)*LMUL" and "If the source EEW is not a supported width, or source EMUL would be below the minimum legal LMUL, the instruction encoding is reserved"); §3.4.2 (minimum legal LMUL is SEWMIN/ELEN); §18.2 Table 19 (Zve32x supported EEW 8, 16, 32); §19 Table 22 (VXUNARY0 vs1 selectors)
    rvvcore_inst_extension_source_supported: assume property (@(posedge clk) disable iff (!rstn) inst_valid[0] && inst_data[26:25] == 2'b10 && inst_data[7:5] == 3'b010 && inst_data[24:19] == 6'b010010 && config_state_valid && !config_state[29] |-> ((inst_data[12:8] != 5'b00110 && inst_data[12:8] != 5'b00111) || (config_state[8:6] != 3'b000 && config_state[2:0] != 3'b110)) && ((inst_data[12:8] != 5'b00100 && inst_data[12:8] != 5'b00101) || (config_state[8:6] == 3'b010 && config_state[2:0] != 3'b110 && config_state[2:0] != 3'b111)));

    // Preserved from rvvcore_spec.sv:1198; external-normative-document: RVV v1.0 §16.4 ("The vrgatherei16.vv form uses SEW/LMUL for the data in vs2 but EEW=16 and EMUL = (16/SEW)*LMUL for the indices in vs1"); §5.2 ("if a vector instruction would require greater than 8 vector registers in a group, the instruction encoding is reserved"); §19 (OPIVV row 001110, vrgatherei16)
    rvvcore_inst_vrgatherei16_index_emul_bound: assume property (@(posedge clk) disable iff (!rstn) inst_valid[0] && inst_data[26:25] == 2'b10 && inst_data[7:5] == 3'b000 && inst_data[24:19] == 6'b001110 && config_state_valid && !config_state[29] |-> !(config_state[8:6] == 3'b000 && config_state[2:0] == 3'b011));

    // Preserved from rvvcore_spec.sv:1219; external-normative-document: RVV v1.0 §7.9 ("The encoded number of registers must be a power of 2 and the vector register numbers must be aligned as with a vector register group, otherwise the instruction encoding is reserved"); §7.9 (whole-register figures: mop=00, lumop/sumop=01000); Table 14 (NFIELDS encoding, nf = NREG-1)
    rvvcore_inst_whole_reg_alignment: assume property (@(posedge clk) disable iff (!rstn) inst_valid[0] && (inst_data[26:25] == 2'b00 || inst_data[26:25] == 2'b01) && inst_data[20:19] == 2'b00 && inst_data[17:13] == 5'b01000 |-> (inst_data[24:22] != 3'b001 || !inst_data[0]) && (inst_data[24:22] != 3'b011 || inst_data[1:0] == 2'b00) && (inst_data[24:22] != 3'b111 || inst_data[2:0] == 3'b000));

    // Preserved from rvvcore_spec.sv:1236; external-normative-document: RVV v1.0 §16.6 ("The source and destination vector register numbers must be aligned appropriately for the vector register group size, and encodings with other vector register numbers are reserved"); §16.6 (simm[2:0] = NREG-1, same encoding as nf[2:0]); §19 (OPIVI row 100111, vmv<nr>r)
    rvvcore_inst_vmvnr_alignment: assume property (@(posedge clk) disable iff (!rstn) inst_valid[0] && inst_data[26:25] == 2'b10 && inst_data[7:5] == 3'b011 && inst_data[24:19] == 6'b100111 |-> (inst_data[12:8] != 5'b00001 || (!inst_data[0] && !inst_data[13])) && (inst_data[12:8] != 5'b00011 || (inst_data[1:0] == 2'b00 && inst_data[14:13] == 2'b00)) && (inst_data[12:8] != 5'b00111 || (inst_data[2:0] == 3'b000 && inst_data[15:13] == 3'b000)));

    // Preserved from rvvcore_spec.sv:1294; external-normative-document: RVV v1.0 §7.3 ("Vector loads and stores have an EEW encoded directly in the instruction. The corresponding EMUL is calculated as EMUL = (EEW/SEW)*LMUL. If the EMUL would be out of range (EMUL>8 or EMUL<1/8), the instruction encoding is reserved"); §7.3 Table 13 (width 000/101/110 are EEW 8/16/32); §3.4.2 (vlmul is a signed exponent)
    rvvcore_inst_lsu_emul_within_range: assume property (@(posedge clk) disable iff (!rstn) inst_valid[0] && (inst_data[26:25] == 2'b00 || inst_data[26:25] == 2'b01) && !inst_data[21] && (inst_data[7:5] == 3'b000 || inst_data[7:5] == 3'b101 || inst_data[7:5] == 3'b110) && (inst_data[20:19] != 2'b00 || (inst_data[17:13] != 5'b01000 && inst_data[17:13] != 5'b01011)) && config_state_valid && !config_state[29] && config_state[2:0] != 3'b100 |-> (((inst_data[7:5] == 3'b000) ? 4'd0 : (inst_data[7:5] == 3'b101) ? 4'd1 : 4'd2) + {1'b0, ~config_state[2], config_state[1:0]}) >= ({1'b0, config_state[8:6]} + 4'd1) && (((inst_data[7:5] == 3'b000) ? 4'd0 : (inst_data[7:5] == 3'b101) ? 4'd1 : 4'd2) + {1'b0, ~config_state[2], config_state[1:0]}) <= ({1'b0, config_state[8:6]} + 4'd7));

    // Preserved from rvvcore_spec.sv:1327; external-normative-document: RVV v1.0 §7.3 ("The vector register groups must have legal register specifiers for the selected EMUL, otherwise the instruction encoding is reserved"); §7.3 (unit-/constant-stride use the encoded EEW/EMUL for the data values); §5.2 (a group is specified by its lowest-numbered register)
    rvvcore_inst_lsu_group_alignment: assume property (@(posedge clk) disable iff (!rstn) inst_valid[0] && (inst_data[26:25] == 2'b00 || inst_data[26:25] == 2'b01) && !inst_data[21] && !inst_data[19] && (inst_data[7:5] == 3'b000 || inst_data[7:5] == 3'b101 || inst_data[7:5] == 3'b110) && (inst_data[20:19] != 2'b00 || (inst_data[17:13] != 5'b01000 && inst_data[17:13] != 5'b01011)) && config_state_valid && !config_state[29] && config_state[2:0] != 3'b100 |-> ((((inst_data[7:5] == 3'b000) ? 4'd0 : (inst_data[7:5] == 3'b101) ? 4'd1 : 4'd2) + {1'b0, ~config_state[2], config_state[1:0]}) != ({1'b0, config_state[8:6]} + 4'd5) || !inst_data[0]) && ((((inst_data[7:5] == 3'b000) ? 4'd0 : (inst_data[7:5] == 3'b101) ? 4'd1 : 4'd2) + {1'b0, ~config_state[2], config_state[1:0]}) != ({1'b0, config_state[8:6]} + 4'd6) || inst_data[1:0] == 2'b00) && ((((inst_data[7:5] == 3'b000) ? 4'd0 : (inst_data[7:5] == 3'b101) ? 4'd1 : 4'd2) + {1'b0, ~config_state[2], config_state[1:0]}) != ({1'b0, config_state[8:6]} + 4'd7) || inst_data[2:0] == 3'b000));

    // Preserved from rvvcore_spec.sv:1358; external-normative-document: RVV v1.0 §7.8 ("The EMUL setting must be such that EMUL * NFIELDS <= 8, otherwise the instruction encoding is reserved"); §7.2 Table 14 (NFIELDS encoding, nf = NFIELDS-1); §7.3 (EMUL = (EEW/SEW)*LMUL)
    rvvcore_inst_lsu_emul_nfields_bound: assume property (@(posedge clk) disable iff (!rstn) inst_valid[0] && (inst_data[26:25] == 2'b00 || inst_data[26:25] == 2'b01) && !inst_data[21] && !inst_data[19] && (inst_data[7:5] == 3'b000 || inst_data[7:5] == 3'b101 || inst_data[7:5] == 3'b110) && (inst_data[20:19] != 2'b00 || (inst_data[17:13] != 5'b01000 && inst_data[17:13] != 5'b01011)) && config_state_valid && !config_state[29] && config_state[2:0] != 3'b100 |-> ((((inst_data[7:5] == 3'b000) ? 4'd0 : (inst_data[7:5] == 3'b101) ? 4'd1 : 4'd2) + {1'b0, ~config_state[2], config_state[1:0]}) != ({1'b0, config_state[8:6]} + 4'd5) || inst_data[24:22] <= 3'd3) && ((((inst_data[7:5] == 3'b000) ? 4'd0 : (inst_data[7:5] == 3'b101) ? 4'd1 : 4'd2) + {1'b0, ~config_state[2], config_state[1:0]}) != ({1'b0, config_state[8:6]} + 4'd6) || inst_data[24:22] <= 3'd1) && ((((inst_data[7:5] == 3'b000) ? 4'd0 : (inst_data[7:5] == 3'b101) ? 4'd1 : 4'd2) + {1'b0, ~config_state[2], config_state[1:0]}) != ({1'b0, config_state[8:6]} + 4'd7) || inst_data[24:22] == 3'b000));

    // Preserved from rvvcore_spec.sv:1433; external-normative-document: RVV v1.0 §6.2 ("When rs1=x0 and rd=x0, the instruction operates as if the current vector length in vl is used as the AVL ... This form can only be used when VLMAX and hence vl is not actually changed by the new SEW/LMUL ratio. Use of the instruction with a new SEW/LMUL ratio that would result in a change of VLMAX is reserved"); §3.4.2 (VLMAX = LMUL*VLEN/SEW; vlmul is a signed exponent); §6.1 (vsetvli zimm layout)
    rvvcore_inst_vsetvli_x0_x0_keeps_vlmax: assume property (@(posedge clk) disable iff (!rstn) inst_valid[0] && inst_data[26:25] == 2'b10 && inst_data[7:5] == 3'b111 && !inst_data[24] && inst_data[4:0] == 5'b00000 && inst_data[12:8] == 5'b00000 && inst_data[15:13] != 3'b100 && !inst_data[18] && inst_data[18:16] != 3'b011 && config_state_valid && !config_state[29] && config_state[2:0] != 3'b100 |-> ({1'b0, ~inst_data[15], inst_data[14:13]} + {1'b0, config_state[8:6]}) == ({1'b0, ~config_state[2], config_state[1:0]} + {1'b0, inst_data[18:16]}));

    // Preserved from rvvcore_spec.sv:1456; external-normative-document: riscv-unprivileged-20250508 §30.6.2 ("Use of the instruction with a new SEW/LMUL ratio that would result in a change of VLMAX is reserved. Use of the instruction is also reserved if vill was 1 beforehand. Implementations may set vill in either case"); RVV v1.0 §6.2 Table 8 (the rd=x0, rs1=x0 row); §6.1 (vsetvl is insn[31:25]=1000000)
    rvvcore_inst_vsetvl_x0_x0_not_under_vill: assume property (@(posedge clk) disable iff (!rstn) inst_valid[0] && inst_data[26:25] == 2'b10 && inst_data[7:5] == 3'b111 && (!inst_data[24] || inst_data[24:18] == 7'b1000000) && inst_data[4:0] == 5'b00000 && inst_data[12:8] == 5'b00000 && config_state_valid |-> !config_state[29]);

    // Preserved from rvvcore_spec.sv:1519; external-normative-document: RVV v1.0 §3.4.4 (vill: remaining vtype bits shall be zero)
    rvvcore_published_vill_zeroes_vtype: assert property (@(posedge clk) disable iff (!rstn) config_state_valid && config_state[29] |-> config_state[13:12] == 2'b00 && config_state[8:6] == 3'b000 && config_state[2:0] == 3'b000);

    // Preserved from rvvcore_spec.sv:1530; external-normative-document: RVV v1.0 §3.4.4 (vill: remaining vtype bits shall be zero)
    // Removed by Leiqi 11-08 review: rvvcore_vcsr_vill_zeroes_vtype; see removal-list.csv.

    // Preserved from rvvcore_spec.sv:1539; external-normative-document: RVV v1.0 §3.4.1 Table 3
    // Reviewed 11-08: Remove config_state_valid guard; stronger state invariant
    rvvcore_published_vsew_defined: assert property (@(posedge clk) disable iff (!rstn) !config_state[29] |-> !config_state[8]);

    // Preserved from rvvcore_spec.sv:1548; external-normative-document: RVV v1.0 §3.4.2 (vlmul encodings; LMUL < SEWMIN/ELEN reserved)
    // Reviewed 11-08: Remove config_state_valid guard; stronger state invariant
    rvvcore_published_vlmul_supported: assert property (@(posedge clk) disable iff (!rstn) !config_state[29] |-> config_state[2:0] != 3'b100 && config_state[2:0] != 3'b101);

    // Preserved from rvvcore_spec.sv:1558; external-normative-document: RVV v1.0 §6.3 rule 5(c); §3.4.2 (VLMAX)
    // Reviewed 11-08: Remove config_state_valid guard; stronger state invariant
    rvvcore_published_vl_within_vlmax: assert property (@(posedge clk) disable iff (!rstn) config_state[28:21] <= 8'd128);

    // Preserved from rvvcore_spec.sv:1566; external-normative-document: RVV v1.0 §18.2 Table 19 (Zve32x: FP64=N, ELEN=32)
    // Reviewed 11-08: Remove config_state_valid guard; stronger state invariant
    rvvcore_zve32x_no_sew64_published: assert property (@(posedge clk) disable iff (!rstn) !config_state[29] |-> config_state[8:6] != 3'b011);

    // Preserved from rvvcore_spec.sv:1581; external-normative-document: RVV v1.0 §18.2 Table 19; §18.2 (Zve32x excludes §16.2 FP scalar move)
    rvvcore_zve32x_no_fp_writeback: assert property (@(posedge clk) disable iff (!rstn) !async_frd_valid);

    // Preserved from rvvcore_spec.sv:1621; external-normative-document: RVV v1.0 §6.1 ("If the vtype setting is not supported by the implementation, then the vill bit is set in vtype, the remaining bits in vtype are set to zero, and the vl register is also set to zero")
    // Reviewed 11-08: Remove config_state_valid guard; stronger state invariant
    rvvcore_published_vill_zeroes_vl: assert property (@(posedge clk) disable iff (!rstn) config_state[29] |-> config_state[28:21] == 8'd0);

    // Preserved from rvvcore_spec.sv:1634; external-normative-document: RVV v1.0 §6.1 ("... and the vl register is also set to zero")
    // Removed by Leiqi 11-08 review: rvvcore_vcsr_vill_zeroes_vl; see removal-list.csv.

    // Preserved from rvvcore_spec.sv:1729; external-normative-document: RVV v1.0 §3.7 ("The use of vstart values greater than the largest element index for the current SEW setting is reserved"); §3.7 Note (VLMAX_max uses the largest LMUL and smallest SEW); §3.4.2 (VLMAX)
    rvvcore_vstart_within_element_range: assume property (@(posedge clk) disable iff (!rstn) config_state_valid && !config_state[29] |-> (config_state[8:6] == 3'b000) ? (vstart <= 7'd127) : (config_state[8:6] == 3'b001) ? (vstart <= 7'd63) : (config_state[8:6] == 3'b010) ? (vstart <= 7'd31) : 1'b1);

    // Preserved from rvvcore_spec.sv:1853; external-normative-document: RVV v1.0 §6.3 rule 5(c) ("vl <= VLMAX"); §3.4.2 ("VLMAX = LMUL*VLEN/SEW"; LMUL >= SEWMIN/ELEN and SEW between SEWMIN and LMUL*ELEN); §18.2 Table 19 (Zve32x: ELEN=32, EEW 8/16/32)
    // Reviewed 11-08: Remove config_state_valid guard; stronger state invariant
    rvvcore_published_vl_within_vtype_vlmax: assert property (@(posedge clk) disable iff (!rstn) !config_state[29] |-> (config_state[8:6] == 3'b000) ? ((config_state[2:0] == 3'b000) ? (config_state[28:21] <= 8'd16) : (config_state[2:0] == 3'b001) ? (config_state[28:21] <= 8'd32) : (config_state[2:0] == 3'b010) ? (config_state[28:21] <= 8'd64) : (config_state[2:0] == 3'b011) ? (config_state[28:21] <= 8'd128) : (config_state[2:0] == 3'b111) ? (config_state[28:21] <= 8'd8) : (config_state[2:0] == 3'b110) ? (config_state[28:21] <= 8'd4) : 1'b1) : (config_state[8:6] == 3'b001) ? ((config_state[2:0] == 3'b000) ? (config_state[28:21] <= 8'd8) : (config_state[2:0] == 3'b001) ? (config_state[28:21] <= 8'd16) : (config_state[2:0] == 3'b010) ? (config_state[28:21] <= 8'd32) : (config_state[2:0] == 3'b011) ? (config_state[28:21] <= 8'd64) : (config_state[2:0] == 3'b111) ? (config_state[28:21] <= 8'd4) : 1'b1) : (config_state[8:6] == 3'b010) ? ((config_state[2:0] == 3'b000) ? (config_state[28:21] <= 8'd4) : (config_state[2:0] == 3'b001) ? (config_state[28:21] <= 8'd8) : (config_state[2:0] == 3'b010) ? (config_state[28:21] <= 8'd16) : (config_state[2:0] == 3'b011) ? (config_state[28:21] <= 8'd32) : 1'b1) : 1'b1);

    // Preserved from rvvcore_spec.sv:1899; external-normative-document: RVV v1.0 §3.4.2 ("An attempt to set an unsupported SEW and LMUL configuration sets the vill bit in vtype"); §6.1 ("If the vtype setting is not supported by the implementation, then the vill bit is set in vtype"); §3.4.1 Table 3 (vsew 1xx reserved); §18.2 Table 19 (Zve32x: ELEN=32, SEWMIN=8, EEW 8/16/32); §6.1 (vsetvli/vsetivli zimm layout)
    rvvcore_unsupported_vtype_sets_vill: assert property (@(posedge clk) disable iff (!rstn) inst_valid[0] && inst_ready[0] && !inst_ready[1] && !inst_ready[2] && !inst_ready[3] && inst_data[26:25] == 2'b10 && inst_data[7:5] == 3'b111 && (!inst_data[24] || inst_data[24:23] == 2'b11) && (inst_data[15:13] == 3'b100 || inst_data[15:13] == 3'b101 || inst_data[18] || inst_data[18:16] == 3'b011 || (inst_data[15:13] == 3'b110 && inst_data[18:16] != 3'b000) || (inst_data[15:13] == 3'b111 && inst_data[18:16] == 3'b010)) |=> ##1 config_state[29]);

    // Preserved from rvvcore_spec.sv:1947; external-normative-document: RVV v1.0 §3.4.2 ("Implementations must provide fractional LMUL settings that allow the narrowest supported type to occupy a fraction of a vector register corresponding to the ratio of the narrowest supported type's width to that of the largest supported type's width" and "For a given supported fractional LMUL setting, implementations must support SEW settings between SEWMIN and LMUL * ELEN, inclusive"); §3.4.3 ("all systems must support all four options"); §18.2 (all Zve* "support the vector configuration instructions"); §3.4.4 (all bits of the vtype argument must be considered)
    rvvcore_supported_vtype_no_vill: assert property (@(posedge clk) disable iff (!rstn) inst_valid[0] && inst_ready[0] && !inst_ready[1] && !inst_ready[2] && !inst_ready[3] && inst_data[26:25] == 2'b10 && inst_data[7:5] == 3'b111 && !inst_data[24] && inst_data[23:21] == 3'b000 && ((inst_data[18:16] == 3'b000 && (inst_data[15:13] == 3'b000 || inst_data[15:13] == 3'b001 || inst_data[15:13] == 3'b010 || inst_data[15:13] == 3'b011 || inst_data[15:13] == 3'b110 || inst_data[15:13] == 3'b111)) || (inst_data[18:16] == 3'b001 && (inst_data[15:13] == 3'b000 || inst_data[15:13] == 3'b001 || inst_data[15:13] == 3'b010 || inst_data[15:13] == 3'b011 || inst_data[15:13] == 3'b111)) || (inst_data[18:16] == 3'b010 && (inst_data[15:13] == 3'b000 || inst_data[15:13] == 3'b001 || inst_data[15:13] == 3'b010 || inst_data[15:13] == 3'b011))) |=> ##1 !config_state[29]);

    // Preserved from rvvcore_spec.sv:1989; external-normative-document: RVV v1.0 §3.4.4 ("All bits of the vtype argument must be considered in determining if the value is supported by the implementation"); riscv-unprivileged-20250508 §30.3.4.4 ("Implementations must consider all bits of the vtype value to determine if the configuration is supported. An unsupported value in any location within the vtype value must result in vill being set"); RVV v1.0 §3.4 ("Bits vtype[XLEN-2:8] should be written with zero, and non-zero values in this field are reserved")
    rvvcore_reserved_vtype_bits_set_vill: assert property (@(posedge clk) disable iff (!rstn) inst_valid[0] && inst_ready[0] && !inst_ready[1] && !inst_ready[2] && !inst_ready[3] && inst_data[26:25] == 2'b10 && inst_data[7:5] == 3'b111 && !inst_data[24] && inst_data[23:21] != 3'b000 |=> ##1 config_state[29]);

    // Preserved from rvvcore_spec.sv:2038; external-normative-document: RVV v1.0 §3.4 ("The read-only XLEN-wide vector type CSR, vtype ... can only be updated by vset{i}vl{i} instructions"); §3.5 ("The XLEN-bit-wide read-only vl CSR can only be updated by the vset{i}vl{i} instructions, and the fault-only-first vector load instruction variants"); §6 (vset{i}vl{i} is OP-V funct3=111); §7.2 Table 11 (the fault-only-first form is mop=00, lumop=10000)
    rvvcore_vtype_and_vl_change_only_on_config: assert property (@(posedge clk) disable iff (!rstn) !(inst_ready[0] && inst_data[26:25] == 2'b10 && inst_data[7:5] == 3'b111) && !(inst_ready[1] && inst_data[85:84] == 2'b10 && inst_data[66:64] == 3'b111) && !(inst_ready[2] && inst_data[144:143] == 2'b10 && inst_data[125:123] == 3'b111) && !(inst_ready[3] && inst_data[203:202] == 2'b10 && inst_data[184:182] == 3'b111) && !(inst_ready[0] && inst_data[26:25] == 2'b00 && inst_data[20:19] == 2'b00 && inst_data[17:13] == 5'b10000) && !(inst_ready[1] && inst_data[85:84] == 2'b00 && inst_data[79:78] == 2'b00 && inst_data[76:72] == 5'b10000) && !(inst_ready[2] && inst_data[144:143] == 2'b00 && inst_data[138:137] == 2'b00 && inst_data[135:131] == 5'b10000) && !(inst_ready[3] && inst_data[203:202] == 2'b00 && inst_data[197:196] == 2'b00 && inst_data[194:190] == 5'b10000) |=> ##1 ($stable(config_state[29:21]) && $stable(config_state[13:12]) && $stable(config_state[8:0])));

    // Preserved from rvvcore_spec.sv:2084; external-normative-document: RVV v1.0 §3.4.1 Table 3
    // Removed by Leiqi 11-08 review: rvvcore_vcsr_vsew_defined; see removal-list.csv.

    // Preserved from rvvcore_spec.sv:2090; external-normative-document: RVV v1.0 §3.4.2 (vlmul encodings; LMUL < SEWMIN/ELEN reserved)
    // Removed by Leiqi 11-08 review: rvvcore_vcsr_vlmul_supported; see removal-list.csv.

    // Preserved from rvvcore_spec.sv:2101; external-normative-document: RVV v1.0 §6.3 rule 5(c); §3.4.2 (VLMAX)
    // Removed by Leiqi 11-08 review: rvvcore_vcsr_vl_within_vlmax; see removal-list.csv.

    // Preserved from rvvcore_spec.sv:2107; external-normative-document: RVV v1.0 §18.2 Table 19 (Zve32x: FP64=N, ELEN=32)
    // Removed by Leiqi 11-08 review: rvvcore_zve32x_no_sew64_vcsr; see removal-list.csv.

    // Preserved from rvvcore_spec.sv:2132; design-embedded-assertion: RvvFrontEnd.sv:449-454 (design's own assert); RVV v1.0 §10.1 (funct3 encoding)
    rvvcore_scalar_operand_supplied: assume property (@(posedge clk) disable iff (!rstn) inst_valid[0] && inst_ready[0] && inst_data[26:25] == 2'b10 && inst_data[7] |-> reg_read_valid[0]);

    // Preserved from rvvcore_spec.sv:2159; external-normative-document: RVV v1.0 §11.4 ("Encodings corresponding to the unmasked versions (vm=1) are reserved"); §19 for the two rows
    rvvcore_inst_carry_requires_mask: assume property (@(posedge clk) disable iff (!rstn) inst_valid[0] && inst_data[26:25] == 2'b10 && ((inst_data[24:19] == 6'b010000 && (inst_data[7:5] == 3'b000 || inst_data[7:5] == 3'b011 || inst_data[7:5] == 3'b100)) || (inst_data[24:19] == 6'b010010 && (inst_data[7:5] == 3'b000 || inst_data[7:5] == 3'b100))) |-> !inst_data[18]);

    // Preserved from rvvcore_spec.sv:2177; external-normative-document: RVV v1.0 §11.16 ("The first operand specifier (vs2) must contain v0, and any other vector register number in vs2 is reserved")
    rvvcore_inst_move_requires_v0_vs2: assume property (@(posedge clk) disable iff (!rstn) inst_valid[0] && inst_data[26:25] == 2'b10 && (inst_data[7:5] == 3'b000 || inst_data[7:5] == 3'b011 || inst_data[7:5] == 3'b100) && inst_data[24:19] == 6'b010111 && inst_data[18] |-> inst_data[17:13] == 5'b00000);

    // Preserved from rvvcore_spec.sv:2210; external-normative-document: RVV v1.0 §15.9 ("The vs2 field of the instruction must be set to v0, otherwise the encoding is reserved"); §19 Table 27 (VMUNARY0, vs1=10001 is vid)
    rvvcore_inst_vid_requires_v0_vs2: assume property (@(posedge clk) disable iff (!rstn) inst_valid[0] && inst_data[26:25] == 2'b10 && inst_data[7:5] == 3'b010 && inst_data[24:19] == 6'b010100 && inst_data[12:8] == 5'b10001 |-> inst_data[17:13] == 5'b00000);

    // Preserved from rvvcore_spec.sv:2256; external-normative-document: RVV v1.0 §11.4 ("For vadc and vsbc, the instruction encoding is reserved if the destination vector register is v0")
    rvvcore_inst_carry_vd_not_v0: assume property (@(posedge clk) disable iff (!rstn) inst_valid[0] && inst_data[26:25] == 2'b10 && ((inst_data[24:19] == 6'b010000 && (inst_data[7:5] == 3'b000 || inst_data[7:5] == 3'b011 || inst_data[7:5] == 3'b100)) || (inst_data[24:19] == 6'b010010 && (inst_data[7:5] == 3'b000 || inst_data[7:5] == 3'b100))) |-> inst_data[4:0] != 5'b00000);

    // Preserved from rvvcore_spec.sv:2269; external-normative-document: RVV v1.0 §5.3 ("The destination vector register group for a masked vector instruction cannot overlap the source mask register (v0) ... These instruction encodings are reserved"); §11.1 (vadd encoding)
    rvvcore_inst_masked_vadd_vd_not_v0: assume property (@(posedge clk) disable iff (!rstn) inst_valid[0] && inst_data[26:25] == 2'b10 && inst_data[7:5] == 3'b000 && inst_data[24:19] == 6'b000000 && !inst_data[18] |-> inst_data[4:0] != 5'b00000);

    // Preserved from rvvcore_spec.sv:2293; external-normative-document: RVV v1.0 §5.2 ("Using other than the lowest-numbered vector register to specify a vector register group is a reserved encoding"); §3.4.2 (vlmul encoding); §11.1 (vadd encoding)
    rvvcore_inst_vadd_group_alignment_arch: assume property (@(posedge clk) disable iff (!rstn) inst_valid[0] && inst_data[26:25] == 2'b10 && inst_data[7:5] == 3'b000 && inst_data[24:19] == 6'b000000 && config_state_valid |-> !((config_state[2:0] == 3'b001 && (inst_data[0] || inst_data[8] || inst_data[13])) || (config_state[2:0] == 3'b010 && (inst_data[1:0] != 2'b00 || inst_data[9:8] != 2'b00 || inst_data[14:13] != 2'b00)) || (config_state[2:0] == 3'b011 && (inst_data[2:0] != 3'b000 || inst_data[10:8] != 3'b000 || inst_data[15:13] != 3'b000))));

    // Preserved from rvvcore_spec.sv:2377; external-normative-document: RVV v1.0 §16.3.1 ("The destination vector register group for vslideup cannot overlap the source vector register group, otherwise the instruction encoding is reserved"); §5.2 (groups start at their lowest-numbered register); §19 (OPIVX/OPIVI row 001110, vslideup)
    rvvcore_inst_vslideup_no_overlap: assume property (@(posedge clk) disable iff (!rstn) inst_valid[0] && inst_data[26:25] == 2'b10 && (inst_data[7:5] == 3'b100 || inst_data[7:5] == 3'b011) && inst_data[24:19] == 6'b001110 && config_state_valid && !config_state[29] && config_state[2:0] != 3'b100 |-> (config_state[2:0] == 3'b001) ? (inst_data[4:1] != inst_data[17:14]) : (config_state[2:0] == 3'b010) ? (inst_data[4:2] != inst_data[17:15]) : (config_state[2:0] == 3'b011) ? (inst_data[4:3] != inst_data[17:16]) : (inst_data[4:0] != inst_data[17:13]));

    // Preserved from rvvcore_spec.sv:2427; external-normative-document: RVV v1.0 §16.4 ("For any vrgather instruction, the destination vector register group cannot overlap with the source vector register groups, otherwise the instruction encoding is reserved"); §16.4 (the .vx/.vi index is a scalar or immediate, not a group); §5.2 (groups start at their lowest-numbered register); §19 (row 001100 marked V/X/I, vrgather)
    rvvcore_inst_vrgather_no_overlap: assume property (@(posedge clk) disable iff (!rstn) inst_valid[0] && inst_data[26:25] == 2'b10 && (inst_data[7:5] == 3'b000 || inst_data[7:5] == 3'b100 || inst_data[7:5] == 3'b011) && inst_data[24:19] == 6'b001100 && config_state_valid && !config_state[29] && config_state[2:0] != 3'b100 |-> ((config_state[2:0] == 3'b001) ? (inst_data[4:1] != inst_data[17:14]) : (config_state[2:0] == 3'b010) ? (inst_data[4:2] != inst_data[17:15]) : (config_state[2:0] == 3'b011) ? (inst_data[4:3] != inst_data[17:16]) : (inst_data[4:0] != inst_data[17:13])) && (inst_data[7:5] != 3'b000 || ((config_state[2:0] == 3'b001) ? (inst_data[4:1] != inst_data[12:9]) : (config_state[2:0] == 3'b010) ? (inst_data[4:2] != inst_data[12:10]) : (config_state[2:0] == 3'b011) ? (inst_data[4:3] != inst_data[12:11]) : (inst_data[4:0] != inst_data[12:8]))));

    // Preserved from rvvcore_spec.sv:2458; external-normative-document: RVV v1.0 §16.5 ("The destination vector register group cannot overlap the source vector register group or the source mask register, otherwise the instruction encoding is reserved"); §5.2 ("For the purpose of determining register group overlap constraints, mask elements have EEW=1"); §19 (OPMVV row 010111, vcompress)
    rvvcore_inst_vcompress_no_overlap: assume property (@(posedge clk) disable iff (!rstn) inst_valid[0] && inst_data[26:25] == 2'b10 && inst_data[7:5] == 3'b010 && inst_data[24:19] == 6'b010111 && config_state_valid && !config_state[29] && config_state[2:0] != 3'b100 |-> (config_state[2:0] == 3'b001) ? (inst_data[4:1] != inst_data[17:14] && inst_data[4:1] != inst_data[12:9]) : (config_state[2:0] == 3'b010) ? (inst_data[4:2] != inst_data[17:15] && inst_data[4:2] != inst_data[12:10]) : (config_state[2:0] == 3'b011) ? (inst_data[4:3] != inst_data[17:16] && inst_data[4:3] != inst_data[12:11]) : (inst_data[4:0] != inst_data[17:13] && inst_data[4:0] != inst_data[12:8]));

    // Preserved from rvvcore_spec.sv:2508; external-normative-document: RVV v1.0 §15.4 ("The destination register cannot overlap the source register and, if masked, cannot overlap the mask register ('v0')"); §15.1 (a mask operand occupies a single vector register regardless of vlmul); §5.2 (mask elements have EEW=1); §19 Table 27 (VMUNARY0, vs1=00001 vmsbf)
    rvvcore_inst_vmsbf_no_overlap: assume property (@(posedge clk) disable iff (!rstn) inst_valid[0] && inst_data[26:25] == 2'b10 && inst_data[7:5] == 3'b010 && inst_data[24:19] == 6'b010100 && inst_data[12:8] == 5'b00001 |-> inst_data[4:0] != inst_data[17:13] && (inst_data[18] || inst_data[4:0] != 5'b00000));

    // Preserved from rvvcore_spec.sv:2516; external-normative-document: RVV v1.0 §15.6 ("The destination register cannot overlap the source register and, if masked, cannot overlap the mask register ('v0')"); §15.1; §5.2; §19 Table 27 (VMUNARY0, vs1=00010 vmsof)
    rvvcore_inst_vmsof_no_overlap: assume property (@(posedge clk) disable iff (!rstn) inst_valid[0] && inst_data[26:25] == 2'b10 && inst_data[7:5] == 3'b010 && inst_data[24:19] == 6'b010100 && inst_data[12:8] == 5'b00010 |-> inst_data[4:0] != inst_data[17:13] && (inst_data[18] || inst_data[4:0] != 5'b00000));

    // Preserved from rvvcore_spec.sv:2524; external-normative-document: RVV v1.0 §15.5 ("The destination register cannot overlap the source register and, if masked, cannot overlap the mask register ('v0')"); §15.1; §5.2; §19 Table 27 (VMUNARY0, vs1=00011 vmsif)
    rvvcore_inst_vmsif_no_overlap: assume property (@(posedge clk) disable iff (!rstn) inst_valid[0] && inst_data[26:25] == 2'b10 && inst_data[7:5] == 3'b010 && inst_data[24:19] == 6'b010100 && inst_data[12:8] == 5'b00011 |-> inst_data[4:0] != inst_data[17:13] && (inst_data[18] || inst_data[4:0] != 5'b00000));

    // Preserved from rvvcore_spec.sv:2541; external-normative-document: RVV v1.0 §15.8 ("The destination register group cannot overlap the source register and, if masked, cannot overlap the mask register (v0)"); §5.2 (groups start at their lowest-numbered register; mask elements have EEW=1); §19 Table 27 (VMUNARY0, vs1=10000 viota)
    rvvcore_inst_viota_no_overlap: assume property (@(posedge clk) disable iff (!rstn) inst_valid[0] && inst_data[26:25] == 2'b10 && inst_data[7:5] == 3'b010 && inst_data[24:19] == 6'b010100 && inst_data[12:8] == 5'b10000 && config_state_valid && !config_state[29] && config_state[2:0] != 3'b100 |-> (config_state[2:0] == 3'b001) ? (inst_data[4:1] != inst_data[17:14] && (inst_data[18] || inst_data[4:1] != 4'b0000)) : (config_state[2:0] == 3'b010) ? (inst_data[4:2] != inst_data[17:15] && (inst_data[18] || inst_data[4:2] != 3'b000)) : (config_state[2:0] == 3'b011) ? (inst_data[4:3] != inst_data[17:16] && (inst_data[18] || inst_data[4:3] != 2'b00)) : (inst_data[4:0] != inst_data[17:13] && (inst_data[18] || inst_data[4:0] != 5'b00000)));

    // Preserved from rvvcore_spec.sv:2568; external-normative-document: RVV v1.0 §16.3.3 ("The vslide1up instruction requires that the destination vector register group does not overlap the source vector register group. Otherwise, the instruction encoding is reserved"); §5.2 (groups start at their lowest-numbered register); §19 (OPMVX row 001110, vslide1up)
    rvvcore_inst_vslide1up_no_overlap: assume property (@(posedge clk) disable iff (!rstn) inst_valid[0] && inst_data[26:25] == 2'b10 && inst_data[7:5] == 3'b110 && inst_data[24:19] == 6'b001110 && config_state_valid && !config_state[29] && config_state[2:0] != 3'b100 |-> (config_state[2:0] == 3'b001) ? (inst_data[4:1] != inst_data[17:14]) : (config_state[2:0] == 3'b010) ? (inst_data[4:2] != inst_data[17:15]) : (config_state[2:0] == 3'b011) ? (inst_data[4:3] != inst_data[17:16]) : (inst_data[4:0] != inst_data[17:13]));

    // Preserved from rvvcore_spec.sv:2608; external-normative-document: RVV v1.0 §16.4 ("For any vrgather instruction, the destination vector register group cannot overlap with the source vector register groups, otherwise the instruction encoding is reserved"); §16.4 ("The vrgatherei16.vv form uses SEW/LMUL for the data in vs2 but EEW=16 and EMUL = (16/SEW)*LMUL for the indices in vs1"); §5.2 (groups start at their lowest-numbered register); §19 (OPIVV row 001110, vrgatherei16)
    rvvcore_inst_vrgatherei16_no_overlap: assume property (@(posedge clk) disable iff (!rstn) inst_valid[0] && inst_data[26:25] == 2'b10 && inst_data[7:5] == 3'b000 && inst_data[24:19] == 6'b001110 && config_state_valid && !config_state[29] && config_state[2:0] != 3'b100 |-> ((config_state[2:0] == 3'b001) ? (inst_data[4:1] != inst_data[17:14]) : (config_state[2:0] == 3'b010) ? (inst_data[4:2] != inst_data[17:15]) : (config_state[2:0] == 3'b011) ? (inst_data[4:3] != inst_data[17:16]) : (inst_data[4:0] != inst_data[17:13])) && ((config_state[8:6] == 3'b000) ? ((config_state[2:0] == 3'b000) ? (inst_data[4:1] != inst_data[12:9]) : (config_state[2:0] == 3'b001) ? (inst_data[4:2] != inst_data[12:10]) : (config_state[2:0] == 3'b010) ? (inst_data[4:3] != inst_data[12:11]) : (config_state[2:0] == 3'b011) ? 1'b1 : (inst_data[4:0] != inst_data[12:8])) : ((config_state[2:0] == 3'b001) ? (inst_data[4:1] != inst_data[12:9]) : (config_state[2:0] == 3'b010) ? (inst_data[4:2] != inst_data[12:10]) : (config_state[2:0] == 3'b011) ? (inst_data[4:3] != inst_data[12:11]) : (inst_data[4:0] != inst_data[12:8]))));

    // Preserved from rvvcore_spec.sv:2655; design-declaration: RvvCore.sv:43,48 (two writeback paths, declared disjoint by function)
    rvvcore_writeback_paths_disjoint: assert property (@(posedge clk) disable iff (!rstn) async_rd_valid |-> (!reg_write_valid[0] || reg_write_addr[4:0] != async_rd_addr) && (!reg_write_valid[1] || reg_write_addr[9:5] != async_rd_addr) && (!reg_write_valid[2] || reg_write_addr[14:10] != async_rd_addr) && (!reg_write_valid[3] || reg_write_addr[19:15] != async_rd_addr));

    // Preserved from rvvcore_spec.sv:2696; design-declaration: RvvCore.sv:43,48 (two writeback paths, declared disjoint by function)
    // Removed by Leiqi 11-08 review: rvvcore_config_writeback_lanes_disjoint; see removal-list.csv.

    // Preserved from rvvcore_spec.sv:2730; rtl-inferred: no document supplied (RvvCore.sv:162-177 shows
    rvvcore_lsu_writeback_ports_disjoint: assume property (@(posedge clk) disable iff (!rstn) !(uop_lsu_valid_lsu2rvv[0] && uop_lsu_valid_lsu2rvv[1]) || uop_lsu_addr_lsu2rvv[4:0] != uop_lsu_addr_lsu2rvv[9:5]);

    // Preserved from rvvcore_spec.sv:2752; design-declaration: RvvCore.sv:88-89 (rvv_idle port and its declared purpose)
    rvvcore_idle_excludes_lsu_request: assert property (@(posedge clk) disable iff (!rstn) rvv_idle |-> uop_lsu_valid_rvv2lsu == 2'b00);

    // Preserved from rvvcore_spec.sv:2755; design-declaration: RvvCore.sv:88-89 (rvv_idle port and its declared purpose)
    rvvcore_idle_excludes_retire: assert property (@(posedge clk) disable iff (!rstn) rvv_idle |-> rd_valid_rob2rt_o == 4'b0000);

    // Preserved from rvvcore_spec.sv:2758; design-declaration: RvvCore.sv:88-89 (rvv_idle port and its declared purpose)
    rvvcore_idle_excludes_config_writeback: assert property (@(posedge clk) disable iff (!rstn) rvv_idle |-> reg_write_valid == 4'b0000);

    // Preserved from rvvcore_spec.sv:2794; design-declaration: RvvCore.sv:88-89 (rvv_idle port and its declared purpose)
    rvvcore_idle_excludes_async_writeback: assert property (@(posedge clk) disable iff (!rstn) rvv_idle |-> !async_rd_valid);

    // Preserved from rvvcore_spec.sv:2801; design-declaration: RvvCore.sv:88-89 (rvv_idle port and its declared purpose)
    rvvcore_idle_excludes_vcsr_update: assert property (@(posedge clk) disable iff (!rstn) rvv_idle |-> !vcsr_valid);

    // Preserved from rvvcore_spec.sv:2809; design-declaration: RvvCore.sv:88-89 (rvv_idle port and its declared purpose)
    rvvcore_idle_excludes_vxsat_write: assert property (@(posedge clk) disable iff (!rstn) rvv_idle |-> !wr_vxsat_valid_o);

    // Preserved from rvvcore_spec.sv:2861; rtl-inferred: no document supplied (RvvCore.sv:88-89 declares
    rvvcore_idle_excludes_trap: assert property (@(posedge clk) disable iff (!rstn) rvv_idle |-> !trap_valid_o);

    // Preserved from rvvcore_spec.sv:2883; rtl-inferred: no document supplied (RvvCore.sv:88-89 declares
    rvvcore_idle_drops_on_inst_accept: assert property (@(posedge clk) disable iff (!rstn) rvv_idle && inst_valid[0] && inst_ready[0] |=> !rvv_idle);

    // Preserved from rvvcore_spec.sv:2919; external-normative-document: RVV v1.0 §3.4.4 (vill raises illegal-instruction); §11.1 (vadd encoding)
    rvvcore_vill_traps_vtype_dependent: assert property (@(posedge clk) disable iff (!rstn) config_state_valid && config_state[29] && inst_valid[0] && inst_ready[0] && inst_data[26:25] == 2'b10 && inst_data[7:5] == 3'b000 && inst_data[24:19] == 6'b000000 |=> trap_valid_o);

    // Preserved from rvvcore_spec.sv:3013; external-normative-document: RVV v1.0 §14 preamble ("Vector reduction operations raise an illegal instruction exception if vstart is non-zero"); §14.1; §19 (OPMVV rows 000000-000111)
    rvvcore_vstart_traps_int_reduction: assert property (@(posedge clk) disable iff (!rstn) config_state_valid && config_state[20:14] != 7'd0 && inst_valid[0] && inst_ready[0] && inst_data[26:25] == 2'b10 && inst_data[7:5] == 3'b010 && inst_data[24:22] == 3'b000 |=> trap_valid_o);

    // Preserved from rvvcore_spec.sv:3024; external-normative-document: RVV v1.0 §14 preamble; §14.2; §19 (OPIVV rows 110000, 110001)
    rvvcore_vstart_traps_widening_reduction: assert property (@(posedge clk) disable iff (!rstn) config_state_valid && config_state[20:14] != 7'd0 && inst_valid[0] && inst_ready[0] && inst_data[26:25] == 2'b10 && inst_data[7:5] == 3'b000 && (inst_data[24:19] == 6'b110000 || inst_data[24:19] == 6'b110001) |=> trap_valid_o);

    // Preserved from rvvcore_spec.sv:3033; external-normative-document: RVV v1.0 §15.2 ("The vcpop.m instruction will raise an illegal instruction exception if vstart is non-zero"); §19 Table 21 (VWXUNARY0, vs1=10000)
    rvvcore_vstart_traps_vcpop: assert property (@(posedge clk) disable iff (!rstn) config_state_valid && config_state[20:14] != 7'd0 && inst_valid[0] && inst_ready[0] && inst_data[26:25] == 2'b10 && inst_data[7:5] == 3'b010 && inst_data[24:19] == 6'b010000 && inst_data[12:8] == 5'b10000 |=> trap_valid_o);

    // Preserved from rvvcore_spec.sv:3041; external-normative-document: RVV v1.0 §15.3 ("The vfirst instruction will raise an illegal instruction exception if vstart is non-zero"); §19 Table 21 (VWXUNARY0, vs1=10001)
    rvvcore_vstart_traps_vfirst: assert property (@(posedge clk) disable iff (!rstn) config_state_valid && config_state[20:14] != 7'd0 && inst_valid[0] && inst_ready[0] && inst_data[26:25] == 2'b10 && inst_data[7:5] == 3'b010 && inst_data[24:19] == 6'b010000 && inst_data[12:8] == 5'b10001 |=> trap_valid_o);

    // Preserved from rvvcore_spec.sv:3049; external-normative-document: RVV v1.0 §15.4 ("The vmsbf instruction will raise an illegal instruction exception if vstart is non-zero"); §19 Table 27 (VMUNARY0, vs1=00001)
    rvvcore_vstart_traps_vmsbf: assert property (@(posedge clk) disable iff (!rstn) config_state_valid && config_state[20:14] != 7'd0 && inst_valid[0] && inst_ready[0] && inst_data[26:25] == 2'b10 && inst_data[7:5] == 3'b010 && inst_data[24:19] == 6'b010100 && inst_data[12:8] == 5'b00001 |=> trap_valid_o);

    // Preserved from rvvcore_spec.sv:3057; external-normative-document: RVV v1.0 §15.5 ("The vmsif instruction will raise an illegal instruction exception if vstart is non-zero"); §19 Table 27 (VMUNARY0, vs1=00011)
    rvvcore_vstart_traps_vmsif: assert property (@(posedge clk) disable iff (!rstn) config_state_valid && config_state[20:14] != 7'd0 && inst_valid[0] && inst_ready[0] && inst_data[26:25] == 2'b10 && inst_data[7:5] == 3'b010 && inst_data[24:19] == 6'b010100 && inst_data[12:8] == 5'b00011 |=> trap_valid_o);

    // Preserved from rvvcore_spec.sv:3065; external-normative-document: RVV v1.0 §15.6 ("The vmsof instruction will raise an illegal instruction exception if vstart is non-zero"); §19 Table 27 (VMUNARY0, vs1=00010)
    rvvcore_vstart_traps_vmsof: assert property (@(posedge clk) disable iff (!rstn) config_state_valid && config_state[20:14] != 7'd0 && inst_valid[0] && inst_ready[0] && inst_data[26:25] == 2'b10 && inst_data[7:5] == 3'b010 && inst_data[24:19] == 6'b010100 && inst_data[12:8] == 5'b00010 |=> trap_valid_o);

    // Preserved from rvvcore_spec.sv:3073; external-normative-document: RVV v1.0 §15.8 ("An illegal instruction exception is raised if vstart is non-zero"); §19 Table 27 (VMUNARY0, vs1=10000)
    rvvcore_vstart_traps_viota: assert property (@(posedge clk) disable iff (!rstn) config_state_valid && config_state[20:14] != 7'd0 && inst_valid[0] && inst_ready[0] && inst_data[26:25] == 2'b10 && inst_data[7:5] == 3'b010 && inst_data[24:19] == 6'b010100 && inst_data[12:8] == 5'b10000 |=> trap_valid_o);

    // Preserved from rvvcore_spec.sv:3081; external-normative-document: RVV v1.0 §16.5 ("Executing a vcompress instruction with a non-zero vstart raises an illegal instruction exception"); §19 (OPMVV row 010111)
    rvvcore_vstart_traps_vcompress: assert property (@(posedge clk) disable iff (!rstn) config_state_valid && config_state[20:14] != 7'd0 && inst_valid[0] && inst_ready[0] && inst_data[26:25] == 2'b10 && inst_data[7:5] == 3'b010 && inst_data[24:19] == 6'b010111 |=> trap_valid_o);

    // Preserved from rvvcore_spec.sv:3167; external-normative-document: RVV v1.0 §7.3 ("Implementations must provide vector loads and stores with EEWs corresponding to all supported SEW settings. Vector load/store encodings for unsupported EEW widths must raise an illegal instruction exception"); §7.3 Table 13 (EEW=64 is width=111); §18.2 Table 19 (Zve32x supported EEW 8, 16, 32)
    rvvcore_eew64_data_load_store_traps: assert property (@(posedge clk) disable iff (!rstn) inst_valid[0] && inst_ready[0] && (inst_data[26:25] == 2'b00 || inst_data[26:25] == 2'b01) && ((inst_data[20:19] == 2'b00 && inst_data[17:13] == 5'b00000) || inst_data[20:19] == 2'b10) && inst_data[7:5] == 3'b111 |=> trap_valid_o);

    // Preserved from rvvcore_spec.sv:3181; external-normative-document: RVV v1.0 §7.2 ("An implementation must raise an illegal instruction exception if the EEW is not supported for offset elements"); §7.3 Table 13 (64-bit index is width=111); §7.2 Tables 9 and 10 (indexed modes are mop=01 and mop=11); §18.2 Table 19 (Zve32x supported EEW 8, 16, 32)
    rvvcore_eew64_index_load_store_traps: assert property (@(posedge clk) disable iff (!rstn) inst_valid[0] && inst_ready[0] && (inst_data[26:25] == 2'b00 || inst_data[26:25] == 2'b01) && inst_data[19] && inst_data[7:5] == 3'b111 |=> trap_valid_o);

    // Preserved from rvvcore_spec.sv:3237; external-normative-document: RVV v1.0 §7.3 ("Implementations must provide vector loads and stores with EEWs corresponding to all supported SEW settings"); §18.2 ("All Zve* extensions provide support for EEW of 8, 16, and 32" and Zve* "support all vector load and store instructions (Section Vector Loads and Stores)"); §7.3 Table 13 (EEW 8/16/32 are width 000/101/110); §18.2 Table 19 (Zve32x supported EEW 8, 16, 32)
    rvvcore_supported_eew_load_store_no_trap: assert property (@(posedge clk) disable iff (!rstn) inst_valid[0] && inst_ready[0] && !inst_ready[1] && !inst_ready[2] && !inst_ready[3] && (inst_data[26:25] == 2'b00 || inst_data[26:25] == 2'b01) && !inst_data[21] && (inst_data[7:5] == 3'b000 || inst_data[7:5] == 3'b101 || inst_data[7:5] == 3'b110) && config_state_valid && !config_state[29] |=> !trap_valid_o);

    // Preserved from rvvcore_spec.sv:3302; design-declaration: rvv_backend.svh:645-659 (UOP_RVV2LSU_t declares
    rvvcore_lsu_request_or_idle_0: assert property (@(posedge clk) disable iff (!rstn) !uop_lsu_valid_rvv2lsu[0] |-> !uop_lsu_idx_valid_rvv2lsu[0] && !uop_lsu_vregfile_valid_rvv2lsu[0] && !uop_lsu_v0_valid_rvv2lsu[0]);

    // Preserved from rvvcore_spec.sv:3308; design-declaration: rvv_backend.svh:645-659 (UOP_RVV2LSU_t declares
    rvvcore_lsu_request_or_idle_1: assert property (@(posedge clk) disable iff (!rstn) !uop_lsu_valid_rvv2lsu[1] |-> !uop_lsu_idx_valid_rvv2lsu[1] && !uop_lsu_vregfile_valid_rvv2lsu[1] && !uop_lsu_v0_valid_rvv2lsu[1]);

    // Preserved from rvvcore_spec.sv:3412; design-declaration: RvvCore.sv:180-182 (the design's own TODO),
    // Removed by Leiqi 11-08 review: rvvcore_xrf_retire_reaches_scalar_port; see removal-list.csv.

    // Preserved from rvvcore_spec.sv:3433; design-declaration: RvvCore.sv:180-182 (the design's own TODO),
    // Removed by Leiqi 11-08 review: rvvcore_retire_slot_quiet_when_invalid; see removal-list.csv.

    // Preserved from rvvcore_spec.sv:3493; rtl-inferred: no document supplied (RvvCore.sv:188-191 wires
    rvvcore_async_rd_needs_retire: assert property (@(posedge clk) disable iff (!rstn) async_rd_valid |-> rd_valid_rob2rt_o[0] && rd_rob2rt_o[79]);

    // Requirement: Valid legal VCSR VL does not exceed VLMAX for its SEW and architectural LMUL
    // Source: RVV v1.0 sections 3.4.2 and 3.4.3; VLEN=128 and ELEN=32
    // Removed by Leiqi 11-08 review: rvvcore_vcsr_vl_within_vtype_vlmax; see removal-list.csv.

endmodule
