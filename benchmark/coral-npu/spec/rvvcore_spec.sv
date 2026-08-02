// Boundary specification for coral-npu's chip top, `RvvCore'.
//
// WHY THIS BOUNDARY EXISTS. The nested `decode_ari_spec' boundary measured
// 4 full / 0 blocked / ONE landing module: every property stopped inside the
// single module it wrapped, so coral was a provenance exhibit and not a
// transport argument. The obligations an RVV core owes are not owed by its
// arithmetic decoder -- they are owed to the SCALAR CORE it hangs off. That
// contract lives here, at the chip edge, and that is where they are stated.
//
// The two boundaries are NESTED VIEWS OF ONE DESIGN, exactly as PLENA_full
// and PLENA_mcu are. Their tables sit side by side and are NEVER added.
//
// THE ROLE. `RvvCore' is an RVV v1.0 **Zve32x, VLEN=128** vector coprocessor
// attached to a scalar RISC-V core. Four things are owed across that edge:
// an instruction-supply channel that does not lose instructions, a
// writeback/retire path that does not collide with itself, a vector CSR
// architectural state that is a LEGAL RVV state, and illegal instructions
// reported rather than executed. Each property below was written from one of
// those four, then given a source, and only then bound to signal names --
// the three-step order of PLAN-1b, kept in that order.
//
// SCOPE, unchanged from the decode boundary: the declared subset is the
// integer configuration this build implements (`VLEN_128', `ZVE32F_ON' off).
// Clauses about the floating-point instruction families are
// `inapplicable-by-configuration', not failures -- with one consequence that
// IS statable here and was not statable at the decode boundary: this build
// has a scalar floating-point writeback port, and no Zve32x instruction may
// ever drive it (`rvvcore_zve32x_no_fp_writeback').
//
// ---------------------------------------------------------------------
// THE BOUNDARY, AND EVERY BIT INDEX DERIVED RATHER THAN ASSERTED
// ---------------------------------------------------------------------
//
// `RVVConfigState' (`rvv_backend.svh:65-80') is a packed struct, and a packed
// struct lays its FIRST-declared member in the MOST significant bits. With
// `VLEN_128' the widths are `VL_WIDTH = $clog2(128)+1 = 8' and
// `VSTART_WIDTH = $clog2(128) = 7' (`rvv_backend_define.svh:153-154'), and
// `ZVE32F_ON' is off so the `frm' member is compiled out. Summing the members
// from the top:
//
//     [29]     vill        1
//     [28:21]  vl          8   (VL_WIDTH)
//     [20:14]  vstart      7   (VSTART_WIDTH)
//     [13]     ma          1
//     [12]     ta          1
//     [11:10]  xrm         2   (RVVXRM)
//     [ 9]     xsat        1
//     [ 8: 6]  sew         3   (RVVSEW: SEW8=0, SEW16=1, SEW32=2, SEW64=3)
//     [ 5: 3]  lmul        3   (RVVLMUL)
//     [ 2: 0]  lmul_orig   3   (RVVLMUL)
//                        ----
//                          30  = the declared width of `vector_csr' and
//                                `config_state', which is the check.
//
// ONE TRAP WORTH STATING LOUDLY. The RVV architectural field `vtype.vlmul' is
// `lmul_orig', i.e. **[2:0]**. `lmul' at [5:3] is coral's own EFFECTIVE LMUL,
// recomputed from `vl' when `REDUCE_LMUL' is on -- it is on
// (`RvvFrontEnd.sv:26,254'). Every vtype property below therefore reads
// [2:0], never [5:3]. The RVVLMUL encoding is the standard's signed vlmul
// (RVV v1.0 §3.4.2): 000=1, 001=2, 010=4, 011=8, 100=reserved, 101=1/8,
// 110=1/4, 111=1/2.
//
// `RVVInstruction' (`rvv_backend.svh:90-95') is `{pc[31:0], opcode[1:0],
// bits[24:0]}', 59 bits, and `inst_data' is a packed array of N=4 of them.
// A packed array puts element 0 in the LEAST significant bits, so lane k
// occupies `inst_data[59*k+58 : 59*k]' and inside a lane:
//
//     [59k+58 : 59k+27]  pc
//     [59k+26 : 59k+25]  opcode   RVVOpCode: LOAD=0, STORE=1, RVV=2
//     [59k+24 : 59k   ]  bits     = insn[31:7], so insn[n] = inst_data[59k+n-7]
//
// from which the fields this file names: funct3 = insn[14:12] = bits[7:5],
// funct6 = insn[31:26] = bits[24:19]. `trap_data_o' is one bare
// `RVVInstruction', so its own [26:25] / [24:0] follow the same table.
// `reg_write_addr' is a packed array of four 5-bit `RegAddrT', so lane k is
// `reg_write_addr[5k+4 : 5k]'.
//
// PART SELECTS RATHER THAN STRUCT-SHAPED COPIES, for the reason plena_spec's
// header gives: a copy is a wire whose definition the frontend may keep
// outside the state constraints, so alias analysis cannot see through one and
// a property stated over a copy reaches nothing. Every property below is
// stated over a signal that crosses `RvvCore''s edge, with the field taken by
// part-select.
//
// THE PROPERTIES ARE GROUPED BY KIND, one section per kind, each banner
// carrying the kind's provenance as `// field: value' lines, exactly as in
// the PLENA specs and in `decode_ari_spec.sv'. A line of the same shape above
// one property overrides the section's value for that property.
//
// `disable iff (!rstn)' IS PRESENT on every kind except reset-behaviour --
// `rstn' is active low, so being in reset is `!rstn'. A property ABOUT reset
// cannot abort on reset, which is why the first section carries no clause.
// Where a submodule has no reset port the clause cannot be carried down: that
// is the DISABLE-IFF-INCOMPATIBLE refusal, and it is expected to appear on
// this tree rather than being a surprise.
//
// TWO PROMISES THE IMPLEMENTATION APPEARS TO CONTRADICT are written here
// anyway, because PLAN-1b's direction rule says a property exists when the
// hardware OUGHT to have it, and a contradiction found that way is a result
// rather than an error:
//
//   * `rvvcore_reset_no_inst_accept' -- `inst_ready_o' is a purely
//     combinational function of `inst_valid_i' and the queue capacity, with
//     no reset qualification at all (`RvvFrontEnd.sv:107-110'), so a core
//     held in reset still signals acceptance and the instruction is lost.
//   * `rvvcore_published_vill_zeroes_vtype' -- when the frontend rejects a
//     vtype it sets `vill' and zeroes `vl' only (`RvvFrontEnd.sv:240-242');
//     `sew', `lmul_orig', `ta' and `ma' keep the rejected values, while RVV
//     v1.0 §3.4.4 says "When the vill bit is set, the other XLEN-1 bits in
//     vtype shall be zero."

module rvvcore_spec(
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

    // =====================================================================
    // reset-behaviour
    //
    // A coprocessor held in reset owes its host exactly one thing: silence.
    // It must not claim an instruction it cannot store, and it must not
    // drive any completion, request or CSR update, because none of those can
    // correspond to work the host asked for. This is the broadest piece of
    // intent at the boundary -- it is about every request-bearing edge --
    // and it is the largest section for that reason and not because reset is
    // interesting.
    //
    // No `disable iff' here: a property about reset cannot abort on reset.
    //
    // semantic_class:        reset-behaviour
    // semantic_domain:       interface
    // evidence_origin:       rtl-inferred
    // evidence_locator:      no document supplied
    // evidence_independence: false
    // reference_type:        T-reset
    // =====================================================================

    // Written as promised even though the frontend contradicts it: acceptance
    // is `inst_ready_o[i] = (psum[i] < capacity) && inst_valid_i[i]', a pure
    // combinational function with no reset term (RvvFrontEnd.sv:107-110).
    rvvcore_reset_no_inst_accept: assert property (@(posedge clk)
        !rstn |=> inst_ready == 4'b0000);

    rvvcore_reset_no_config_writeback: assert property (@(posedge clk)
        !rstn |=> reg_write_valid == 4'b0000);

    rvvcore_reset_no_async_writeback: assert property (@(posedge clk)
        !rstn |=> !async_rd_valid);

    rvvcore_reset_no_trap: assert property (@(posedge clk)
        !rstn |=> !trap_valid_o);

    rvvcore_reset_no_lsu_request: assert property (@(posedge clk)
        !rstn |=> uop_lsu_valid_rvv2lsu == 2'b00);

    rvvcore_reset_no_vcsr_update: assert property (@(posedge clk)
        !rstn |=> !vcsr_valid);

    rvvcore_reset_no_retire: assert property (@(posedge clk)
        !rstn |=> rd_valid_rob2rt_o == 4'b0000);

    rvvcore_reset_no_vxsat_write: assert property (@(posedge clk)
        !rstn |=> !wr_vxsat_valid_o);

    // =====================================================================
    // interface-handshake
    //
    // Every channel at this boundary is a valid/ready pair, and the rule that
    // makes such a pair usable is that a raised valid stays raised until the
    // peer takes it. Without it no downstream module can be given an
    // environment: a module cannot be shown to make progress if its producer
    // may retract. The instruction channel's rule is an ASSUMPTION (the
    // scalar core is the producer); the core's own three request channels
    // carry it as ASSERTIONS.
    //
    // No external protocol document is cited and none exists in the tree:
    // these are point-to-point design-private channels, unlike PLENA's
    // vendored TileLink package. Labelled rtl-inferred, not dressed up.
    //
    // MERGED 2026-08-02 (17 -> 9): this section's class is now `interface-protocol'; the pre-merge name is kept as `semantic_subclass'.
    // semantic_class:        interface-protocol
    // semantic_subclass:     interface-handshake
    // semantic_domain:       interface
    // evidence_origin:       rtl-inferred
    // evidence_locator:      no document supplied
    // evidence_independence: false
    // reference_type:        T-handshake
    // =====================================================================

    // Lane 0 stands for the supply channel: the four lanes are one issue port
    // replicated N=4 times, so one representative is written rather than four
    // restatements of the same sentence. The two LSU ports below are NOT a
    // replication -- `NUM_LSU = 2' is two physical paths -- so both are
    // written.
    rvvcore_inst_offer_persists: assume property (@(posedge clk) disable iff (!rstn)
        inst_valid[0] && !inst_ready[0] |=> inst_valid[0]);

    rvvcore_vcsr_request_persists: assert property (@(posedge clk) disable iff (!rstn)
        vcsr_valid && !vcsr_ready |=> vcsr_valid);

    rvvcore_async_rd_request_persists: assert property (@(posedge clk) disable iff (!rstn)
        async_rd_valid && !async_rd_ready |=> async_rd_valid);

    rvvcore_lsu_request_persists_0: assert property (@(posedge clk) disable iff (!rstn)
        uop_lsu_valid_rvv2lsu[0] && !uop_lsu_ready_lsu2rvv[0]
            |=> uop_lsu_valid_rvv2lsu[0]);

    rvvcore_lsu_request_persists_1: assert property (@(posedge clk) disable iff (!rstn)
        uop_lsu_valid_rvv2lsu[1] && !uop_lsu_ready_lsu2rvv[1]
            |=> uop_lsu_valid_rvv2lsu[1]);

    // Credit advertised to the producer must be credit that exists, or the
    // scalar core over-issues and instructions are dropped. The bound is the
    // design's own declaration of the port's range rather than a number we
    // chose: the port is `[$clog2(2*N + 1)-1:0]' with `N = 4'
    // (RvvCore.sv:15,90), i.e. declared to carry 0..8 -- while four bits can
    // express 9..15, so this is a real exclusion and not the field-width
    // tautology PLENA's R3 audit deleted.
    // evidence_origin:       design-declaration
    // evidence_locator:      RvvCore.sv:15,90 (parameter N=4; queue_capacity port width $clog2(2*N+1))
    rvvcore_capacity_within_interface: assert property (@(posedge clk) disable iff (!rstn)
        queue_capacity <= 4'd8);

    // =====================================================================
    // payload-stability
    //
    // The twin of the kind above: that one says the request stays offered,
    // this one says it stays the SAME request. A peer that samples on the
    // accepting edge must not be able to see one address and complete
    // another.
    //
    // MERGED 2026-08-02 (17 -> 9): this section's class is now `interface-protocol'; the pre-merge name is kept as `semantic_subclass'.
    // semantic_class:        interface-protocol
    // semantic_subclass:     payload-stability
    // semantic_domain:       interface
    // evidence_origin:       rtl-inferred
    // evidence_locator:      no document supplied
    // evidence_independence: false
    // reference_type:        T-payload
    // =====================================================================

    rvvcore_vcsr_payload_stable: assert property (@(posedge clk) disable iff (!rstn)
        vcsr_valid && !vcsr_ready |=> $stable(vector_csr));

    rvvcore_async_rd_payload_stable: assert property (@(posedge clk) disable iff (!rstn)
        async_rd_valid && !async_rd_ready
            |=> $stable(async_rd_addr) && $stable(async_rd_data));

    // LSU port 0's vector-register payload; the part-selects are the lane-0
    // halves of the two packed arrays (RegAddrT[1:0] and VRegDataT[1:0]).
    rvvcore_lsu_payload_stable_0: assert property (@(posedge clk) disable iff (!rstn)
        uop_lsu_valid_rvv2lsu[0] && !uop_lsu_ready_lsu2rvv[0]
            |=> $stable(uop_lsu_vregfile_addr_rvv2lsu[4:0])
             && $stable(uop_lsu_vregfile_data_rvv2lsu[127:0]));

    // Added 2026-08-02 (PLAN-1e F4/T15). LSU port 1, and the reason it is a
    // second entry rather than a restatement is the one this file already
    // gives two sections up: `NUM_LSU = 2' is TWO PHYSICAL PATHS, not one
    // path replicated, which is why the non-withdrawal rule was written for
    // both. Payload stability had been written for port 0 only, so the pair
    // said the two ports are equals for one obligation and not for the
    // other. Port 1's halves of the two packed arrays are the upper ones.
    rvvcore_lsu_payload_stable_1: assert property (@(posedge clk) disable iff (!rstn)
        uop_lsu_valid_rvv2lsu[1] && !uop_lsu_ready_lsu2rvv[1]
            |=> $stable(uop_lsu_vregfile_addr_rvv2lsu[9:5])
             && $stable(uop_lsu_vregfile_data_rvv2lsu[255:128]));

    // The producer's side of the same rule, on lane 0 of the supply channel.
    rvvcore_inst_payload_stable: assume property (@(posedge clk) disable iff (!rstn)
        inst_valid[0] && !inst_ready[0] |=> $stable(inst_data[58:0]));

    // =====================================================================
    // encoding-legality
    //
    // RVV v1.0 §5 "Vector Instruction Formats": "The instructions in the
    // vector extension fit under two existing major opcodes (LOAD-FP and
    // STORE-FP) and one new major opcode (OP-V)." Three categories, and
    // coral pre-decodes them into the two-bit `RVVOpCode' (LOAD=0, STORE=1,
    // RVV=2, `rvv_backend.svh:84-88'). The fourth encoding names no category
    // the standard defines, so a scalar core must not hand one over.
    //
    // One property covers all four lanes: the sentence is about the channel,
    // not about a lane, and splitting it would be four wordings of one rule.
    // Lane k's opcode is `inst_data[59k+26 : 59k+25]' per the header table.
    //
    // MERGED 2026-08-02 (17 -> 9): this section's class is now `instruction-legality'; the pre-merge name is kept as `semantic_subclass'.
    // semantic_class:        instruction-legality
    // semantic_subclass:     encoding-legality
    // semantic_domain:       ISA
    // evidence_origin:       external-normative-document
    // evidence_locator:      RVV v1.0 §5 (LOAD-FP, STORE-FP, OP-V)
    // evidence_independence: true
    // reference_type:        R1
    // =====================================================================

    rvvcore_inst_major_opcode_defined: assume property (@(posedge clk) disable iff (!rstn)
        (!inst_valid[0] || inst_data[26:25]   != 2'b11) &&
        (!inst_valid[1] || inst_data[85:84]   != 2'b11) &&
        (!inst_valid[2] || inst_data[144:143] != 2'b11) &&
        (!inst_valid[3] || inst_data[203:202] != 2'b11));

    // =====================================================================
    // configuration-state-legality
    //
    // This is the kind coral can fill and PLENA structurally cannot: PLENA's
    // configuration is fixed at build time, coral carries a RUNTIME
    // architectural vector state and PUBLISHES it across the chip edge on two
    // channels. `config_state' with `config_state_valid' is the settled state
    // broadcast to the host (`config_state_valid' is raised exactly when no
    // instruction occupies a frontend slot, `RvvFrontEnd.sv:89-96', so it
    // means "this is the architectural state, nothing in flight can change
    // it"); `vector_csr' with `vcsr_valid'/`vcsr_ready' is the CSR write the
    // core sends back to the host's CSR file. A value written into the
    // architectural `vtype' must be a legal `vtype'. That is what these say,
    // and the clause numbers are checkable without our say-so.
    //
    // THE CLASS NAME WAS RULED ON 2026-08-01 and this section carries the
    // result. PLAN-1b had to disclose that RVV's R2 is RUNTIME
    // configuration-state legality while the twelve-class frame only had the
    // box `build-configuration-legality' -- PLENA's, where configuration is
    // fixed when the design is built. Same box, different thing. The ruling
    // separates them: `configuration-state-legality' is the new class for a
    // state the machine carries and republishes at run time, and
    // `build-configuration-legality' keeps its old meaning, what THIS BUILD
    // implements (PLENA's `isa_v_ele_op_available' stays there, and so do the
    // two Zve32x entries at the end of this section, which are about the
    // profile compiled in and not about a value in a register). EVERY property
    // here therefore carries its own `semantic_class' line, so which of the two
    // it is can be read off the property and not counted back to a banner.
    //
    // All fields per the header table, and `vtype.vlmul' is [2:0], NOT [5:3].
    //
    // MERGED 2026-08-02 (17 -> 9): this section's class is now `configuration-legality'; the pre-merge name is kept as `semantic_subclass'.
    // semantic_class:        configuration-legality
    // semantic_subclass:     configuration-state-legality
    // semantic_domain:       configuration
    // evidence_origin:       external-normative-document
    // evidence_locator:      RVV v1.0 §3.4 (vtype layout and fields)
    // evidence_independence: true
    // reference_type:        R2
    // =====================================================================

    // RVV v1.0 §3.4.4, final sentence: "When the vill bit is set, the other
    // XLEN-1 bits in vtype shall be zero." The vtype fields present in
    // `RVVConfigState' are vma [13], vta [12], vsew [8:6] and vlmul [2:0];
    // vl, vstart, vxrm and vxsat are separate CSRs and are not part of vtype,
    // and [5:3] is coral's derived effective LMUL, not an architectural
    // field -- so those are excluded by the clause's own scope rather than by
    // convenience.
    //
    // The frontend zeroes vl only (RvvFrontEnd.sv:236-242), so this is
    // expected to be refuted. It is written as promised, per PLAN-1b: a
    // promise the implementation contradicts is a result.
    // semantic_class:        configuration-legality
    // semantic_subclass:     configuration-state-legality
    // evidence_locator:      RVV v1.0 §3.4.4 (vill: remaining vtype bits shall be zero)
    rvvcore_published_vill_zeroes_vtype: assert property (@(posedge clk) disable iff (!rstn)
        config_state_valid && config_state[29]
            |-> config_state[13:12] == 2'b00 && config_state[8:6] == 3'b000
             && config_state[2:0]   == 3'b000);

    // Same clause on the other channel -- the value actually written into the
    // host's vtype CSR. A different channel is a different entry, not a
    // rewording of one.
    // semantic_class:        configuration-legality
    // semantic_subclass:     configuration-state-legality
    // evidence_locator:      RVV v1.0 §3.4.4 (vill: remaining vtype bits shall be zero)
    rvvcore_vcsr_vill_zeroes_vtype: assert property (@(posedge clk) disable iff (!rstn)
        vcsr_valid && vector_csr[29]
            |-> vector_csr[13:12] == 2'b00 && vector_csr[8:6] == 3'b000
             && vector_csr[2:0]   == 3'b000);

    // Table 3 reserves every vsew encoding whose high bit is one.
    // semantic_class:        configuration-legality
    // semantic_subclass:     configuration-state-legality
    // evidence_locator:      RVV v1.0 §3.4.1 Table 3
    rvvcore_published_vsew_defined: assert property (@(posedge clk) disable iff (!rstn)
        config_state_valid && !config_state[29] |-> !config_state[8]);

    // vlmul=3'b100 is reserved outright; Zve32x has ELEN=32 and SEWMIN=8, so
    // LMUL=1/8 (3'b101) is below SEWMIN/ELEN=1/4 and reserved for this
    // profile too.
    // semantic_class:        configuration-legality
    // semantic_subclass:     configuration-state-legality
    // evidence_locator:      RVV v1.0 §3.4.2 (vlmul encodings; LMUL < SEWMIN/ELEN reserved)
    rvvcore_published_vlmul_supported: assert property (@(posedge clk) disable iff (!rstn)
        config_state_valid && !config_state[29]
            |-> config_state[2:0] != 3'b100 && config_state[2:0] != 3'b101);

    // vl never exceeds this build's largest possible VLMAX:
    // LMUL_max * VLEN / SEW_min = 8 * 128 / 8 = 128. The field is eight bits
    // wide and can express 129..255, so the bound excludes something.
    // semantic_class:        configuration-legality
    // semantic_subclass:     configuration-state-legality
    // evidence_locator:      RVV v1.0 §6.3 rule 5(c); §3.4.2 (VLMAX)
    rvvcore_published_vl_within_vlmax: assert property (@(posedge clk) disable iff (!rstn)
        config_state_valid |-> config_state[28:21] <= 8'd128);

    // Zve32x supports EEW 8/16/32 only, so a settled legal state cannot carry
    // SEW=64 (RVVSEW::SEW64 = 3'b011).
    // semantic_class:        configuration-legality
    // semantic_subclass:     build-configuration-legality
    // evidence_locator:      RVV v1.0 §18.2 Table 19 (Zve32x: FP64=N, ELEN=32)
    rvvcore_zve32x_no_sew64_published: assert property (@(posedge clk) disable iff (!rstn)
        config_state_valid && !config_state[29] |-> config_state[8:6] != 3'b011);

    // The scalar floating-point writeback port exists in this build and no
    // instruction of this profile may ever drive it. §18.2 gives Zve32x
    // FP32=N and FP64=N, and its permutation sentence excludes §16.2
    // explicitly -- "Zve32x and Zve64x do not implement the floating-point
    // scalar move instructions" -- which removes `vfmv.f.s', the one
    // instruction that writes an f register. So the channel is quiet for the
    // life of the build. The decode boundary's `coral_zve32x_no_fp_decode'
    // says the FP encodings do not decode; this says the FP RESULT PATH never
    // fires, one channel further out.
    // semantic_class:        configuration-legality
    // semantic_subclass:     build-configuration-legality
    // evidence_locator:      RVV v1.0 §18.2 Table 19; §18.2 (Zve32x excludes §16.2 FP scalar move)
    rvvcore_zve32x_no_fp_writeback: assert property (@(posedge clk) disable iff (!rstn)
        !async_frd_valid);

    // =====================================================================
    // field-dependency
    //
    // MERGED 2026-08-02 (17 -> 9): this section's class is now `instruction-legality'; the pre-merge name is kept as `semantic_subclass'.
    // semantic_class:        instruction-legality
    // semantic_subclass:     field-dependency
    // semantic_domain:       interface
    // evidence_origin:       design-embedded-assertion
    // evidence_locator:      RvvFrontEnd.sv:449-454 (design's own assert); RVV v1.0 §10.1 (funct3 encoding)
    // evidence_independence: false
    // reference_type:        R1
    // =====================================================================

    // An instruction that needs a scalar source operand cannot be executed
    // without one, so the supplier must present it in the cycle the
    // instruction is taken. Which instructions those are is readable off the
    // encoding: RVV v1.0 §10.1 gives funct3 = OPIVX/OPFVF/OPMVX/OPCFG the
    // high bit, i.e. funct3[2] = insn[14] = bits[7] = `inst_data[7]' on
    // lane 0, and those are exactly the categories taking a scalar operand.
    // The pairing itself is the design's own declaration -- coral ships an
    // assertion saying it (`RvvFrontEnd.sv:449-454'), the same status as
    // PLENA's one embedded assertion, so independence stays false.
    rvvcore_scalar_operand_supplied: assume property (@(posedge clk) disable iff (!rstn)
        inst_valid[0] && inst_ready[0] && inst_data[26:25] == 2'b10 && inst_data[7]
            |-> reg_read_valid[0]);

    // =====================================================================
    // port-conflict-freedom
    //
    // Outside the twelve-class frame; recorded against TAXONOMY.md's B table
    // as T-portconflict, the class PLENA opened with one entry.
    //
    // The design declares two writeback paths into ONE scalar register file
    // and declares them disjoint by function: "Scalar Regfile writeback for
    // configuration functions" (RvvCore.sv:43) and "... for non-configuration
    // functions" (RvvCore.sv:48). An instruction is one or the other, never
    // both, so the two paths must not present writes to the same
    // architectural register in the same cycle -- the host's register file
    // would see an ambiguous write, and neither path carries a priority
    // signal that would resolve it.
    //
    // Lane k's address is `reg_write_addr[5k+4 : 5k]' per the header table.
    //
    // MERGED 2026-08-02 (17 -> 9): this section's class is now `storage-discipline'; the pre-merge name is kept as `semantic_subclass'.
    // semantic_class:        storage-discipline
    // semantic_subclass:     port-conflict-freedom
    // semantic_domain:       interface
    // evidence_origin:       design-declaration
    // evidence_locator:      RvvCore.sv:43,48 (two writeback paths, declared disjoint by function)
    // evidence_independence: false
    // reference_type:        T-portconflict
    // =====================================================================

    rvvcore_writeback_paths_disjoint: assert property (@(posedge clk) disable iff (!rstn)
        async_rd_valid
            |-> (!reg_write_valid[0] || reg_write_addr[4:0]   != async_rd_addr)
             && (!reg_write_valid[1] || reg_write_addr[9:5]   != async_rd_addr)
             && (!reg_write_valid[2] || reg_write_addr[14:10] != async_rd_addr)
             && (!reg_write_valid[3] || reg_write_addr[19:15] != async_rd_addr));

    // =====================================================================
    // execution-state-sequencing
    //
    // `rvv_idle' is the port by which the core tells its host that nothing is
    // outstanding (RvvCore.sv:88-89). What that report is FOR -- context
    // switch, power gating, safe reconfiguration -- is only sound if it is
    // never raised in a cycle where the core is still driving work at its own
    // edge. So idle excludes each outstanding-work signal, one property per
    // channel.
    //
    // semantic_class:        execution-state-sequencing
    // semantic_domain:       interface
    // evidence_origin:       design-declaration
    // evidence_locator:      RvvCore.sv:88-89 (rvv_idle port and its declared purpose)
    // evidence_independence: false
    // reference_type:        T-pipeline
    // =====================================================================

    rvvcore_idle_excludes_lsu_request: assert property (@(posedge clk) disable iff (!rstn)
        rvv_idle |-> uop_lsu_valid_rvv2lsu == 2'b00);

    rvvcore_idle_excludes_retire: assert property (@(posedge clk) disable iff (!rstn)
        rvv_idle |-> rd_valid_rob2rt_o == 4'b0000);

    rvvcore_idle_excludes_config_writeback: assert property (@(posedge clk) disable iff (!rstn)
        rvv_idle |-> reg_write_valid == 4'b0000);

    // =====================================================================
    // illegal-encoding-inertness
    //
    // RVV v1.0 §3.4.4: "If the vill bit is set, then any attempt to execute a
    // vector instruction that depends upon vtype will raise an
    // illegal-instruction exception." At this boundary the exception is
    // `trap_valid_o', so the clause is directly statable -- which it was not
    // at the decode boundary, where the only visible refusal was
    // `!lcmd_valid'.
    //
    // WRITTEN NARROWLY ON PURPOSE. The clause's own Note says "vset{i}vl{i}
    // and whole-register loads, stores, and moves do not depend upon vtype",
    // so a rule over all OP-V instructions would demand a trap the standard
    // does not ask for. The antecedent is therefore one unambiguously
    // vtype-dependent family, VADD.VV (funct3 = OPIVV = 3'b000, funct6 =
    // 6'b000000 per §11.1), the same narrowing `coral_masked_vadd_vd_not_v0'
    // uses at the decode boundary.
    //
    // Fields on lane 0 per the header table: opcode `inst_data[26:25]',
    // funct3 = bits[7:5] = `inst_data[7:5]', funct6 = bits[24:19] =
    // `inst_data[24:19]'. `config_state_valid' in the antecedent is what
    // makes the state the one this instruction will be judged against:
    // it means no instruction is in a frontend slot, so no in-flight
    // vsetvl can change vtype under the instruction being accepted.
    //
    // semantic_class:        illegal-encoding-inertness
    // semantic_domain:       ISA
    // evidence_origin:       external-normative-document
    // evidence_locator:      RVV v1.0 §3.4.4 (vill raises illegal-instruction); §11.1 (vadd encoding)
    // evidence_independence: true
    // reference_type:        R7
    // =====================================================================

    rvvcore_vill_traps_vtype_dependent: assert property (@(posedge clk) disable iff (!rstn)
        config_state_valid && config_state[29] &&
        inst_valid[0] && inst_ready[0] &&
        inst_data[26:25] == 2'b10 && inst_data[7:5] == 3'b000 &&
        inst_data[24:19] == 6'b000000
            |=> trap_valid_o);

endmodule
