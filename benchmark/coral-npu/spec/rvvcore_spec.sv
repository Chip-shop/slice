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
//
// AMENDED 2026-08-03 (PLAN-1h H1), comment only, nothing above deleted: the
// count is no longer two. Nine more properties are written here expecting to
// be refuted, and by ONE fact rather than nine. `trap_valid_o' is driven only
// by vill (`RvvFrontEnd.sv:356'), so the standard's requirement that certain
// instructions raise an illegal-instruction exception when `vstart' is
// non-zero -- §14's reductions, §15.2/15.3/15.4/15.5/15.6/15.8, §16.5 -- is
// not implemented at all. That is a Zve32x conformance finding, since §18.2
// mandates those very sections; it is reported once, and the nine properties
// below root in eight clauses (§14's preamble mandates twice), not nine
// defects -- one root cause, nine properties, eight clauses. Ruling E5 already
// settles that such entries stay as written.
//
// THE SECOND THING THAT ROUND ADDED, and it is a change of shape rather than
// a count: the instruction-supply channel now carries a legality family of
// its own, written as ASSUMPTIONS. The four obligations listed above are what
// this core owes its host; a supply channel also runs the other way, and what
// the HOST owes the core is that the stream it hands over contains only
// encodings the standard defines. The family banner in `encoding-legality'
// derives the instruction word's field layout, with three self-checks, and
// explains why the same clauses are assertions at the nested decode boundary
// and assumptions here.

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
    // reset-contract
    //
    // AN ENVIRONMENT FACT, NOT A PROMISE THIS HARDWARE MAKES, and the only
    // entry of that kind in this file. Everything else here is intent: what
    // `RvvCore' owes its host. This is the other direction -- what the HOST
    // owes `RvvCore' -- and it is stated once, at the chip's outermost
    // boundary, because that is where a chip's reset protocol is a fact
    // about the chip rather than a guess about a submodule.
    //
    // THE ACCOUNTING RULE (ruling D1, 2026-08-02). A reset-contract entry is
    // never counted as an intent, never appears in a chip table, and carries
    // no `semantic_class:' line -- which is why this banner has none, and
    // why scripts/table.py skips the label rather than raising its
    // missing-class complaint over it.
    //
    // WHAT IT SAYS. `rstn' is asserted at the initial instant. Nothing more:
    // it does NOT say reset is released afterwards, and it does not forbid
    // reset being asserted again. That matters here more than anywhere,
    // because `rvvcore_reset_no_inst_accept' below is a question about what
    // this core does WHILE HELD IN RESET, and under a one-shot reset -- the
    // semantics EBMC's own `--reset' implements, true at cycle 0 and false
    // ever after -- that question could never be answered at all. The tool
    // reads this body at the initial instant only; the kind carries the
    // meaning, `assume property' is merely the channel that carries it down
    // the hierarchy, SVA having no spelling for "at time zero".
    //
    // WHAT IT DOES NOT DO. It zeroes no register. A submodule's power-on
    // state stays free except where this core's own reset logic makes it
    // otherwise, which for coral is an asynchronous active-low reset arm
    // (RvvFrontEnd.sv:326-347) that takes effect through the transition
    // relation. Where that arm leaves a field unassigned -- and
    // `config_state_q.lmul_orig' is such a field -- the flip-flop stays free
    // and whatever that refutes is a finding about the RTL, not a gap to be
    // plugged with an assumption nobody can source.
    //
    // entry_class:           environment-fact
    // environment_fact:      reset-contract
    // reset_port:            rstn
    // reset_polarity:        active-low
    // reset_style:           asynchronous
    // evidence_origin:       design-declaration
    // evidence_locator:      RvvCore.sv:24 (the port); RvvFrontEnd.sv:326-327
    //                        (`always_ff @(posedge clk or negedge rstn)' with
    //                        an `if (!rstn)' arm -- the family every
    //                        sequential block in this design belongs to)
    // evidence_independence: false
    // =====================================================================

    reset_contract_power_on: assume property (@(posedge clk) !rstn);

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

    // ---- THE SUPPLY-CHANNEL LEGALITY FAMILY ------------------------------
    //
    // Added 2026-08-03 (PLAN-1h H1). The ruling this family executes:
    // instruction legality has to live at the top, because that is where it
    // broadcasts. The nested decode boundary carries 193 instruction-legality
    // entries and they land in exactly one module; the obligations an
    // instruction STREAM owes an RVV core are owed at the chip edge, and this
    // is the channel they are owed across.
    //
    // HOW MANY OF THOSE 193 COME ACROSS -- asked and answered rather than
    // assumed. 189 of them -- one per OCCUPIED §19 cell -- are the mapping
    // family, whose subject is `lcmd''s width fields. There is no `lcmd' at
    // this boundary: what crosses here is the RAW INSTRUCTION WORD, before the
    // frontend has read rs1 or attached any architectural state. Those 189 are
    // not restatable here and are not restated -- that is a fact about the two
    // boundaries, not a gap.
    // The remaining FOUR have the raw instruction word as their subject, and
    // each is accounted for rather than counted out: TWO are the
    // field-dependency pair and are restated here this round, in the
    // field-dependency section below; ONE (`rvv_opcode_defined') was already
    // restated at this boundary in an earlier round, as
    // `rvvcore_inst_major_opcode_defined'; and ONE
    // (`coral_no_config_in_arithmetic') is an internal routing rule about
    // where a configuration instruction may appear INSIDE the decoder, which
    // belongs where it is and is not owed by the supplier.
    //
    // WHY THESE ARE ASSUMPTIONS WHERE THE DECODE BOUNDARY WROTE ASSERTIONS,
    // which is the whole reason this family exists rather than being a copy.
    // That boundary has a REFUSAL BIT: `lcmd_valid' is the decoder's entire
    // legality verdict, so `reserved |-> !lcmd_valid' is a claim about the
    // design. This boundary has no such bit. `trap_valid_o' is not one: the
    // standard demands an illegal-instruction exception only where it says so
    // in words -- vill (§3.4.4) and a non-zero vstart on the instructions
    // listed in the illegal-encoding-inertness section below -- and about a
    // merely RESERVED encoding it says nothing a machine must do. Asserting a
    // trap there would be inventing a clause.
    // What is statable here is the other face of the same clause: an
    // instruction stream handed to an RVV core owes it that the stream
    // contains no encoding the standard leaves unassigned. That is an
    // obligation on the SCALAR CORE, i.e. on the environment, and an
    // assumption is what an obligation on the environment is written as --
    // the form `rvvcore_inst_major_opcode_defined' above already uses.
    // So each entry below is a DIFFERENT SENTENCE from its decode-boundary
    // counterpart: different boundary, different subject (the supplier rather
    // than the decoder), different modality. Per the PLAN-1f rule that makes
    // it a new entry, and the counterpart is named on each so the pair can be
    // read together.
    //
    // THE INSTRUCTION WORD AT THIS BOUNDARY, DERIVED RATHER THAN ASSERTED.
    // `RvvFrontEnd' declares the port `input RVVInstruction [N-1:0]
    // inst_data_i' (RvvFrontEnd.sv:38) and `RvvCore' forwards the same
    // declaration outward (RvvCore.sv:33) with `N = 4' (RvvCore.sv:15).
    // `RVVInstruction' is the packed struct `{pc[`PC_WIDTH-1:0], opcode[1:0],
    // bits[24:0]}' (rvv_backend.svh:90-95) and `PC_WIDTH = 32'
    // (rvv_backend_define.svh:100), so one element is 32 + 2 + 25 = 59 bits
    // and the port is 4 x 59 = 236 bits.
    //   SELF-CHECK ONE: the wrapper's port is declared `inst_data[235:0]',
    //   which is 236 bits. The two numbers agree, and that agreement is what
    //   makes the rest of this derivation checkable rather than asserted.
    // A packed array puts element 0 in the LEAST significant bits, so lane k
    // is `inst_data[59k+58 : 59k]', and inside a lane pc = [59k+58:59k+27],
    // opcode = [59k+26:59k+25], bits = [59k+24:59k]. `bits' is insn[31:7] (the
    // struct's own comment), so insn[n] = inst_data[59k + n - 7]:
    //
    //     funct6 = insn[31:26] -> inst_data[59k+24 : 59k+19]
    //     vm     = insn[25]    -> inst_data[59k+18]
    //     vs2    = insn[24:20] -> inst_data[59k+17 : 59k+13]
    //     vs1    = insn[19:15] -> inst_data[59k+12 : 59k+ 8]   (rs1 / imm)
    //     funct3 = insn[14:12] -> inst_data[59k+ 7 : 59k+ 5]
    //     vd     = insn[11: 7] -> inst_data[59k+ 4 : 59k+ 0]   (rd)
    //
    //   SELF-CHECK TWO: the two ends of `bits' must land on the two ends of
    //   the field. insn[31] -> inst_data[59k+24] and insn[7] -> inst_data[59k]
    //   are exactly the declared bounds of `bits'.
    //   SELF-CHECK THREE, against entries written before this table existed
    //   and not altered for it: `rvvcore_inst_major_opcode_defined' above
    //   reads lane 0's opcode at [26:25], and `rvvcore_scalar_operand_supplied'
    //   reads funct3[2] at inst_data[7]. Both agree with the table.
    //
    // LANE 0 STANDS FOR THE CHANNEL, per this file's own convention and the
    // justification it already gives two sections up: the four lanes are ONE
    // ISSUE PORT REPLICATED N=4 TIMES, so one representative is written rather
    // than four restatements of one sentence. `rvvcore_inst_major_opcode_defined'
    // is the single exception -- it has no antecedent and is one flat
    // conjunction -- and it is left exactly as it stands.
    //
    // FIVE BLANK CELLS, ONE PER COLUMN, AND DELIBERATELY NOT MORE. The §19
    // integer listing has five columns inside this build's declared subset and
    // each has unassigned cells. The complete occupancy of all five was
    // derived from the standard in PLAN-1f and is recorded in
    // `docs/benchmark-coverage.md', so the full blank set is known and could be
    // enumerated here. Its size is RE-DERIVED here rather than quoted: five
    // columns of 64 (funct6) cells each is 320 cells, of which 189 are occupied
    // -- one per mapping-family entry at the decode boundary -- leaving 131
    // blanks. It is not enumerated, for the reason the decode boundary's own
    // reserved-blank family gives for its five: an entry per blank cell would
    // be ONE obligation written a hundred and thirty-one
    // times, and what makes each entry worth having is that it is a checkable
    // citation into the printed table, which one per column already is. The
    // five cells named below are the SAME five that boundary named, so each
    // pair reads as one fact seen from two sides.
    //
    // semantic_class:        instruction-legality
    // semantic_subclass:     encoding-legality
    // semantic_domain:       ISA
    // evidence_origin:       external-normative-document
    // evidence_locator:      RVV v1.0 §19 Vector Instruction Listing (integer
    //                        table; the per-entry lines below name the cell)
    // evidence_independence: true
    // reference_type:        R1
    //
    // The block above governs every entry down to the end of this section.

    // funct6=010100 has no OPIVV instruction assigned.
    // Counterpart at the decode boundary: `coral_reserved_opivv_quiet'.
    // evidence_locator:      RVV v1.0 §19 (row 010100 x OPIVV is blank)
    rvvcore_inst_no_reserved_opivv: assume property (@(posedge clk) disable iff (!rstn)
        inst_valid[0] && inst_data[26:25] == 2'b10 && inst_data[7:5] == 3'b000
            |-> inst_data[24:19] != 6'b010100);

    // vsub exists in OPIVV and OPIVX; its OPIVI variant is unassigned.
    // Counterpart at the decode boundary: `coral_reserved_vsub_vi_quiet'.
    // evidence_locator:      RVV v1.0 §19 (row 000010 x OPIVI is blank)
    rvvcore_inst_no_reserved_opivi: assume property (@(posedge clk) disable iff (!rstn)
        inst_valid[0] && inst_data[26:25] == 2'b10 && inst_data[7:5] == 3'b011
            |-> inst_data[24:19] != 6'b000010);

    // Row 110000 carries vwredsumu in the V column only, so the vector-scalar
    // form of that row names nothing.
    // Counterpart at the decode boundary: `coral_reserved_opivx_quiet'.
    // evidence_locator:      RVV v1.0 §19 (row 110000 x OPIVX is blank)
    rvvcore_inst_no_reserved_opivx: assume property (@(posedge clk) disable iff (!rstn)
        inst_valid[0] && inst_data[26:25] == 2'b10 && inst_data[7:5] == 3'b100
            |-> inst_data[24:19] != 6'b110000);

    // Row 001110 carries vslide1up in the X column only -- sliding by one
    // element is defined for a scalar source and not for a vector one.
    // Counterpart at the decode boundary: `coral_reserved_opmvv_quiet'.
    // evidence_locator:      RVV v1.0 §19 (row 001110 x OPMVV is blank)
    rvvcore_inst_no_reserved_opmvv: assume property (@(posedge clk) disable iff (!rstn)
        inst_valid[0] && inst_data[26:25] == 2'b10 && inst_data[7:5] == 3'b010
            |-> inst_data[24:19] != 6'b001110);

    // Row 000000 carries vredsum in the V column only; a reduction has no
    // vector-scalar form.
    // Counterpart at the decode boundary: `coral_reserved_opmvx_quiet'.
    // evidence_locator:      RVV v1.0 §19 (row 000000 x OPMVX is blank)
    rvvcore_inst_no_reserved_opmvx: assume property (@(posedge clk) disable iff (!rstn)
        inst_valid[0] && inst_data[26:25] == 2'b10 && inst_data[7:5] == 3'b110
            |-> inst_data[24:19] != 6'b000000);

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

    // Added 2026-08-03 (PLAN-1h H1). These are the two entries restated from
    // the decode boundary THIS ROUND. Of that boundary's 193
    // instruction-legality entries, 189 have `lcmd''s width fields as subject
    // and cannot cross; the other four have the raw instruction word as
    // subject, and these two are the pair whose subject is a relationship
    // between two FIELDS of that word, which is what crosses here. (Of the
    // other two, `rvv_opcode_defined' was already restated at this boundary as
    // `rvvcore_inst_major_opcode_defined', and `coral_no_config_in_arithmetic'
    // is an internal routing rule that belongs where it is.) Both
    // carry their own provenance because this section's banner is about the
    // design's embedded assertion, and these two are clause-derived; the
    // supply-channel family banner in encoding-legality above explains why
    // they are assumptions here and assertions there, and its bit table is
    // what the field selections come from.

    // vadc/vsbc take their carry/borrow from v0 and are therefore encoded as
    // masked instructions; the unmasked forms are not other instructions, they
    // are reserved. Counterpart: `coral_carry_requires_mask'.
    // semantic_class:        instruction-legality
    // semantic_subclass:     field-dependency
    // evidence_origin:       external-normative-document
    // evidence_locator:      RVV v1.0 §11.4 ("Encodings corresponding to the unmasked versions (vm=1) are reserved"); §19 for the two rows
    // evidence_independence: true
    rvvcore_inst_carry_requires_mask: assume property (@(posedge clk) disable iff (!rstn)
        inst_valid[0] && inst_data[26:25] == 2'b10 &&
        ((inst_data[24:19] == 6'b010000 &&
          (inst_data[7:5] == 3'b000 || inst_data[7:5] == 3'b011 ||
           inst_data[7:5] == 3'b100)) ||
         (inst_data[24:19] == 6'b010010 &&
          (inst_data[7:5] == 3'b000 || inst_data[7:5] == 3'b100)))
            |-> !inst_data[18]);

    // vmv.v.* shares funct6 with vmerge and is distinguished by vm=1. In that
    // form vs2 must hold v0; every other vs2 number is reserved, so the
    // encoding does not silently become a third instruction.
    // Counterpart: `coral_move_requires_v0_vs2'.
    // semantic_class:        instruction-legality
    // semantic_subclass:     field-dependency
    // evidence_origin:       external-normative-document
    // evidence_locator:      RVV v1.0 §11.16 ("The first operand specifier (vs2) must contain v0, and any other vector register number in vs2 is reserved")
    // evidence_independence: true
    rvvcore_inst_move_requires_v0_vs2: assume property (@(posedge clk) disable iff (!rstn)
        inst_valid[0] && inst_data[26:25] == 2'b10 &&
        (inst_data[7:5] == 3'b000 || inst_data[7:5] == 3'b011 ||
         inst_data[7:5] == 3'b100) &&
        inst_data[24:19] == 6'b010111 && inst_data[18]
            |-> inst_data[17:13] == 5'b00000);

    // =====================================================================
    // operand-addressability
    //
    // Added 2026-08-03 (PLAN-1h H1), and this section exists at all because a
    // recorded refusal was too broad. PLAN-1b's promise list rejected
    // operand-addressability at this boundary (k30-k32) on the ground that
    // every register number crossing here is exactly as wide as the file it
    // indexes -- five bits for thirty-two registers -- so a range statement
    // would be the tautology PLENA's R3 audit deleted. That reason is correct
    // and it is not withdrawn. It disposes of RANGE. It says nothing about the
    // other thing the standard reserves at the operand level: WHICH register
    // number a particular encoding may name. §5.2 reserves a register group
    // that does not start at its lowest-numbered register, §5.3 reserves a
    // masked instruction whose destination overlaps v0, and §11.4 reserves
    // vadc/vsbc with vd = v0. None of those is a range, none is a tautology,
    // and all three are about the instruction word that crosses this edge.
    //
    // ASSUMPTIONS, for the reason the supply-channel family banner gives: the
    // clauses say an encoding is RESERVED, not that a machine must refuse it,
    // and this boundary has no refusal bit to assert about anyway.
    //
    // NARROWED TO VADD.VV where the clause is about masked instructions or
    // about register groups in general -- the same narrowing the decode
    // boundary uses, and for the same reason: a rule quantified over "every
    // masked instruction" would have to know which encodings write mask
    // values or a reduction scalar, since §5.3 exempts exactly those, and that
    // exemption list is not something to reconstruct silently.
    //
    // semantic_class:        operand-addressability
    // semantic_domain:       ISA
    // evidence_origin:       external-normative-document
    // evidence_locator:      RVV v1.0 §5.2; §5.3; §11.4 (the per-entry lines
    //                        below name the clause each one uses)
    // evidence_independence: true
    // reference_type:        R3
    // =====================================================================

    // v0 supplies the carry, so it cannot also be the destination.
    // Counterpart: `coral_carry_vd_not_v0'.
    // evidence_locator:      RVV v1.0 §11.4 ("For vadc and vsbc, the instruction encoding is reserved if the destination vector register is v0")
    rvvcore_inst_carry_vd_not_v0: assume property (@(posedge clk) disable iff (!rstn)
        inst_valid[0] && inst_data[26:25] == 2'b10 &&
        ((inst_data[24:19] == 6'b010000 &&
          (inst_data[7:5] == 3'b000 || inst_data[7:5] == 3'b011 ||
           inst_data[7:5] == 3'b100)) ||
         (inst_data[24:19] == 6'b010010 &&
          (inst_data[7:5] == 3'b000 || inst_data[7:5] == 3'b100)))
            |-> inst_data[4:0] != 5'b00000);

    // A masked instruction reads its mask from v0 while it writes vd; if the
    // two are the same register the instruction destroys the mask it is still
    // reading. Counterpart: `coral_masked_vadd_vd_not_v0'.
    // evidence_locator:      RVV v1.0 §5.3 ("The destination vector register group for a masked vector instruction cannot overlap the source mask register (v0) ... These instruction encodings are reserved"); §11.1 (vadd encoding)
    rvvcore_inst_masked_vadd_vd_not_v0: assume property (@(posedge clk) disable iff (!rstn)
        inst_valid[0] && inst_data[26:25] == 2'b10 &&
        inst_data[7:5] == 3'b000 && inst_data[24:19] == 6'b000000 &&
        !inst_data[18]
            |-> inst_data[4:0] != 5'b00000);

    // Register-group alignment, and this is the entry that only THIS boundary
    // can state in this shape. §5.2 makes a group specified by other than its
    // lowest-numbered register a reserved encoding, so with LMUL = 2/4/8 the
    // low 1/2/3 bits of each register field must be zero. The decode boundary
    // reads LMUL out of the arch_state travelling inside the same command
    // word; here the instruction channel carries no architectural state at
    // all, so the entry has to CROSS TWO CHANNELS -- the instruction offered
    // on the supply channel against the architectural state the core
    // broadcasts. `config_state_valid' is what makes the second one the state
    // this instruction will be judged against: it is raised exactly when no
    // instruction occupies a frontend slot (RvvFrontEnd.sv:89-96), so no
    // in-flight vsetvl can move vtype underneath.
    // `vtype.vlmul' is `lmul_orig' = config_state[2:0], NOT the reduced
    // effective LMUL at [5:3] -- the trap this file's header states loudly.
    // Fields per the supply-channel family's bit table: vd = inst_data[4:0],
    // vs1 = inst_data[12:8], vs2 = inst_data[17:13]; §3.4.2 encodes vlmul as
    // 001=2, 010=4, 011=8. Counterpart: `coral_vadd_group_alignment_arch'.
    // evidence_locator:      RVV v1.0 §5.2 ("Using other than the lowest-numbered vector register to specify a vector register group is a reserved encoding"); §3.4.2 (vlmul encoding); §11.1 (vadd encoding)
    rvvcore_inst_vadd_group_alignment_arch: assume property (@(posedge clk) disable iff (!rstn)
        inst_valid[0] && inst_data[26:25] == 2'b10 &&
        inst_data[7:5] == 3'b000 && inst_data[24:19] == 6'b000000 &&
        config_state_valid
            |-> !((config_state[2:0] == 3'b001 &&
                   (inst_data[0] || inst_data[8] || inst_data[13])) ||
                  (config_state[2:0] == 3'b010 &&
                   (inst_data[1:0] != 2'b00 || inst_data[9:8] != 2'b00 ||
                    inst_data[14:13] != 2'b00)) ||
                  (config_state[2:0] == 3'b011 &&
                   (inst_data[2:0] != 3'b000 || inst_data[10:8] != 3'b000 ||
                    inst_data[15:13] != 3'b000))));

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

    // ---- THE NON-ZERO-VSTART FAMILY --------------------------------------
    //
    // Added 2026-08-03 (PLAN-1h H1). This is the half of instruction legality
    // that ONLY the top boundary can state, and the reason is the one the
    // section banner above already gives: the decode boundary's whole
    // vocabulary of refusal is `!lcmd_valid', while the standard here does not
    // say "reserved", it says an exception is RAISED -- and the exception is a
    // port of this chip.
    //
    // WHERE THE MEMBERS COME FROM, and this family is ENUMERATED rather than
    // sampled: the standard states the rule as separate normative sentences,
    // one per instruction or group, of the form "... will raise an illegal
    // instruction exception if vstart is non-zero". Searching the standard for
    // that sentence gives exactly EIGHT normative sites inside the Zve32x
    // subset -- §14's reduction preamble, §15.2, §15.3, §15.4, §15.5, §15.6,
    // §15.8 and §16.5 -- and the nine entries below occupy all eight (the
    // reduction preamble is written twice because §14.1 and §14.2 sit in
    // different columns of the §19 listing and so have different encodings).
    // §15.9's vid.v is deliberately NOT here: it has no such sentence, and the
    // criterion is the sentence, not the family resemblance.
    // §3.7 carries a NINTH normative sentence of this rule -- instructions
    // "will raise an illegal instruction exception as defined below" when
    // vstart is out of range -- and it is deliberately not counted as a SITE:
    // it names no instruction, so no encoding can be rooted at it. The eight
    // above are the sentences that name what they govern.
    //
    // WHY THE RULE EXISTS, stated without looking at the design: these
    // instructions cannot be resumed midway. A reduction has an accumulator
    // and a mask scan has a prefix meaning, so starting at element vstart does
    // not compute a suffix of the same answer -- it computes a different
    // answer, silently. A machine that runs them anyway is wrong, not slow.
    //
    // NINE ENTRIES THAT ARE EXPECTED TO BE REFUTED, AND BY ONE FACT. This
    // design's only trap condition is
    //     unaligned_trap_valid[i] = valid_inst_q[i] && !is_setvl[i] &&
    //                               inst_config_state[i+1].vill;
    // (RvvFrontEnd.sv:356) -- `trap_valid_o' is driven by vill alone and
    // `vstart' takes no part in it. So the profile requirement is not
    // implemented at all, which is a §18.2 conformance finding (Zve32x
    // mandates §14.1, §14.2, §15 and §16 minus §16.2). It is ONE finding
    // reported by nine properties, not nine defects, and it must be counted
    // that way. The entries are written as promised per PLAN-1b's direction
    // rule and kept per ruling E5, exactly as the two contradictions this
    // file's header already names.
    //   Why nine and not one representative: the decode boundary picks one
    //   representative per column for its reserved-blank family because those
    //   cells share one absent decoder arm -- they share an IMPLEMENTATION
    //   fact. What these nine share is the reason they will fail, not their
    //   source: they root in EIGHT DIFFERENT SENTENCES of the standard -- §14's
    //   reduction preamble mandates twice, which is exactly why nine entries
    //   occupy eight sites -- and `CLAUSES.md' §4's deliverable is how many
    //   clauses can be rooted at a boundary. One representative would erase
    //   SEVEN clauses from that count. The family in one line: ONE ROOT CAUSE,
    //   NINE PROPERTIES, EIGHT CLAUSES.
    //
    // ANTECEDENT SHAPE, copied from `rvvcore_vill_traps_vtype_dependent'
    // above rather than invented: the instruction is ACCEPTED
    // (`inst_valid[0] && inst_ready[0]'), and the architectural state is the
    // settled one (`config_state_valid', i.e. no instruction in a frontend
    // slot, so nothing in flight can move vstart underneath). vstart is
    // `config_state[20:14]' per this file's header table. Encodings are per
    // the supply-channel family's bit table in encoding-legality: funct3 =
    // inst_data[7:5], funct6 = inst_data[24:19], vs1 = inst_data[12:8].
    //
    // evidence_locator lines below name the clause and, where the instruction
    // is selected by the vs1 field, the §19 encoding-space table.
    //
    // semantic_class:        illegal-encoding-inertness
    // semantic_domain:       ISA
    // evidence_origin:       external-normative-document
    // evidence_locator:      RVV v1.0 §14, §15, §16.5 (the "illegal
    //                        instruction exception if vstart is non-zero"
    //                        sentences; per-entry lines refine it)
    // evidence_independence: true
    // reference_type:        R7
    //
    // The block above governs every entry down to the end of this section. It
    // repeats the section banner's five values unchanged -- it is here so the
    // family can be read on its own, not to override anything.

    // Single-width integer reductions: OPMVV rows 000000..000111 of the §19
    // integer listing (vredsum, vredand, vredor, vredxor, vredminu, vredmin,
    // vredmaxu, vredmax). All eight rows of that block are occupied and all
    // eight are reductions, and they are exactly the funct6 values whose top
    // three bits are zero -- funct6[5:3] = inst_data[24:22] -- so one property
    // covers the block rather than eight properties naming one clause.
    // evidence_locator:      RVV v1.0 §14 preamble ("Vector reduction operations raise an illegal instruction exception if vstart is non-zero"); §14.1; §19 (OPMVV rows 000000-000111)
    rvvcore_vstart_traps_int_reduction: assert property (@(posedge clk) disable iff (!rstn)
        config_state_valid && config_state[20:14] != 7'd0 &&
        inst_valid[0] && inst_ready[0] &&
        inst_data[26:25] == 2'b10 && inst_data[7:5] == 3'b010 &&
        inst_data[24:22] == 3'b000
            |=> trap_valid_o);

    // Widening integer reductions. Same clause, but §14.2's two instructions
    // sit in the OPIVV column at rows 110000 (vwredsumu) and 110001
    // (vwredsum), so they cannot share the antecedent above.
    // evidence_locator:      RVV v1.0 §14 preamble; §14.2; §19 (OPIVV rows 110000, 110001)
    rvvcore_vstart_traps_widening_reduction: assert property (@(posedge clk) disable iff (!rstn)
        config_state_valid && config_state[20:14] != 7'd0 &&
        inst_valid[0] && inst_ready[0] &&
        inst_data[26:25] == 2'b10 && inst_data[7:5] == 3'b000 &&
        (inst_data[24:19] == 6'b110000 || inst_data[24:19] == 6'b110001)
            |=> trap_valid_o);

    // vcpop.m (printed vpopc in the Table 21 encoding space).
    // evidence_locator:      RVV v1.0 §15.2 ("The vcpop.m instruction will raise an illegal instruction exception if vstart is non-zero"); §19 Table 21 (VWXUNARY0, vs1=10000)
    rvvcore_vstart_traps_vcpop: assert property (@(posedge clk) disable iff (!rstn)
        config_state_valid && config_state[20:14] != 7'd0 &&
        inst_valid[0] && inst_ready[0] &&
        inst_data[26:25] == 2'b10 && inst_data[7:5] == 3'b010 &&
        inst_data[24:19] == 6'b010000 && inst_data[12:8] == 5'b10000
            |=> trap_valid_o);

    // evidence_locator:      RVV v1.0 §15.3 ("The vfirst instruction will raise an illegal instruction exception if vstart is non-zero"); §19 Table 21 (VWXUNARY0, vs1=10001)
    rvvcore_vstart_traps_vfirst: assert property (@(posedge clk) disable iff (!rstn)
        config_state_valid && config_state[20:14] != 7'd0 &&
        inst_valid[0] && inst_ready[0] &&
        inst_data[26:25] == 2'b10 && inst_data[7:5] == 3'b010 &&
        inst_data[24:19] == 6'b010000 && inst_data[12:8] == 5'b10001
            |=> trap_valid_o);

    // evidence_locator:      RVV v1.0 §15.4 ("The vmsbf instruction will raise an illegal instruction exception if vstart is non-zero"); §19 Table 27 (VMUNARY0, vs1=00001)
    rvvcore_vstart_traps_vmsbf: assert property (@(posedge clk) disable iff (!rstn)
        config_state_valid && config_state[20:14] != 7'd0 &&
        inst_valid[0] && inst_ready[0] &&
        inst_data[26:25] == 2'b10 && inst_data[7:5] == 3'b010 &&
        inst_data[24:19] == 6'b010100 && inst_data[12:8] == 5'b00001
            |=> trap_valid_o);

    // evidence_locator:      RVV v1.0 §15.5 ("The vmsif instruction will raise an illegal instruction exception if vstart is non-zero"); §19 Table 27 (VMUNARY0, vs1=00011)
    rvvcore_vstart_traps_vmsif: assert property (@(posedge clk) disable iff (!rstn)
        config_state_valid && config_state[20:14] != 7'd0 &&
        inst_valid[0] && inst_ready[0] &&
        inst_data[26:25] == 2'b10 && inst_data[7:5] == 3'b010 &&
        inst_data[24:19] == 6'b010100 && inst_data[12:8] == 5'b00011
            |=> trap_valid_o);

    // evidence_locator:      RVV v1.0 §15.6 ("The vmsof instruction will raise an illegal instruction exception if vstart is non-zero"); §19 Table 27 (VMUNARY0, vs1=00010)
    rvvcore_vstart_traps_vmsof: assert property (@(posedge clk) disable iff (!rstn)
        config_state_valid && config_state[20:14] != 7'd0 &&
        inst_valid[0] && inst_ready[0] &&
        inst_data[26:25] == 2'b10 && inst_data[7:5] == 3'b010 &&
        inst_data[24:19] == 6'b010100 && inst_data[12:8] == 5'b00010
            |=> trap_valid_o);

    // evidence_locator:      RVV v1.0 §15.8 ("An illegal instruction exception is raised if vstart is non-zero"); §19 Table 27 (VMUNARY0, vs1=10000)
    rvvcore_vstart_traps_viota: assert property (@(posedge clk) disable iff (!rstn)
        config_state_valid && config_state[20:14] != 7'd0 &&
        inst_valid[0] && inst_ready[0] &&
        inst_data[26:25] == 2'b10 && inst_data[7:5] == 3'b010 &&
        inst_data[24:19] == 6'b010100 && inst_data[12:8] == 5'b10000
            |=> trap_valid_o);

    // evidence_locator:      RVV v1.0 §16.5 ("Executing a vcompress instruction with a non-zero vstart raises an illegal instruction exception"); §19 (OPMVV row 010111)
    rvvcore_vstart_traps_vcompress: assert property (@(posedge clk) disable iff (!rstn)
        config_state_valid && config_state[20:14] != 7'd0 &&
        inst_valid[0] && inst_ready[0] &&
        inst_data[26:25] == 2'b10 && inst_data[7:5] == 3'b010 &&
        inst_data[24:19] == 6'b010111
            |=> trap_valid_o);

endmodule
