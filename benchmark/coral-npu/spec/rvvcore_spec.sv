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
    // THE IMPLICATION'S FORM FOLLOWS THE TARGET, and the section is uniform
    // in that rule rather than in its spelling: an output that is
    // COMBINATIONAL at this boundary owes silence at the very edge `rstn' is
    // sampled asserted and so carries the overlapping `|->', while an output
    // driven by a flip-flop cannot answer before the next edge and so carries
    // the non-overlapping `|=>' -- which is why `rvvcore_reset_no_inst_accept'
    // alone reads `|->' here and its seven siblings, every one of them a
    // registered output, read `|=>'. Statable from the boundary port list and universal interface conventions; no implementation logic consulted.
    //
    // semantic_class:        reset-behaviour
    // semantic_domain:       interface
    // evidence_origin:       io-convention
    // evidence_locator:      no document supplied
    // evidence_independence: false
    // reference_type:        T-reset
    // =====================================================================

    // Written as promised even though the frontend contradicts it: acceptance
    // is `inst_ready_o[i] = (psum[i] < capacity) && inst_valid_i[i]', a pure
    // combinational function with no reset term (RvvFrontEnd.sv:107-110).
    //
    // AMENDED 2026-08-07 (ruling of that date, resolving the C4/E5 wording
    // question raised by `docs/triage_coral_r1.md' §1.3). THE FORM CHANGED,
    // `|=>' to `|->'; the label did not, and nothing above is withdrawn.
    // `inst_ready_o' is pure combinational logic (RvvFrontEnd.sv:107-111), so
    // the reset obligation is SAME-CYCLE: while `rstn' is asserted at a
    // sampling edge, ready must already read zero at that same edge. The
    // non-overlapping form placed the consequent one edge later, which is one
    // cycle broader than this section's held-in-reset sentence and reaches
    // past a release of reset. That extra reach admitted a witness of
    // PERMITTED behaviour -- reset released at the consequent cycle, the core
    // accepting on the first cycle after release, the shape `report.md' rules
    // out of the PLENA figures (its §19 supplement, item 4) -- and it is the
    // reason the archived counterexample was a weak exhibit. The reach is
    // retired. The entry is not weakened by this: under E5 what the hardware
    // OUGHT to promise stays written, and the held-in-reset witnesses already
    // on record (triage §1.3, CF-V1 and CF-2, `rstn = 0' at both cycles) are
    // witnesses of the overlapping form too.
    //
    // WHAT IT COSTS IN THE RECORD, said rather than left to be discovered:
    // the verdict in `log/coral-npu/verdicts.json' was decided against the OLD
    // text, so its content fingerprint no longer matches this sentence. The
    // stored answer is neither deleted nor replayed -- the product prints
    // `unknown (not attempted: property text changed since last verdict)' --
    // and the entry is re-decided the next time `--prove' is run.
    rvvcore_reset_no_inst_accept: assert property (@(posedge clk)
        !rstn |-> inst_ready == 4'b0000);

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
    // Statable from the boundary port list and universal interface conventions; no implementation logic consulted.
    // MERGED 2026-08-02 (17 -> 9): this section's class is now `interface-protocol'; the pre-merge name is kept as `semantic_subclass'.
    // semantic_class:        interface-protocol
    // semantic_subclass:     interface-handshake
    // semantic_domain:       interface
    // evidence_origin:       io-convention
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
    // another. Statable from the boundary port list and universal interface conventions; no implementation logic consulted.
    //
    // MERGED 2026-08-02 (17 -> 9): this section's class is now `interface-protocol'; the pre-merge name is kept as `semantic_subclass'.
    // semantic_class:        interface-protocol
    // semantic_subclass:     payload-stability
    // semantic_domain:       interface
    // evidence_origin:       io-convention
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

    // ---- THE PROSE-CLAUSE ENCODING FAMILY --------------------------------
    //
    // Added 2026-08-07 (round 2, the systematic RVV clause sweep). The family
    // above reads §19 as a TABLE OF BLANK CELLS and is capped at one cell per
    // column by a recorded design decision. This family is the other half of
    // encoding legality and it is not a table at all: the standard states
    // these rules in PROSE, one normative sentence per rule, and every entry
    // below carries the sentence it is rooted in. The cap does not reach here
    // -- a sentence is not a cell -- and the two families never name the same
    // encoding twice, which is checked by inspection: the five entries above
    // name funct6 rows 010100/000010/110000/001110/000000 in the OP-V
    // columns, and no entry below has any of those five as its whole subject.
    //
    // WHY THIS BANNER REPEATS THE PROVENANCE. The block above declares that
    // it "governs every entry down to the end of this section", and its
    // `evidence_locator' is the §19 listing -- which is NOT where these come
    // from. So all five values are restated here with the locator replaced,
    // and each entry additionally names and QUOTES its own clause.
    //
    // ASSUMPTIONS, for the reason the supply-channel banner above already
    // gives at length: the standard says an encoding is RESERVED, and about a
    // merely reserved encoding it says nothing a machine MUST do. This
    // boundary has no refusal bit to assert over. What is statable here is
    // the obligation on the SUPPLIER, and an obligation on the environment is
    // written as an assumption. (The two entries in this round that DO assert
    // a trap are in illegal-encoding-inertness, where the standard uses the
    // word "exception" in so many words.)
    //
    // §18.2 APPLICABILITY, CHECKED PER CLAUSE RATHER THAN ASSUMED. §18.2
    // says Zve* extensions "support all vector load and store instructions
    // (Section Vector Loads and Stores)", "support all vector mask
    // instructions (Section Vector Mask Instructions)", and "support all
    // vector permutation instructions (Section Vector Permutation
    // Instructions), except that Zve32x and Zve64x do not implement the
    // floating-point scalar move instructions". So §7, §15 and §16 are all
    // IN SCOPE for this build, with §16.2 the single exclusion -- and §16.2
    // is the one section no entry below touches.
    //
    // THE VECTOR LOAD/STORE FIELD LAYOUT, DERIVED FROM §7.1 RATHER THAN
    // ASSERTED. §7.1's two format figures give, for both LOAD-FP and
    // STORE-FP:
    //
    //     insn[31:29] nf    insn[28] mew    insn[27:26] mop    insn[25] vm
    //     insn[24:20] lumop / sumop / rs2 / vs2
    //     insn[19:15] rs1   insn[14:12] width    insn[11:7] vd / vs3
    //
    // and the bit table above maps insn[n] to `inst_data[59k + n - 7]', so on
    // lane 0:
    //
    //     nf    -> inst_data[24:22]      mew   -> inst_data[21]
    //     mop   -> inst_data[20:19]      vm    -> inst_data[18]
    //     lumop -> inst_data[17:13]      rs1   -> inst_data[12:8]
    //     width -> inst_data[7:5]        vd    -> inst_data[4:0]
    //
    //   SELF-CHECK ONE: the table above gives funct6 = insn[31:26] =
    //   `inst_data[24:19]'. Here {nf, mew, mop} is also insn[31:26], and
    //   [24:22] ++ [21] ++ [20:19] is exactly [24:19]. The two decompositions
    //   cover the identical bits, which is what makes this derivation
    //   checkable rather than asserted.
    //   SELF-CHECK TWO, against RTL written before this table existed and not
    //   altered for it: `RvvFrontEnd.sv:437-439' reads a strided load/store
    //   as `inst_q[i].bits[20:19] == 2'b10' under the comment "Only strided
    //   loads/stores (mop=0b10) read rs2". That is mop at `inst_data[20:19]'
    //   with strided = 2'b10, which is both this table and §7.2's Table 9/10.
    //
    // WHICH OPCODE IS WHICH: coral pre-decodes the major opcode into
    // `RVVOpCode' (LOAD=0, STORE=1, RVV=2, rvv_backend.svh:84-88), so
    // `inst_data[26:25]' is 2'b00 for a vector load, 2'b01 for a vector store
    // and 2'b10 for OP-V. Every load/store entry below is written over BOTH
    // 2'b00 and 2'b01 where the clause governs both, because the two are
    // separate encodings and not one replicated -- the same reason this file
    // gives for writing both LSU ports.
    //
    // LANE 0 STANDS FOR THE CHANNEL, per this file's standing convention: the
    // four lanes are one issue port replicated N=4 times.
    //
    // EXPECTED LANDING, disclosed here once rather than ten times: these are
    // assumptions on an input channel, so they appear in the discharge report
    // as host promises and produce no verdict. What they buy is clause
    // coverage with a checkable citation, which is what this family is for.
    //
    // semantic_class:        instruction-legality
    // semantic_subclass:     encoding-legality
    // semantic_domain:       ISA
    // evidence_origin:       external-normative-document
    // evidence_locator:      RVV v1.0 §7.1-§7.3, §7.9, §15.1, §16.1, §16.5,
    //                        §16.6 (the per-entry lines quote the sentence
    //                        each one is rooted in); §18.2 for applicability
    // evidence_independence: true
    // reference_type:        R1
    //
    // The block above governs every entry down to the end of this section.

    // A vector load or store must carry a width the vector extension owns.
    // Table 13's four vector rows are width = 000 (8b), 101 (16b), 110 (32b)
    // and 111 (64b); widths 001/010/011/100 are the standard scalar
    // floating-point loads and stores FLH/FLW/FLD/FLQ, which are NOT vector
    // instructions and must never be routed to a vector coprocessor. This is
    // an obligation on the SCALAR CORE's pre-decode, which is exactly the
    // kind of promise this channel is for, and it is a real exclusion: four
    // of the eight width values are excluded.
    // evidence_locator:      RVV v1.0 §7.3 ("Vector loads and stores are encoded using width values that are not claimed by the standard scalar floating-point loads and stores"); §7.3 Table 13 (vector rows are width 000/101/110/111)
    rvvcore_inst_lsu_width_is_vector: assume property (@(posedge clk) disable iff (!rstn)
        inst_valid[0] &&
        (inst_data[26:25] == 2'b00 || inst_data[26:25] == 2'b01)
            |-> inst_data[7:5] == 3'b000 || inst_data[7:5] == 3'b101 ||
                inst_data[7:5] == 3'b110 || inst_data[7:5] == 3'b111);

    // The extended-memory-element-width bit. Table 13's last row reserves the
    // whole mew=1 half of the encoding space, for every width and every
    // addressing mode, and the prose says why: those encodings are held for
    // memory element sizes of 128 bits and above that do not exist yet.
    // evidence_locator:      RVV v1.0 §7.3 ("The mew bit (inst[28]) when set is expected to be used to encode expanded memory sizes of 128 bits and above, but these encodings are currently reserved"); §7.3 Table 13 (row `Reserved: mew=1')
    rvvcore_inst_lsu_mew_reserved: assume property (@(posedge clk) disable iff (!rstn)
        inst_valid[0] &&
        (inst_data[26:25] == 2'b00 || inst_data[26:25] == 2'b01)
            |-> !inst_data[21]);

    // The unit-stride load sub-mode. §7.2's Table 11 assigns four lumop
    // values -- 00000 unit-stride, 01000 whole-register, 01011 mask EEW=8,
    // 10000 fault-only-first -- and its last row reserves the other
    // twenty-eight. Guarded by mop = 00, because lumop occupies the same
    // instruction bits as rs2 (strided) and vs2 (indexed), so outside
    // unit-stride the field is not a lumop at all and nothing is claimed
    // about it. That guard is the reason this is not a field-width
    // tautology: 28 of 32 values are excluded in the mode where the field
    // has this meaning.
    // evidence_locator:      RVV v1.0 §7.2 Table 11 lumop ("other encodings reserved"); §7.1 (lumop is insn[24:20] and only under mop=00)
    rvvcore_inst_lumop_defined: assume property (@(posedge clk) disable iff (!rstn)
        inst_valid[0] && inst_data[26:25] == 2'b00 && inst_data[20:19] == 2'b00
            |-> inst_data[17:13] == 5'b00000 || inst_data[17:13] == 5'b01000 ||
                inst_data[17:13] == 5'b01011 || inst_data[17:13] == 5'b10000);

    // The store side of the same rule, and a DIFFERENT table rather than a
    // rewording: §7.2's Table 12 assigns only THREE sumop values -- there is
    // no fault-only-first store -- so the two entries do not have the same
    // consequent and one could not stand for the other.
    // evidence_locator:      RVV v1.0 §7.2 Table 12 sumop ("other encodings reserved"); §7.1 (sumop is insn[24:20] and only under mop=00)
    rvvcore_inst_sumop_defined: assume property (@(posedge clk) disable iff (!rstn)
        inst_valid[0] && inst_data[26:25] == 2'b01 && inst_data[20:19] == 2'b00
            |-> inst_data[17:13] == 5'b00000 || inst_data[17:13] == 5'b01000 ||
                inst_data[17:13] == 5'b01011);

    // The whole-register load/store transfer count. In this one sub-mode the
    // nf field does not count segment fields, it counts whole vector
    // registers, and §7.9 admits only the four powers of two 1, 2, 4 and 8 --
    // encoded, per the NFIELDS convention, as nf = NREG-1 in {000, 001, 011,
    // 111}. Both opcodes carry the form (vl<nf>r and vs<nf>r) and §7.9's two
    // figures fix the same lumop/sumop = 01000 for both, so the antecedent
    // names both.
    // evidence_locator:      RVV v1.0 §7.9 ("Only NFIELDS values of 1, 2, 4, 8 are supported, with other values reserved"); §7.9 (whole-register figures: mop=00, lumop/sumop=01000)
    rvvcore_inst_whole_reg_nfields: assume property (@(posedge clk) disable iff (!rstn)
        inst_valid[0] &&
        (inst_data[26:25] == 2'b00 || inst_data[26:25] == 2'b01) &&
        inst_data[20:19] == 2'b00 && inst_data[17:13] == 5'b01000
            |-> inst_data[24:22] == 3'b000 || inst_data[24:22] == 3'b001 ||
                inst_data[24:22] == 3'b011 || inst_data[24:22] == 3'b111);

    // Mask-register logical operations are unmasked by definition -- a mask
    // operation has no inactive elements to skip -- so the masked half of
    // their encoding space is reserved. The block is the eight OPMVV rows
    // 011000..011111 (vmandnot, vmand, vmor, vmxor, vmornot, vmnand, vmnor,
    // vmxnor), which are exactly the funct6 values whose top three bits are
    // 011, i.e. funct6[5:3] = `inst_data[24:22]'. One property covers the
    // block rather than eight naming one sentence -- the same shape, and the
    // same justification, as `rvvcore_vstart_traps_int_reduction' below.
    // §18.2 mandates §15 in full for Zve32x.
    // evidence_locator:      RVV v1.0 §15.1 ("Vector mask logical instructions are always unmasked, so there are no inactive elements, and the encodings with vm=0 are reserved"); §19 (OPMVV rows 011000-011111)
    rvvcore_inst_mask_logical_unmasked: assume property (@(posedge clk) disable iff (!rstn)
        inst_valid[0] && inst_data[26:25] == 2'b10 &&
        inst_data[7:5] == 3'b010 && inst_data[24:22] == 3'b011
            |-> inst_data[18]);

    // The integer scalar moves. Both halves of the pair are named because the
    // clause names both and they sit in different columns of §19: vmv.x.s is
    // VWXUNARY0 (OPMVV, funct6 010000) selected by vs1 = 00000 per Table 21,
    // and vmv.s.x is VRXUNARY0 (OPMVX, same funct6) selected by vs2 = 00000
    // per Table 20. Splitting them into two entries would be two wordings of
    // one sentence, so they share one. §16.1 is IN SCOPE for Zve32x: §18.2
    // excludes only §16.2, the FLOATING-POINT scalar moves.
    // evidence_locator:      RVV v1.0 §16.1 ("The encodings corresponding to the masked versions (vm=0) of vmv.x.s and vmv.s.x are reserved"); §19 Table 20 (VRXUNARY0, vs2=00000), Table 21 (VWXUNARY0, vs1=00000)
    rvvcore_inst_scalar_move_unmasked: assume property (@(posedge clk) disable iff (!rstn)
        inst_valid[0] && inst_data[26:25] == 2'b10 &&
        inst_data[24:19] == 6'b010000 &&
        ((inst_data[7:5] == 3'b010 && inst_data[12:8]  == 5'b00000) ||
         (inst_data[7:5] == 3'b110 && inst_data[17:13] == 5'b00000))
            |-> inst_data[18]);

    // vcompress takes its selector from vs1 as an ordinary source operand, so
    // it has no spare mask specifier and its masked encoding is reserved.
    // This is a DIFFERENT sentence from the §16.5 clause already used by
    // `rvvcore_vstart_traps_vcompress' below -- that one is about a non-zero
    // vstart raising an exception, this one is about the vm bit -- so the two
    // are two clauses at one section, not one clause twice.
    // evidence_locator:      RVV v1.0 §16.5 ("vcompress is encoded as an unmasked instruction (vm=1). The equivalent masked instruction (vm=0) is reserved"); §19 (OPMVV row 010111)
    rvvcore_inst_vcompress_unmasked: assume property (@(posedge clk) disable iff (!rstn)
        inst_valid[0] && inst_data[26:25] == 2'b10 &&
        inst_data[7:5] == 3'b010 && inst_data[24:19] == 6'b010111
            |-> inst_data[18]);

    // The whole-register move. vmv<nr>r.v shares funct6 100111 with vsmul but
    // is the OPIVI form (§19 prints the two in one cell), and the register
    // count lives in the immediate field: simm[2:0] = NREG-1 with the whole
    // of simm[4:0] constrained, so simm must be 0, 1, 3 or 7 and the other
    // twenty-eight values are reserved. §18.2 mandates §16 for Zve32x.
    // evidence_locator:      RVV v1.0 §16.6 ("The value of NREG must be 1, 2, 4, or 8, and values of simm[4:0] other than 0, 1, 3, and 7 are reserved"); §19 (OPIVI row 100111, vmv<nr>r)
    rvvcore_inst_vmvnr_nreg_defined: assume property (@(posedge clk) disable iff (!rstn)
        inst_valid[0] && inst_data[26:25] == 2'b10 &&
        inst_data[7:5] == 3'b011 && inst_data[24:19] == 6'b100111
            |-> inst_data[12:8] == 5'b00000 || inst_data[12:8] == 5'b00001 ||
                inst_data[12:8] == 5'b00011 || inst_data[12:8] == 5'b00111);

    // THE ONE ENTRY IN THIS FAMILY WHOSE ANTECEDENT IS EMPTY ONLY BECAUSE OF
    // THE PROFILE, so the §18.2 step is spelled out rather than assumed.
    // §11.3's integer extension instructions widen a source whose EEW is
    // SEW/2, SEW/4 or SEW/8, and the clause reserves the encoding when that
    // source EEW is not a supported width. On a Zve32x build the supported
    // EEWs are 8, 16 and 32 (§18.2 Table 19) and the largest SEW is therefore
    // 32, so the vf8 forms would need a source EEW of at most 32/8 = 4 --
    // below the smallest width this profile has. The vf8 pair is thus
    // reserved for the LIFE OF THE BUILD, not for a particular vtype, which
    // is why the property needs no `config_state' term: there is no settled
    // architectural state on this build under which it becomes legal.
    // `rvvcore_zve32x_no_sew64_published' above is the entry that makes that
    // last step checkable rather than assumed -- it is the promise that
    // SEW=64 never appears in a published state here.
    //
    // NARROWED TO vf8 ON PURPOSE, and the narrowing is recorded so it is not
    // mistaken for the whole clause. The vf4 and vf2 forms are reserved on
    // this build too, but CONDITIONALLY -- vf4 needs SEW=32, vf2 needs SEW of
    // at least 16, and the clause's second half ("or source EMUL would be
    // below the minimum legal LMUL") adds a second dimension in LMUL that
    // must be read together with the first. That two-dimensional condition is
    // worth writing and is not written here rather than written approximately;
    // vf8 is the part of the clause that is unconditional at this boundary,
    // and it is the part stated.
    //
    // Encoding: VXUNARY0 is OPMVV funct6 010010 and §19's Table 22 selects
    // the six forms by vs1, with 00010 = vzext.vf8 and 00011 = vsext.vf8.
    // (The same funct6 in the OPIVV and OPIVX columns is vsbc, a different
    // instruction, which is why the antecedent pins funct3 to OPMVV.)
    // evidence_locator:      RVV v1.0 §11.3 ("If the source EEW is not a supported width, or source EMUL would be below the minimum legal LMUL, the instruction encoding is reserved"); §18.2 Table 19 (Zve32x supported EEW 8, 16, 32); §19 Table 22 (VXUNARY0, vs1=00010 vzext.vf8, 00011 vsext.vf8)
    rvvcore_inst_no_vf8_extension: assume property (@(posedge clk) disable iff (!rstn)
        inst_valid[0] && inst_data[26:25] == 2'b10 &&
        inst_data[7:5] == 3'b010 && inst_data[24:19] == 6'b010010
            |-> inst_data[12:8] != 5'b00010 && inst_data[12:8] != 5'b00011);

    // THE GROUP-SIZE CEILING, and this is the second entry in the file that
    // has to CROSS TWO CHANNELS -- the instruction offered on the supply
    // channel against the architectural state the core broadcasts -- for the
    // reason `rvvcore_inst_vadd_group_alignment_arch' gives: the instruction
    // channel carries no architectural state, and LMUL is what decides
    // whether this encoding is reserved. `config_state_valid' is what makes
    // the state the one this instruction will be judged against
    // (RvvFrontEnd.sv:89-96), and `vtype.vlmul' is `lmul_orig' =
    // config_state[2:0], NOT the reduced effective LMUL at [5:3].
    //
    // THE SUBJECT is the widening integer arithmetic block: the OPMVV and
    // OPMVX columns of §19 rows 110000..111111, every occupied cell of which
    // is a widening operation (vwaddu, vwadd, vwsubu, vwsub, the four .w
    // forms, vwmulu, vwmulsu, vwmul, vwmaccu, vwmacc, vwmaccus, vwmaccsu).
    // Those are funct6[5:4] = 2'b11, i.e. `inst_data[24:23] == 2'b11'. Each
    // writes a destination group with EMUL = 2*LMUL, so at LMUL=8 the result
    // would need sixteen vector registers and the encoding is reserved.
    //
    // THE WIDENING REDUCTIONS ARE NOT IN THIS ANTECEDENT, and because that is
    // the first thing an auditor should check about an assumption of this
    // shape, the check is written down rather than left to be repeated.
    // vwredsumu and vwredsum have a widened SCALAR destination held in the
    // first element of ONE register with EMUL=1 (§5.2's closing sentence:
    // "Widened scalar values, e.g., input and output to a widening reduction
    // operation, are held in the first element of a vector register and have
    // EMUL=1"), so the ceiling does not bite on them and an assumption that
    // it did would delete legal stimulus. They are excluded BY THE FUNCT3
    // TERM, not by a funct6 exclusion: §19's first column is
    // OPIVV/OPIVX/OPIVI and its second is OPMVV/OPMVX, and rows 110000 and
    // 110001 carry vwredsumu/vwredsum in the FIRST column (marked `V' only,
    // i.e. OPIVV = funct3 3'b000) while carrying vwaddu/vwadd in the SECOND
    // (marked `V X', i.e. OPMVV/OPMVX = funct3 3'b010/3'b110). This
    // antecedent names 3'b010 and 3'b110 and so cannot reach them.
    //   CROSS-CHECK, against an entry written in an earlier round and not
    //   altered for this one: `rvvcore_vstart_traps_widening_reduction' below
    //   reads exactly those two funct6 rows and pins them to
    //   `inst_data[7:5] == 3'b000'. Two entries, written independently,
    //   agree on the column -- which is the check.
    //   AND THE CONVERSE MATTERS AS MUCH: excluding funct6 110000/110001
    //   here would NOT remove the reductions (they are already out); it would
    //   remove vwaddu.vv/.vx and vwadd.vv/.vx, which are genuine widening
    //   operations that the clause DOES reserve at LMUL=8. That is why the
    //   exclusion is written as a funct3 term and never as a funct6 one.
    //
    // ONE CELL IS EXCLUDED BY FUNCT6, and it is the blank one. Row 111001 is
    // unassigned in both the OPMVV and the OPMVX columns, and the standard
    // says nothing about what may accompany an encoding it has not assigned.
    // Assuming this instruction cannot be offered at LMUL=8 would therefore
    // be an environment constraint with no clause behind it -- the same
    // failure mode `config_state[2:0] != 3'b100' guards against in the
    // non-overlap family below, and the reason that guard exists there. The
    // §19 reserved-cell cap is untouched by this: nothing is CLAIMED about
    // the cell, it is simply left outside the antecedent.
    // evidence_locator:      RVV v1.0 §5.2 ("if a vector instruction would require greater than 8 vector registers in a group, the instruction encoding is reserved. For example, a widening operation that produces a widened vector register group result when LMUL=8 is reserved as this would imply a result EMUL=16"); §3.4.2 (vlmul encoding, 011=8); §19 (OPMVV/OPMVX rows 110000-111111)
    rvvcore_inst_widening_not_lmul8: assume property (@(posedge clk) disable iff (!rstn)
        inst_valid[0] && inst_data[26:25] == 2'b10 &&
        (inst_data[7:5] == 3'b010 || inst_data[7:5] == 3'b110) &&
        inst_data[24:23] == 2'b11 && inst_data[24:19] != 6'b111001 &&
        config_state_valid && !config_state[29]
            |-> config_state[2:0] != 3'b011);

    // ---- ROUND 3: THE SUPPLY-CHANNEL CLAUSES THE TWO AUDITS FOUND -------
    //
    // Added 2026-08-07 (round 3). Two systematic sweeps were run against this
    // file: `rvv-coverage-report.md' enumerated all 290 normative sentences of
    // RVV v1.0 §1-§19, and `riscv-base-coverage-report.md' enumerated the
    // delta between that document and the RATIFIED base manual (Volume I
    // §30, tag `20250508'). The entries below are the supply-channel half of
    // what those two found missing. Each names the audit item it discharges,
    // so the reports and the file can be diffed by a reader.
    //
    // ASSUMPTIONS, for the reason the two family banners above already give at
    // length: every clause here says an encoding is RESERVED, and about a
    // merely reserved encoding the standard says nothing a machine MUST do.
    // What is statable at this boundary is the obligation on the SCALAR CORE
    // that supplies the stream, and an obligation on the environment is
    // written as an assumption.
    //
    // TWO CHANNELS AGAIN. Most of these read `config_state' as well as
    // `inst_data', for the reason `rvvcore_inst_vadd_group_alignment_arch'
    // gives: EMUL, "group" and "SEW/LMUL ratio" are words about architectural
    // state, and the instruction channel carries none. `config_state_valid'
    // is what makes the state the one this instruction will be judged against
    // (RvvFrontEnd.sv:89-96), `!config_state[29]' keeps the antecedent out of
    // vill (under vill the vtype fields are not a configuration at all), and
    // `config_state[2:0] != 3'b100' keeps it off the vlmul encoding §3.4.2
    // reserves outright -- the discipline the non-overlap family states in
    // full and this block does not restate at each entry.
    //
    // THE BIASED-EXPONENT FORM, derived here once because four entries below
    // use it and a reader should be able to check it rather than trust it.
    // §3.4.2 encodes vlmul as a SIGNED three-bit exponent: 000=1 (0), 001=2
    // (+1), 010=4 (+2), 011=8 (+3), 101=1/8 (-3), 110=1/4 (-2), 111=1/2 (-1),
    // 100 reserved (-4). A three-bit two's-complement value plus four is the
    // same three bits with the top one inverted, so
    //
    //     lmul_exp + 4  =  {~vlmul[2], vlmul[1:0]}
    //
    //   SELF-CHECK: 000 -> {1,00} = 4 = 0+4; 011 -> {1,11} = 7 = 3+4;
    //   111 -> {0,11} = 3 = -1+4; 110 -> {0,10} = 2 = -2+4; 101 -> {0,01} =
    //   1 = -3+4. Five of the seven live encodings, checked by hand.
    //
    // Likewise `vsew' is log2(SEW/8), so log2(SEW) = 3 + vsew, and an EEW
    // encoded in a load/store `width' field is log2(EEW/8) = 0 for width=000
    // (8b), 1 for 101 (16b), 2 for 110 (32b) -- §7.3's Table 13. Every
    // exponent below is therefore a small unsigned number, every sum is
    // written zero-extended to FOUR bits so that no addition can wrap (the
    // largest sum any of them forms is 2 + 7 = 9), and no `$signed' appears
    // anywhere: a width-related mistake in an ASSUMPTION deletes legal
    // stimulus silently, so the arithmetic is kept in a range that cannot
    // overflow rather than kept short.
    //
    // LANE 0 STANDS FOR THE CHANNEL, per this file's standing convention.
    //
    // EXPECTED LANDING: assumptions on an input channel, so they appear in
    // the discharge report as host promises and produce no verdict -- the
    // same disclosure the prose-clause family makes once for all of its
    // members.
    //
    // semantic_class:        instruction-legality
    // semantic_subclass:     encoding-legality
    // semantic_domain:       ISA
    // evidence_origin:       external-normative-document
    // evidence_locator:      RVV v1.0 §5.2, §6.2, §7.3, §7.8, §7.9, §11.3,
    //                        §16.4, §16.6; riscv-unprivileged-20250508
    //                        §30.5.2, §30.6.2 (the per-entry lines quote the
    //                        sentence each one is rooted in)
    // evidence_independence: true
    // reference_type:        R1
    //
    // The block above governs every entry down to the end of this section.

    // M-03(a). THE NARROWING TWIN OF `rvvcore_inst_widening_not_lmul8'.
    // That entry states §5.2's group ceiling for the widening block, where
    // the DESTINATION would need EMUL=2*LMUL. The narrowing instructions are
    // the mirror image: §19's rows 101100..101111 in the OPIVV, OPIVX and
    // OPIVI columns are vnsrl, vnsra, vnclipu and vnclip, whose SOURCE vs2
    // carries EEW=2*SEW and therefore EMUL=2*LMUL. At LMUL=8 that source
    // would be sixteen registers and the same sentence reserves the encoding.
    // funct6[5:2] = `inst_data[24:21]', so the four rows are 4'b1011.
    // The audit filed this as row 5-8 ("the same sentence for narrowing
    // sources"), M-03.
    // evidence_locator:      RVV v1.0 §5.2 ("The largest vector register group used by an instruction can not be greater than 8 vector registers (i.e., EMUL<=8), and if a vector instruction would require greater than 8 vector registers in a group, the instruction encoding is reserved"); §10.3 (narrowing encodings follow §5.2); §19 (OPIVV/OPIVX/OPIVI rows 101100-101111)
    rvvcore_inst_narrowing_not_lmul8: assume property (@(posedge clk) disable iff (!rstn)
        inst_valid[0] && inst_data[26:25] == 2'b10 &&
        (inst_data[7:5] == 3'b000 || inst_data[7:5] == 3'b011 ||
         inst_data[7:5] == 3'b100) &&
        inst_data[24:21] == 4'b1011 &&
        config_state_valid && !config_state[29]
            |-> config_state[2:0] != 3'b011);

    // M-B1, first arm. THE RATIFIED MANUAL'S NEW SENTENCE, and it is a
    // different constraint from every overlap rule already in this file. The
    // rules in operand-addressability below are about a DESTINATION group
    // meeting a source; this one is about two SOURCES meeting each other, and
    // it exists because a register read at two different element widths in
    // one instruction cannot be renamed or restarted coherently. RVV v1.0
    // does not state it at all -- it is one of the three genuinely new
    // normative sentences the base-manual audit found in Volume I §30.5.2.
    //
    // WHERE IT BITES ON THIS SUBSET. A `.wv' widening form reads vs2 at
    // EEW=2*SEW (EMUL=2*LMUL) and vs1 at EEW=SEW (EMUL=LMUL), so if vs1's
    // group lies inside vs2's group that register is read at both widths.
    // §19's OPMVV rows 110100..110111 are vwaddu.w, vwadd.w, vwsubu.w and
    // vwsub.w -- funct6[5:2] = 4'b1101 = `inst_data[24:21]'. The `.wx' forms
    // in OPMVX take their narrow operand from an x register, so there is no
    // second vector read and nothing to claim; the antecedent names OPMVV
    // only, the same guarding `rvvcore_inst_vrgather_no_overlap' applies to
    // its vs1 half.
    //
    // HOW THE COMPARISON IS DERIVED, in the shape the non-overlap family
    // already uses. Both groups start at their lowest-numbered register
    // (§5.2), vs2's group is 2*LMUL registers and vs1's is LMUL, so vs1's
    // group -- being the smaller and itself aligned -- meets vs2's exactly
    // when the two numbers agree ABOVE the low log2(2*LMUL) bits:
    //
    //     LMUL=1 (000) : vs1[4:1] != vs2[4:1]
    //     LMUL=2 (001) : vs1[4:2] != vs2[4:2]
    //     LMUL=4 (010) : vs1[4:3] != vs2[4:3]
    //     fractional   : both operands are one register; vs1 != vs2
    //
    // LMUL=8 IS OUTSIDE THE ANTECEDENT and not swallowed by a last arm:
    // `rvvcore_inst_widening_not_lmul8' above already reserves these rows
    // there, so a claim here would be a second statement of one exclusion,
    // and the 2*LMUL=16 group it would have to compare does not exist. 3'b100
    // is excluded for the family's standing reason.
    // vs1 = `inst_data[12:8]', vs2 = `inst_data[17:13]'.
    // evidence_locator:      riscv-unprivileged-20250508 §30.5.2 ("A vector register cannot be used to provide source operands with more than one EEW for a single instruction. An encoding that would result in the same vector register being read with two or more different EEWs, including when the vector register appears at different positions within two or more vector register groups, is reserved"); RVV v1.0 §5.2 (groups start at their lowest-numbered register); §11.2 and §19 (OPMVV rows 110100-110111, the .w forms)
    rvvcore_inst_wv_sources_distinct_eew: assume property (@(posedge clk) disable iff (!rstn)
        inst_valid[0] && inst_data[26:25] == 2'b10 &&
        inst_data[7:5] == 3'b010 && inst_data[24:21] == 4'b1101 &&
        config_state_valid && !config_state[29] &&
        config_state[2:0] != 3'b100 && config_state[2:0] != 3'b011
            |-> (config_state[2:0] == 3'b000) ? (inst_data[12:9]  != inst_data[17:14]) :
                (config_state[2:0] == 3'b001) ? (inst_data[12:10] != inst_data[17:15]) :
                (config_state[2:0] == 3'b010) ? (inst_data[12:11] != inst_data[17:16]) :
                                                (inst_data[12:8]  != inst_data[17:13]));

    // M-B1, second arm. The same ratified sentence on the narrowing block,
    // and a second entry rather than a widened antecedent because the two
    // occupy different columns of §19 and read different funct6 rows: these
    // are the OPIVV rows 101100..101111 whose vs2 is the 2*SEW source and
    // whose vs1 is the SEW-wide shift or clip amount. The ladder is the one
    // derived on the entry above, unchanged. LMUL=8 is excluded here by
    // `rvvcore_inst_narrowing_not_lmul8' at the head of this block, which is
    // why this antecedent may exclude 3'b011 without claiming anything there.
    // The OPIVX and OPIVI forms take the narrow operand from an x register or
    // an immediate and are not named.
    // evidence_locator:      riscv-unprivileged-20250508 §30.5.2 ("An encoding that would result in the same vector register being read with two or more different EEWs, including when the vector register appears at different positions within two or more vector register groups, is reserved"); RVV v1.0 §5.2; §11.7 and §12.5 (the narrowing shifts and clips); §19 (OPIVV rows 101100-101111)
    rvvcore_inst_narrowing_sources_distinct_eew: assume property (@(posedge clk) disable iff (!rstn)
        inst_valid[0] && inst_data[26:25] == 2'b10 &&
        inst_data[7:5] == 3'b000 && inst_data[24:21] == 4'b1011 &&
        config_state_valid && !config_state[29] &&
        config_state[2:0] != 3'b100 && config_state[2:0] != 3'b011
            |-> (config_state[2:0] == 3'b000) ? (inst_data[12:9]  != inst_data[17:14]) :
                (config_state[2:0] == 3'b001) ? (inst_data[12:10] != inst_data[17:15]) :
                (config_state[2:0] == 3'b010) ? (inst_data[12:11] != inst_data[17:16]) :
                                                (inst_data[12:8]  != inst_data[17:13]));

    // M-03(b). THE HALF OF §11.3 THIS FILE RECORDED AS DEFERRED, NOW
    // WRITTEN. `rvvcore_inst_no_vf8_extension' above states the part of the
    // clause that is unconditional on a Zve32x build, and its own comment
    // says why the rest was left: "vf4 needs SEW=32, vf2 needs SEW of at
    // least 16, and the clause's second half ... adds a second dimension in
    // LMUL that must be read together with the first. That two-dimensional
    // condition is worth writing and is not written here rather than written
    // approximately". It is written here, in both dimensions, and that note
    // is answered rather than overturned -- the entry it describes is
    // unchanged and vf8 is not restated below.
    //
    // BOTH DIMENSIONS, from the clause's two halves:
    //   * source EEW = SEW/2 or SEW/4 must be a SUPPORTED width. §18.2's
    //     Table 19 gives Zve32x EEW 8, 16, 32, so vf2 needs SEW >= 16
    //     (vsew != 000) and vf4 needs SEW = 32 (vsew = 010).
    //   * source EMUL = (EEW/SEW)*LMUL must not fall below the minimum legal
    //     LMUL, which for this profile is SEWMIN/ELEN = 8/32 = 1/4. vf2 has
    //     EMUL = LMUL/2, so LMUL must be at least 1/2 -- vlmul 110 (1/4) is
    //     out. vf4 has EMUL = LMUL/4, so LMUL must be at least 1 -- vlmul 110
    //     and 111 are both out. (vlmul 101 = 1/8 is already excluded from
    //     every published state by `rvvcore_published_vlmul_supported'.)
    // Encoding: VXUNARY0 is OPMVV funct6 010010 and §19's Table 22 selects
    // the forms by vs1 -- 00100 vzext.vf4, 00101 vsext.vf4, 00110 vzext.vf2,
    // 00111 vsext.vf2. The sign of the extension is not a width, so the two
    // members of each pair share one arm.
    // evidence_locator:      RVV v1.0 §11.3 ("The EEW of the source is 1/2, 1/4, or 1/8 of SEW, while EMUL of the source is (EEW/SEW)*LMUL" and "If the source EEW is not a supported width, or source EMUL would be below the minimum legal LMUL, the instruction encoding is reserved"); §3.4.2 (minimum legal LMUL is SEWMIN/ELEN); §18.2 Table 19 (Zve32x supported EEW 8, 16, 32); §19 Table 22 (VXUNARY0 vs1 selectors)
    rvvcore_inst_extension_source_supported: assume property (@(posedge clk) disable iff (!rstn)
        inst_valid[0] && inst_data[26:25] == 2'b10 &&
        inst_data[7:5] == 3'b010 && inst_data[24:19] == 6'b010010 &&
        config_state_valid && !config_state[29]
            |-> ((inst_data[12:8] != 5'b00110 && inst_data[12:8] != 5'b00111) ||
                 (config_state[8:6] != 3'b000 && config_state[2:0] != 3'b110))
             && ((inst_data[12:8] != 5'b00100 && inst_data[12:8] != 5'b00101) ||
                 (config_state[8:6] == 3'b010 && config_state[2:0] != 3'b110 &&
                  config_state[2:0] != 3'b111)));

    // M-03(c). THE INDEX GROUP OF `vrgatherei16'. §16.4 gives that form an
    // index EMUL of (16/SEW)*LMUL, which is the only place in the arithmetic
    // subset where an operand's EMUL is not LMUL and not 2*LMUL. At SEW=8 it
    // is 2*LMUL, so LMUL=8 would need sixteen index registers and §5.2's
    // ceiling reserves the encoding. At SEW=16 it is LMUL and at SEW=32 it is
    // LMUL/2, neither of which can exceed 8, so the exclusion is exactly one
    // (vsew, vlmul) pair and the property says so rather than dressing it up
    // as a table.
    //
    // ONLY THE UPPER HALF OF THE CEILING IS CLAIMED. §5.2 states the >8 rule
    // in words; the corresponding lower bound for an arithmetic source is
    // stated by §11.3 for the integer extensions and is NOT restated at §16.4
    // for the gather indices, so nothing is claimed about (16/SEW)*LMUL
    // falling below the minimum legal LMUL. Writing it would be inventing a
    // sentence the section does not have.
    // The encoding is §19's OPIVV row 001110 -- the same row that carries
    // vslideup in the X and I columns, which is why the antecedent names the
    // column and not the row alone.
    // evidence_locator:      RVV v1.0 §16.4 ("The vrgatherei16.vv form uses SEW/LMUL for the data in vs2 but EEW=16 and EMUL = (16/SEW)*LMUL for the indices in vs1"); §5.2 ("if a vector instruction would require greater than 8 vector registers in a group, the instruction encoding is reserved"); §19 (OPIVV row 001110, vrgatherei16)
    rvvcore_inst_vrgatherei16_index_emul_bound: assume property (@(posedge clk) disable iff (!rstn)
        inst_valid[0] && inst_data[26:25] == 2'b10 &&
        inst_data[7:5] == 3'b000 && inst_data[24:19] == 6'b001110 &&
        config_state_valid && !config_state[29]
            |-> !(config_state[8:6] == 3'b000 && config_state[2:0] == 3'b011));

    // M-11, first half -- what `coral.md' called "the cheapest single
    // addition available", and it is cheap because the whole-register form
    // needs no architectural state at all. §7.9's nf field counts REGISTERS
    // rather than segment fields, and `rvvcore_inst_whole_reg_nfields' above
    // already states the first half of its sentence (the count is a power of
    // two). This is the second half of the SAME sentence -- the numbers must
    // be aligned as a group of that size would be -- and it is a separate
    // entry because the two halves are separate obligations: a machine can
    // honour the count and still be handed vl4re8.v with vd=v3.
    // NREG = nf+1, so nf=001 is a group of 2, 011 of 4, 111 of 8, and the low
    // 1/2/3 bits of vd must be zero. nf = `inst_data[24:22]', vd/vs3 =
    // `inst_data[4:0]'. Both opcodes carry the form and §7.9's two figures
    // fix lumop/sumop = 01000 for both, so the antecedent names both -- the
    // same shape as the nfields entry it completes.
    // evidence_locator:      RVV v1.0 §7.9 ("The encoded number of registers must be a power of 2 and the vector register numbers must be aligned as with a vector register group, otherwise the instruction encoding is reserved"); §7.9 (whole-register figures: mop=00, lumop/sumop=01000); Table 14 (NFIELDS encoding, nf = NREG-1)
    rvvcore_inst_whole_reg_alignment: assume property (@(posedge clk) disable iff (!rstn)
        inst_valid[0] &&
        (inst_data[26:25] == 2'b00 || inst_data[26:25] == 2'b01) &&
        inst_data[20:19] == 2'b00 && inst_data[17:13] == 5'b01000
            |-> (inst_data[24:22] != 3'b001 || !inst_data[0])
             && (inst_data[24:22] != 3'b011 || inst_data[1:0] == 2'b00)
             && (inst_data[24:22] != 3'b111 || inst_data[2:0] == 3'b000));

    // M-11, second half. §16.6's whole-register move states the same
    // obligation in its own words and about TWO register fields rather than
    // one, so it is a separate entry at a separate section and not a column
    // of the one above. `rvvcore_inst_vmvnr_nreg_defined' already states the
    // simm sentence; this states the alignment sentence that follows it.
    // simm[2:0] = NREG-1 with the same NFIELDS encoding, so simm=00001 is a
    // group of 2, 00011 of 4, 00111 of 8. simm = `inst_data[12:8]',
    // vd = `inst_data[4:0]', vs2 = `inst_data[17:13]'.
    // evidence_locator:      RVV v1.0 §16.6 ("The source and destination vector register numbers must be aligned appropriately for the vector register group size, and encodings with other vector register numbers are reserved"); §16.6 (simm[2:0] = NREG-1, same encoding as nf[2:0]); §19 (OPIVI row 100111, vmv<nr>r)
    rvvcore_inst_vmvnr_alignment: assume property (@(posedge clk) disable iff (!rstn)
        inst_valid[0] && inst_data[26:25] == 2'b10 &&
        inst_data[7:5] == 3'b011 && inst_data[24:19] == 6'b100111
            |-> (inst_data[12:8] != 5'b00001 ||
                 (!inst_data[0] && !inst_data[13]))
             && (inst_data[12:8] != 5'b00011 ||
                 (inst_data[1:0] == 2'b00 && inst_data[14:13] == 2'b00))
             && (inst_data[12:8] != 5'b00111 ||
                 (inst_data[2:0] == 3'b000 && inst_data[15:13] == 3'b000)));

    // ---- M-10: THE LOAD/STORE EMUL CLAUSES -------------------------------
    //
    // §7.3 computes a load or store's EMUL from the width field and vtype --
    // EMUL = (EEW/SEW)*LMUL -- and then states THREE obligations over it, at
    // two sections. The three entries below are those three; they share one
    // arithmetic derivation, which is written here once.
    //
    // THE EXPONENT. Everything in the formula is a power of two, so take
    // logarithms: log2(EMUL) = log2(EEW) - log2(SEW) + log2(LMUL), i.e. with
    // the biased form derived at the head of this block,
    //
    //     log2(EMUL) + 4  =  eew_exp + (lmul_exp + 4) - vsew
    //
    // where eew_exp is 0/1/2 for width 000/101/110 (§7.3 Table 13: EEW 8, 16,
    // 32) and vsew is `config_state[8:6]'. Every entry below writes the LEFT
    // side of that equation as `eew_exp + {~vlmul[2], vlmul[1:0]}' and moves
    // `vsew' to the other side of the comparison, so no subtraction appears
    // and no intermediate can go negative. All operands are zero-extended to
    // four bits and the largest sum formed is 2 + 7 = 9.
    //
    // WHICH ENCODINGS THE FORMULA GOVERNS, and the two it does not.
    // §7.9's whole-register form takes its register count from nf and not
    // from the formula (EMUL = NREG), and §7.4's mask form has EEW=8 with an
    // effective length of ceil(vl/8); both are selected by lumop/sumop under
    // mop=00 (01000 and 01011), and both are excluded by name. Nothing else
    // is: unit-stride, fault-only-first, constant-stride and the two indexed
    // modes all encode an EEW in `width' and all take the formula.
    //
    // width = 3'b111 IS EXCLUDED because on this profile it is EEW=64, which
    // §18.2 does not support and which `rvvcore_eew64_data_load_store_traps'
    // and `rvvcore_eew64_index_load_store_traps' already demand a trap for.
    // An EMUL claim about an operand width the build cannot perform would be
    // claiming something about an encoding whose disposition is already
    // settled the other way. `mew' is excluded by the same reasoning --
    // `rvvcore_inst_lsu_mew_reserved' reserves that half outright.
    //
    // WHAT IS NOT WRITTEN, named so it is not re-proposed blind. §7.8's
    // "would increment past 31" sentence needs vd + EMUL*NFIELDS as a NUMBER
    // rather than as an exponent, i.e. a shift by a computed amount; and
    // §7.8.3's indexed-segment overlap needs the DATA group (EMUL=LMUL) and
    // the INDEX group (the formula) compared against each other, which is a
    // second ladder in vsew as well as vlmul. Both are writable and neither
    // is written approximately. Recorded here, as the vrgatherei16 note in
    // operand-addressability is recorded there.

    // M-10, first: the range itself. -3 <= log2(EMUL) <= 3 is EMUL between
    // 1/8 and 8, which is what the clause names.
    // evidence_locator:      RVV v1.0 §7.3 ("Vector loads and stores have an EEW encoded directly in the instruction. The corresponding EMUL is calculated as EMUL = (EEW/SEW)*LMUL. If the EMUL would be out of range (EMUL>8 or EMUL<1/8), the instruction encoding is reserved"); §7.3 Table 13 (width 000/101/110 are EEW 8/16/32); §3.4.2 (vlmul is a signed exponent)
    rvvcore_inst_lsu_emul_within_range: assume property (@(posedge clk) disable iff (!rstn)
        inst_valid[0] &&
        (inst_data[26:25] == 2'b00 || inst_data[26:25] == 2'b01) &&
        !inst_data[21] &&
        (inst_data[7:5] == 3'b000 || inst_data[7:5] == 3'b101 ||
         inst_data[7:5] == 3'b110) &&
        (inst_data[20:19] != 2'b00 ||
         (inst_data[17:13] != 5'b01000 && inst_data[17:13] != 5'b01011)) &&
        config_state_valid && !config_state[29] &&
        config_state[2:0] != 3'b100
            |-> (((inst_data[7:5] == 3'b000) ? 4'd0 :
                  (inst_data[7:5] == 3'b101) ? 4'd1 : 4'd2) +
                 {1'b0, ~config_state[2], config_state[1:0]})
                    >= ({1'b0, config_state[8:6]} + 4'd1)
             && (((inst_data[7:5] == 3'b000) ? 4'd0 :
                  (inst_data[7:5] == 3'b101) ? 4'd1 : 4'd2) +
                 {1'b0, ~config_state[2], config_state[1:0]})
                    <= ({1'b0, config_state[8:6]} + 4'd7));

    // M-10, second: the register specifier. A group of 2^k registers must
    // start at a multiple of 2^k, so log2(EMUL)=1/2/3 -- the biased sum
    // exceeding vsew by 5/6/7 -- forces the low 1/2/3 bits of vd to zero.
    // For EMUL <= 1 the group is a single register and nothing is claimed.
    //
    // NON-INDEXED MODES ONLY (`!inst_data[19]', i.e. mop[0]=0). §7.3 says
    // "vector unit-stride and constant-stride use the EEW/EMUL encoded in the
    // instruction for the data values, while vector indexed loads and stores
    // use the EEW/EMUL encoded in the instruction for the INDEX values and
    // the SEW/LMUL encoded in vtype for the data values" -- so under an
    // indexed mode the EMUL this formula computes belongs to vs2 and not to
    // vd, and an alignment claim about vd there would be about the wrong
    // operand. That arm is the second of the two pieces named as not written.
    // evidence_locator:      RVV v1.0 §7.3 ("The vector register groups must have legal register specifiers for the selected EMUL, otherwise the instruction encoding is reserved"); §7.3 (unit-/constant-stride use the encoded EEW/EMUL for the data values); §5.2 (a group is specified by its lowest-numbered register)
    rvvcore_inst_lsu_group_alignment: assume property (@(posedge clk) disable iff (!rstn)
        inst_valid[0] &&
        (inst_data[26:25] == 2'b00 || inst_data[26:25] == 2'b01) &&
        !inst_data[21] && !inst_data[19] &&
        (inst_data[7:5] == 3'b000 || inst_data[7:5] == 3'b101 ||
         inst_data[7:5] == 3'b110) &&
        (inst_data[20:19] != 2'b00 ||
         (inst_data[17:13] != 5'b01000 && inst_data[17:13] != 5'b01011)) &&
        config_state_valid && !config_state[29] &&
        config_state[2:0] != 3'b100
            |-> ((((inst_data[7:5] == 3'b000) ? 4'd0 :
                   (inst_data[7:5] == 3'b101) ? 4'd1 : 4'd2) +
                  {1'b0, ~config_state[2], config_state[1:0]})
                     != ({1'b0, config_state[8:6]} + 4'd5) || !inst_data[0])
             && ((((inst_data[7:5] == 3'b000) ? 4'd0 :
                   (inst_data[7:5] == 3'b101) ? 4'd1 : 4'd2) +
                  {1'b0, ~config_state[2], config_state[1:0]})
                     != ({1'b0, config_state[8:6]} + 4'd6) || inst_data[1:0] == 2'b00)
             && ((((inst_data[7:5] == 3'b000) ? 4'd0 :
                   (inst_data[7:5] == 3'b101) ? 4'd1 : 4'd2) +
                  {1'b0, ~config_state[2], config_state[1:0]})
                     != ({1'b0, config_state[8:6]} + 4'd7) || inst_data[2:0] == 3'b000));

    // M-10, third: the segment product. §7.8 bounds EMUL * NFIELDS at 8 --
    // the number of vector registers a segmented access touches -- so with
    // NFIELDS = nf+1 the bound reads: at EMUL=2 at most four fields, at
    // EMUL=4 at most two, at EMUL=8 exactly one, and at EMUL<=1 nothing is
    // excluded because nf+1 never exceeds 8. Non-indexed modes only, for the
    // reason the entry above gives: under an indexed mode the data groups
    // this product counts have EMUL=LMUL and not the encoded EMUL.
    // evidence_locator:      RVV v1.0 §7.8 ("The EMUL setting must be such that EMUL * NFIELDS <= 8, otherwise the instruction encoding is reserved"); §7.2 Table 14 (NFIELDS encoding, nf = NFIELDS-1); §7.3 (EMUL = (EEW/SEW)*LMUL)
    rvvcore_inst_lsu_emul_nfields_bound: assume property (@(posedge clk) disable iff (!rstn)
        inst_valid[0] &&
        (inst_data[26:25] == 2'b00 || inst_data[26:25] == 2'b01) &&
        !inst_data[21] && !inst_data[19] &&
        (inst_data[7:5] == 3'b000 || inst_data[7:5] == 3'b101 ||
         inst_data[7:5] == 3'b110) &&
        (inst_data[20:19] != 2'b00 ||
         (inst_data[17:13] != 5'b01000 && inst_data[17:13] != 5'b01011)) &&
        config_state_valid && !config_state[29] &&
        config_state[2:0] != 3'b100
            |-> ((((inst_data[7:5] == 3'b000) ? 4'd0 :
                   (inst_data[7:5] == 3'b101) ? 4'd1 : 4'd2) +
                  {1'b0, ~config_state[2], config_state[1:0]})
                     != ({1'b0, config_state[8:6]} + 4'd5) || inst_data[24:22] <= 3'd3)
             && ((((inst_data[7:5] == 3'b000) ? 4'd0 :
                   (inst_data[7:5] == 3'b101) ? 4'd1 : 4'd2) +
                  {1'b0, ~config_state[2], config_state[1:0]})
                     != ({1'b0, config_state[8:6]} + 4'd6) || inst_data[24:22] <= 3'd1)
             && ((((inst_data[7:5] == 3'b000) ? 4'd0 :
                   (inst_data[7:5] == 3'b101) ? 4'd1 : 4'd2) +
                  {1'b0, ~config_state[2], config_state[1:0]})
                     != ({1'b0, config_state[8:6]} + 4'd7) || inst_data[24:22] == 3'b000));

    // ---- M-07 AND M-B2: THE TWO RESERVED CASES OF THE x0/x0 FORM ---------
    //
    // §6.2's Table 8 gives `vset{i}vl{i}' three AVL encodings, and the third
    // -- rd=x0 together with rs1=x0 -- keeps the existing vl while changing
    // vtype. Because vl is kept rather than recomputed, the standard reserves
    // the form in the cases where the kept value would no longer be legal,
    // and it names TWO of them: RVV v1.0 names one, and the ratified Volume I
    // adds the second. Both are supplier obligations and both are written.
    // `coral.md' calls the first "the strongest un-written candidate".
    //
    // ONLY `vsetvli' CARRIES THE FIRST. The comparison it needs is between
    // the NEW SEW/LMUL ratio and the current one, and only `vsetvli' puts the
    // new vtype in the instruction word (`vsetvl' reads it from an x register
    // that does not cross this edge, and `vsetivli' has an immediate AVL and
    // so has no rs1=x0 form at all). `vsetvl' does carry the second, which
    // needs no new vtype -- so the two antecedents differ, and they differ
    // for a reason rather than by oversight.
    //
    // THE vsetvli FIELD LAYOUT, derived from §6.1's figure and checked
    // against the design. `vsetvli' is insn[31]=0 with zimm[10:0] =
    // insn[30:20], and vtype's low byte is {vma, vta, vsew[2:0], vlmul[2:0]},
    // so vlmul = zimm[2:0] = insn[22:20], vsew = zimm[5:3] = insn[25:23],
    // vta = insn[26], vma = insn[27], and zimm[10:8] = insn[30:28] are the
    // reserved bits. On lane 0, insn[n] = `inst_data[n-7]':
    //
    //     insn[31] (the form bit) -> inst_data[24]
    //     vlmul                   -> inst_data[15:13]
    //     vsew                    -> inst_data[18:16]
    //     vta / vma               -> inst_data[19] / inst_data[20]
    //     zimm[10:8] reserved     -> inst_data[23:21]
    //
    //   SELF-CHECK, against RTL written before this table existed: the
    //   frontend reads `inst_q[i].bits[15:13]' into `lmul_orig',
    //   `bits[18:16]' into `sew', `bits[19]' into `ta' and `bits[20]' into
    //   `ma' (RvvFrontEnd.sv:169-172), and `bits[j]' is `inst_data[j]' on
    //   lane 0. Four fields, four agreements.

    // M-07. VLMAX = LMUL * VLEN / SEW, so two vtypes have the same VLMAX
    // exactly when log2(LMUL) - log2(SEW) is the same for both. In the biased
    // form derived at the head of this block that is
    //
    //     (lmul_exp_new + 4) - vsew_new  ==  (lmul_exp_cur + 4) - vsew_cur
    //
    // and the property writes it with the two subtractions moved across the
    // equality, so both sides are sums of small unsigned numbers.
    // RESERVED ENCODINGS ARE OUTSIDE THE ANTECEDENT on both sides: the new
    // vlmul may not be 3'b100 and the new vsew may not be 3'b1xx or 3'b011
    // (SEW=64, which §18.2 excludes from this profile), because a ratio is
    // not defined for a vtype the standard does not assign, and the current
    // state is guarded by `!config_state[29]' and `config_state[2:0] !=
    // 3'b100' for the same reason.
    // evidence_locator:      RVV v1.0 §6.2 ("When rs1=x0 and rd=x0, the instruction operates as if the current vector length in vl is used as the AVL ... This form can only be used when VLMAX and hence vl is not actually changed by the new SEW/LMUL ratio. Use of the instruction with a new SEW/LMUL ratio that would result in a change of VLMAX is reserved"); §3.4.2 (VLMAX = LMUL*VLEN/SEW; vlmul is a signed exponent); §6.1 (vsetvli zimm layout)
    rvvcore_inst_vsetvli_x0_x0_keeps_vlmax: assume property (@(posedge clk) disable iff (!rstn)
        inst_valid[0] && inst_data[26:25] == 2'b10 &&
        inst_data[7:5] == 3'b111 && !inst_data[24] &&
        inst_data[4:0] == 5'b00000 && inst_data[12:8] == 5'b00000 &&
        inst_data[15:13] != 3'b100 && !inst_data[18] &&
        inst_data[18:16] != 3'b011 &&
        config_state_valid && !config_state[29] &&
        config_state[2:0] != 3'b100
            |-> ({1'b0, ~inst_data[15], inst_data[14:13]} +
                 {1'b0, config_state[8:6]})
                == ({1'b0, ~config_state[2], config_state[1:0]} +
                    {1'b0, inst_data[18:16]}));

    // M-B2. The ratified manual's second reserved case, and one this file
    // could not have carried: RVV v1.0 lacks the sentence entirely. It needs
    // no VLMAX arithmetic -- the form is reserved outright while vill is set,
    // because the vl it promises to keep is the zero that §6.1 forced and
    // keeping it would silently produce a legal-looking configuration with no
    // length. Both instruction forms that have an rs1 field carry it:
    // `vsetvli' (insn[31]=0) and `vsetvl' (insn[31:25]=1000000, i.e.
    // `inst_data[24:18] == 7'b1000000'). `vsetivli' has an immediate AVL and
    // no rs1=x0 form, so it is not named.
    // evidence_locator:      riscv-unprivileged-20250508 §30.6.2 ("Use of the instruction with a new SEW/LMUL ratio that would result in a change of VLMAX is reserved. Use of the instruction is also reserved if vill was 1 beforehand. Implementations may set vill in either case"); RVV v1.0 §6.2 Table 8 (the rd=x0, rs1=x0 row); §6.1 (vsetvl is insn[31:25]=1000000)
    rvvcore_inst_vsetvl_x0_x0_not_under_vill: assume property (@(posedge clk) disable iff (!rstn)
        inst_valid[0] && inst_data[26:25] == 2'b10 &&
        inst_data[7:5] == 3'b111 &&
        (!inst_data[24] || inst_data[24:18] == 7'b1000000) &&
        inst_data[4:0] == 5'b00000 && inst_data[12:8] == 5'b00000 &&
        config_state_valid
            |-> !config_state[29]);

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

    // ---- WHAT §3.4.4 LEAVES OUT, AND THE CSR THAT OWNS IT ----------------
    //
    // Added 2026-08-07 (round 2, the systematic RVV clause sweep). The two
    // vill entries at the top of this section state §3.4.4's sentence and,
    // correctly, state it over the vtype FIELDS ONLY -- their own comment
    // says so: "vl, vstart, vxrm and vxsat are separate CSRs and are not part
    // of vtype". That is right about §3.4.4 and it leaves a hole, because a
    // DIFFERENT clause covers vl in the same breath. §6.1's closing sentence
    // is one sentence about three things: vill is set, the rest of vtype goes
    // to zero, and "the vl register is also set to zero". Only the first two
    // are stated in this file. The third is stated here.
    //
    // NOT A DUPLICATE, and the test is what a counterexample would show: an
    // implementation could satisfy both §3.4.4 entries -- vtype fully zeroed
    // under vill -- and still leave a stale non-zero vl, which is precisely
    // the state that makes vill unrecoverable, because software reading back
    // vtype and vl to restore them with a single vsetvl would restore a
    // length the configuration does not admit. Different clause, different
    // register, different failure.
    //
    // PRE-REGISTERED PREDICTION: PROVED, if a verdict is reached at all --
    // and this is the round's one entry expected to HOLD where its neighbour
    // falls, which is why it is worth writing. `RvvFrontEnd.sv:240-242' is
    // `if (inst_config_state[i+1].vill) inst_config_state[i+1].vl = 0;',
    // under the design's own comment "If illegal, set to 0. See end of
    // section 6.1 of RVV spec." So the frontend implements exactly the third
    // conjunct of §6.1 and none of the second -- which is the same fact this
    // file's header already reports from the other side ("the frontend
    // zeroes vl only"), turned from a footnote into a checkable sentence.
    // The pair is the point: §6.1's vl half holds, §3.4.4's vtype half does
    // not, and the two entries together say which half is missing.
    //
    // semantic_class:        configuration-legality
    // semantic_subclass:     configuration-state-legality
    // evidence_origin:       external-normative-document
    // evidence_locator:      RVV v1.0 §6.1 ("If the vtype setting is not supported by the implementation, then the vill bit is set in vtype, the remaining bits in vtype are set to zero, and the vl register is also set to zero")
    // evidence_independence: true
    rvvcore_published_vill_zeroes_vl: assert property (@(posedge clk) disable iff (!rstn)
        config_state_valid && config_state[29] |-> config_state[28:21] == 8'd0);

    // The same clause on the other channel -- the value actually written into
    // the host's CSR file. A different channel is a different entry and not a
    // rewording of one, exactly as `rvvcore_vcsr_vill_zeroes_vtype' above is
    // to `rvvcore_published_vill_zeroes_vtype'; this pair simply follows the
    // precedent that pair set.
    // semantic_class:        configuration-legality
    // semantic_subclass:     configuration-state-legality
    // evidence_origin:       external-normative-document
    // evidence_locator:      RVV v1.0 §6.1 ("... and the vl register is also set to zero")
    // evidence_independence: true
    rvvcore_vcsr_vill_zeroes_vl: assert property (@(posedge clk) disable iff (!rstn)
        vcsr_valid && vector_csr[29] |-> vector_csr[28:21] == 8'd0);

    // ---- THE ONE CONFIGURATION OBLIGATION THAT RUNS THE OTHER WAY --------
    //
    // Every other entry in this section is a promise `RvvCore' makes about a
    // state it PUBLISHES. This one is about a state it is HANDED. `vstart' is
    // an INPUT port (RvvCore.sv:26; RvvFrontEnd.sv:31), sampled straight into
    // the architectural state the frontend attaches to each instruction
    // (`inst_config_state[0].vstart = vstart_i', RvvFrontEnd.sv:144), so the
    // party that must keep it in range is the HOST's CSR file. This file's
    // arrival-direction rule makes that an assumption -- the same rule that
    // makes `rvvcore_inst_offer_persists' one.
    //
    // AND THE CLAUSE ITSELF SAYS AN ASSERTION WOULD BE WRONG HERE. §3.7
    // reserves the out-of-range value and then adds, in a Note, "It is
    // recommended that implementations trap if vstart is out of bounds. It is
    // not required to trap." A `|=> trap_valid_o' entry would therefore be
    // demanding something the standard explicitly does not require, which is
    // the one thing this corpus refuses to do. The obligation that DOES exist
    // is the supplier's, and that is what is written.
    //
    // THE BOUND, AND THE WEAKER OF THE TWO READINGS TAKEN ON PURPOSE. The
    // clause says "for the current SEW setting" and names no LMUL, and §3.7's
    // own Note sizes the CSR by "the largest LMUL setting (8) and the
    // smallest SEW setting (8)". So the largest element index is read as
    // LMULmax * VLEN / SEW - 1 with LMULmax = 8 and VLEN = 128:
    //
    //     SEW= 8 (3'b000):  8*128/8  = 128 elements, indices 0..127
    //     SEW=16 (3'b001):  8*128/16 =  64 elements, indices 0.. 63
    //     SEW=32 (3'b010):  8*128/32 =  32 elements, indices 0.. 31
    //
    // The stronger reading -- VLMAX for the CURRENT LMUL as well -- would be
    // a tighter bound the clause's words do not carry, so it is not taken.
    // The SEW=8 arm is the port's own width and excludes nothing; it is
    // written anyway so the property is one statement over the whole SEW
    // field rather than a selective one, and the exclusion lives in the other
    // two arms, which cut the 7-bit port to 6 and 5 bits of legal range.
    // The final arm claims NOTHING: SEW=64 is not a state this build's
    // Zve32x profile admits (`rvvcore_zve32x_no_sew64_published' above says
    // so) and 3'b1xx is reserved by §3.4.1's Table 3, so for those values the
    // supplier is promised nothing rather than promised something unsourced.
    //
    // AMENDED 2026-08-07 (round 3, M-B3), PROSE ONLY -- THE EXPRESSION ABOVE
    // AND BELOW IS UNCHANGED, AND THE PARAGRAPH THIS FOLLOWS IS NOT
    // WITHDRAWN. The base-manual audit (`riscv-base-coverage-report.md',
    // §4.1.a row V-D8 and M-B3) found that the sentence this entry is rooted
    // in CHANGED between the document it was written against and the ratified
    // integration. The two readings, side by side:
    //
    //   RVV v1.0 §3.7 (`RelatedWork/riscv-v-spec-1.0.pdf'):
    //     "The use of vstart values greater than the largest element index
    //      for the current SEW setting is reserved."
    //   Volume I §30.3.7 (`RelatedWork/riscv-unprivileged-20250508.pdf',
    //   ratified tag 20250508):
    //     "The use of vstart values greater than the largest element index
    //      for the current vtype setting is reserved."
    //
    // `vtype' names `vlmul'. So the ratified words carry the STRONGER
    // reading -- VLMAX for the current LMUL as well -- that the paragraph
    // above says the RVV 1.0 words do not carry. The paragraph was right
    // about its document and is wrong about the newer one, and both facts are
    // recorded here rather than one replacing the other.
    //
    // THE EXPRESSION IS LEFT EXACTLY AS WRITTEN, and this is a decision
    // rather than an omission. Under the ratified reading the bound is
    // VLMAX-1 = LMUL*VLEN/SEW - 1, which at VLEN=128 is 3 at (SEW=32,
    // LMUL=1) where the per-SEW arms below admit 31 -- eight times too
    // permissive. But the entry is an ASSUMPTION, and for an assumption
    // OVER-PERMISSIVE IS THE SOUND DIRECTION: it promises the design less
    // than the standard allows us to promise, so every assertion decided
    // underneath it is decided over a SUPERSET of the legal stimulus. A
    // refutation found under this contract is a real refutation; only a
    // PROVED verdict could be weakened by tightening it, and tightening an
    // assumption is the move that silently deletes legal traces. Replacing a
    // sound bound with a tighter one in the same round that introduces it
    // would also make the two audits' figures incomparable. The tightening is
    // therefore recorded as owed, not applied.
    //
    // WHAT THE TIGHTER FORM WOULD BE, so it is not re-derived: the three
    // SEW-indexed constants become a two-dimensional table over
    // `config_state[8:6]' and `config_state[2:0]', VLMAX-1 =
    // (VLEN >> (3 + vsew)) scaled by the signed vlmul exponent -- the same
    // ladder shape `rvvcore_published_vl_within_vtype_vlmax' below now
    // carries for vl. When that is applied, this entry's `evidence_locator'
    // moves from RVV v1.0 §3.7 to Volume I §30.3.7 and the RVV 1.0 citation
    // becomes the historical one; until then the locator below names the
    // document the expression actually implements, which is the honest
    // pairing.
    //
    // semantic_class:        configuration-legality
    // semantic_subclass:     configuration-state-legality
    // evidence_origin:       external-normative-document
    // evidence_locator:      RVV v1.0 §3.7 ("The use of vstart values greater than the largest element index for the current SEW setting is reserved"); §3.7 Note (VLMAX_max uses the largest LMUL and smallest SEW); §3.4.2 (VLMAX)
    // evidence_independence: true
    rvvcore_vstart_within_element_range: assume property (@(posedge clk) disable iff (!rstn)
        config_state_valid && !config_state[29]
            |-> (config_state[8:6] == 3'b000) ? (vstart <= 7'd127) :
                (config_state[8:6] == 3'b001) ? (vstart <= 7'd63)  :
                (config_state[8:6] == 3'b010) ? (vstart <= 7'd31)  : 1'b1);

    // ---- ROUND 3: THE PUBLICATION CLAUSES THE AUDITS FOUND ---------------
    //
    // Added 2026-08-07 (round 3). This section already says that a PUBLISHED
    // vtype is well-formed field by field. What the RVV audit found missing
    // is the other three things the standard says about the same channel:
    // that vl is bounded by the VLMAX OF THAT vtype and not by a build
    // constant (M-09), that vill is set exactly when the vtype is
    // unsupported (M-02 and the positive half of M-04/M-05), that all bits of
    // the vtype argument are considered (M-06), and that vtype and vl change
    // only through a configuration instruction (M-01). The four vcsr twins at
    // the end of the block are the audit's "free twins" surprise.
    //
    // THE TWO-CYCLE PAIRING, derived once because five entries below depend
    // on it and because a recorded rejection (r4) says this pairing cannot be
    // made. It cannot be made for AVL, which is read from a scalar register
    // whose value never crosses this edge -- that rejection stands. It CAN be
    // made for the vtype ARGUMENT, which is in the instruction word, and the
    // frontend's slot structure is what makes the window bounded rather than
    // open-ended:
    //
    //   * acceptance is combinational -- `inst_accepted[i] = (psum[i] <
    //     capacity) && inst_valid_i[i]' and `inst_ready_o[i] =
    //     inst_accepted[i]' (RvvFrontEnd.sv:107-111);
    //   * a slot holds an accepted instruction for EXACTLY ONE cycle --
    //     `valid_inst_q[i] <= inst_accepted[i]' and `inst_q[i] <=
    //     inst_data_i[i]' (RvvFrontEnd.sv:124,132). This is a slot bank, not
    //     a queue: nothing accumulates in it;
    //   * the architectural state is recomputed from those slots and latched
    //     once -- `config_state_q <= inst_config_state[N]'
    //     (RvvFrontEnd.sv:345), with `config_state = config_state_q'
    //     (RvvFrontEnd.sv:97) forwarded straight out of `RvvCore'
    //     (RvvCore.sv:129-130).
    //
    // So an instruction accepted at cycle t is in a slot at t+1 and its
    // effect on `config_state' is visible at t+2, always, with no queue depth
    // to guess. That is what `|=> ##1' spells below, and it is the only
    // timing claim in this file that is not a same-cycle implication.
    //
    // LANE 0 ALONE, AND THE OTHER THREE HELD OFF. `inst_config_state' is
    // CHAINED across the four lanes (RvvFrontEnd.sv:150-151), so a
    // configuration instruction in a later lane overrides an earlier one and
    // a sentence about lane 0 would not be a sentence about the published
    // result. Every entry below therefore adds `!inst_ready[1] &&
    // !inst_ready[2] && !inst_ready[3]', which is exactly "no other lane was
    // accepted" because `inst_ready_o[i]' IS `inst_accepted[i]'. This is a
    // narrowing of the antecedent, never a claim about the other lanes.
    //
    // semantic_class:        configuration-legality
    // semantic_subclass:     configuration-state-legality
    // semantic_domain:       configuration
    // evidence_origin:       external-normative-document
    // evidence_locator:      RVV v1.0 §3.4, §3.4.1, §3.4.2, §3.4.4, §3.5,
    //                        §6.1, §6.3, §7.3, §18.2 (the per-entry lines
    //                        quote the sentence each one is rooted in)
    // evidence_independence: true
    // reference_type:        R2

    // M-09. THE ENTRY THAT REPLACES A CONSTANT WITH THE CLAUSE.
    // `rvvcore_published_vl_within_vlmax' above checks `vl <= 128', and 128
    // is the GLOBAL maximum VLMAX of this build (LMUL=8, SEW=8) rather than
    // the VLMAX of the state being published. §6.3's rule 5(c) is a
    // per-vtype bound: at SEW=32 and LMUL=1 VLMAX is 4, and the older entry
    // admits vl=127. That entry is not withdrawn -- it is the weaker of the
    // two and it holds unconditionally, including under vill where this one
    // claims nothing -- and this is the sentence 5(c) actually says.
    // `coral.md''s rejection r10 flagged exactly this for a ruling.
    //
    // THE LADDER IS VLMAX = LMUL * VLEN / SEW WITH VLEN=128, WRITTEN OUT.
    // Only the (vsew, vlmul) pairs this profile supports carry an arm; the
    // rest claim 1'b1, for the discipline this file states everywhere -- the
    // standard says nothing about the value of a field under a configuration
    // it does not assign, and neither does this entry. The supported set is
    // §3.4.2's two conditions (LMUL >= SEWMIN/ELEN = 1/4, and SEW <=
    // LMUL*ELEN) evaluated at ELEN=32, SEWMIN=8:
    //
    //     vsew=000 (SEW= 8):  1->16   2->32   4->64   8->128   1/2->8  1/4->4
    //     vsew=001 (SEW=16):  1-> 8   2->16   4->32   8-> 64   1/2->4
    //     vsew=010 (SEW=32):  1-> 4   2-> 8   4->16   8-> 32
    //
    // PRE-REGISTERED PREDICTION: PROVED. The frontend computes this table
    // itself -- `vlmax[i]' is `(k*VLENB) >> sew' for each vlmul arm
    // (RvvFrontEnd.sv:229-238, VLENB=16) -- and then writes
    // `vl = (avl > vlmax) ? vlmax : avl' (RvvFrontEnd.sv:243-247), with the
    // vill arm forcing vl=0 before it. So vl is by construction the minimum
    // of AVL and this very quantity, and the only way the entry could fall is
    // if a published `!vill' state could carry a (vsew, vlmul) pair the vill
    // ladder at :203-226 does not reject -- which is the pair set tabulated
    // above. The prediction is written before the run and is checked against
    // the run in `spec-additions-coral3.md'.
    //
    // OUTCOME OF THAT SPOT CHECK, RECORDED AGAINST THE PREDICTION AND NOT
    // INSTEAD OF IT. The prediction was WRONG: a single-property `--prove'
    // run decided this entry REFUTED at `RvvCore.frontend', counterexample at
    // cycle 3, k-induction, 6.5 s. The prediction's reasoning about the
    // TRANSITION is nevertheless intact, and the counterexample says so --
    // it never takes one. Its `config_state' is the same value in all four
    // timeframes, 30'h1C000003, i.e. vill=0, vl=224, vsew=000, vlmul=011,
    // with `rstn' HIGH throughout and `config_state_valid' rising at cycle 3
    // because the slots happen to be empty. That is a POWER-ON value of
    // `config_state_q', not a value any `vsetvl' computed: vl=224 exceeds
    // even the build-wide VLMAX of 128, so the older
    // `rvvcore_published_vl_within_vlmax' above is refuted by the very same
    // state.
    // WHY THE STATE IS AVAILABLE TO THE SOLVER: `reset_contract_power_on' is
    // an ASSUMPTION AT THE CHIP EDGE and it does not transport into this
    // child -- the verdict line records "assuming 0 environment
    // constraint(s)" and the trace header records "assumptions: 0 carried
    // here" -- so `RvvFrontEnd' is decided from an arbitrary initial state in
    // which the reset arm at RvvFrontEnd.sv:326-347 has never run. The
    // refutation is therefore about the reachability envelope this boundary
    // hands its children and NOT about §6.3 rule 5(c) or about the ladder
    // below, and it is left exactly as written: an entry is not softened
    // because the premise it needs is missing, and manufacturing an
    // initial-state assumption to make it pass would be the unsourced
    // constraint this file refuses everywhere else. The finding to carry
    // forward is that the whole `configuration-legality' family shares this
    // exposure, the older vl entry included.
    // evidence_locator:      RVV v1.0 §6.3 rule 5(c) ("vl <= VLMAX"); §3.4.2 ("VLMAX = LMUL*VLEN/SEW"; LMUL >= SEWMIN/ELEN and SEW between SEWMIN and LMUL*ELEN); §18.2 Table 19 (Zve32x: ELEN=32, EEW 8/16/32)
    rvvcore_published_vl_within_vtype_vlmax: assert property (@(posedge clk) disable iff (!rstn)
        config_state_valid && !config_state[29]
            |-> (config_state[8:6] == 3'b000)
                    ? ((config_state[2:0] == 3'b000) ? (config_state[28:21] <= 8'd16)  :
                       (config_state[2:0] == 3'b001) ? (config_state[28:21] <= 8'd32)  :
                       (config_state[2:0] == 3'b010) ? (config_state[28:21] <= 8'd64)  :
                       (config_state[2:0] == 3'b011) ? (config_state[28:21] <= 8'd128) :
                       (config_state[2:0] == 3'b111) ? (config_state[28:21] <= 8'd8)   :
                       (config_state[2:0] == 3'b110) ? (config_state[28:21] <= 8'd4)   : 1'b1) :
                (config_state[8:6] == 3'b001)
                    ? ((config_state[2:0] == 3'b000) ? (config_state[28:21] <= 8'd8)  :
                       (config_state[2:0] == 3'b001) ? (config_state[28:21] <= 8'd16) :
                       (config_state[2:0] == 3'b010) ? (config_state[28:21] <= 8'd32) :
                       (config_state[2:0] == 3'b011) ? (config_state[28:21] <= 8'd64) :
                       (config_state[2:0] == 3'b111) ? (config_state[28:21] <= 8'd4)  : 1'b1) :
                (config_state[8:6] == 3'b010)
                    ? ((config_state[2:0] == 3'b000) ? (config_state[28:21] <= 8'd4)  :
                       (config_state[2:0] == 3'b001) ? (config_state[28:21] <= 8'd8)  :
                       (config_state[2:0] == 3'b010) ? (config_state[28:21] <= 8'd16) :
                       (config_state[2:0] == 3'b011) ? (config_state[28:21] <= 8'd32) : 1'b1)
                    : 1'b1);

    // M-02. THE OBLIGATION THIS SECTION HAD ONLY THE CONSEQUENCE OF. The two
    // vill entries at the head of this section say what must be true ONCE
    // vill is set; §3.4.2 and §6.1 say WHEN it must be set, and that sentence
    // was not written. It is the one clause that turns the vtype-legality
    // family from a set of shape checks into a contract: without it a machine
    // could satisfy every entry above by never setting vill at all and
    // publishing whatever it was handed.
    //
    // THE UNSUPPORTED SET IS THE COMPLEMENT OF THE SUPPORTED SET tabulated
    // on the entry above, and is written from §3.4.2's own two conditions
    // rather than from the design: vlmul 100 is reserved outright, vlmul 101
    // (1/8) is below SEWMIN/ELEN, vsew 1xx is reserved by §3.4.1's Table 3
    // and vsew 011 (SEW=64) is outside §18.2's Zve32x EEW set, vlmul 110
    // (1/4) admits SEW=8 only (LMUL*ELEN = 8) and vlmul 111 (1/2) admits SEW
    // up to 16.
    // Both immediate-vtype forms are named: `vsetvli' (insn[31]=0) and
    // `vsetivli' (insn[31:30]=11) place vlmul and vsew at the same bits, so
    // one antecedent covers both. `vsetvl' is not named -- its vtype comes
    // from an x register that does not cross this edge.
    //
    // PRE-REGISTERED PREDICTION: PROVED. `RvvFrontEnd.sv:203-226' is exactly
    // this ladder, arm for arm, with `default: vill = 1' catching vsew 011
    // and 1xx.
    // evidence_locator:      RVV v1.0 §3.4.2 ("An attempt to set an unsupported SEW and LMUL configuration sets the vill bit in vtype"); §6.1 ("If the vtype setting is not supported by the implementation, then the vill bit is set in vtype"); §3.4.1 Table 3 (vsew 1xx reserved); §18.2 Table 19 (Zve32x: ELEN=32, SEWMIN=8, EEW 8/16/32); §6.1 (vsetvli/vsetivli zimm layout)
    rvvcore_unsupported_vtype_sets_vill: assert property (@(posedge clk) disable iff (!rstn)
        inst_valid[0] && inst_ready[0] &&
        !inst_ready[1] && !inst_ready[2] && !inst_ready[3] &&
        inst_data[26:25] == 2'b10 && inst_data[7:5] == 3'b111 &&
        (!inst_data[24] || inst_data[24:23] == 2'b11) &&
        (inst_data[15:13] == 3'b100 || inst_data[15:13] == 3'b101 ||
         inst_data[18] || inst_data[18:16] == 3'b011 ||
         (inst_data[15:13] == 3'b110 && inst_data[18:16] != 3'b000) ||
         (inst_data[15:13] == 3'b111 && inst_data[18:16] == 3'b010))
            |=> ##1 config_state[29]);

    // M-04 and M-05, the positive half, and the reason it is ONE assertion
    // rather than the family of `cover' statements the audit sketched. §3.4.2
    // and §18.2 state capability in the form "implementations must support
    // X"; a cover asks only whether X is REACHABLE, which is a question about
    // the stimulus and not an obligation on the design, and this corpus's
    // kinds are assertions and assumptions -- the tool has no third one to
    // record a cover as. The checkable face of "must support" at this
    // boundary is the one the standard itself gives in the next breath: an
    // unsupported setting sets vill, so a SUPPORTED setting must not. That is
    // an assertion over the same channel as the entry above, and it is the
    // exact complement of it -- together the pair says vill is set if AND
    // ONLY IF the vtype is unsupported, which is the whole of §3.4.2's
    // capability content that this edge can carry.
    //
    // WHICH ROWS IT DISCHARGES. The supported set enumerated in its
    // antecedent contains all four integer LMULs (§3.4.2 "implementations
    // must support LMUL 1, 2, 4, 8"), both fractional LMULs this profile is
    // required to provide (1/2 and 1/4 at ELEN=32, SEWMIN=8), and every SEW
    // between SEWMIN and LMUL*ELEN for each of them (§3.4.2's fractional
    // sentence, which is the audit's M-05). vta and vma appear NOWHERE in the
    // antecedent, and that absence is the claim: all four (vta, vma)
    // combinations must publish without vill, which is §3.4.3's "all systems
    // must support all four options". The configuration instruction itself
    // reaching a publication is §18.2's "support the vector configuration
    // instructions".
    //
    // `vsetvli' ONLY, and with `inst_data[23:21] == 3'b000'. A positive claim
    // has to be made about a WHOLE vtype argument, and §3.4.4 says every bit
    // of it counts -- so the reserved bits zimm[10:8] must be zero for the
    // setting to be a supported one at all. `vsetivli' has a ten-bit zimm and
    // a different reserved field, so it is left to a separate entry rather
    // than folded in with a bit range that is right for one form and wrong
    // for the other.
    //
    // PRE-REGISTERED PREDICTION: PROVED, by the same ladder as M-02 read from
    // its `default: vill = 0' arms (RvvFrontEnd.sv:208,215,223).
    // evidence_locator:      RVV v1.0 §3.4.2 ("Implementations must provide fractional LMUL settings that allow the narrowest supported type to occupy a fraction of a vector register corresponding to the ratio of the narrowest supported type's width to that of the largest supported type's width" and "For a given supported fractional LMUL setting, implementations must support SEW settings between SEWMIN and LMUL * ELEN, inclusive"); §3.4.3 ("all systems must support all four options"); §18.2 (all Zve* "support the vector configuration instructions"); §3.4.4 (all bits of the vtype argument must be considered)
    rvvcore_supported_vtype_no_vill: assert property (@(posedge clk) disable iff (!rstn)
        inst_valid[0] && inst_ready[0] &&
        !inst_ready[1] && !inst_ready[2] && !inst_ready[3] &&
        inst_data[26:25] == 2'b10 && inst_data[7:5] == 3'b111 &&
        !inst_data[24] && inst_data[23:21] == 3'b000 &&
        ((inst_data[18:16] == 3'b000 &&
          (inst_data[15:13] == 3'b000 || inst_data[15:13] == 3'b001 ||
           inst_data[15:13] == 3'b010 || inst_data[15:13] == 3'b011 ||
           inst_data[15:13] == 3'b110 || inst_data[15:13] == 3'b111)) ||
         (inst_data[18:16] == 3'b001 &&
          (inst_data[15:13] == 3'b000 || inst_data[15:13] == 3'b001 ||
           inst_data[15:13] == 3'b010 || inst_data[15:13] == 3'b011 ||
           inst_data[15:13] == 3'b111)) ||
         (inst_data[18:16] == 3'b010 &&
          (inst_data[15:13] == 3'b000 || inst_data[15:13] == 3'b001 ||
           inst_data[15:13] == 3'b010 || inst_data[15:13] == 3'b011)))
            |=> ##1 !config_state[29]);

    // M-06. THE SENTENCE BOTH DOCUMENTS STATE AND THE RATIFIED ONE
    // STRENGTHENS. RVV v1.0 §3.4.4 says all bits of the vtype argument must
    // be considered; Volume I §30.3.4.4 turns that into a per-FIELD demand --
    // "An unsupported value in any location within the vtype value must
    // result in vill being set" -- which is the form this entry states. The
    // only location a `vsetvli' argument has beyond the five vtype fields is
    // zimm[10:8], §3.4's reserved band, and a non-zero value there is by
    // definition an unsupported value in a location within the vtype value.
    //
    // PRE-REGISTERED PREDICTION: REFUTED, and the mechanism is an ABSENCE
    // rather than a wrong arm. The frontend reads `bits[15:13]',
    // `bits[18:16]', `bits[19]' and `bits[20]' out of the instruction
    // (RvvFrontEnd.sv:169-172) and computes vill from `sew' and `lmul_orig'
    // alone (:203-226). `bits[23:21]' is read nowhere: the reserved band is
    // not checked, not stored, and cannot influence vill. So a `vsetvli' with
    // zimm[10:8] non-zero publishes a state with vill clear, and the
    // counterexample should be one cycle deep. The finding is a §3.4.4
    // conformance gap of exactly the kind that clause's own Note warns about
    // ("All bits must be checked to ensure that new code assuming unsupported
    // vector features in vtype traps instead of executing incorrectly on an
    // older implementation") -- this build IS the older implementation, and
    // it executes rather than trapping. Written as promised per PLAN-1b and
    // kept per ruling E5.
    // evidence_locator:      RVV v1.0 §3.4.4 ("All bits of the vtype argument must be considered in determining if the value is supported by the implementation"); riscv-unprivileged-20250508 §30.3.4.4 ("Implementations must consider all bits of the vtype value to determine if the configuration is supported. An unsupported value in any location within the vtype value must result in vill being set"); RVV v1.0 §3.4 ("Bits vtype[XLEN-2:8] should be written with zero, and non-zero values in this field are reserved")
    rvvcore_reserved_vtype_bits_set_vill: assert property (@(posedge clk) disable iff (!rstn)
        inst_valid[0] && inst_ready[0] &&
        !inst_ready[1] && !inst_ready[2] && !inst_ready[3] &&
        inst_data[26:25] == 2'b10 && inst_data[7:5] == 3'b111 &&
        !inst_data[24] && inst_data[23:21] != 3'b000
            |=> ##1 config_state[29]);

    // M-01. THE PROVENANCE OF THE ARCHITECTURAL STATE ITSELF. §3.4 and §3.5
    // each say their register "can only be updated by" the configuration
    // instructions, §3.5 adding the fault-only-first loads for vl. Every
    // other entry in this section constrains the VALUE published; this one
    // constrains WHEN it may move at all, and without it a machine could
    // satisfy all of them and still rewrite vtype behind the host's back.
    //
    // THE FIELDS THIS COVERS, and the three it deliberately does not.
    // `config_state[29:21]' is vill and vl, `[13:12]' is vma and vta, and
    // `[8:0]' is vsew, coral's effective lmul and vtype.vlmul -- the whole of
    // what §3.4 and §3.5 govern. `vstart' `[20:14]', `vxrm' `[11:10]' and
    // `vxsat' `[9]' are OUTSIDE the claim because they are separate CSRs the
    // standard lets other instructions and the host move, and because at this
    // boundary they are INPUT ports resampled into the state every cycle
    // (`inst_config_state[0].vstart = vstart_i', RvvFrontEnd.sv:144-146). A
    // stability claim over them would be a claim about the host's CSR file.
    //
    // THE FAULT-ONLY-FIRST EXCEPTION IS IN THE ANTECEDENT, not left out of
    // it. §3.5 names the FoF loads as a second legitimate writer of vl, so an
    // antecedent that forbade every change except after a configuration
    // instruction would be stating more than the clause. §7.2's Table 11
    // encodes the FoF form as mop=00 with lumop=10000 under the LOAD opcode,
    // and all four lanes are excluded on that pattern as well as on the
    // configuration pattern. That this design has no path by which a FoF load
    // could move vl is a fact about the design and not a licence to write a
    // stronger sentence than the standard's.
    //
    // ALL FOUR LANES APPEAR HERE, unlike the entries above. Those pin a
    // single lane so that the published result is attributable to it; this
    // one says nothing moved, so every lane that could have moved something
    // has to be excluded. Lane k's opcode is `inst_data[59k+26 : 59k+25]',
    // funct3 is `[59k+7 : 59k+5]', mop is `[59k+20 : 59k+19]' and lumop is
    // `[59k+17 : 59k+13]', per this file's header table.
    //
    // PRE-REGISTERED PREDICTION: PROVED. `inst_config_state[i+1]' is seeded
    // from `inst_config_state[i]' and only the `is_setvl[i]' arm assigns any
    // of the fields named above (RvvFrontEnd.sv:150-322), and `is_setvl[i]'
    // requires `valid_inst_q[i]' with opcode RVV and funct3 3'b111
    // (:156-158). With no such instruction accepted at t, the chain at t+1 is
    // the identity on these fields and the latch at t+2 carries them
    // unchanged.
    // evidence_locator:      RVV v1.0 §3.4 ("The read-only XLEN-wide vector type CSR, vtype ... can only be updated by vset{i}vl{i} instructions"); §3.5 ("The XLEN-bit-wide read-only vl CSR can only be updated by the vset{i}vl{i} instructions, and the fault-only-first vector load instruction variants"); §6 (vset{i}vl{i} is OP-V funct3=111); §7.2 Table 11 (the fault-only-first form is mop=00, lumop=10000)
    rvvcore_vtype_and_vl_change_only_on_config: assert property (@(posedge clk) disable iff (!rstn)
        !(inst_ready[0] && inst_data[26:25]   == 2'b10 && inst_data[7:5]     == 3'b111) &&
        !(inst_ready[1] && inst_data[85:84]   == 2'b10 && inst_data[66:64]   == 3'b111) &&
        !(inst_ready[2] && inst_data[144:143] == 2'b10 && inst_data[125:123] == 3'b111) &&
        !(inst_ready[3] && inst_data[203:202] == 2'b10 && inst_data[184:182] == 3'b111) &&
        !(inst_ready[0] && inst_data[26:25]   == 2'b00 && inst_data[20:19]   == 2'b00 &&
          inst_data[17:13]   == 5'b10000) &&
        !(inst_ready[1] && inst_data[85:84]   == 2'b00 && inst_data[79:78]   == 2'b00 &&
          inst_data[76:72]   == 5'b10000) &&
        !(inst_ready[2] && inst_data[144:143] == 2'b00 && inst_data[138:137] == 2'b00 &&
          inst_data[135:131] == 5'b10000) &&
        !(inst_ready[3] && inst_data[203:202] == 2'b00 && inst_data[197:196] == 2'b00 &&
          inst_data[194:190] == 5'b10000)
            |=> ##1 ($stable(config_state[29:21]) && $stable(config_state[13:12]) &&
                     $stable(config_state[8:0])));

    // ---- THE FOUR vcsr TWINS ---------------------------------------------
    //
    // Added 2026-08-07 (round 3), from the RVV audit's fourth surprise: "the
    // vcsr channel is covered asymmetrically". `vector_csr'/`vcsr_valid' is
    // the value this core writes into the HOST'S CSR file, and until now it
    // carried only the two vill-zeroing twins, while the four other
    // vtype-legality sentences were stated on `config_state' alone. Both
    // channels publish an architectural vector state; a legality sentence
    // that holds on one and is unstated on the other is a sentence the host
    // is owed on the channel it actually writes into its register file.
    //
    // THE PRECEDENT IS THIS SECTION'S OWN. `rvvcore_vcsr_vill_zeroes_vtype'
    // is to `rvvcore_published_vill_zeroes_vtype' exactly what these four are
    // to their `published_' counterparts, and its comment states the rule the
    // four follow: "A different channel is a different entry, not a rewording
    // of one." The structure is copied from that pair without change --
    // `vcsr_valid' in place of `config_state_valid', `vector_csr' in place of
    // `config_state', the same bit positions (both ports are the same 30-bit
    // `RVVConfigState'), the same clause, the same locator.
    //
    // WHY THEY ARE NOT ADDED TO ANY CLAUSE COUNT. Each restates a sentence
    // already carried on the other channel, so the corpus's clause coverage
    // is unchanged by them; what changes is the CHANNEL coverage, which is
    // what the surprise was about. The audit says the same in its own words
    // ("they are not counted in the 44 above"), and it is repeated here so
    // the four are never read as new clause coverage.

    // semantic_class:        configuration-legality
    // semantic_subclass:     configuration-state-legality
    // evidence_locator:      RVV v1.0 §3.4.1 Table 3
    rvvcore_vcsr_vsew_defined: assert property (@(posedge clk) disable iff (!rstn)
        vcsr_valid && !vector_csr[29] |-> !vector_csr[8]);

    // semantic_class:        configuration-legality
    // semantic_subclass:     configuration-state-legality
    // evidence_locator:      RVV v1.0 §3.4.2 (vlmul encodings; LMUL < SEWMIN/ELEN reserved)
    rvvcore_vcsr_vlmul_supported: assert property (@(posedge clk) disable iff (!rstn)
        vcsr_valid && !vector_csr[29]
            |-> vector_csr[2:0] != 3'b100 && vector_csr[2:0] != 3'b101);

    // The weaker, build-constant form of the vl bound, twinned to match its
    // `published_' counterpart exactly; the per-vtype form added above is not
    // twinned, because a twin of it would be a second new sentence rather
    // than the free restatement this block is for.
    // semantic_class:        configuration-legality
    // semantic_subclass:     configuration-state-legality
    // evidence_locator:      RVV v1.0 §6.3 rule 5(c); §3.4.2 (VLMAX)
    rvvcore_vcsr_vl_within_vlmax: assert property (@(posedge clk) disable iff (!rstn)
        vcsr_valid |-> vector_csr[28:21] <= 8'd128);

    // semantic_class:        configuration-legality
    // semantic_subclass:     build-configuration-legality
    // evidence_locator:      RVV v1.0 §18.2 Table 19 (Zve32x: FP64=N, ELEN=32)
    rvvcore_zve32x_no_sew64_vcsr: assert property (@(posedge clk) disable iff (!rstn)
        vcsr_valid && !vector_csr[29] |-> vector_csr[8:6] != 3'b011);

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

    // Added 2026-08-07 (round 2, the systematic RVV clause sweep). The THIRD
    // instruction in the standard whose vs2 field is not an operand at all.
    // vid.v writes each element's own index, so it reads no vector source;
    // the field that would have named one is required to be zero and every
    // other value is a reserved encoding. It is put here rather than in
    // operand-addressability because it is the same SENTENCE SHAPE as
    // `rvvcore_inst_move_requires_v0_vs2' directly above -- a field of the
    // instruction word constrained by another field, which is what this
    // subclass is -- and not a statement about which register a group may
    // start at.
    //
    // §15.9 is in scope: §18.2 says Zve* extensions "support all vector mask
    // instructions (Section Vector Mask Instructions)" without exception.
    // The encoding is §19's VMUNARY0 space -- OPMVV, funct6 010100 -- with
    // vid selected by vs1 = 10001 per Table 27, the same space
    // `rvvcore_vstart_traps_viota' below reads at vs1 = 10000. vs2 is
    // `inst_data[17:13]' per the supply-channel family's bit table.
    //
    // NOT a §19 blank-cell entry, and the distinction matters because of the
    // recorded one-cell-per-column cap: this is a PROSE sentence about an
    // OCCUPIED cell's operand field, not a claim that a cell is empty.
    // semantic_class:        instruction-legality
    // semantic_subclass:     field-dependency
    // evidence_origin:       external-normative-document
    // evidence_locator:      RVV v1.0 §15.9 ("The vs2 field of the instruction must be set to v0, otherwise the encoding is reserved"); §19 Table 27 (VMUNARY0, vs1=10001 is vid)
    // evidence_independence: true
    rvvcore_inst_vid_requires_v0_vs2: assume property (@(posedge clk) disable iff (!rstn)
        inst_valid[0] && inst_data[26:25] == 2'b10 &&
        inst_data[7:5] == 3'b010 && inst_data[24:19] == 6'b010100 &&
        inst_data[12:8] == 5'b10001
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

    // ---- THE NON-OVERLAP FAMILY ------------------------------------------
    //
    // Added 2026-08-07 (round 2, the systematic RVV clause sweep). This
    // section already carries §5.3's general non-overlap rule (a masked
    // instruction's destination against v0) and §5.2's alignment rule. What
    // it does not carry is the OTHER kind of reserved overlap: three §16
    // instructions each state, in their own normative sentence, that their
    // destination group may not overlap a named SOURCE group. Those are not
    // the §5.3 rule -- §5.3 is about the mask register -- and they are not
    // §5.2's general clause either, which permits destination/source overlap
    // in the equal-EEW case these three are excluded from by name.
    //
    // WHY THREE ENTRIES AND NOT ONE. Each is a separate normative sentence at
    // a separate section (§16.3.1, §16.4, §16.5), each governs a different
    // encoding, and two of the three name TWO sources rather than one. A
    // single property over "the permutation instructions" would have to
    // reconstruct which instructions are in that set, which is exactly the
    // kind of silent reconstruction this file's operand-addressability banner
    // already refuses.
    //
    // THESE CROSS TWO CHANNELS for the reason the entry above gives -- the
    // instruction channel carries no architectural state, and "group" is a
    // word about LMUL -- so `config_state_valid' guards the pairing and
    // `vtype.vlmul' is `lmul_orig' = config_state[2:0].
    //
    // HOW "GROUPS DO NOT OVERLAP" IS EXPRESSED, derived rather than asserted.
    // §5.2 makes a group start at its lowest-numbered register and this
    // file's `rvvcore_inst_vadd_group_alignment_arch' already states the
    // resulting alignment. Given aligned starts, two groups of 2^m registers
    // are disjoint exactly when their register numbers differ ABOVE the low m
    // bits, so with vd = `inst_data[4:0]', vs2 = `inst_data[17:13]' and
    // vs1 = `inst_data[12:8]':
    //
    //     LMUL=1 or fractional : vd[4:0] != vsX[4:0]
    //     LMUL=2 (vlmul 001)   : vd[4:1] != vsX[4:1]
    //     LMUL=4 (vlmul 010)   : vd[4:2] != vsX[4:2]
    //     LMUL=8 (vlmul 011)   : vd[4:3] != vsX[4:3]
    //
    // For FRACTIONAL LMUL each operand occupies one register, so the LMUL=1
    // arm covers 3'b101/110/111 as well as 3'b000 -- a group of one is still
    // a group, and one register overlaps another exactly when it is the same
    // register.
    //
    // `config_state[2:0] != 3'b100' IS IN EVERY ANTECEDENT, and this is a
    // discipline point rather than a detail. 3'b100 is the vlmul encoding
    // §3.4.2 reserves outright; the standard says nothing about what a
    // register number may be under a vtype that cannot legally exist, so
    // these ASSUMPTIONS claim nothing there. Letting the last arm swallow
    // 3'b100 would have been an over-constraint on the environment with no
    // clause behind it, which is the failure mode an unsourced assumption is.
    // `!config_state[29]' is in the antecedent for the same reason: under
    // vill the vtype fields are not an architectural configuration at all.
    //
    // EXPECTED LANDING: assumptions on an input channel, so host promises
    // with no verdict, as for the family in encoding-legality above.
    //
    // The section banner's five provenance values are unchanged for these
    // three; each carries its own `evidence_locator' below, as every entry in
    // this section already does.
    // =====================================================================

    // vslideup writes vd[i+OFFSET] from vs2[i] with i ascending, so a
    // destination overlapping the source would overwrite source elements the
    // instruction has not read yet; the standard's Note says exactly that
    // ("avoids WAR hazards on the input vectors during execution, and enables
    // restart with non-zero vstart"). The encoding is §19's funct6 001110 in
    // the OPIVX and OPIVI columns -- NOT OPIVV, where that row is
    // vrgatherei16 and a different instruction entirely, which is why the
    // antecedent names the two columns rather than the row.
    // §18.2 mandates §16 for Zve32x apart from §16.2.
    // evidence_locator:      RVV v1.0 §16.3.1 ("The destination vector register group for vslideup cannot overlap the source vector register group, otherwise the instruction encoding is reserved"); §5.2 (groups start at their lowest-numbered register); §19 (OPIVX/OPIVI row 001110, vslideup)
    rvvcore_inst_vslideup_no_overlap: assume property (@(posedge clk) disable iff (!rstn)
        inst_valid[0] && inst_data[26:25] == 2'b10 &&
        (inst_data[7:5] == 3'b100 || inst_data[7:5] == 3'b011) &&
        inst_data[24:19] == 6'b001110 &&
        config_state_valid && !config_state[29] &&
        config_state[2:0] != 3'b100
            |-> (config_state[2:0] == 3'b001) ? (inst_data[4:1] != inst_data[17:14]) :
                (config_state[2:0] == 3'b010) ? (inst_data[4:2] != inst_data[17:15]) :
                (config_state[2:0] == 3'b011) ? (inst_data[4:3] != inst_data[17:16]) :
                                                (inst_data[4:0] != inst_data[17:13]));

    // vrgather reads vs2 at indices taken from vs1, so BOTH sources must stay
    // clear of the destination -- the clause says "the source vector register
    // groups", plural, and this entry states both halves rather than the
    // convenient one.
    //
    // ALL THREE FORMS, because the clause says "for ANY vrgather
    // instruction". §19 row 001100 is marked `V X I', so the row is OPIVV,
    // OPIVX and OPIVI (funct3 3'b000, 3'b100, 3'b011) and all three are named
    // in the antecedent. The CONSEQUENT is where the three differ, and the
    // difference is written into it rather than solved by dropping two forms:
    //
    //   * the destination-against-vs2 half holds for all three -- vs2 is the
    //     gathered data group, EEW=SEW and EMUL=LMUL, in every form;
    //   * the destination-against-vs1 half is GUARDED BY `inst_data[7:5] !=
    //     3'b000', i.e. it is claimed only for the .vv form. In .vx the index
    //     comes from a scalar x register and in .vi from a 5-bit immediate;
    //     the vs1 FIELD is still there but it does not name a vector register
    //     group, so a non-overlap claim about it would be an environment
    //     constraint with no clause behind it -- the failure mode this family
    //     guards against everywhere else.
    //
    // An earlier draft of this entry covered .vv alone and so stated less
    // than "any vrgather instruction" says. The guarded conjunct is what lets
    // one label carry the whole clause without inventing anything.
    //
    // vrgatherei16.vv IS NOT HERE, and it is a different instruction rather
    // than a fourth form: it occupies §19's OPIVV row 001110, not row 001100
    // (which is why `rvvcore_inst_vslideup_no_overlap' above has to name
    // columns rather than a row). Its data source vs2 has EEW=SEW and
    // EMUL=LMUL, so THAT half would fit the ladder below unchanged -- but its
    // INDEX source vs1 holds 16-bit indices, giving EEW=16 and
    // EMUL=(16/SEW)*LMUL, which is LMUL*2 at SEW=8, LMUL at SEW=16 and
    // LMUL/2 at SEW=32. Its group comparison therefore needs a second ladder
    // over EMUL rather than LMUL, in SEW as well as vlmul. That is writable
    // and it is not written approximately: stating only the vs2 half under
    // this label would put half a clause behind a name that claims the whole
    // of it, which is worse than stating it separately in a later round.
    // Recorded here so it is not re-proposed blind.
    // evidence_locator:      RVV v1.0 §16.4 ("For any vrgather instruction, the destination vector register group cannot overlap with the source vector register groups, otherwise the instruction encoding is reserved"); §16.4 (the .vx/.vi index is a scalar or immediate, not a group); §5.2 (groups start at their lowest-numbered register); §19 (row 001100 marked V/X/I, vrgather)
    rvvcore_inst_vrgather_no_overlap: assume property (@(posedge clk) disable iff (!rstn)
        inst_valid[0] && inst_data[26:25] == 2'b10 &&
        (inst_data[7:5] == 3'b000 || inst_data[7:5] == 3'b100 ||
         inst_data[7:5] == 3'b011) &&
        inst_data[24:19] == 6'b001100 &&
        config_state_valid && !config_state[29] &&
        config_state[2:0] != 3'b100
            |-> ((config_state[2:0] == 3'b001) ? (inst_data[4:1] != inst_data[17:14]) :
                 (config_state[2:0] == 3'b010) ? (inst_data[4:2] != inst_data[17:15]) :
                 (config_state[2:0] == 3'b011) ? (inst_data[4:3] != inst_data[17:16]) :
                                                 (inst_data[4:0] != inst_data[17:13]))
             && (inst_data[7:5] != 3'b000 ||
                 ((config_state[2:0] == 3'b001) ? (inst_data[4:1] != inst_data[12:9]) :
                  (config_state[2:0] == 3'b010) ? (inst_data[4:2] != inst_data[12:10]) :
                  (config_state[2:0] == 3'b011) ? (inst_data[4:3] != inst_data[12:11]) :
                                                  (inst_data[4:0] != inst_data[12:8]))));

    // vcompress packs the elements of vs2 selected by the mask in vs1 into
    // the front of vd, so it must be clear of both -- and the clause names
    // them separately because they are not the same kind of thing: vs2 is a
    // group of EMUL = LMUL, while vs1 holds MASK elements, which §5.2 gives
    // EEW=1 and which therefore occupy ONE register regardless of LMUL.
    // The comparison written for vs1 is nevertheless the same one: with vd
    // aligned to its group, "the single register vs1 lies inside vd's group"
    // is exactly "vs1 and vd agree above the group's low bits", so the ladder
    // reads correctly for both operands without pretending vs1 is a group.
    // This is §16.5's overlap sentence; §16.5's vstart sentence is
    // `rvvcore_vstart_traps_vcompress' and its vm sentence is
    // `rvvcore_inst_vcompress_unmasked' -- three clauses at one section, and
    // the three are named together here so the set can be audited as a set.
    // evidence_locator:      RVV v1.0 §16.5 ("The destination vector register group cannot overlap the source vector register group or the source mask register, otherwise the instruction encoding is reserved"); §5.2 ("For the purpose of determining register group overlap constraints, mask elements have EEW=1"); §19 (OPMVV row 010111, vcompress)
    rvvcore_inst_vcompress_no_overlap: assume property (@(posedge clk) disable iff (!rstn)
        inst_valid[0] && inst_data[26:25] == 2'b10 &&
        inst_data[7:5] == 3'b010 && inst_data[24:19] == 6'b010111 &&
        config_state_valid && !config_state[29] &&
        config_state[2:0] != 3'b100
            |-> (config_state[2:0] == 3'b001)
                    ? (inst_data[4:1] != inst_data[17:14] && inst_data[4:1] != inst_data[12:9]) :
                (config_state[2:0] == 3'b010)
                    ? (inst_data[4:2] != inst_data[17:15] && inst_data[4:2] != inst_data[12:10]) :
                (config_state[2:0] == 3'b011)
                    ? (inst_data[4:3] != inst_data[17:16] && inst_data[4:3] != inst_data[12:11]) :
                      (inst_data[4:0] != inst_data[17:13] && inst_data[4:0] != inst_data[12:8]));

    // ---- ROUND 3: THE REST OF THE NON-OVERLAP SENTENCES (M-13) -----------
    //
    // Added 2026-08-07 (round 3). The family above carries three of the
    // standard's destination/source non-overlap sentences; the RVV audit's
    // M-13 enumerates the six that were left, at six sections, and they are
    // written here. The family's own reasoning is unchanged and is not
    // restated: one entry per normative sentence because each governs a
    // different encoding and two of them name two operands; two channels
    // because "group" is a word about LMUL; `config_state[2:0] != 3'b100'
    // and `!config_state[29]' in every antecedent that reads a group, because
    // nothing is claimed under a vtype the standard does not assign.
    //
    // THREE OF THE SIX NEED NO ARCHITECTURAL STATE AT ALL, which is worth
    // saying because it is the first time in this family. §15.4, §15.5 and
    // §15.6 govern vmsbf.m, vmsif.m and vmsof.m, whose destination AND source
    // are both MASK registers -- §5.2 gives mask elements EEW=1 and §15.1
    // says such an operand "occupies a single vector register regardless of
    // the setting of the vlmul field", so each side is one register whatever
    // vtype says. Overlap is then simply equality, the LMUL ladder does not
    // apply, and `config_state' does not appear. Reading the ladder in
    // anyway would have made three properties depend on a state their clauses
    // do not mention.
    //
    // THE ENCODINGS are §19's VMUNARY0 space -- OPMVV, funct6 010100 -- with
    // the instruction selected by vs1 per Table 27: 00001 vmsbf, 00010 vmsof,
    // 00011 vmsif, 10000 viota. These are the same four selectors the
    // non-zero-vstart family below reads, and the two families agree on them,
    // which is the check. vslide1up is OPMVX row 001110 and vrgatherei16 is
    // OPIVV row 001110 -- one §19 row, three different instructions across
    // the three columns, which is exactly why this file's entries name a
    // column and a row and never a row alone.
    //
    // The section banner's five provenance values are unchanged for these
    // six; each carries its own `evidence_locator', as every entry in this
    // section already does.

    // evidence_locator:      RVV v1.0 §15.4 ("The destination register cannot overlap the source register and, if masked, cannot overlap the mask register ('v0')"); §15.1 (a mask operand occupies a single vector register regardless of vlmul); §5.2 (mask elements have EEW=1); §19 Table 27 (VMUNARY0, vs1=00001 vmsbf)
    rvvcore_inst_vmsbf_no_overlap: assume property (@(posedge clk) disable iff (!rstn)
        inst_valid[0] && inst_data[26:25] == 2'b10 &&
        inst_data[7:5] == 3'b010 && inst_data[24:19] == 6'b010100 &&
        inst_data[12:8] == 5'b00001
            |-> inst_data[4:0] != inst_data[17:13] &&
                (inst_data[18] || inst_data[4:0] != 5'b00000));

    // evidence_locator:      RVV v1.0 §15.6 ("The destination register cannot overlap the source register and, if masked, cannot overlap the mask register ('v0')"); §15.1; §5.2; §19 Table 27 (VMUNARY0, vs1=00010 vmsof)
    rvvcore_inst_vmsof_no_overlap: assume property (@(posedge clk) disable iff (!rstn)
        inst_valid[0] && inst_data[26:25] == 2'b10 &&
        inst_data[7:5] == 3'b010 && inst_data[24:19] == 6'b010100 &&
        inst_data[12:8] == 5'b00010
            |-> inst_data[4:0] != inst_data[17:13] &&
                (inst_data[18] || inst_data[4:0] != 5'b00000));

    // evidence_locator:      RVV v1.0 §15.5 ("The destination register cannot overlap the source register and, if masked, cannot overlap the mask register ('v0')"); §15.1; §5.2; §19 Table 27 (VMUNARY0, vs1=00011 vmsif)
    rvvcore_inst_vmsif_no_overlap: assume property (@(posedge clk) disable iff (!rstn)
        inst_valid[0] && inst_data[26:25] == 2'b10 &&
        inst_data[7:5] == 3'b010 && inst_data[24:19] == 6'b010100 &&
        inst_data[12:8] == 5'b00011
            |-> inst_data[4:0] != inst_data[17:13] &&
                (inst_data[18] || inst_data[4:0] != 5'b00000));

    // viota.m is the member of the same encoding space whose clause says
    // "destination register GROUP" and not "destination register", and the
    // difference is real rather than editorial: §15.8 writes a prefix sum
    // into SEW-wide elements, so vd is a group of EMUL=LMUL while vs2 stays a
    // single mask register. The comparison is therefore the vcompress vs1
    // shape -- with vd aligned to its group, "the single register vs2 lies
    // inside vd's group" is exactly "vs2 and vd agree above the group's low
    // bits" -- and the masked half is the same statement about register zero:
    // v0 must not lie inside vd's group either.
    // evidence_locator:      RVV v1.0 §15.8 ("The destination register group cannot overlap the source register and, if masked, cannot overlap the mask register (v0)"); §5.2 (groups start at their lowest-numbered register; mask elements have EEW=1); §19 Table 27 (VMUNARY0, vs1=10000 viota)
    rvvcore_inst_viota_no_overlap: assume property (@(posedge clk) disable iff (!rstn)
        inst_valid[0] && inst_data[26:25] == 2'b10 &&
        inst_data[7:5] == 3'b010 && inst_data[24:19] == 6'b010100 &&
        inst_data[12:8] == 5'b10000 &&
        config_state_valid && !config_state[29] &&
        config_state[2:0] != 3'b100
            |-> (config_state[2:0] == 3'b001)
                    ? (inst_data[4:1] != inst_data[17:14] &&
                       (inst_data[18] || inst_data[4:1] != 4'b0000)) :
                (config_state[2:0] == 3'b010)
                    ? (inst_data[4:2] != inst_data[17:15] &&
                       (inst_data[18] || inst_data[4:2] != 3'b000)) :
                (config_state[2:0] == 3'b011)
                    ? (inst_data[4:3] != inst_data[17:16] &&
                       (inst_data[18] || inst_data[4:3] != 2'b00))
                    : (inst_data[4:0] != inst_data[17:13] &&
                       (inst_data[18] || inst_data[4:0] != 5'b00000)));

    // vslide1up is the sibling `rvvcore_inst_vslideup_no_overlap' above does
    // not reach: the same ascending-index write and therefore the same WAR
    // argument, but a different §19 row and its own normative sentence at its
    // own section. Both operands are ordinary groups of EMUL=LMUL, so the
    // ladder is that entry's, unchanged. §19 row 001110 carries vslide1up in
    // the OPMVX column alone -- `rvvcore_inst_no_reserved_opmvv' above is the
    // entry that says the OPMVV cell of that row is blank, and the OPIVV cell
    // is vrgatherei16, the entry below.
    // evidence_locator:      RVV v1.0 §16.3.3 ("The vslide1up instruction requires that the destination vector register group does not overlap the source vector register group. Otherwise, the instruction encoding is reserved"); §5.2 (groups start at their lowest-numbered register); §19 (OPMVX row 001110, vslide1up)
    rvvcore_inst_vslide1up_no_overlap: assume property (@(posedge clk) disable iff (!rstn)
        inst_valid[0] && inst_data[26:25] == 2'b10 &&
        inst_data[7:5] == 3'b110 && inst_data[24:19] == 6'b001110 &&
        config_state_valid && !config_state[29] &&
        config_state[2:0] != 3'b100
            |-> (config_state[2:0] == 3'b001) ? (inst_data[4:1] != inst_data[17:14]) :
                (config_state[2:0] == 3'b010) ? (inst_data[4:2] != inst_data[17:15]) :
                (config_state[2:0] == 3'b011) ? (inst_data[4:3] != inst_data[17:16]) :
                                                (inst_data[4:0] != inst_data[17:13]));

    // THE ENTRY `rvvcore_inst_vrgather_no_overlap' ABOVE RECORDS AS OWED, AND
    // IT IS WRITTEN HERE RATHER THAN BY WIDENING THAT ONE. Its note says
    // vrgatherei16 "is a different instruction rather than a fourth form: it
    // occupies §19's OPIVV row 001110, not row 001100", that its vs2 half
    // would fit the existing ladder unchanged, and that its vs1 half "needs a
    // second ladder over EMUL rather than LMUL, in SEW as well as vlmul.
    // That is writable and it is not written approximately". Here is the
    // second ladder, so the clause "for any vrgather instruction" is now
    // carried over all four forms by two labels.
    //
    // THE SECOND LADDER, derived. §16.4 gives the indices EEW=16 and
    // EMUL = (16/SEW)*LMUL, so the index group is 2*LMUL registers at SEW=8,
    // LMUL at SEW=16 and LMUL/2 at SEW=32, while vd stays at LMUL. Two
    // aligned groups meet exactly when their numbers agree above the low bits
    // of the LARGER of the two, so the granularity is max(LMUL, EMUL_index):
    //
    //     SEW= 8 : 2*LMUL  -- one step COARSER than the vs2 comparison
    //     SEW=16 : LMUL    -- the same as the vs2 comparison
    //     SEW=32 : LMUL    -- EMUL_index is LMUL/2, so LMUL still dominates
    //
    // which is why the vs1 half below is a two-armed conditional on `vsew'
    // whose second arm is textually the vs2 ladder. At SEW=8 with LMUL=8 the
    // index group would be sixteen registers and the encoding is already
    // reserved by `rvvcore_inst_vrgatherei16_index_emul_bound' in
    // encoding-legality, so that arm claims 1'b1 rather than comparing a
    // group that cannot exist.
    // BOTH SOURCES, because the clause says "the source vector register
    // groups", plural, and because unlike vrgather.vx/.vi this form's vs1 IS
    // a vector register group -- there is no guard to write.
    // evidence_locator:      RVV v1.0 §16.4 ("For any vrgather instruction, the destination vector register group cannot overlap with the source vector register groups, otherwise the instruction encoding is reserved"); §16.4 ("The vrgatherei16.vv form uses SEW/LMUL for the data in vs2 but EEW=16 and EMUL = (16/SEW)*LMUL for the indices in vs1"); §5.2 (groups start at their lowest-numbered register); §19 (OPIVV row 001110, vrgatherei16)
    rvvcore_inst_vrgatherei16_no_overlap: assume property (@(posedge clk) disable iff (!rstn)
        inst_valid[0] && inst_data[26:25] == 2'b10 &&
        inst_data[7:5] == 3'b000 && inst_data[24:19] == 6'b001110 &&
        config_state_valid && !config_state[29] &&
        config_state[2:0] != 3'b100
            |-> ((config_state[2:0] == 3'b001) ? (inst_data[4:1] != inst_data[17:14]) :
                 (config_state[2:0] == 3'b010) ? (inst_data[4:2] != inst_data[17:15]) :
                 (config_state[2:0] == 3'b011) ? (inst_data[4:3] != inst_data[17:16]) :
                                                 (inst_data[4:0] != inst_data[17:13]))
             && ((config_state[8:6] == 3'b000)
                    ? ((config_state[2:0] == 3'b000) ? (inst_data[4:1] != inst_data[12:9])  :
                       (config_state[2:0] == 3'b001) ? (inst_data[4:2] != inst_data[12:10]) :
                       (config_state[2:0] == 3'b010) ? (inst_data[4:3] != inst_data[12:11]) :
                       (config_state[2:0] == 3'b011) ? 1'b1 :
                                                       (inst_data[4:0] != inst_data[12:8]))
                    : ((config_state[2:0] == 3'b001) ? (inst_data[4:1] != inst_data[12:9])  :
                       (config_state[2:0] == 3'b010) ? (inst_data[4:2] != inst_data[12:10]) :
                       (config_state[2:0] == 3'b011) ? (inst_data[4:3] != inst_data[12:11]) :
                                                       (inst_data[4:0] != inst_data[12:8]))));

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

    // Added 2026-08-06 (spec-gaps.md 1.3, C6-C7). This kind was a FAMILY OF
    // ONE: a single entry about the two writeback paths that meet in the
    // host's scalar register file, on a boundary that has two more places
    // where several writers meet one file and nothing arbitrates them. The
    // argument is the section banner's own -- "the two paths must not present
    // writes to the same architectural register in the same cycle" -- and it
    // is restated here on the two siblings that were left out, not softened
    // and not widened.

    // THE CONFIGURATION WRITEBACK IS FOUR PORTS, NOT ONE, and the section
    // above compares each of them against the async path without ever
    // comparing them against each other. `reg_write_valid' and
    // `reg_write_addr' are per-lane (RvvCore.sv:44-45), the four lanes fire
    // independently -- `reg_write_valid_o[i] = is_setvl[i]' and
    // `reg_write_addr_o[i] = inst_q[i].bits[4:0]' (RvvFrontEnd.sv:380-381) --
    // and no priority, order or lane-index signal crosses the edge with them.
    // A host that sees two lanes naming one architectural register in one
    // cycle therefore cannot know which value its register file must end up
    // holding, which is the same ambiguity the entry above forbids.
    //
    // x0 IS EXCLUDED FROM THE ANTECEDENT and the reason is architectural
    // rather than convenient: a write to x0 is discarded by the scalar core's
    // own definition of that register, so two lanes naming x0 is not an
    // ambiguous write at all. Every other register number is.
    //
    // PRE-REGISTERED PREDICTION: REFUTED, and the mechanism is in the ISA
    // rather than in the RTL. Two `vsetvli' instructions with the same `rd'
    // in one bundle are a legal RISC-V instruction stream; `is_setvl' is
    // raised for both (RvvFrontEnd.sv:173,181,197) and the interface declares
    // no order between the lanes, so the collision is reachable and the
    // promise is one this interface cannot keep as it stands. The finding is
    // that this port group needs an arbitration or ordering rule it does not
    // have -- the same shape as the TODO that governs the
    // writeback-consistency section at the end of this file.
    rvvcore_config_writeback_lanes_disjoint: assert property (@(posedge clk) disable iff (!rstn)
        (!(reg_write_valid[0] && reg_write_valid[1]) || reg_write_addr[4:0]   == 5'b00000 || reg_write_addr[4:0]   != reg_write_addr[9:5])   &&
        (!(reg_write_valid[0] && reg_write_valid[2]) || reg_write_addr[4:0]   == 5'b00000 || reg_write_addr[4:0]   != reg_write_addr[14:10]) &&
        (!(reg_write_valid[0] && reg_write_valid[3]) || reg_write_addr[4:0]   == 5'b00000 || reg_write_addr[4:0]   != reg_write_addr[19:15]) &&
        (!(reg_write_valid[1] && reg_write_valid[2]) || reg_write_addr[9:5]   == 5'b00000 || reg_write_addr[9:5]   != reg_write_addr[14:10]) &&
        (!(reg_write_valid[1] && reg_write_valid[3]) || reg_write_addr[9:5]   == 5'b00000 || reg_write_addr[9:5]   != reg_write_addr[19:15]) &&
        (!(reg_write_valid[2] && reg_write_valid[3]) || reg_write_addr[14:10] == 5'b00000 || reg_write_addr[14:10] != reg_write_addr[19:15]));

    // THE THIRD PLACE, AND IT ARRIVES FROM OUTSIDE, which is what makes it an
    // assumption rather than an assertion. The two LSU return paths both
    // write the vector register file -- both feed
    // `uop_lsu_lsu2rvv[i].vregfile_write_*' (RvvCore.sv:171-174) -- and
    // nothing inside this chip arbitrates them, but
    // `uop_lsu_valid_lsu2rvv' and `uop_lsu_addr_lsu2rvv' are INPUTS, so the
    // party that must keep the two paths off one vector register is the
    // external LSU and not `RvvCore'. This file's arrival-direction rule
    // makes that an assumption, the same way the instruction channel's
    // non-withdrawal rule is one.
    //
    // WHAT THIS IS NOT, stated because an unsourced assumption is the one
    // thing this corpus refuses to write: it is not a constraint invented to
    // make something provable. No entry above needs it, none was left
    // unprovable without it, and it narrows no antecedent anywhere in this
    // file. It is here because the obligation exists and has an owner, and an
    // obligation nobody has written down is one nobody has agreed to. NO
    // DOCUMENT SUPPLIES IT -- there is no vendored bus specification on this
    // channel -- and the provenance below says so rather than dressing the
    // entry up; that is the same status `rvvcore_inst_offer_persists' carries.
    // Address halves per the packed-array convention this file already uses
    // for the rvv2lsu pair: path 0 is [4:0], path 1 is [9:5].
    // evidence_origin:       rtl-inferred
    // evidence_locator:      no document supplied (RvvCore.sv:162-177 shows
    //                        the two paths meeting one vector register file
    //                        with no arbitration; the guarantor is external)
    rvvcore_lsu_writeback_ports_disjoint: assume property (@(posedge clk) disable iff (!rstn)
        !(uop_lsu_valid_lsu2rvv[0] && uop_lsu_valid_lsu2rvv[1]) ||
        uop_lsu_addr_lsu2rvv[4:0] != uop_lsu_addr_lsu2rvv[9:5]);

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

    // Added 2026-08-06 (spec-gaps.md 1.3, C8-C10). THE ASYMMETRY THIS FIXES:
    // this boundary announces work on EIGHT channels, the reset family above
    // is complete over all eight, and this family covered three of the same
    // eight. Idle is ONE sentence about the whole edge -- "nothing is
    // outstanding" -- so a channel left out of it is a channel on which the
    // report is silent, not a channel the report exempts. Three of the
    // missing five are written here.
    //
    // THE TWO THAT ARE NOT, named rather than passed over. `trap_valid_o'
    // comes from the frontend (RvvCore.sv:127), so an illegal instruction can
    // trap in a cycle in which nothing is outstanding; whether a trap counts
    // as outstanding work is a question for the architect and not something
    // to settle by choosing which way to write the property, so it is raised
    // and not written. `inst_ready' is not a promise at all -- accepting a
    // new instruction while idle is exactly what an idle coprocessor should
    // do -- so there is nothing to state.

    // The non-configuration scalar writeback.
    //
    // PRE-REGISTERED PREDICTION: this one may be REFUTED, and the mechanism
    // is worth stating before the run rather than after it. `rvv_idle'
    // requires `rob_empty' (rvv_backend.sv:1152), but `async_rd_valid' is
    // `rt_xrf_valid_rvv2rvs[0]' (RvvCore.sv:189) =
    // `rt2rob_write_ready[0] & w_xrf[0]' (rvv_backend_retire.sv:277-279),
    // and none of those terms is the ROB's entry valid: `w_xrf[0]' reads the
    // bundle's own `w_type' and `w_valid' (rvv_backend_retire.sv:156), and
    // that `w_valid' is `res_mem[ptr].w_valid & uop_done[ptr]'
    // (rvv_backend_rob.sv:281) -- a result-memory bit an emptied ROB does not
    // clear. So an empty ROB whose result memory still holds a finished
    // scalar write can raise this port in a cycle where idle is asserted. If
    // that state is reachable the entry is refuted, and the refutation is the
    // finding: the idle report and the scalar port disagree about what
    // "nothing outstanding" means.
    rvvcore_idle_excludes_async_writeback: assert property (@(posedge clk) disable iff (!rstn)
        rvv_idle |-> !async_rd_valid);

    // The vector-CSR writeback. `vcsr_valid' is the retire stage's
    // `rt2vcsr_write_valid' (rvv_backend.sv:1112), which is raised only for a
    // retiring trapped uop in slot 0 (rvv_backend_retire.sv:194), so an idle
    // core has nothing to publish on it.
    rvvcore_idle_excludes_vcsr_update: assert property (@(posedge clk) disable iff (!rstn)
        rvv_idle |-> !vcsr_valid);

    // The vxsat update. It is the retire stage's `rt2vxsat_write_valid'
    // (rvv_backend.sv:1102; rvv_backend_retire.sv:199) carried out to the
    // port at RvvCore.sv:287, and a saturation flag is a consequence of a
    // vector write that has just retired -- so, like the two above, it
    // belongs to work an idle core says it does not have.
    rvvcore_idle_excludes_vxsat_write: assert property (@(posedge clk) disable iff (!rstn)
        rvv_idle |-> !wr_vxsat_valid_o);

    // Added 2026-08-07 (round 2). THE FAMILY IS NOW COMPLETE OVER ALL EIGHT
    // ANNOUNCING CHANNELS. The block above named the two it left out and gave
    // a reason for each; both reasons are answered here rather than
    // overturned, because neither was wrong -- they were reasons to think
    // harder about what the sentence should SAY, not reasons for silence.
    //
    // ON `trap_valid_o': the open question was "does a trap count as
    // outstanding work?". It is answered by looking at what the idle report
    // is FOR, which is the section banner's own criterion -- context switch,
    // power gating, safe reconfiguration -- and by that criterion the answer
    // is not in doubt. A host that gates the clock or swaps context in a
    // cycle in which this core is raising an illegal-instruction exception
    // loses the exception. Whether the trapping instruction is "work" in the
    // pipeline sense is beside the point; the port is live and the host is
    // being told it may stop listening.
    //
    // ON `inst_ready': the earlier note is exactly right and is NOT
    // withdrawn -- accepting an instruction while idle is what an idle
    // coprocessor should do, and no property here says otherwise. What the
    // channel does owe is the NEXT step: a core that has taken work must stop
    // reporting that it has none. That is the sentence, and it is a different
    // sentence from the seven above -- they are same-cycle exclusions, this
    // one is a transition -- which is why it is written with `|=>' and reads
    // as a promise about the report rather than about the channel.
    //
    // semantic_class:        execution-state-sequencing
    // semantic_domain:       interface
    // evidence_origin:       rtl-inferred
    // evidence_locator:      no document supplied (RvvCore.sv:88-89 declares
    //                        the port and its purpose; RvvCore.sv:239 is the
    //                        whole of its definition, `rvv_idle =
    //                        rvv_backend_idle && (frontend_cmd_valid == 0)')
    // evidence_independence: false
    // reference_type:        T-pipeline

    // PRE-REGISTERED PREDICTION: REFUTED, and the mechanism is one line of
    // RTL rather than a guess. `rvv_idle = rvv_backend_idle &&
    // (frontend_cmd_valid == 0)' (RvvCore.sv:239), while the frontend's two
    // outputs for a slot are
    //     unaligned_trap_valid[i] = valid_inst_q[i] && !is_setvl[i] && vill
    //     unaligned_cmd_valid[i]  = valid_inst_q[i] && !is_setvl[i] && !vill
    // (RvvFrontEnd.sv:356-360) -- COMPLEMENTARY on the vill term. So a
    // trapping instruction is by construction an instruction that produces NO
    // command, `frontend_cmd_valid' stays zero, and with an empty backend
    // `rvv_idle' and `trap_valid_o' are both high in the same cycle. The
    // refutation is not an accident of the coding: it says the idle report
    // does not cover the one channel a host must not miss, and the cheapest
    // fix -- OR the trap into the idle term -- is a one-line change this
    // entry is the argument for.
    rvvcore_idle_excludes_trap: assert property (@(posedge clk) disable iff (!rstn)
        rvv_idle |-> !trap_valid_o);

    // The eighth channel, and the only entry in this family that is about a
    // transition rather than a coincidence. Lane 0 stands for the supply
    // channel, per this file's standing convention.
    //
    // PRE-REGISTERED PREDICTION: REFUTED, by the SAME structural fact and by
    // a second one, so the counterexample should be easy to reach. An
    // instruction accepted at cycle t appears as `valid_inst_q[0]' at t+1
    // (RvvFrontEnd.sv:109-110 defines acceptance and :124 latches it into
    // `valid_inst_q'), and it raises `frontend_cmd_valid' at t+1 only if it
    // is neither a
    // configuration instruction nor a trapping one. A `vsetvli' is
    // `is_setvl' (RvvFrontEnd.sv:173,181,197) and so produces no command --
    // yet at t+1 it IS driving `reg_write_valid' (RvvFrontEnd.sv:380-381),
    // which is the very channel `rvvcore_idle_excludes_config_writeback'
    // above forbids under idle. So the two entries are refuted by one trace
    // and the finding is a single sentence: coral's idle report is a report
    // about the BACKEND, and the frontend does work the report does not see.
    // The second path is the trapping instruction of the entry above.
    // Cross-referenced rather than duplicated: this is not a third defect.
    rvvcore_idle_drops_on_inst_accept: assert property (@(posedge clk) disable iff (!rstn)
        rvv_idle && inst_valid[0] && inst_ready[0] |=> !rvv_idle);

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

    // ---- THE UNSUPPORTED-EEW FAMILY --------------------------------------
    //
    // Added 2026-08-07 (round 2, the systematic RVV clause sweep). The family
    // above is every "illegal instruction exception if vstart is non-zero"
    // sentence in the Zve32x subset. It is not every sentence in which the
    // standard DEMANDS an exception. Two more sit in §7, they are about the
    // element width rather than about vstart, and they are the only two other
    // sites at which this boundary's `trap_valid_o' is owed by name.
    //
    // WHY THEY EXIST AT ALL FOR THIS BUILD, and this is a §18.2 question
    // answered before the properties were written rather than after. §18.2's
    // Table 19 gives Zve32x "Supported EEW: 8, 16, 32", and its prose repeats
    // it -- "All Zve* extensions provide support for EEW of 8, 16, and 32,
    // and Zve64* extensions also support EEW of 64." §7.3's Table 13 encodes
    // EEW=64 as width = 3'b111. So width=111 is, for THIS profile, exactly an
    // "unsupported EEW width", and §7.3's next sentence turns that into a
    // demand on the machine. Note the shape of the argument: the clause is
    // profile-independent, the SET IT PICKS OUT is profile-dependent, and the
    // set is non-empty here only because this build is Zve32x. On a Zve64x
    // build these two entries would have an empty antecedent and should not
    // be written -- said here so the scoping is auditable.
    //
    // TWO ENTRIES, TWO SENTENCES, DISJOINT ANTECEDENTS. §7.3's sentence is
    // about the DATA element width and §7.2's is about the OFFSET (index)
    // element width -- the latter sits in §7.2's indexed-addressing paragraph
    // and not in §7.3, which is where it would be looked for and is why the
    // location is spelled out. §7.1/§7.3 make the width field mean one or the
    // other
    // depending on the addressing mode: "Vector unit-stride and constant-
    // stride use the EEW/EMUL encoded in the instruction for the data values,
    // while vector indexed loads and stores use the EEW/EMUL encoded in the
    // instruction for the index values". The two antecedents are split on
    // exactly that line -- mop[0] = `inst_data[19]' is 0 for unit-stride and
    // strided, 1 for the two indexed forms (§7.2 Tables 9 and 10) -- so
    // neither entry restates the other and each is rooted where it belongs.
    //
    // THE WHOLE-REGISTER FORM IS EXCLUDED, deliberately and by name. §7.9's
    // vl<nf>re64.v carries width=111 too, but the standard's word there is a
    // Note reading "Implementations SHOULD raise illegal instruction
    // exceptions on vl<nf>r instructions for EEW values that are not
    // supported" -- should, not must, and in a Note rather than in normative
    // text. Demanding a trap there would be inventing a clause, so the
    // unit-stride antecedent is narrowed to lumop/sumop = 00000, the plain
    // unit-stride encoding, rather than covering all of mop=00.
    //
    // PRE-REGISTERED PREDICTION: BOTH REFUTED, AND BY THE ROOT CAUSE THIS
    // SECTION ALREADY REPORTS -- not by a new defect. `trap_valid_o' is
    // driven by vill alone (RvvFrontEnd.sv:356), so no property whose
    // consequent is a trap for any reason other than vill can hold on this
    // design. That is the same one fact the nine-property family above roots
    // in, and it is named here rather than re-derived so that the count is
    // read correctly: the corpus now carries ELEVEN properties over TEN
    // clauses rooting in ONE root cause. These two are written and not
    // suppressed because the OBLIGATIONS are distinct -- a machine could
    // implement the vstart traps and still execute a 64-bit-element load, and
    // a reviewer reading only the vstart family would not learn that this
    // build accepts an instruction its own profile cannot perform -- but they
    // are NOT two more defects, and anyone counting them as such is
    // double-counting. Ruling E5 keeps them as written.
    //
    // Fields per the load/store bit table derived in the encoding-legality
    // section above: mop = `inst_data[20:19]', lumop/sumop =
    // `inst_data[17:13]', width = `inst_data[7:5]'. Antecedent shape copied
    // from the family above: the instruction is ACCEPTED.
    //
    // semantic_class:        illegal-encoding-inertness
    // semantic_domain:       ISA
    // evidence_origin:       external-normative-document
    // evidence_locator:      RVV v1.0 §7.3 and §7.2 (the two "must raise an
    //                        illegal instruction exception" sentences about
    //                        element width); §18.2 Table 19 for the set they
    //                        pick out on this build
    // evidence_independence: true
    // reference_type:        R7

    // Data-element width. Plain unit-stride (mop=00 with lumop/sumop=00000)
    // and constant-stride (mop=10), which are the two modes in which the
    // width field names the DATA element width.
    // evidence_locator:      RVV v1.0 §7.3 ("Implementations must provide vector loads and stores with EEWs corresponding to all supported SEW settings. Vector load/store encodings for unsupported EEW widths must raise an illegal instruction exception"); §7.3 Table 13 (EEW=64 is width=111); §18.2 Table 19 (Zve32x supported EEW 8, 16, 32)
    rvvcore_eew64_data_load_store_traps: assert property (@(posedge clk) disable iff (!rstn)
        inst_valid[0] && inst_ready[0] &&
        (inst_data[26:25] == 2'b00 || inst_data[26:25] == 2'b01) &&
        ((inst_data[20:19] == 2'b00 && inst_data[17:13] == 5'b00000) ||
          inst_data[20:19] == 2'b10) &&
        inst_data[7:5] == 3'b111
            |=> trap_valid_o);

    // Offset-element width. The two indexed modes (mop = 01 unordered and 11
    // ordered, i.e. mop[0] = 1), in which the width field names the width of
    // the INDEX elements read from vs2 and the data width comes from vtype
    // instead. A separate sentence of the standard, at a separate section,
    // about a separate operand.
    // evidence_locator:      RVV v1.0 §7.2 ("An implementation must raise an illegal instruction exception if the EEW is not supported for offset elements"); §7.3 Table 13 (64-bit index is width=111); §7.2 Tables 9 and 10 (indexed modes are mop=01 and mop=11); §18.2 Table 19 (Zve32x supported EEW 8, 16, 32)
    rvvcore_eew64_index_load_store_traps: assert property (@(posedge clk) disable iff (!rstn)
        inst_valid[0] && inst_ready[0] &&
        (inst_data[26:25] == 2'b00 || inst_data[26:25] == 2'b01) &&
        inst_data[19] && inst_data[7:5] == 3'b111
            |=> trap_valid_o);

    // ---- ROUND 3: THE OTHER FACE OF THE SAME PORT (M-04, §7.3/§18.2) -----
    //
    // Added 2026-08-07 (round 3). Every entry in this section so far says
    // when `trap_valid_o' MUST fire. §7.3 and §18.2 state the matching
    // positive obligation -- that a supported element width must be
    // PERFORMED, not refused -- and the audit filed it as part of M-04. It is
    // written here rather than as a `cover' because the tool's kinds are
    // assertions and assumptions, and because reachability is a question
    // about the stimulus while this is an obligation on the design: a machine
    // that raised an illegal-instruction exception on `vle16.v' would violate
    // §18.2's "support all vector load and store instructions" whether or not
    // any test ever presented one.
    //
    // WIDTHS 000, 101 AND 110 ARE EXACTLY §18.2's SUPPORTED SET on this
    // build -- EEW 8, 16 and 32 by Table 19, encoded per §7.3's Table 13 --
    // so the antecedent is the complement of the two `eew64' entries above.
    // The three of them together say of the vector width field: these three
    // values must work, this fourth one must trap, and the other four are the
    // scalar floating-point loads a vector coprocessor must never be handed
    // (`rvvcore_inst_lsu_width_is_vector', an assumption, in
    // encoding-legality). `mew' is excluded because
    // `rvvcore_inst_lsu_mew_reserved' reserves that half of the space.
    //
    // `config_state_valid && !config_state[29]' IS IN THE ANTECEDENT and it
    // is not a convenience. §3.4.4 says a vtype-dependent instruction under
    // vill MUST raise an illegal-instruction exception, and a vector load
    // with an EEW-derived EMUL is vtype-dependent -- so under vill the
    // demanded behaviour is the opposite one, and an unconditional claim here
    // would contradict the entry at the head of this section. The other three
    // lanes are held off for the reason the configuration entries give:
    // `trap_valid_o' is a chip-wide OR over the lanes
    // (RvvFrontEnd.sv:356,401), so a trap raised by lane 2 would refute a
    // sentence about lane 0 without saying anything about it.
    //
    // PRE-REGISTERED PREDICTION: PROVED, and it is the one entry in this
    // section predicted to hold -- which is the point of writing it. The
    // eleven entries above are refuted by one fact, that `trap_valid_o' is
    // driven by vill alone (RvvFrontEnd.sv:356); that same fact is what makes
    // this one hold, because with vill clear at acceptance the trap term is
    // identically zero. So the pair of predictions is a single statement
    // about this design read twice: coral traps for exactly one reason, which
    // is too few reasons for §7 and §14-§16 and exactly the right number for
    // §7.3's positive half.
    //
    // semantic_class:        illegal-encoding-inertness
    // semantic_domain:       ISA
    // evidence_origin:       external-normative-document
    // evidence_locator:      RVV v1.0 §7.3 ("Implementations must provide vector loads and stores with EEWs corresponding to all supported SEW settings"); §18.2 ("All Zve* extensions provide support for EEW of 8, 16, and 32" and Zve* "support all vector load and store instructions (Section Vector Loads and Stores)"); §7.3 Table 13 (EEW 8/16/32 are width 000/101/110); §18.2 Table 19 (Zve32x supported EEW 8, 16, 32)
    // evidence_independence: true
    // reference_type:        R7
    rvvcore_supported_eew_load_store_no_trap: assert property (@(posedge clk) disable iff (!rstn)
        inst_valid[0] && inst_ready[0] &&
        !inst_ready[1] && !inst_ready[2] && !inst_ready[3] &&
        (inst_data[26:25] == 2'b00 || inst_data[26:25] == 2'b01) &&
        !inst_data[21] &&
        (inst_data[7:5] == 3'b000 || inst_data[7:5] == 3'b101 ||
         inst_data[7:5] == 3'b110) &&
        config_state_valid && !config_state[29]
            |=> !trap_valid_o);

    // =====================================================================
    // access-well-formedness
    //
    // Added 2026-08-06 (spec-gaps.md 1.2, C3-C4). This kind had no live
    // representative anywhere in the corpus; the rvv2lsu channel is where
    // coral can give it one, and the reason is structural rather than
    // opportunistic.
    //
    // THAT CHANNEL IS AN ACCESS REQUEST. One beat valid
    // (`uop_lsu_valid_rvv2lsu[i]') carries a bundle with three operand
    // qualifiers of its own -- an index operand, a vector-register read and a
    // v0 mask -- because `UOP_RVV2LSU_t' declares `vidx_valid',
    // `vregfile_read_valid' and `v0_valid' as fields of the one beat
    // (rvv_backend.svh:645-659), and `RvvCore' unpacks them onto separate
    // chip ports (RvvCore.sv:148-159). The question this kind asks is the one
    // the two kinds already written on this channel do not ask: they ask
    // whether a request is HELD until taken (interface-handshake) and whether
    // its payload STANDS STILL (payload-stability); this asks whether the
    // combination of qualifiers presented is a well-formed request at all.
    //
    // THE RULE such a channel has is that the sub-valids belong to the beat.
    // A qualifier raised outside a request is a request the LSU was never
    // told about, and an LSU that reads any of the three without first
    // reading the beat valid would act on it. Both physical paths are
    // written: `NUM_LSU = 2' is two paths and not one replicated, the same
    // reason this file already gives for its two handshake entries and its
    // two payload entries.
    //
    // NOT WRITTEN, recorded so it is not re-proposed: "the request's
    // vector-register address is in range". `RegAddrT' is five bits against
    // thirty-two vector registers, which is exactly the k30-k32 tautology
    // PLENA's R3 audit deleted.
    //
    // PRE-REGISTERED PREDICTION: BOTH REFUTED, by ONE mechanism. The bundle
    // is the LSU reservation station's `dataout', presented unconditionally
    // (rvv_backend.sv:729), while the beat valid is gated --
    // `uop_lsu_valid_rvv2lsu[0] = lsu_rs_valid_pre[0]' and path 1's valid
    // additionally requires path 0 to have been accepted in the same cycle
    // (rvv_backend.sv:750-752). So a bundle whose sub-valids are set can sit
    // at the head of the station with its beat valid low, and path 1 is the
    // easier of the two to reach. Written as promised per PLAN-1b: the
    // refutation says the sub-valids are not qualified by the beat, which is
    // a fact the author of any LSU on the other side of this channel needs.
    //
    // semantic_class:        storage-discipline
    // semantic_subclass:     access-well-formedness
    // semantic_domain:       interface
    // evidence_origin:       design-declaration
    // evidence_locator:      rvv_backend.svh:645-659 (UOP_RVV2LSU_t declares
    //                        three operand qualifiers inside one beat);
    //                        RvvCore.sv:148-159 (unpacked onto the ports)
    // evidence_independence: false
    // reference_type:        T-access
    // =====================================================================

    rvvcore_lsu_request_or_idle_0: assert property (@(posedge clk) disable iff (!rstn)
        !uop_lsu_valid_rvv2lsu[0]
            |-> !uop_lsu_idx_valid_rvv2lsu[0]
             && !uop_lsu_vregfile_valid_rvv2lsu[0]
             && !uop_lsu_v0_valid_rvv2lsu[0]);

    rvvcore_lsu_request_or_idle_1: assert property (@(posedge clk) disable iff (!rstn)
        !uop_lsu_valid_rvv2lsu[1]
            |-> !uop_lsu_idx_valid_rvv2lsu[1]
             && !uop_lsu_vregfile_valid_rvv2lsu[1]
             && !uop_lsu_v0_valid_rvv2lsu[1]);

    // =====================================================================
    // writeback-consistency
    //
    // Added 2026-08-06 (spec-gaps.md 1.2, C1-C2). THE DESIGN DECLARES THIS
    // GAP ITSELF, in a comment sitting above the tie-off that causes it:
    // "TODO(derekjchow): Properly arbitrate write-back tie-offs by extending
    // interface. For time being, only accept from slot 0"
    // (RvvCore.sv:180-182), followed by `rt_rvs_ready_rvs2rvv[0] =
    // async_rd_ready' and `rt_rvs_ready_rvs2rvv[i] = 0' for i >= 1
    // (RvvCore.sv:188,192-194). In the retire stage a slot whose `w_type' is
    // XRF takes its ready from that very vector -- `rt2rob_write_ready[0] =
    // rvs2rt_write_ready[0]' and `rt2rob_write_ready[j] =
    // rt2rob_write_ready[j-1] & rvs2rt_write_ready[j]'
    // (rvv_backend_retire.sv:227,247) -- so a scalar-writing uop in slot 1, 2
    // or 3 can never complete, and the chaining means it blocks every later
    // slot too. What these two entries are for is turning a source-code TODO
    // into a sentence checkable at the chip edge.
    //
    // THE RETIRE BUNDLE'S BIT LAYOUT, DERIVED AND SELF-CHECKED, in the manner
    // this file's header uses for `RVVConfigState' and `RVVInstruction'. No
    // entry above needed it, so it is derived here, where it is first used.
    // `ROB2RT_t' (rvv_backend.svh:776-792) is a packed struct, and a packed
    // struct lays its FIRST-declared member in the MOST significant bits.
    // With `TB_SUPPORT' and `ZVE32F_ON' off its members are:
    //
    //     w_valid       1   logic
    //     w_index       5   REGFILE_INDEX_WIDTH (rvv_backend_define.svh:167)
    //     w_data      128   VLEN (rvv_backend_define.svh:135)
    //     w_type        1   W_DATA_TYPE_e, `logic [0:0]' with ZVE32F_ON off
    //                       (rvv_backend.svh:453-463); VRF = 0, XRF = 1
    //     vd_type      32   BYTE_TYPE_t = BYTE_TYPE_e [VLENB-1:0], i.e.
    //                       16 x 2 bits (rvv_backend.svh:506-512,521)
    //     trap_flag     1   logic
    //     vector_csr   30   RVVConfigState, per this file's header table
    //     vxsaturate   16   VLENB (rvv_backend_define.svh:147)
    //                 ---
    //                 214
    //
    //   SELF-CHECK: `rd_rob2rt_o' is `ROB2RT_t [NUM_RT_UOP-1:0]' with
    //   `NUM_RT_UOP = 4' (rvv_backend_define.svh:99), so 4 x 214 = 856 bits;
    //   the wrapper's port is declared `[855:0]' and the netlist carries the
    //   same width (netlist/design.v:1004). The numbers agree, which is what
    //   makes the rest of this derivation checkable rather than asserted.
    //
    // Within a slot, MSB-first from that table: w_valid [213], w_index
    // [212:208], w_data [207:80], w_type [79], vd_type [78:47], trap_flag
    // [46], vector_csr [45:16], vxsaturate [15:0]. A packed array puts
    // element 0 in the LEAST significant bits -- the convention `inst_data'
    // already follows -- so slot j occupies [214j+213 : 214j], and the two
    // fields these entries name are:
    //
    //     slot 0:  w_valid = rd_rob2rt_o[213]    w_type = rd_rob2rt_o[79]
    //     slot 1:  w_valid = rd_rob2rt_o[427]    w_type = rd_rob2rt_o[293]
    //
    // WHAT THE EXPORTED VALID MEANS, and it is not what its name suggests:
    // `rd_valid_rob2rt_o = rd_valid_rob2rt & rd_ready_rt2rob'
    // (rvv_backend.sv:1148), so the port announces an ACCEPTED retirement,
    // while `rd_rob2rt_o = rd_rob2rt' (rvv_backend.sv:1149) is the raw
    // bundle. Both entries below turn on that difference, and it is stated
    // here once rather than twice.
    //
    // semantic_class:        storage-discipline
    // semantic_subclass:     writeback-consistency
    // semantic_domain:       interface
    // evidence_origin:       design-declaration
    // evidence_locator:      RvvCore.sv:180-182 (the design's own TODO),
    //                        188,192-194 (the tie-off it describes);
    //                        rvv_backend_retire.sv:227,247 (an XRF slot's
    //                        ready is that vector, chained)
    // evidence_independence: false
    // reference_type:        T-writeback
    // =====================================================================

    // A scalar-writing uop must be able to reach the scalar writeback port
    // from ANY retire slot, not only from slot 0. For an XRF slot, reaching
    // the port IS being accepted: that slot's ready is the scalar port's own
    // readiness chained through the earlier slots
    // (rvv_backend_retire.sv:247), and the exported valid is that readiness
    // ANDed with the ROB's entry valid. So the sentence is written on slot 1,
    // with the host's scalar port held ready so that no host-side stall can
    // be mistaken for the core's own refusal.
    //
    // PRE-REGISTERED PREDICTION: REFUTED, and the mechanism is the design's
    // own TODO rather than a guess. `rt_rvs_ready_rvs2rvv[1] = 0'
    // (RvvCore.sv:192-194) makes `rd_valid_rob2rt_o[1]' identically false for
    // an XRF slot, so the entry is refuted the moment the antecedent is
    // reachable -- and it is reachable, because the bundle's `w_valid' is
    // `res_mem[ptr].w_valid & uop_done[ptr]' (rvv_backend_rob.sv:281) and its
    // `w_type' comes from the uop (rvv_backend_rob.sv:284), neither of them
    // touched by the tie-off. The counterexample is the interface extension
    // the TODO asks for, written as a trace.
    //
    // ONE HONEST QUALIFICATION, because the antecedent is over the bundle
    // alone: the ROB's own per-slot entry valid is not exported -- only the
    // accepted form is -- so "slot 1 announces a scalar write" has to be read
    // off the bundle. Whether the bundle can carry `w_valid' with no live
    // entry behind it is exactly what the second entry below asks, and the
    // two are meant to be read together.
    rvvcore_xrf_retire_reaches_scalar_port: assert property (@(posedge clk) disable iff (!rstn)
        rd_rob2rt_o[427] && rd_rob2rt_o[293] && async_rd_ready
            |-> rd_valid_rob2rt_o[1]);

    // The other half of the same port pair, and the plainer sentence: a slot
    // the boundary does not announce carries no write. A host reading the
    // retire bundle uses `rd_valid_rob2rt_o[j]' to decide whether slot j
    // means anything at all, so a slot whose valid is low must not be
    // presenting a write for that host to act on. Slot 0 is written because
    // it is the only slot the scalar path is wired to, so it is the slot on
    // which a stale announcement would actually be acted upon.
    //
    // PRE-REGISTERED PREDICTION: REFUTED, and by TWO independent mechanisms,
    // which is why it is worth writing rather than assuming. First, the
    // exported valid is gated by acceptance (rvv_backend.sv:1148) while the
    // bundle is the raw ROB output (rvv_backend.sv:1149), so a retirement the
    // host has not yet taken shows a low valid over a set `w_valid'. Second
    // and independently, that `w_valid' is a result-memory bit
    // (rvv_backend_rob.sv:281) which an invalid entry does not clear. The
    // finding either way is one sentence: the two ports of this pair do not
    // describe the same instant.
    rvvcore_retire_slot_quiet_when_invalid: assert property (@(posedge clk) disable iff (!rstn)
        !rd_valid_rob2rt_o[0] |-> !rd_rob2rt_o[213]);

    // =====================================================================
    // response-causality
    //
    // Added 2026-08-06 (spec-gaps.md 1.2, C5). A section that has to argue
    // for its own existence, because a recorded refusal covers most of its
    // ground. PLAN-1b's promise list rejected this kind at this boundary
    // (k42) and the reason was right as far as it went: every response this
    // core gives its host is separated from the request that caused it by the
    // command queue and the ROB, so there is no BOUNDED sentence of the form
    // "a response implies a request n cycles ago" to be written without
    // inventing the n. That disposes of the instruction -> response
    // direction, and it is not withdrawn.
    //
    // WHAT IT DOES NOT DISPOSE OF is a SAME-CYCLE pairing between two things
    // this chip announces on two different ports. `async_rd_valid' is the
    // scalar writeback the host must act on; `rd_valid_rob2rt_o' with the
    // retire bundle is the retirement the host observes. The first is
    // supposed to be a consequence of the second -- a scalar register is
    // written because a uop that writes it retired -- and no delay has to be
    // invented, because both are announced in the same cycle.
    //
    // WHY THIS IS NOT A RESTATEMENT OF ONE ASSIGN, which is the audit
    // question this kind attracts and the reason `v_out_fp ==
    // m_out_fp[95:0]' was refused on PLENA_systolic. `async_rd_valid =
    // rt_xrf_valid_rvv2rvs[0]' (RvvCore.sv:189) and `rt2xrf_write_valid[0] =
    // rt2rob_write_ready[0] & w_xrf[0]' (rvv_backend_retire.sv:277-279),
    // while the exported `rd_valid_rob2rt_o[0] = rd_valid_rob2rt[0] &
    // rd_ready_rt2rob[0]' (rvv_backend.sv:1148). The ROB's own entry valid
    // `rd_valid_rob2rt[0]' therefore appears in the CONSEQUENT and is absent
    // from the antecedent's cone entirely, so this is a genuine cross-check
    // between two ports and not a copy of one wire.
    //
    // Slot-0 `w_type' is `rd_rob2rt_o[79]' per the retire-bundle table
    // derived in the writeback-consistency section above, and XRF is 1
    // (rvv_backend.svh:453-463) -- the bit is read directly rather than
    // compared, since the type is one bit wide in this build.
    //
    // PRE-REGISTERED PREDICTION: this may be REFUTED, by the same fact the
    // idle entry above pre-registers -- the bundle's `w_valid' is a
    // result-memory bit rather than an entry valid (rvv_backend_rob.sv:281),
    // so the scalar port can be raised in a cycle in which no ROB entry
    // retires. It is written as promised all the same: what the host is owed
    // is that a scalar writeback names a retirement, and a refutation of that
    // is a finding about this pair of ports rather than an error in the
    // sentence.
    //
    // semantic_class:        interface-protocol
    // semantic_subclass:     response-causality
    // semantic_domain:       interface
    // evidence_origin:       rtl-inferred
    // evidence_locator:      no document supplied (RvvCore.sv:188-191 wires
    //                        the scalar port to retire slot 0;
    //                        rvv_backend.sv:1148 exports the retire valid)
    // evidence_independence: false
    // reference_type:        T-causality
    // =====================================================================

    rvvcore_async_rd_needs_retire: assert property (@(posedge clk) disable iff (!rstn)
        async_rd_valid |-> rd_valid_rob2rt_o[0] && rd_rob2rt_o[79]);

    // =====================================================================
    // PILOT (2026-08-07): decode entries restated at the chip boundary
    //
    // TWO ENTRIES ONLY, and they are here to be looked at rather than to be
    // counted. The 2026-08-07 ruling reverses D4 and asks for the 210 entries
    // of `decode_ari_spec.sv' to be restated at THIS boundary as hierarchical
    // references into the arithmetic decode unit inside `RvvCore' -- the way
    // `plena_spec.sv' reads `u_plena.exe_stage_op'. These two are the pilot
    // the ruling asked for first; the remaining 208 are not written yet.
    //
    // NOTHING IS RE-DERIVED. The `inst' and `lcmd' bit layouts are the ones
    // `decode_ari_spec.sv''s header derives from `rvv_backend.svh' and
    // `rvv_backend_define.svh', and the clause citations below are that
    // file's, carried over word for word. Each entry names the decode-boundary
    // label it was restated from, so the two files can be diffed by a reader.
    //
    // THE PATH, and why the signals are the same signals.
    // `RvvCore.backend.u_decode_de1' is a pure wiring module: lane 0's
    // `inst[88:0]' and `inst_valid[0]' go straight to
    // `DECODE_UNIT[0].u_decode_unit', and inside that the `inst' bus goes
    // straight on to `u_ari_decode' while `inst_valid' is gated to
    // `valid_ari = inst_valid & (inst[88:87] == 2'b10)'. There is no register
    // on either leg and no rename between the referenced net and the module
    // port, so what is read here in a cycle is what the decode boundary read
    // in that cycle. `DECODE_UNIT[0].u_decode_unit' is an escaped identifier
    // in the netlist -- a generate-block instance name that contains a dot --
    // hence the backslash and the terminating space in the paths below.
    //
    // LANE 0 ONLY. `u_decode_de1' has two identical lanes and the netlist
    // specialises each into its own module; `decode_ari_spec.sv' wrapped
    // lane 0's, so lane 0's is what these restate. Lane 1 is a separate
    // instance of a separate specialised module and would be separate entries.
    //
    // NO `disable iff (!rstn)' ON THESE TWO, and it is not an oversight.
    // `rvv_backend_decode_unit_ari' is combinational and has no reset port at
    // all, so an abort condition naming `rstn' cannot be carried into it --
    // the DISABLE-IFF-INCOMPATIBLE refusal, the same one `decode_ari_spec.sv'
    // states in its own header. Carrying the clause would block the landing
    // that is the whole reason for restating these here.
    // =====================================================================

    // semantic_class:        instruction-legality
    // semantic_subclass:     encoding-legality
    // semantic_domain:       ISA
    // evidence_origin:       external-normative-document
    // evidence_locator:      RVV v1.0 §19 (row 000100 x OPIVV = vminu); §11.9; §5.2
    // evidence_independence: true
    // reference_type:        R1
    // restated from decode_ari_spec.coral_map_vminu
    rvvcore_decode_map_vminu: assert property (@(posedge clk)
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst_valid &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[88:87] == 2'b10 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[69:67] == 3'b000 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[86:81] == 6'b000100 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd_valid
            |-> u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[41:39] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2) &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[44:42] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2));

    // semantic_class:        interface-protocol
    // semantic_subclass:     response-causality
    // semantic_domain:       interface
    // evidence_origin:       rtl-inferred
    // evidence_locator:      no document supplied
    // evidence_independence: false
    // reference_type:        T-causality
    // restated from decode_ari_spec.ari_lcmd_needs_inst
    rvvcore_decode_lcmd_needs_inst: assert property (@(posedge clk)
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd_valid
            |-> u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst_valid);


    // =====================================================================
    // THE DECODE BOUNDARY, RESTATED HERE IN FULL  (2026-08-07)
    //
    // The PILOT block above is two entries. This is the other two hundred and
    // two, and with them every ASSERTION `decode_ari_spec.sv' states now also
    // stands at this boundary -- the one a host actually meets.
    //
    // THE ARITHMETIC, stated once so that it can be checked rather than
    // trusted. `decode_ari_spec.sv' holds 210 properties: 204 `assert' and 6
    // `assume'. Two of the 204 are already here as the PILOT pair above
    // (`rvvcore_decode_map_vminu', `rvvcore_decode_lcmd_needs_inst'); the
    // remaining 202 are below. 204 restated assertions in total, and none of
    // them written twice. The 6 assumptions are NOT here, and their absence is
    // a ruling rather than an oversight.
    //
    // WHY THE SIX ASSUMPTIONS STAY AT THE DECODE BOUNDARY. At
    // `decode_ari_spec.sv' the four decode ports are a module's own INPUTS,
    // driven by nothing that specification can see, so `assume' there carries
    // its ordinary meaning: a promise demanded of an external environment,
    // owed by whoever drives the boundary. Written HERE the same four names
    // resolve to nets INSIDE `RvvCore', driven by `u_decode_de1' out of the
    // frontend -- and an assumption over an internally driven net constrains
    // no environment at all. It excuses whatever the design does upstream of
    // it, and every proof underneath inherits the excuse. Lifting the six
    // would convert external-boundary promises into author-assumptions over
    // internally driven nets, an honesty downgrade, and we refuse it. They are
    // `rvv_opcode_defined', `coral_no_config_in_arithmetic',
    // `coral_valid_vsew_defined', `coral_valid_lmul_supported',
    // `coral_valid_lmul_supported_arch' and `coral_vl_within_build_max'. Each
    // is marked EXCLUDED in place below, at the point of the decode file where
    // it stands, so that a reader meets the gap where the property is rather
    // than discovering it by counting.
    //
    // AND WHAT THAT COSTS, stated rather than hidden. The decode-boundary
    // proof round discharged its assertions WITH those six as environment
    // constraints -- `docs/diagnostics/decode-20260803/verdicts.json' records
    // "assuming 6 environment constraint(s)" on every attempt it made. The
    // entries below have no such constraints and are decided against the
    // design as it stands. An entry proved there and refuted here is therefore
    // not a contradiction between two files: it is the frontend failing to
    // supply what the decode unit was promised, which is a finding about the
    // chip and precisely what this boundary exists to make visible.
    //
    // THE PATH IS THE PILOT'S PATH, unchanged and not re-argued:
    //
    //     u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode
    //
    // The PILOT banner above establishes it -- `u_decode_de1' is pure wiring,
    // no register and no rename sits between the referenced net and the module
    // port, and `DECODE_UNIT[0].u_decode_unit' is an escaped identifier
    // because a generate-block instance name contains a dot, hence the
    // backslash and the terminating space. That argument covers every entry
    // below without being repeated at each of them.
    //
    // LANE 0 ONLY, for the pilot's reason: `u_decode_de1' has two identical
    // lanes, the netlist specialises each into its own module, and
    // `decode_ari_spec.sv' wrapped lane 0's. Lane 1 is a separate instance of
    // a separate module and would be separate entries; it is not written here,
    // and that is a stated limit rather than a claim of coverage.
    //
    // NO `disable iff (!rstn)' ON ANY ENTRY BELOW, said once here instead of
    // two hundred and two times. `rvv_backend_decode_unit_ari' is
    // combinational and has no reset port at all, so an abort condition naming
    // `rstn' cannot be carried into it -- the DISABLE-IFF-INCOMPATIBLE
    // refusal, the same one `decode_ari_spec.sv' states in its own header.
    // Carrying the clause would block the landing that is the whole reason for
    // restating these here.
    //
    // NOTHING IS RE-DERIVED. The `inst[88:0]' and `lcmd[136:0]' bit layouts,
    // the `RVVCmd' and `LCMD_t' member orders, the EEW/SEW enumeration
    // identity and every clause citation are `decode_ari_spec.sv''s, carried
    // word for word. WHERE A CARRIED COMMENT BELOW SAYS "this file's header"
    // IT MEANS `decode_ari_spec.sv''s HEADER: that is where those derivations
    // are, that is where they stay, and a reader checking a bit number should
    // read them there.
    //
    // THE BANNERS BELOW ARE `decode_ari_spec.sv''s OWN, CARRIED VERBATIM, and
    // this file's own notes are marked `RESTATED SECTION' and set apart from
    // them. Carrying rather than paraphrasing is not deference: a banner here
    // is machinery. `scripts/table.py' classifies a property by the nearest
    // `semantic_class:' line above it, so a paraphrase that dropped or renamed
    // one field would silently reclassify up to a hundred and eighty-eight
    // entries. The field blocks therefore arrive unedited, and every per-entry
    // `// field: value' override arrives with its property.
    //
    // PROVENANCE PER ENTRY. Every entry below carries a
    // `// restated from decode_ari_spec.<label> (lifted 2026-08-07 per ruling)'
    // line, so the two files can be diffed name by name. The naming rule is
    // mechanical -- strip the `coral_' / `ari_' / `rvv_' prefix, prepend
    // `rvvcore_decode_' -- and it is injective over the 204 and collides with
    // nothing already in this file.
    //
    // THE TWINS. `decode_ari_spec.sv' carries two `_arch' pairs, each written
    // because coral's EFFECTIVE LMUL (`inst[5:3]', reduced from `vl') and the
    // architectural `vtype.vlmul' (`lmul_orig', `inst[2:0]') are two different
    // values of one command, and constraining one says nothing about the
    // other. Exactly one of the pairs survives the assumption ruling AS A
    // PAIR: `coral_vadd_group_alignment' and `_arch' are both assertions and
    // are both restated below, adjacent and with their prose intact, because
    // restating one without the other would leave the weaker of the two
    // standing alone at this boundary. `coral_valid_lmul_supported' and
    // `_arch' are both ASSUMPTIONS and both stay at the decode boundary,
    // together; splitting that pair was never on the table.
    //
    // NO PRE-REGISTERED PREDICTION IS ADDED HERE. This file's own entries
    // carry predictions where one was written before the proof round;
    // `decode_ari_spec.sv' carries none, and inventing one now -- with its
    // 2026-08-03 verdicts already on disk -- would be a prediction written
    // with the answer in hand, which is worth less than nothing. What IS
    // carried is the risk face its PART TWO banner states about the widening
    // rows, in that banner, unedited.
    //
    // `decode_ari_spec.sv' IS NEITHER DELETED NOR EDITED. It remains the
    // historical and diagnostic view: the boundary at which these 210
    // sentences were first written and first decided, and the only place at
    // which the six assumptions are honest. The two files are NESTED VIEWS OF
    // ONE DESIGN, and `benchmark/coral-npu/config.mk' already rules that their
    // tables sit side by side and are never added.
    //
    // PER-ENTRY DOCUMENTATION IS NOT REPEATED HERE. Each source entry's row,
    // column, clause and argument is written out in `spec_coral_decoder.md';
    // the restatement's own index, new label against source label, is
    // `spec-lift-coral-decode.md'.
    // =====================================================================

    // ---------------------------------------------------------------------
    // RESTATED SECTION 1 of 6: encoding-legality -- THE MAPPING FAMILY.
    //
    // 188 entries: the 189 the family holds at the decode boundary, less
    // `coral_map_vminu', which is the first PILOT entry above and is not
    // written twice. The OPIVV column comes first, then PART TWO's OPIVX,
    // OPIVI, OPMVV and OPMVX.
    //
    // The decode file's `encoding-legality' banner, which opens that section
    // above the family, is NOT carried: the only two properties it governs
    // directly are `rvv_opcode_defined' and `coral_no_config_in_arithmetic',
    // both assumptions and both excluded, so carrying the banner would leave a
    // classification with nothing under it. What is carried starts at the
    // family's own sub-banner, which states the family's complete field block
    // and governs every entry to the end of the section.
    // ---------------------------------------------------------------------

    // EXCLUDED, and left as a marker rather than closed over:
    //     decode_ari_spec.rvv_opcode_defined
    //     decode_ari_spec.coral_no_config_in_arithmetic
    // are `assume's and stay at the decode boundary. They stand above the
    // mapping family in that file, which is where they are marked here.
    // Restating either would turn a promise demanded of an external input into
    // an author-assumption over a net this design drives itself -- see this
    // block's banner. Their statements, their prose and their provenance are
    // unchanged there.

    // ---- THE MAPPING FAMILY: one entry per row of the §19 listing --------
    //
    // Added 2026-08-02 (PLAN-1e F3). Every entry above and below says what
    // must NOT decode. This family says what a decoded command must BE. The
    // standard's instruction listing is a table -- funct6 down the side,
    // funct3 across the top -- and for each occupied cell the standard fixes
    // the element width of every operand. So the decoder's output is not
    // free: `this encoding' implies `this command, with these widths', and a
    // decoder that accepted vnsrl and reported a single-width source has
    // silently changed which instruction the program contains. That is the
    // positive contract, and it is the one thing a reserved-encoding rule
    // cannot express.
    //
    // WHY THE WIDTH FIELDS ARE THE RIGHT OBSERVABLE. `LCMD_t' is the design's
    // own declaration of what a decoded command carries
    // (`rvv_backend.svh:137-152'), and the width fields are the only part of
    // it the STANDARD fixes: `eew_vd', `eew_vs2', `eew_vs1'. Everything else
    // in the command is either the instruction copied through or a
    // micro-architectural count. So the family is the §19 table crossed with
    // exactly those three declared fields.
    //
    // `lcmd' BIT LAYOUT, derived rather than asserted, the same way this
    // file's header derives `inst'. `LCMD_t' is a packed struct, first member
    // most significant; `UOP_INDEX_WIDTH = 5' and `VL_WIDTH = 8'
    // (`rvv_backend_define.svh:131,154'):
    //
    //     [136:48]  cmd        89  = the RVVCmd of this file's header
    //                              (opcode [136:135], bits [134:110],
    //                               rs1 [109:78], arch_state [77:48])
    //     [47:45]   eew_vs1     3   (EEW_e)
    //     [44:42]   eew_vs2     3
    //     [41:39]   eew_vd      3
    //     [38:36]   eew_max     3
    //     [35:32]   emul_vs1    4   (EMUL_e)
    //     [31:28]   emul_vs2    4
    //     [27:24]   emul_vd     4
    //     [23:20]   emul_max    4
    //     [19:15]   uop_vstart  5   (UOP_INDEX_WIDTH)
    //     [14:10]   uop_index_max 5
    //     [ 9: 2]   evl         8   (VL_WIDTH)
    //     [ 1]      force_vma_agnostic
    //     [ 0]      force_vta_agnostic
    //                        ----
    //                         137  = the declared width of `lcmd', which is
    //                                the check.
    //
    // HOW A WIDTH IS WRITTEN. `EEW_e' is declared EEW_NONE=0, EEW1=1, EEW8=2,
    // EEW16=3, EEW32=4, EEW64=5 (`rvv_backend.svh:127-134') and `RVVSEW' is
    // SEW8=0, SEW16=1, SEW32=2, SEW64=3, so the two declarations line up:
    // EEW(SEW) is `sew + 2' and EEW(2*SEW) is `sew + 3', with `sew' =
    // inst[8:6]. The arithmetic is three bits wide on both sides, so it is
    // the identity of the two enumerations and not a re-encoding. What the
    // CLAUSE contributes is which of the three each operand takes; what the
    // declaration contributes is only how to spell it.
    //
    // EVERY ENTRY IS CONDITIONED ON `lcmd_valid'. This family is about the
    // command produced, not about whether the encoding is accepted -- vill,
    // an illegal vtype, a misaligned register group and this build's absent
    // SEW=64 all make acceptance conditional, and each of those already has
    // its own entry in this file. Conditioning here keeps this family saying
    // one thing: IF you decode this encoding, the command must carry the
    // widths the standard assigns it.
    //
    // ENUMERATED, NOT SAMPLED, and over a stated table: the OPIVV column of
    // the §19 integer listing, all thirty-eight occupied rows. Each funct6
    // has its own arm in the decoder, so the members share no logic and one
    // representative would certify nothing about the rest -- the opposite of
    // the reserved-blank family below, where a whole column falls through one
    // absent arm and one representative per column is the honest form.
    // The other four columns (OPIVX, OPIVI, OPMVV, OPMVX) are a DIFFERENT
    // TABLE, not the remainder of this one: what changes across a column is
    // the form of the source operand (vector, scalar, immediate), so `eew_vs1'
    // takes a different value per column and the width evidence moves from
    // §19 to the per-instruction prose of §11/§12. Recorded in
    // `docs/benchmark-coverage.md' so the omission is visible rather than
    // silent.
    //   AMENDED 2026-08-02 (PLAN-1f), comment only, no statement touched: that
    //   different table has since been written, as PART TWO of this family
    //   further down this section. The paragraph above is left standing
    //   because its reasoning is what PART TWO had to obey -- the four columns
    //   are still a different table, and are treated as one there.
    //
    // MERGED 2026-08-02 (17 -> 9): this section's class is now `instruction-legality'; the pre-merge name is kept as `semantic_subclass'.
    // semantic_class:        instruction-legality
    // semantic_subclass:     encoding-legality
    // semantic_domain:       ISA
    // evidence_origin:       external-normative-document
    // evidence_locator:      RVV v1.0 §19 Vector Instruction Listing (integer
    //                        table, OPIVV column) with §5.2 for what an
    //                        operand width means; the per-entry lines below
    //                        name the row and the clause
    // evidence_independence: true
    // reference_type:        R1
    //
    // The block above governs every entry down to the end of this section.

    // ---- single-width integer arithmetic: vd, vs2 at SEW -----------------
    //
    // §5.2: "By default, for most operands of most instructions, EEW=SEW and
    // EMUL=LMUL." These rows are that default.

    // evidence_locator:      RVV v1.0 §19 (row 000000 x OPIVV = vadd); §11.1; §5.2
    // restated from decode_ari_spec.coral_map_vadd (lifted 2026-08-07 per ruling)
    rvvcore_decode_map_vadd: assert property (@(posedge clk)
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst_valid &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[88:87] == 2'b10 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[69:67] == 3'b000 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[86:81] == 6'b000000 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd_valid
            |-> u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[41:39] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2) &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[44:42] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 000010 x OPIVV = vsub); §11.1; §5.2
    // restated from decode_ari_spec.coral_map_vsub (lifted 2026-08-07 per ruling)
    rvvcore_decode_map_vsub: assert property (@(posedge clk)
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst_valid &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[88:87] == 2'b10 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[69:67] == 3'b000 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[86:81] == 6'b000010 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd_valid
            |-> u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[41:39] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2) &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[44:42] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2));

    // ALREADY ABOVE, and not written a second time:
    //     decode_ari_spec.coral_map_vminu  ->  rvvcore_decode_map_vminu
    // is the first PILOT entry of this block. Its clause line and its
    // statement are there, unchanged.

    // evidence_locator:      RVV v1.0 §19 (row 000101 x OPIVV = vmin); §11.9; §5.2
    // restated from decode_ari_spec.coral_map_vmin (lifted 2026-08-07 per ruling)
    rvvcore_decode_map_vmin: assert property (@(posedge clk)
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst_valid &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[88:87] == 2'b10 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[69:67] == 3'b000 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[86:81] == 6'b000101 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd_valid
            |-> u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[41:39] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2) &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[44:42] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 000110 x OPIVV = vmaxu); §11.9; §5.2
    // restated from decode_ari_spec.coral_map_vmaxu (lifted 2026-08-07 per ruling)
    rvvcore_decode_map_vmaxu: assert property (@(posedge clk)
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst_valid &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[88:87] == 2'b10 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[69:67] == 3'b000 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[86:81] == 6'b000110 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd_valid
            |-> u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[41:39] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2) &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[44:42] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 000111 x OPIVV = vmax); §11.9; §5.2
    // restated from decode_ari_spec.coral_map_vmax (lifted 2026-08-07 per ruling)
    rvvcore_decode_map_vmax: assert property (@(posedge clk)
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst_valid &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[88:87] == 2'b10 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[69:67] == 3'b000 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[86:81] == 6'b000111 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd_valid
            |-> u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[41:39] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2) &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[44:42] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 001001 x OPIVV = vand); §11.5; §5.2
    // restated from decode_ari_spec.coral_map_vand (lifted 2026-08-07 per ruling)
    rvvcore_decode_map_vand: assert property (@(posedge clk)
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst_valid &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[88:87] == 2'b10 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[69:67] == 3'b000 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[86:81] == 6'b001001 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd_valid
            |-> u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[41:39] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2) &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[44:42] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 001010 x OPIVV = vor); §11.5; §5.2
    // restated from decode_ari_spec.coral_map_vor (lifted 2026-08-07 per ruling)
    rvvcore_decode_map_vor: assert property (@(posedge clk)
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst_valid &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[88:87] == 2'b10 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[69:67] == 3'b000 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[86:81] == 6'b001010 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd_valid
            |-> u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[41:39] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2) &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[44:42] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 001011 x OPIVV = vxor); §11.5; §5.2
    // restated from decode_ari_spec.coral_map_vxor (lifted 2026-08-07 per ruling)
    rvvcore_decode_map_vxor: assert property (@(posedge clk)
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst_valid &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[88:87] == 2'b10 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[69:67] == 3'b000 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[86:81] == 6'b001011 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd_valid
            |-> u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[41:39] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2) &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[44:42] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 010000 x OPIVV = vadc); §11.4; §5.2
    // restated from decode_ari_spec.coral_map_vadc (lifted 2026-08-07 per ruling)
    rvvcore_decode_map_vadc: assert property (@(posedge clk)
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst_valid &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[88:87] == 2'b10 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[69:67] == 3'b000 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[86:81] == 6'b010000 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd_valid
            |-> u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[41:39] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2) &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[44:42] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 010010 x OPIVV = vsbc); §11.4; §5.2
    // restated from decode_ari_spec.coral_map_vsbc (lifted 2026-08-07 per ruling)
    rvvcore_decode_map_vsbc: assert property (@(posedge clk)
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst_valid &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[88:87] == 2'b10 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[69:67] == 3'b000 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[86:81] == 6'b010010 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd_valid
            |-> u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[41:39] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2) &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[44:42] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2));

    // This row is two instructions selected by vm -- vmerge reads vs2, the
    // vm=1 move form does not -- so what the row fixes for BOTH is the
    // destination, and only the destination is stated. Naming vs2 here would
    // be reading the row as if it held one instruction.
    // evidence_locator:      RVV v1.0 §19 (row 010111 x OPIVV = vmerge/vmv); §11.15; §11.16; §5.2
    // restated from decode_ari_spec.coral_map_vmerge_vmv (lifted 2026-08-07 per ruling)
    rvvcore_decode_map_vmerge_vmv: assert property (@(posedge clk)
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst_valid &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[88:87] == 2'b10 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[69:67] == 3'b000 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[86:81] == 6'b010111 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd_valid
            |-> u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[41:39] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 100000 x OPIVV = vsaddu); §12.1; §5.2
    // restated from decode_ari_spec.coral_map_vsaddu (lifted 2026-08-07 per ruling)
    rvvcore_decode_map_vsaddu: assert property (@(posedge clk)
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst_valid &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[88:87] == 2'b10 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[69:67] == 3'b000 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[86:81] == 6'b100000 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd_valid
            |-> u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[41:39] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2) &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[44:42] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 100001 x OPIVV = vsadd); §12.1; §5.2
    // restated from decode_ari_spec.coral_map_vsadd (lifted 2026-08-07 per ruling)
    rvvcore_decode_map_vsadd: assert property (@(posedge clk)
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst_valid &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[88:87] == 2'b10 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[69:67] == 3'b000 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[86:81] == 6'b100001 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd_valid
            |-> u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[41:39] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2) &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[44:42] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 100010 x OPIVV = vssubu); §12.1; §5.2
    // restated from decode_ari_spec.coral_map_vssubu (lifted 2026-08-07 per ruling)
    rvvcore_decode_map_vssubu: assert property (@(posedge clk)
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst_valid &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[88:87] == 2'b10 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[69:67] == 3'b000 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[86:81] == 6'b100010 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd_valid
            |-> u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[41:39] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2) &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[44:42] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 100011 x OPIVV = vssub); §12.1; §5.2
    // restated from decode_ari_spec.coral_map_vssub (lifted 2026-08-07 per ruling)
    rvvcore_decode_map_vssub: assert property (@(posedge clk)
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst_valid &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[88:87] == 2'b10 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[69:67] == 3'b000 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[86:81] == 6'b100011 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd_valid
            |-> u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[41:39] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2) &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[44:42] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 100101 x OPIVV = vsll); §11.6; §5.2
    // restated from decode_ari_spec.coral_map_vsll (lifted 2026-08-07 per ruling)
    rvvcore_decode_map_vsll: assert property (@(posedge clk)
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst_valid &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[88:87] == 2'b10 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[69:67] == 3'b000 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[86:81] == 6'b100101 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd_valid
            |-> u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[41:39] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2) &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[44:42] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 100111 x OPIVV = vsmul); §12.3; §5.2
    // restated from decode_ari_spec.coral_map_vsmul (lifted 2026-08-07 per ruling)
    rvvcore_decode_map_vsmul: assert property (@(posedge clk)
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst_valid &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[88:87] == 2'b10 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[69:67] == 3'b000 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[86:81] == 6'b100111 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd_valid
            |-> u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[41:39] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2) &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[44:42] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 101000 x OPIVV = vsrl); §11.6; §5.2
    // restated from decode_ari_spec.coral_map_vsrl (lifted 2026-08-07 per ruling)
    rvvcore_decode_map_vsrl: assert property (@(posedge clk)
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst_valid &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[88:87] == 2'b10 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[69:67] == 3'b000 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[86:81] == 6'b101000 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd_valid
            |-> u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[41:39] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2) &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[44:42] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 101001 x OPIVV = vsra); §11.6; §5.2
    // restated from decode_ari_spec.coral_map_vsra (lifted 2026-08-07 per ruling)
    rvvcore_decode_map_vsra: assert property (@(posedge clk)
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst_valid &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[88:87] == 2'b10 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[69:67] == 3'b000 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[86:81] == 6'b101001 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd_valid
            |-> u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[41:39] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2) &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[44:42] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 101010 x OPIVV = vssrl); §12.4; §5.2
    // restated from decode_ari_spec.coral_map_vssrl (lifted 2026-08-07 per ruling)
    rvvcore_decode_map_vssrl: assert property (@(posedge clk)
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst_valid &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[88:87] == 2'b10 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[69:67] == 3'b000 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[86:81] == 6'b101010 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd_valid
            |-> u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[41:39] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2) &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[44:42] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 101011 x OPIVV = vssra); §12.4; §5.2
    // restated from decode_ari_spec.coral_map_vssra (lifted 2026-08-07 per ruling)
    rvvcore_decode_map_vssra: assert property (@(posedge clk)
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst_valid &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[88:87] == 2'b10 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[69:67] == 3'b000 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[86:81] == 6'b101011 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd_valid
            |-> u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[41:39] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2) &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[44:42] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2));

    // ---- register gather: the index operand is the whole point -----------
    //
    // §16.4: "The vrgather.vv form uses SEW/LMUL for both the data and
    // indices. The vrgatherei16.vv form uses SEW/LMUL for the data in vs2
    // but EEW=16 ... for the indices in vs1." Two adjacent rows that differ
    // in exactly one width field, which is why both are written and why
    // these are the two entries in this family that name `eew_vs1'.

    // evidence_locator:      RVV v1.0 §19 (row 001100 x OPIVV = vrgather); §16.4
    // restated from decode_ari_spec.coral_map_vrgather (lifted 2026-08-07 per ruling)
    rvvcore_decode_map_vrgather: assert property (@(posedge clk)
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst_valid &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[88:87] == 2'b10 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[69:67] == 3'b000 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[86:81] == 6'b001100 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd_valid
            |-> u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[41:39] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2) &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[44:42] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2) &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[47:45] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 001110 x OPIVV = vrgatherei16); §16.4
    // restated from decode_ari_spec.coral_map_vrgatherei16 (lifted 2026-08-07 per ruling)
    rvvcore_decode_map_vrgatherei16: assert property (@(posedge clk)
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst_valid &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[88:87] == 2'b10 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[69:67] == 3'b000 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[86:81] == 6'b001110 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd_valid
            |-> u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[41:39] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2) &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[44:42] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2) &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[47:45] == 3'd3);

    // ---- rows whose destination is a mask: vd at EEW=1 --------------------
    //
    // §5.2: "For the purpose of determining register group overlap
    // constraints, mask elements have EEW=1." §11.8 gives the compares a mask
    // destination and §11.4 gives the carry-out instructions one. A decoder
    // that reported these as single-width would be describing a different
    // instruction: the destination is a mask register, not a vector of
    // elements.

    // evidence_locator:      RVV v1.0 §19 (row 010001 x OPIVV = vmadc); §11.4; §5.2
    // restated from decode_ari_spec.coral_map_vmadc (lifted 2026-08-07 per ruling)
    rvvcore_decode_map_vmadc: assert property (@(posedge clk)
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst_valid &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[88:87] == 2'b10 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[69:67] == 3'b000 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[86:81] == 6'b010001 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd_valid
            |-> u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[41:39] == 3'd1 &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[44:42] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 010011 x OPIVV = vmsbc); §11.4; §5.2
    // restated from decode_ari_spec.coral_map_vmsbc (lifted 2026-08-07 per ruling)
    rvvcore_decode_map_vmsbc: assert property (@(posedge clk)
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst_valid &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[88:87] == 2'b10 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[69:67] == 3'b000 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[86:81] == 6'b010011 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd_valid
            |-> u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[41:39] == 3'd1 &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[44:42] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 011000 x OPIVV = vmseq); §11.8; §5.2
    // restated from decode_ari_spec.coral_map_vmseq (lifted 2026-08-07 per ruling)
    rvvcore_decode_map_vmseq: assert property (@(posedge clk)
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst_valid &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[88:87] == 2'b10 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[69:67] == 3'b000 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[86:81] == 6'b011000 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd_valid
            |-> u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[41:39] == 3'd1 &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[44:42] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 011001 x OPIVV = vmsne); §11.8; §5.2
    // restated from decode_ari_spec.coral_map_vmsne (lifted 2026-08-07 per ruling)
    rvvcore_decode_map_vmsne: assert property (@(posedge clk)
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst_valid &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[88:87] == 2'b10 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[69:67] == 3'b000 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[86:81] == 6'b011001 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd_valid
            |-> u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[41:39] == 3'd1 &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[44:42] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 011010 x OPIVV = vmsltu); §11.8; §5.2
    // restated from decode_ari_spec.coral_map_vmsltu (lifted 2026-08-07 per ruling)
    rvvcore_decode_map_vmsltu: assert property (@(posedge clk)
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst_valid &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[88:87] == 2'b10 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[69:67] == 3'b000 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[86:81] == 6'b011010 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd_valid
            |-> u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[41:39] == 3'd1 &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[44:42] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 011011 x OPIVV = vmslt); §11.8; §5.2
    // restated from decode_ari_spec.coral_map_vmslt (lifted 2026-08-07 per ruling)
    rvvcore_decode_map_vmslt: assert property (@(posedge clk)
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst_valid &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[88:87] == 2'b10 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[69:67] == 3'b000 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[86:81] == 6'b011011 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd_valid
            |-> u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[41:39] == 3'd1 &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[44:42] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 011100 x OPIVV = vmsleu); §11.8; §5.2
    // restated from decode_ari_spec.coral_map_vmsleu (lifted 2026-08-07 per ruling)
    rvvcore_decode_map_vmsleu: assert property (@(posedge clk)
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst_valid &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[88:87] == 2'b10 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[69:67] == 3'b000 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[86:81] == 6'b011100 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd_valid
            |-> u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[41:39] == 3'd1 &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[44:42] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 011101 x OPIVV = vmsle); §11.8; §5.2
    // restated from decode_ari_spec.coral_map_vmsle (lifted 2026-08-07 per ruling)
    rvvcore_decode_map_vmsle: assert property (@(posedge clk)
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst_valid &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[88:87] == 2'b10 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[69:67] == 3'b000 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[86:81] == 6'b011101 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd_valid
            |-> u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[41:39] == 3'd1 &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[44:42] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2));

    // ---- narrowing rows: the source is the double-width one ---------------
    //
    // §5.2: "Narrowing instructions have a source operand that has
    // EEW=2*SEW ... but with a destination where EEW=SEW." These four rows
    // are the integer and fixed-point narrowings this profile mandates; the
    // asymmetry between vd and vs2 IS the instruction, so both fields are
    // named.

    // evidence_locator:      RVV v1.0 §19 (row 101100 x OPIVV = vnsrl); §11.7; §5.2
    // restated from decode_ari_spec.coral_map_vnsrl (lifted 2026-08-07 per ruling)
    rvvcore_decode_map_vnsrl: assert property (@(posedge clk)
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst_valid &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[88:87] == 2'b10 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[69:67] == 3'b000 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[86:81] == 6'b101100 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd_valid
            |-> u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[41:39] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2) &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[44:42] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd3));

    // evidence_locator:      RVV v1.0 §19 (row 101101 x OPIVV = vnsra); §11.7; §5.2
    // restated from decode_ari_spec.coral_map_vnsra (lifted 2026-08-07 per ruling)
    rvvcore_decode_map_vnsra: assert property (@(posedge clk)
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst_valid &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[88:87] == 2'b10 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[69:67] == 3'b000 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[86:81] == 6'b101101 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd_valid
            |-> u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[41:39] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2) &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[44:42] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd3));

    // evidence_locator:      RVV v1.0 §19 (row 101110 x OPIVV = vnclipu); §12.5; §5.2
    // restated from decode_ari_spec.coral_map_vnclipu (lifted 2026-08-07 per ruling)
    rvvcore_decode_map_vnclipu: assert property (@(posedge clk)
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst_valid &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[88:87] == 2'b10 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[69:67] == 3'b000 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[86:81] == 6'b101110 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd_valid
            |-> u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[41:39] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2) &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[44:42] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd3));

    // evidence_locator:      RVV v1.0 §19 (row 101111 x OPIVV = vnclip); §12.5; §5.2
    // restated from decode_ari_spec.coral_map_vnclip (lifted 2026-08-07 per ruling)
    rvvcore_decode_map_vnclip: assert property (@(posedge clk)
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst_valid &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[88:87] == 2'b10 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[69:67] == 3'b000 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[86:81] == 6'b101111 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd_valid
            |-> u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[41:39] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2) &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[44:42] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd3));

    // ---- widening reductions: the destination is the double-width one -----
    //
    // §14.2, in the standard's own comment: "vwredsumu.vs vd, vs2, vs1, vm #
    // 2*SEW = 2*SEW + sum(zero-extend(SEW))" -- the vector source is read at
    // SEW and the accumulator and result are 2*SEW. The mirror image of the
    // narrowing rows, and the last two occupied rows of this column.

    // evidence_locator:      RVV v1.0 §19 (row 110000 x OPIVV = vwredsumu); §14.2; §5.2
    // restated from decode_ari_spec.coral_map_vwredsumu (lifted 2026-08-07 per ruling)
    rvvcore_decode_map_vwredsumu: assert property (@(posedge clk)
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst_valid &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[88:87] == 2'b10 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[69:67] == 3'b000 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[86:81] == 6'b110000 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd_valid
            |-> u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[41:39] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd3) &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[44:42] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 110001 x OPIVV = vwredsum); §14.2; §5.2
    // restated from decode_ari_spec.coral_map_vwredsum (lifted 2026-08-07 per ruling)
    rvvcore_decode_map_vwredsum: assert property (@(posedge clk)
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst_valid &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[88:87] == 2'b10 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[69:67] == 3'b000 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[86:81] == 6'b110001 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd_valid
            |-> u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[41:39] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd3) &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[44:42] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2));

    // ---- THE MAPPING FAMILY, PART TWO: THE OTHER FOUR COLUMNS ------------
    //
    // Added 2026-08-02 (PLAN-1f). The banner above is about the OPIVV column
    // and says, correctly for its date, that the remaining four columns are a
    // DIFFERENT TABLE. They are; this block is that table, and the whole of
    // it. §10.1 Table 15 gives the five integer columns their funct3 values --
    // OPIVV=3'b000, OPMVV=3'b010, OPIVI=3'b011, OPIVX=3'b100, OPMVX=3'b110 --
    // and the four blocks below take them in the order OPIVX, OPIVI, OPMVV,
    // OPMVX. The occupied cells were re-derived from the printed §19 listing
    // column by column before a line of this block was written, and the
    // derivation is recorded in `docs/benchmark-coverage.md' so that a reader
    // can re-derive it independently and compare cell for cell. The counts it
    // yields are 40 / 29 / 50 / 34, against the 38 of the OPIVV column above.
    //
    // WHY THIS IS NOT THE SAME TABLE TWICE. What a column fixes is decided by
    // the FORM of its second source operand, and that form changes down the
    // list: OPIVV and OPMVV read a vector register, OPIVX and OPMVX read an x
    // register whose value arrives already read in `inst[61:30]', OPIVI reads
    // a five-bit immediate out of the instruction word. §5.2 assigns an EEW to
    // vector operands; it does not assign one to a scalar or to an immediate,
    // and neither does any clause of §11, §12, §14, §15 or §16. So `eew_vs1'
    // is claimed in the OPMVV block and NOWHERE ELSE in this part -- not
    // because the field is missing (`LCMD_t' declares it for every command and
    // offers `EEW_NONE'), but because what the design chooses to put there is
    // the design's answer to a question the standard never asks, and the
    // direction rule writes an entry only where an external source states one.
    //
    // AND THE ROWS ARE NOT THE SAME ROWS. Beyond the width of the source, the
    // four columns bring in instruction families the OPIVV column does not
    // contain at all: the single-width reductions (§14.1), the eight mask
    // register logicals (§15.1), the integer divides (§11.11), the whole
    // widening arithmetic block (§11.2, §11.12, §11.14) including its `.w'
    // forms, the slides (§16.3), the compress (§16.5), the whole-register move
    // (§16.6), the scalar moves (§16.1) and three vs1-selected encoding spaces
    // (§19 Tables 20, 21, 22, 27). Each of these has its own width sentence in
    // its own clause, quoted at the group it governs below. Two cells are left
    // UNWRITTEN because their clause set fixes nothing common to the whole
    // cell; both are OPMVV, both are argued at their rows, and both are in the
    // ledger rather than filled by analogy with a neighbouring row.
    //
    // ONE ROW, ONE ENTRY, ONE COLUMN. The same funct6 in a different column is
    // a different instruction and gets its own entry (funct6 100111 is vsmul
    // in the V and X columns and vmv<nr>r.v in the I column -- two clauses,
    // §12.3 and §16.6, and two different width rules); the same funct6 twice
    // in one column never happens, which is checkable by reading the funct3
    // and funct6 constants off the entries. Labels carry a column suffix
    // (`_vx', `_vi', `_mvv', `_mvx') because the mnemonics repeat across
    // columns; the unsuffixed `coral_map_*' labels above are the OPIVV column.
    //
    // A RISK FACE STATED RATHER THAN HIDDEN, as PLAN-1e did for its two. The
    // widening rows demand `eew_vd' = 2*SEW, which at SEW=32 is EEW=64 -- a
    // width Zve32x does not have (§18.2 Table 19). Whether such an encoding
    // should be ACCEPTED is a legality question and belongs to a different
    // kind; these entries are conditioned on `lcmd_valid' and so say only what
    // an accepted command must carry. If the proof round turns one of them
    // into a counterexample, that is a finding under the E5 rule and not a
    // reason to weaken the text here. Nothing in this part was written with a
    // decoder source file open: the cells come from the printed listing and
    // the widths from the clause prose, and `rvv_backend.svh' was read only
    // for the declarations of `LCMD_t' and `EEW_e' -- which fix how a width is
    // spelled, never which width a row takes.
    //
    // MERGED 2026-08-02 (17 -> 9): this section's class is now `instruction-legality'; the pre-merge name is kept as `semantic_subclass'.
    // semantic_class:        instruction-legality
    // semantic_subclass:     encoding-legality
    // semantic_domain:       ISA
    // evidence_origin:       external-normative-document
    // evidence_locator:      RVV v1.0 §19 Vector Instruction Listing (integer
    //                        table, OPIVX / OPIVI / OPMVV / OPMVX columns)
    //                        with §10.1 Table 15 for the funct3 of each column
    //                        and §5.2 for what an operand width means; the
    //                        per-entry lines below name the row and the clause
    // evidence_independence: true
    // reference_type:        R1
    //
    // This block governs every entry from here to the end of the section.

    // ---- OPIVX COLUMN (funct3 = 3'b100), forty occupied cells ------------
    //
    // Added 2026-08-02 (PLAN-1f). What changes from the column above is the
    // FORM OF THE SECOND SOURCE, and with it what the standard is able to fix.
    // §5 gives OPIVX a scalar operand: the vs1 field is `rs1', an index into
    // the integer register file, and its value reaches this boundary already
    // read, in `inst[61:30]'. An x register has no element width -- §5.2
    // assigns EEW to VECTOR operands -- so no clause of the standard fixes
    // `eew_vs1' for any cell of this column. `LCMD_t' declares the field
    // (`rvv_backend.svh:139') and even offers `EEW_NONE' for it, but that is
    // the DESIGN's answer to a question the standard does not ask, and by the
    // provenance rule an entry with no external source is not written at all.
    // Every entry below therefore names `eew_vd' and `eew_vs2' and stops.
    //
    // The row-to-clause map is the same one the OPIVV column used, because a
    // row of §19 is one instruction in three encodings and §11/§12 state the
    // widths once for all of them ("vadd.vv / vadd.vx / vadd.vi" is a single
    // clause). What is NOT carried over is the width of the source: nothing
    // here is analogised from the V column, it is re-read per clause.

    // single-width rows: vd and vs2 at SEW (§5.2's default).

    // evidence_locator:      RVV v1.0 §19 (row 000000 x OPIVX = vadd); §11.1; §5.2
    // restated from decode_ari_spec.coral_map_vadd_vx (lifted 2026-08-07 per ruling)
    rvvcore_decode_map_vadd_vx: assert property (@(posedge clk)
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst_valid &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[88:87] == 2'b10 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[69:67] == 3'b100 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[86:81] == 6'b000000 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd_valid
            |-> u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[41:39] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2) &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[44:42] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 000010 x OPIVX = vsub); §11.1; §5.2
    // restated from decode_ari_spec.coral_map_vsub_vx (lifted 2026-08-07 per ruling)
    rvvcore_decode_map_vsub_vx: assert property (@(posedge clk)
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst_valid &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[88:87] == 2'b10 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[69:67] == 3'b100 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[86:81] == 6'b000010 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd_valid
            |-> u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[41:39] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2) &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[44:42] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 000011 x OPIVX = vrsub); §11.1; §5.2
    // restated from decode_ari_spec.coral_map_vrsub_vx (lifted 2026-08-07 per ruling)
    rvvcore_decode_map_vrsub_vx: assert property (@(posedge clk)
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst_valid &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[88:87] == 2'b10 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[69:67] == 3'b100 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[86:81] == 6'b000011 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd_valid
            |-> u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[41:39] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2) &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[44:42] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 000100 x OPIVX = vminu); §11.9; §5.2
    // restated from decode_ari_spec.coral_map_vminu_vx (lifted 2026-08-07 per ruling)
    rvvcore_decode_map_vminu_vx: assert property (@(posedge clk)
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst_valid &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[88:87] == 2'b10 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[69:67] == 3'b100 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[86:81] == 6'b000100 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd_valid
            |-> u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[41:39] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2) &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[44:42] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 000101 x OPIVX = vmin); §11.9; §5.2
    // restated from decode_ari_spec.coral_map_vmin_vx (lifted 2026-08-07 per ruling)
    rvvcore_decode_map_vmin_vx: assert property (@(posedge clk)
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst_valid &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[88:87] == 2'b10 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[69:67] == 3'b100 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[86:81] == 6'b000101 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd_valid
            |-> u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[41:39] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2) &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[44:42] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 000110 x OPIVX = vmaxu); §11.9; §5.2
    // restated from decode_ari_spec.coral_map_vmaxu_vx (lifted 2026-08-07 per ruling)
    rvvcore_decode_map_vmaxu_vx: assert property (@(posedge clk)
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst_valid &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[88:87] == 2'b10 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[69:67] == 3'b100 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[86:81] == 6'b000110 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd_valid
            |-> u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[41:39] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2) &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[44:42] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 000111 x OPIVX = vmax); §11.9; §5.2
    // restated from decode_ari_spec.coral_map_vmax_vx (lifted 2026-08-07 per ruling)
    rvvcore_decode_map_vmax_vx: assert property (@(posedge clk)
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst_valid &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[88:87] == 2'b10 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[69:67] == 3'b100 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[86:81] == 6'b000111 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd_valid
            |-> u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[41:39] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2) &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[44:42] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 001001 x OPIVX = vand); §11.5; §5.2
    // restated from decode_ari_spec.coral_map_vand_vx (lifted 2026-08-07 per ruling)
    rvvcore_decode_map_vand_vx: assert property (@(posedge clk)
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst_valid &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[88:87] == 2'b10 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[69:67] == 3'b100 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[86:81] == 6'b001001 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd_valid
            |-> u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[41:39] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2) &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[44:42] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 001010 x OPIVX = vor); §11.5; §5.2
    // restated from decode_ari_spec.coral_map_vor_vx (lifted 2026-08-07 per ruling)
    rvvcore_decode_map_vor_vx: assert property (@(posedge clk)
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst_valid &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[88:87] == 2'b10 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[69:67] == 3'b100 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[86:81] == 6'b001010 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd_valid
            |-> u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[41:39] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2) &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[44:42] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 001011 x OPIVX = vxor); §11.5; §5.2
    // restated from decode_ari_spec.coral_map_vxor_vx (lifted 2026-08-07 per ruling)
    rvvcore_decode_map_vxor_vx: assert property (@(posedge clk)
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst_valid &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[88:87] == 2'b10 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[69:67] == 3'b100 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[86:81] == 6'b001011 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd_valid
            |-> u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[41:39] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2) &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[44:42] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 010000 x OPIVX = vadc); §11.4; §5.2
    // restated from decode_ari_spec.coral_map_vadc_vx (lifted 2026-08-07 per ruling)
    rvvcore_decode_map_vadc_vx: assert property (@(posedge clk)
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst_valid &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[88:87] == 2'b10 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[69:67] == 3'b100 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[86:81] == 6'b010000 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd_valid
            |-> u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[41:39] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2) &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[44:42] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 010010 x OPIVX = vsbc); §11.4; §5.2
    // restated from decode_ari_spec.coral_map_vsbc_vx (lifted 2026-08-07 per ruling)
    rvvcore_decode_map_vsbc_vx: assert property (@(posedge clk)
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst_valid &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[88:87] == 2'b10 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[69:67] == 3'b100 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[86:81] == 6'b010010 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd_valid
            |-> u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[41:39] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2) &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[44:42] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 100000 x OPIVX = vsaddu); §12.1; §5.2
    // restated from decode_ari_spec.coral_map_vsaddu_vx (lifted 2026-08-07 per ruling)
    rvvcore_decode_map_vsaddu_vx: assert property (@(posedge clk)
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst_valid &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[88:87] == 2'b10 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[69:67] == 3'b100 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[86:81] == 6'b100000 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd_valid
            |-> u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[41:39] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2) &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[44:42] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 100001 x OPIVX = vsadd); §12.1; §5.2
    // restated from decode_ari_spec.coral_map_vsadd_vx (lifted 2026-08-07 per ruling)
    rvvcore_decode_map_vsadd_vx: assert property (@(posedge clk)
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst_valid &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[88:87] == 2'b10 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[69:67] == 3'b100 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[86:81] == 6'b100001 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd_valid
            |-> u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[41:39] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2) &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[44:42] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 100010 x OPIVX = vssubu); §12.1; §5.2
    // restated from decode_ari_spec.coral_map_vssubu_vx (lifted 2026-08-07 per ruling)
    rvvcore_decode_map_vssubu_vx: assert property (@(posedge clk)
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst_valid &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[88:87] == 2'b10 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[69:67] == 3'b100 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[86:81] == 6'b100010 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd_valid
            |-> u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[41:39] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2) &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[44:42] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 100011 x OPIVX = vssub); §12.1; §5.2
    // restated from decode_ari_spec.coral_map_vssub_vx (lifted 2026-08-07 per ruling)
    rvvcore_decode_map_vssub_vx: assert property (@(posedge clk)
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst_valid &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[88:87] == 2'b10 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[69:67] == 3'b100 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[86:81] == 6'b100011 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd_valid
            |-> u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[41:39] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2) &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[44:42] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 100101 x OPIVX = vsll); §11.6; §5.2
    // restated from decode_ari_spec.coral_map_vsll_vx (lifted 2026-08-07 per ruling)
    rvvcore_decode_map_vsll_vx: assert property (@(posedge clk)
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst_valid &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[88:87] == 2'b10 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[69:67] == 3'b100 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[86:81] == 6'b100101 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd_valid
            |-> u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[41:39] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2) &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[44:42] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 100111 x OPIVX = vsmul); §12.3; §5.2
    // restated from decode_ari_spec.coral_map_vsmul_vx (lifted 2026-08-07 per ruling)
    rvvcore_decode_map_vsmul_vx: assert property (@(posedge clk)
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst_valid &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[88:87] == 2'b10 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[69:67] == 3'b100 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[86:81] == 6'b100111 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd_valid
            |-> u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[41:39] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2) &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[44:42] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 101000 x OPIVX = vsrl); §11.6; §5.2
    // restated from decode_ari_spec.coral_map_vsrl_vx (lifted 2026-08-07 per ruling)
    rvvcore_decode_map_vsrl_vx: assert property (@(posedge clk)
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst_valid &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[88:87] == 2'b10 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[69:67] == 3'b100 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[86:81] == 6'b101000 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd_valid
            |-> u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[41:39] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2) &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[44:42] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 101001 x OPIVX = vsra); §11.6; §5.2
    // restated from decode_ari_spec.coral_map_vsra_vx (lifted 2026-08-07 per ruling)
    rvvcore_decode_map_vsra_vx: assert property (@(posedge clk)
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst_valid &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[88:87] == 2'b10 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[69:67] == 3'b100 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[86:81] == 6'b101001 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd_valid
            |-> u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[41:39] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2) &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[44:42] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 101010 x OPIVX = vssrl); §12.4; §5.2
    // restated from decode_ari_spec.coral_map_vssrl_vx (lifted 2026-08-07 per ruling)
    rvvcore_decode_map_vssrl_vx: assert property (@(posedge clk)
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst_valid &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[88:87] == 2'b10 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[69:67] == 3'b100 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[86:81] == 6'b101010 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd_valid
            |-> u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[41:39] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2) &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[44:42] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 101011 x OPIVX = vssra); §12.4; §5.2
    // restated from decode_ari_spec.coral_map_vssra_vx (lifted 2026-08-07 per ruling)
    rvvcore_decode_map_vssra_vx: assert property (@(posedge clk)
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst_valid &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[88:87] == 2'b10 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[69:67] == 3'b100 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[86:81] == 6'b101011 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd_valid
            |-> u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[41:39] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2) &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[44:42] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2));

    // permutation rows whose scalar operand is an INDEX or an OFFSET, not a
    // datum. §16.4 for the vector-scalar gather: "These read one element from
    // the source vector at the given index" -- the data stay at SEW/LMUL and
    // only the index moved into the x register. §16.3.1/§16.3.2 move elements
    // within one register group, so source and destination are the same width;
    // neither clause states an exception to §5.2's default, and an exception is
    // what §5.2 requires before a width departs from SEW.

    // evidence_locator:      RVV v1.0 §19 (row 001100 x OPIVX = vrgather); §16.4; §5.2
    // restated from decode_ari_spec.coral_map_vrgather_vx (lifted 2026-08-07 per ruling)
    rvvcore_decode_map_vrgather_vx: assert property (@(posedge clk)
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst_valid &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[88:87] == 2'b10 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[69:67] == 3'b100 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[86:81] == 6'b001100 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd_valid
            |-> u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[41:39] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2) &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[44:42] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 001110 x OPIVX = vslideup); §16.3.1; §5.2
    // restated from decode_ari_spec.coral_map_vslideup_vx (lifted 2026-08-07 per ruling)
    rvvcore_decode_map_vslideup_vx: assert property (@(posedge clk)
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst_valid &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[88:87] == 2'b10 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[69:67] == 3'b100 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[86:81] == 6'b001110 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd_valid
            |-> u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[41:39] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2) &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[44:42] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 001111 x OPIVX = vslidedown); §16.3.2; §5.2
    // restated from decode_ari_spec.coral_map_vslidedown_vx (lifted 2026-08-07 per ruling)
    rvvcore_decode_map_vslidedown_vx: assert property (@(posedge clk)
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst_valid &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[88:87] == 2'b10 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[69:67] == 3'b100 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[86:81] == 6'b001111 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd_valid
            |-> u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[41:39] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2) &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[44:42] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2));

    // The vm bit splits this row into vmerge.vxm (§11.15, reads vs2) and
    // vmv.v.x (§11.16, does not), exactly as in the OPIVV column, so only the
    // destination is common to both and only the destination is stated.

    // evidence_locator:      RVV v1.0 §19 (row 010111 x OPIVX = vmerge/vmv); §11.15; §11.16; §5.2
    // restated from decode_ari_spec.coral_map_vmerge_vmv_vx (lifted 2026-08-07 per ruling)
    rvvcore_decode_map_vmerge_vmv_vx: assert property (@(posedge clk)
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst_valid &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[88:87] == 2'b10 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[69:67] == 3'b100 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[86:81] == 6'b010111 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd_valid
            |-> u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[41:39] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2));

    // rows whose destination is a mask: vd at EEW=1 (§5.2), vs2 at SEW.
    // §11.4 for the carry-out pair, §11.8 for the compares. Note that this
    // column carries two compares the V column does not have at all -- vmsgtu
    // and vmsgt exist only against a scalar or an immediate, because the
    // vector-vector case is covered by reversing the operands of vmslt.

    // evidence_locator:      RVV v1.0 §19 (row 010001 x OPIVX = vmadc); §11.4; §5.2
    // restated from decode_ari_spec.coral_map_vmadc_vx (lifted 2026-08-07 per ruling)
    rvvcore_decode_map_vmadc_vx: assert property (@(posedge clk)
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst_valid &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[88:87] == 2'b10 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[69:67] == 3'b100 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[86:81] == 6'b010001 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd_valid
            |-> u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[41:39] == 3'd1 &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[44:42] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 010011 x OPIVX = vmsbc); §11.4; §5.2
    // restated from decode_ari_spec.coral_map_vmsbc_vx (lifted 2026-08-07 per ruling)
    rvvcore_decode_map_vmsbc_vx: assert property (@(posedge clk)
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst_valid &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[88:87] == 2'b10 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[69:67] == 3'b100 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[86:81] == 6'b010011 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd_valid
            |-> u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[41:39] == 3'd1 &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[44:42] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 011000 x OPIVX = vmseq); §11.8; §5.2
    // restated from decode_ari_spec.coral_map_vmseq_vx (lifted 2026-08-07 per ruling)
    rvvcore_decode_map_vmseq_vx: assert property (@(posedge clk)
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst_valid &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[88:87] == 2'b10 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[69:67] == 3'b100 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[86:81] == 6'b011000 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd_valid
            |-> u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[41:39] == 3'd1 &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[44:42] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 011001 x OPIVX = vmsne); §11.8; §5.2
    // restated from decode_ari_spec.coral_map_vmsne_vx (lifted 2026-08-07 per ruling)
    rvvcore_decode_map_vmsne_vx: assert property (@(posedge clk)
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst_valid &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[88:87] == 2'b10 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[69:67] == 3'b100 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[86:81] == 6'b011001 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd_valid
            |-> u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[41:39] == 3'd1 &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[44:42] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 011010 x OPIVX = vmsltu); §11.8; §5.2
    // restated from decode_ari_spec.coral_map_vmsltu_vx (lifted 2026-08-07 per ruling)
    rvvcore_decode_map_vmsltu_vx: assert property (@(posedge clk)
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst_valid &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[88:87] == 2'b10 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[69:67] == 3'b100 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[86:81] == 6'b011010 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd_valid
            |-> u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[41:39] == 3'd1 &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[44:42] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 011011 x OPIVX = vmslt); §11.8; §5.2
    // restated from decode_ari_spec.coral_map_vmslt_vx (lifted 2026-08-07 per ruling)
    rvvcore_decode_map_vmslt_vx: assert property (@(posedge clk)
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst_valid &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[88:87] == 2'b10 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[69:67] == 3'b100 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[86:81] == 6'b011011 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd_valid
            |-> u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[41:39] == 3'd1 &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[44:42] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 011100 x OPIVX = vmsleu); §11.8; §5.2
    // restated from decode_ari_spec.coral_map_vmsleu_vx (lifted 2026-08-07 per ruling)
    rvvcore_decode_map_vmsleu_vx: assert property (@(posedge clk)
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst_valid &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[88:87] == 2'b10 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[69:67] == 3'b100 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[86:81] == 6'b011100 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd_valid
            |-> u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[41:39] == 3'd1 &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[44:42] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 011101 x OPIVX = vmsle); §11.8; §5.2
    // restated from decode_ari_spec.coral_map_vmsle_vx (lifted 2026-08-07 per ruling)
    rvvcore_decode_map_vmsle_vx: assert property (@(posedge clk)
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst_valid &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[88:87] == 2'b10 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[69:67] == 3'b100 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[86:81] == 6'b011101 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd_valid
            |-> u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[41:39] == 3'd1 &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[44:42] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 011110 x OPIVX = vmsgtu); §11.8; §5.2
    // restated from decode_ari_spec.coral_map_vmsgtu_vx (lifted 2026-08-07 per ruling)
    rvvcore_decode_map_vmsgtu_vx: assert property (@(posedge clk)
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst_valid &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[88:87] == 2'b10 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[69:67] == 3'b100 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[86:81] == 6'b011110 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd_valid
            |-> u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[41:39] == 3'd1 &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[44:42] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 011111 x OPIVX = vmsgt); §11.8; §5.2
    // restated from decode_ari_spec.coral_map_vmsgt_vx (lifted 2026-08-07 per ruling)
    rvvcore_decode_map_vmsgt_vx: assert property (@(posedge clk)
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst_valid &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[88:87] == 2'b10 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[69:67] == 3'b100 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[86:81] == 6'b011111 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd_valid
            |-> u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[41:39] == 3'd1 &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[44:42] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2));

    // narrowing rows: vs2 at 2*SEW, vd at SEW (§5.2's narrowing sentence).

    // evidence_locator:      RVV v1.0 §19 (row 101100 x OPIVX = vnsrl); §11.7; §5.2
    // restated from decode_ari_spec.coral_map_vnsrl_vx (lifted 2026-08-07 per ruling)
    rvvcore_decode_map_vnsrl_vx: assert property (@(posedge clk)
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst_valid &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[88:87] == 2'b10 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[69:67] == 3'b100 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[86:81] == 6'b101100 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd_valid
            |-> u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[41:39] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2) &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[44:42] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd3));

    // evidence_locator:      RVV v1.0 §19 (row 101101 x OPIVX = vnsra); §11.7; §5.2
    // restated from decode_ari_spec.coral_map_vnsra_vx (lifted 2026-08-07 per ruling)
    rvvcore_decode_map_vnsra_vx: assert property (@(posedge clk)
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst_valid &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[88:87] == 2'b10 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[69:67] == 3'b100 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[86:81] == 6'b101101 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd_valid
            |-> u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[41:39] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2) &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[44:42] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd3));

    // evidence_locator:      RVV v1.0 §19 (row 101110 x OPIVX = vnclipu); §12.5; §5.2
    // restated from decode_ari_spec.coral_map_vnclipu_vx (lifted 2026-08-07 per ruling)
    rvvcore_decode_map_vnclipu_vx: assert property (@(posedge clk)
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst_valid &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[88:87] == 2'b10 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[69:67] == 3'b100 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[86:81] == 6'b101110 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd_valid
            |-> u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[41:39] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2) &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[44:42] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd3));

    // evidence_locator:      RVV v1.0 §19 (row 101111 x OPIVX = vnclip); §12.5; §5.2
    // restated from decode_ari_spec.coral_map_vnclip_vx (lifted 2026-08-07 per ruling)
    rvvcore_decode_map_vnclip_vx: assert property (@(posedge clk)
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst_valid &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[88:87] == 2'b10 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[69:67] == 3'b100 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[86:81] == 6'b101111 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd_valid
            |-> u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[41:39] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2) &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[44:42] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd3));

    // ---- OPIVI COLUMN (funct3 = 3'b011), twenty-nine occupied cells -------
    //
    // Added 2026-08-02 (PLAN-1f). Here the second source is a five-bit
    // immediate carried in the instruction word itself (§5, and the field is
    // `inst[74:70]' by this file's header derivation). An immediate is not a
    // register and has no element width at all, so as in the OPIVX column
    // `eew_vs1' is left unstated -- with even less room for doubt, since there
    // is no register for it to describe.
    //
    // This column is SHORTER than the other two, and the gaps are the point:
    // vsub, vminu/vmin/vmaxu/vmax, vsbc/vmsbc, vmsltu/vmslt, vssubu/vssub and
    // vsmul have no immediate form. Those blanks are the reserved family's
    // business, not this one; one of them is already written as
    // `coral_reserved_vsub_vi_quiet' below.

    // single-width rows: vd and vs2 at SEW.

    // evidence_locator:      RVV v1.0 §19 (row 000000 x OPIVI = vadd); §11.1; §5.2
    // restated from decode_ari_spec.coral_map_vadd_vi (lifted 2026-08-07 per ruling)
    rvvcore_decode_map_vadd_vi: assert property (@(posedge clk)
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst_valid &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[88:87] == 2'b10 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[69:67] == 3'b011 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[86:81] == 6'b000000 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd_valid
            |-> u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[41:39] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2) &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[44:42] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 000011 x OPIVI = vrsub); §11.1; §5.2
    // restated from decode_ari_spec.coral_map_vrsub_vi (lifted 2026-08-07 per ruling)
    rvvcore_decode_map_vrsub_vi: assert property (@(posedge clk)
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst_valid &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[88:87] == 2'b10 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[69:67] == 3'b011 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[86:81] == 6'b000011 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd_valid
            |-> u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[41:39] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2) &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[44:42] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 001001 x OPIVI = vand); §11.5; §5.2
    // restated from decode_ari_spec.coral_map_vand_vi (lifted 2026-08-07 per ruling)
    rvvcore_decode_map_vand_vi: assert property (@(posedge clk)
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst_valid &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[88:87] == 2'b10 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[69:67] == 3'b011 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[86:81] == 6'b001001 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd_valid
            |-> u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[41:39] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2) &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[44:42] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 001010 x OPIVI = vor); §11.5; §5.2
    // restated from decode_ari_spec.coral_map_vor_vi (lifted 2026-08-07 per ruling)
    rvvcore_decode_map_vor_vi: assert property (@(posedge clk)
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst_valid &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[88:87] == 2'b10 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[69:67] == 3'b011 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[86:81] == 6'b001010 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd_valid
            |-> u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[41:39] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2) &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[44:42] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 001011 x OPIVI = vxor); §11.5; §5.2
    // restated from decode_ari_spec.coral_map_vxor_vi (lifted 2026-08-07 per ruling)
    rvvcore_decode_map_vxor_vi: assert property (@(posedge clk)
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst_valid &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[88:87] == 2'b10 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[69:67] == 3'b011 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[86:81] == 6'b001011 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd_valid
            |-> u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[41:39] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2) &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[44:42] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 010000 x OPIVI = vadc); §11.4; §5.2
    // restated from decode_ari_spec.coral_map_vadc_vi (lifted 2026-08-07 per ruling)
    rvvcore_decode_map_vadc_vi: assert property (@(posedge clk)
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst_valid &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[88:87] == 2'b10 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[69:67] == 3'b011 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[86:81] == 6'b010000 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd_valid
            |-> u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[41:39] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2) &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[44:42] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 100000 x OPIVI = vsaddu); §12.1; §5.2
    // restated from decode_ari_spec.coral_map_vsaddu_vi (lifted 2026-08-07 per ruling)
    rvvcore_decode_map_vsaddu_vi: assert property (@(posedge clk)
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst_valid &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[88:87] == 2'b10 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[69:67] == 3'b011 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[86:81] == 6'b100000 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd_valid
            |-> u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[41:39] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2) &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[44:42] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 100001 x OPIVI = vsadd); §12.1; §5.2
    // restated from decode_ari_spec.coral_map_vsadd_vi (lifted 2026-08-07 per ruling)
    rvvcore_decode_map_vsadd_vi: assert property (@(posedge clk)
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst_valid &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[88:87] == 2'b10 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[69:67] == 3'b011 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[86:81] == 6'b100001 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd_valid
            |-> u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[41:39] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2) &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[44:42] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 100101 x OPIVI = vsll); §11.6; §5.2
    // restated from decode_ari_spec.coral_map_vsll_vi (lifted 2026-08-07 per ruling)
    rvvcore_decode_map_vsll_vi: assert property (@(posedge clk)
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst_valid &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[88:87] == 2'b10 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[69:67] == 3'b011 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[86:81] == 6'b100101 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd_valid
            |-> u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[41:39] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2) &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[44:42] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 101000 x OPIVI = vsrl); §11.6; §5.2
    // restated from decode_ari_spec.coral_map_vsrl_vi (lifted 2026-08-07 per ruling)
    rvvcore_decode_map_vsrl_vi: assert property (@(posedge clk)
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst_valid &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[88:87] == 2'b10 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[69:67] == 3'b011 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[86:81] == 6'b101000 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd_valid
            |-> u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[41:39] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2) &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[44:42] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 101001 x OPIVI = vsra); §11.6; §5.2
    // restated from decode_ari_spec.coral_map_vsra_vi (lifted 2026-08-07 per ruling)
    rvvcore_decode_map_vsra_vi: assert property (@(posedge clk)
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst_valid &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[88:87] == 2'b10 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[69:67] == 3'b011 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[86:81] == 6'b101001 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd_valid
            |-> u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[41:39] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2) &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[44:42] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 101010 x OPIVI = vssrl); §12.4; §5.2
    // restated from decode_ari_spec.coral_map_vssrl_vi (lifted 2026-08-07 per ruling)
    rvvcore_decode_map_vssrl_vi: assert property (@(posedge clk)
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst_valid &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[88:87] == 2'b10 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[69:67] == 3'b011 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[86:81] == 6'b101010 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd_valid
            |-> u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[41:39] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2) &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[44:42] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 101011 x OPIVI = vssra); §12.4; §5.2
    // restated from decode_ari_spec.coral_map_vssra_vi (lifted 2026-08-07 per ruling)
    rvvcore_decode_map_vssra_vi: assert property (@(posedge clk)
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst_valid &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[88:87] == 2'b10 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[69:67] == 3'b011 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[86:81] == 6'b101011 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd_valid
            |-> u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[41:39] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2) &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[44:42] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2));

    // permutation rows with an immediate index or offset. The last of them is
    // the one cell of this whole table where the immediate is not an operand
    // at all: §16.6 gives funct6 100111 an OPIVI meaning that is a DIFFERENT
    // INSTRUCTION from the vsmul this row carries in the V and X columns
    // ("The instruction uses the same funct6 encoding as the vsmul instruction
    // but with an immediate operand"), and simm[2:0] encodes NREG. Its width
    // rule is stated outright -- "The instructions operate as if EEW=SEW,
    // EMUL = NREG" -- so vd and vs2 are both at SEW and neither is at 2*SEW,
    // which is precisely what a decoder sharing the vsmul arm would get wrong.

    // evidence_locator:      RVV v1.0 §19 (row 001100 x OPIVI = vrgather); §16.4; §5.2
    // restated from decode_ari_spec.coral_map_vrgather_vi (lifted 2026-08-07 per ruling)
    rvvcore_decode_map_vrgather_vi: assert property (@(posedge clk)
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst_valid &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[88:87] == 2'b10 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[69:67] == 3'b011 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[86:81] == 6'b001100 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd_valid
            |-> u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[41:39] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2) &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[44:42] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 001110 x OPIVI = vslideup); §16.3.1; §5.2
    // restated from decode_ari_spec.coral_map_vslideup_vi (lifted 2026-08-07 per ruling)
    rvvcore_decode_map_vslideup_vi: assert property (@(posedge clk)
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst_valid &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[88:87] == 2'b10 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[69:67] == 3'b011 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[86:81] == 6'b001110 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd_valid
            |-> u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[41:39] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2) &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[44:42] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 001111 x OPIVI = vslidedown); §16.3.2; §5.2
    // restated from decode_ari_spec.coral_map_vslidedown_vi (lifted 2026-08-07 per ruling)
    rvvcore_decode_map_vslidedown_vi: assert property (@(posedge clk)
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst_valid &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[88:87] == 2'b10 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[69:67] == 3'b011 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[86:81] == 6'b001111 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd_valid
            |-> u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[41:39] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2) &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[44:42] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 100111 x OPIVI = vmv<nr>r); §16.6
    // restated from decode_ari_spec.coral_map_vmvnrr_vi (lifted 2026-08-07 per ruling)
    rvvcore_decode_map_vmvnrr_vi: assert property (@(posedge clk)
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst_valid &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[88:87] == 2'b10 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[69:67] == 3'b011 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[86:81] == 6'b100111 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd_valid
            |-> u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[41:39] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2) &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[44:42] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2));

    // vmerge.vim / vmv.v.i: two instructions under one vm bit, destination
    // only, for the reason given in the V and X columns.

    // evidence_locator:      RVV v1.0 §19 (row 010111 x OPIVI = vmerge/vmv); §11.15; §11.16; §5.2
    // restated from decode_ari_spec.coral_map_vmerge_vmv_vi (lifted 2026-08-07 per ruling)
    rvvcore_decode_map_vmerge_vmv_vi: assert property (@(posedge clk)
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst_valid &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[88:87] == 2'b10 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[69:67] == 3'b011 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[86:81] == 6'b010111 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd_valid
            |-> u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[41:39] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2));

    // mask-destination rows: vd at EEW=1, vs2 at SEW.

    // evidence_locator:      RVV v1.0 §19 (row 010001 x OPIVI = vmadc); §11.4; §5.2
    // restated from decode_ari_spec.coral_map_vmadc_vi (lifted 2026-08-07 per ruling)
    rvvcore_decode_map_vmadc_vi: assert property (@(posedge clk)
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst_valid &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[88:87] == 2'b10 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[69:67] == 3'b011 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[86:81] == 6'b010001 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd_valid
            |-> u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[41:39] == 3'd1 &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[44:42] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 011000 x OPIVI = vmseq); §11.8; §5.2
    // restated from decode_ari_spec.coral_map_vmseq_vi (lifted 2026-08-07 per ruling)
    rvvcore_decode_map_vmseq_vi: assert property (@(posedge clk)
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst_valid &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[88:87] == 2'b10 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[69:67] == 3'b011 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[86:81] == 6'b011000 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd_valid
            |-> u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[41:39] == 3'd1 &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[44:42] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 011001 x OPIVI = vmsne); §11.8; §5.2
    // restated from decode_ari_spec.coral_map_vmsne_vi (lifted 2026-08-07 per ruling)
    rvvcore_decode_map_vmsne_vi: assert property (@(posedge clk)
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst_valid &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[88:87] == 2'b10 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[69:67] == 3'b011 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[86:81] == 6'b011001 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd_valid
            |-> u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[41:39] == 3'd1 &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[44:42] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 011100 x OPIVI = vmsleu); §11.8; §5.2
    // restated from decode_ari_spec.coral_map_vmsleu_vi (lifted 2026-08-07 per ruling)
    rvvcore_decode_map_vmsleu_vi: assert property (@(posedge clk)
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst_valid &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[88:87] == 2'b10 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[69:67] == 3'b011 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[86:81] == 6'b011100 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd_valid
            |-> u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[41:39] == 3'd1 &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[44:42] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 011101 x OPIVI = vmsle); §11.8; §5.2
    // restated from decode_ari_spec.coral_map_vmsle_vi (lifted 2026-08-07 per ruling)
    rvvcore_decode_map_vmsle_vi: assert property (@(posedge clk)
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst_valid &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[88:87] == 2'b10 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[69:67] == 3'b011 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[86:81] == 6'b011101 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd_valid
            |-> u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[41:39] == 3'd1 &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[44:42] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 011110 x OPIVI = vmsgtu); §11.8; §5.2
    // restated from decode_ari_spec.coral_map_vmsgtu_vi (lifted 2026-08-07 per ruling)
    rvvcore_decode_map_vmsgtu_vi: assert property (@(posedge clk)
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst_valid &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[88:87] == 2'b10 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[69:67] == 3'b011 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[86:81] == 6'b011110 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd_valid
            |-> u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[41:39] == 3'd1 &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[44:42] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 011111 x OPIVI = vmsgt); §11.8; §5.2
    // restated from decode_ari_spec.coral_map_vmsgt_vi (lifted 2026-08-07 per ruling)
    rvvcore_decode_map_vmsgt_vi: assert property (@(posedge clk)
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst_valid &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[88:87] == 2'b10 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[69:67] == 3'b011 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[86:81] == 6'b011111 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd_valid
            |-> u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[41:39] == 3'd1 &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[44:42] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2));

    // narrowing rows: vs2 at 2*SEW, vd at SEW.

    // evidence_locator:      RVV v1.0 §19 (row 101100 x OPIVI = vnsrl); §11.7; §5.2
    // restated from decode_ari_spec.coral_map_vnsrl_vi (lifted 2026-08-07 per ruling)
    rvvcore_decode_map_vnsrl_vi: assert property (@(posedge clk)
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst_valid &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[88:87] == 2'b10 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[69:67] == 3'b011 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[86:81] == 6'b101100 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd_valid
            |-> u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[41:39] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2) &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[44:42] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd3));

    // evidence_locator:      RVV v1.0 §19 (row 101101 x OPIVI = vnsra); §11.7; §5.2
    // restated from decode_ari_spec.coral_map_vnsra_vi (lifted 2026-08-07 per ruling)
    rvvcore_decode_map_vnsra_vi: assert property (@(posedge clk)
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst_valid &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[88:87] == 2'b10 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[69:67] == 3'b011 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[86:81] == 6'b101101 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd_valid
            |-> u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[41:39] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2) &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[44:42] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd3));

    // evidence_locator:      RVV v1.0 §19 (row 101110 x OPIVI = vnclipu); §12.5; §5.2
    // restated from decode_ari_spec.coral_map_vnclipu_vi (lifted 2026-08-07 per ruling)
    rvvcore_decode_map_vnclipu_vi: assert property (@(posedge clk)
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst_valid &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[88:87] == 2'b10 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[69:67] == 3'b011 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[86:81] == 6'b101110 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd_valid
            |-> u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[41:39] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2) &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[44:42] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd3));

    // evidence_locator:      RVV v1.0 §19 (row 101111 x OPIVI = vnclip); §12.5; §5.2
    // restated from decode_ari_spec.coral_map_vnclip_vi (lifted 2026-08-07 per ruling)
    rvvcore_decode_map_vnclip_vi: assert property (@(posedge clk)
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst_valid &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[88:87] == 2'b10 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[69:67] == 3'b011 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[86:81] == 6'b101111 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd_valid
            |-> u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[41:39] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2) &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[44:42] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd3));

    // ---- OPMVV COLUMN (funct3 = 3'b010), fifty occupied cells, forty-eight
    // ---- written and two left in the ledger ------------------------------
    //
    // Added 2026-08-02 (PLAN-1f). This is the column where `eew_vs1' comes
    // back: §5 gives OPMVV a vector second source, so all three declared width
    // fields have a clause to answer to, and this column is the only one of
    // the five in which a decoder can get `eew_vs1' wrong.
    //
    // It is also where the standard stops being a single table. Three of its
    // rows are not instructions but ENCODING SPACES -- §19's Tables 21, 22 and
    // 27 -- in which the vs1 field selects among several instructions that do
    // not agree about their operand widths, and one row is a mask-consuming
    // permutation. Each is handled below on its own clause, and where the
    // members of a row disagree the entry states only what the WHOLE ROW
    // fixes, exactly as `coral_map_vmerge_vmv' does in the OPIVV column. Where
    // a row fixes nothing at all, no entry is written and the reason is
    // recorded instead; the two such cells are named at their rows below and
    // in `docs/benchmark-coverage.md'. Nothing in this column is analogised
    // from a neighbouring row.

    // Single-width reductions. §14.1, first sentence: "All operands and results
    // of single-width reduction instructions have the same SEW width." The
    // scalar accumulator lives in vs1[0] and the result in vd[0], but both are
    // SEW-wide elements of vector registers, so all three fields are named --
    // and the accumulator's width is exactly what the widening reductions in
    // the OPIVV column change, which is why stating it here is not redundant.

    // evidence_locator:      RVV v1.0 §19 (row 000000 x OPMVV = vredsum); §14.1; §5.2
    // restated from decode_ari_spec.coral_map_vredsum_mvv (lifted 2026-08-07 per ruling)
    rvvcore_decode_map_vredsum_mvv: assert property (@(posedge clk)
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst_valid &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[88:87] == 2'b10 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[69:67] == 3'b010 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[86:81] == 6'b000000 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd_valid
            |-> u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[41:39] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2) &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[44:42] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2) &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[47:45] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 000001 x OPMVV = vredand); §14.1; §5.2
    // restated from decode_ari_spec.coral_map_vredand_mvv (lifted 2026-08-07 per ruling)
    rvvcore_decode_map_vredand_mvv: assert property (@(posedge clk)
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst_valid &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[88:87] == 2'b10 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[69:67] == 3'b010 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[86:81] == 6'b000001 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd_valid
            |-> u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[41:39] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2) &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[44:42] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2) &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[47:45] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 000010 x OPMVV = vredor); §14.1; §5.2
    // restated from decode_ari_spec.coral_map_vredor_mvv (lifted 2026-08-07 per ruling)
    rvvcore_decode_map_vredor_mvv: assert property (@(posedge clk)
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst_valid &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[88:87] == 2'b10 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[69:67] == 3'b010 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[86:81] == 6'b000010 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd_valid
            |-> u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[41:39] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2) &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[44:42] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2) &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[47:45] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 000011 x OPMVV = vredxor); §14.1; §5.2
    // restated from decode_ari_spec.coral_map_vredxor_mvv (lifted 2026-08-07 per ruling)
    rvvcore_decode_map_vredxor_mvv: assert property (@(posedge clk)
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst_valid &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[88:87] == 2'b10 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[69:67] == 3'b010 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[86:81] == 6'b000011 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd_valid
            |-> u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[41:39] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2) &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[44:42] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2) &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[47:45] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 000100 x OPMVV = vredminu); §14.1; §5.2
    // restated from decode_ari_spec.coral_map_vredminu_mvv (lifted 2026-08-07 per ruling)
    rvvcore_decode_map_vredminu_mvv: assert property (@(posedge clk)
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst_valid &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[88:87] == 2'b10 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[69:67] == 3'b010 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[86:81] == 6'b000100 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd_valid
            |-> u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[41:39] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2) &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[44:42] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2) &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[47:45] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 000101 x OPMVV = vredmin); §14.1; §5.2
    // restated from decode_ari_spec.coral_map_vredmin_mvv (lifted 2026-08-07 per ruling)
    rvvcore_decode_map_vredmin_mvv: assert property (@(posedge clk)
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst_valid &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[88:87] == 2'b10 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[69:67] == 3'b010 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[86:81] == 6'b000101 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd_valid
            |-> u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[41:39] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2) &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[44:42] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2) &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[47:45] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 000110 x OPMVV = vredmaxu); §14.1; §5.2
    // restated from decode_ari_spec.coral_map_vredmaxu_mvv (lifted 2026-08-07 per ruling)
    rvvcore_decode_map_vredmaxu_mvv: assert property (@(posedge clk)
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst_valid &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[88:87] == 2'b10 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[69:67] == 3'b010 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[86:81] == 6'b000110 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd_valid
            |-> u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[41:39] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2) &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[44:42] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2) &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[47:45] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 000111 x OPMVV = vredmax); §14.1; §5.2
    // restated from decode_ari_spec.coral_map_vredmax_mvv (lifted 2026-08-07 per ruling)
    rvvcore_decode_map_vredmax_mvv: assert property (@(posedge clk)
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst_valid &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[88:87] == 2'b10 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[69:67] == 3'b010 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[86:81] == 6'b000111 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd_valid
            |-> u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[41:39] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2) &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[44:42] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2) &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[47:45] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2));

    // Averaging add/subtract, vector-vector form. §12.2 shifts the result
    // right by one and rounds it; nothing widens, so §5.2's default stands for
    // all three operands.

    // evidence_locator:      RVV v1.0 §19 (row 001000 x OPMVV = vaaddu); §12.2; §5.2
    // restated from decode_ari_spec.coral_map_vaaddu_mvv (lifted 2026-08-07 per ruling)
    rvvcore_decode_map_vaaddu_mvv: assert property (@(posedge clk)
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst_valid &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[88:87] == 2'b10 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[69:67] == 3'b010 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[86:81] == 6'b001000 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd_valid
            |-> u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[41:39] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2) &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[44:42] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2) &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[47:45] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 001001 x OPMVV = vaadd); §12.2; §5.2
    // restated from decode_ari_spec.coral_map_vaadd_mvv (lifted 2026-08-07 per ruling)
    rvvcore_decode_map_vaadd_mvv: assert property (@(posedge clk)
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst_valid &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[88:87] == 2'b10 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[69:67] == 3'b010 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[86:81] == 6'b001001 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd_valid
            |-> u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[41:39] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2) &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[44:42] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2) &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[47:45] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 001010 x OPMVV = vasubu); §12.2; §5.2
    // restated from decode_ari_spec.coral_map_vasubu_mvv (lifted 2026-08-07 per ruling)
    rvvcore_decode_map_vasubu_mvv: assert property (@(posedge clk)
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst_valid &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[88:87] == 2'b10 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[69:67] == 3'b010 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[86:81] == 6'b001010 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd_valid
            |-> u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[41:39] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2) &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[44:42] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2) &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[47:45] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 001011 x OPMVV = vasub); §12.2; §5.2
    // restated from decode_ari_spec.coral_map_vasub_mvv (lifted 2026-08-07 per ruling)
    rvvcore_decode_map_vasub_mvv: assert property (@(posedge clk)
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst_valid &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[88:87] == 2'b10 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[69:67] == 3'b010 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[86:81] == 6'b001011 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd_valid
            |-> u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[41:39] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2) &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[44:42] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2) &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[47:45] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2));

    // ROW 010000 x OPMVV = VWXUNARY0: NO ENTRY WRITTEN, and this is the
    // decision the round was most at risk of fudging. §19 Table 21 puts three
    // instructions in this cell, selected by vs1: vmv.x.s (vs1=00000),
    // vcpop.m (10000) and vfirst.m (10001). All three write a SCALAR x
    // register, so there is no vector destination for a clause to give a
    // width to -- `eew_vd' is not a field the standard speaks about here at
    // all. And their sources disagree: §16.1 makes vmv.x.s read "a single
    // SEW-wide element from index 0 of the source vector register", while
    // §15.2 and §15.3 make vs2 of vcpop.m and vfirst.m "a single vector
    // register holding mask register values", i.e. EEW=1 by §5.2. No width
    // field is common to the row, so a row-level entry would have to pick one
    // member and pretend it is the cell. Splitting the cell on vs1 is barred
    // by this family's own near-duplicate rule (one entry per cell), so the
    // cell is left in the ledger with this reason rather than filled.
    //
    // ROW 010010 x OPMVV = VXUNARY0: the destination only. §19 Table 22 puts
    // the six vzext/vsext forms in this cell, and §11.3 fixes their source
    // width per form -- "The EEW of the source is 1/2, 1/4, or 1/8 of SEW" --
    // so `eew_vs2' is not a property of the row. The same clause's next
    // sentence IS: "The destination has EEW equal to SEW and EMUL equal to
    // LMUL", true of all six. So one field is stated and the other is not,
    // for the same reason `coral_map_vmerge_vmv' names only vd.

    // evidence_locator:      RVV v1.0 §19 (row 010010 x OPMVV = VXUNARY0); §11.3; §5.2
    // restated from decode_ari_spec.coral_map_vxunary0_mvv (lifted 2026-08-07 per ruling)
    rvvcore_decode_map_vxunary0_mvv: assert property (@(posedge clk)
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst_valid &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[88:87] == 2'b10 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[69:67] == 3'b010 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[86:81] == 6'b010010 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd_valid
            |-> u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[41:39] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2));

    // ROW 010100 x OPMVV = VMUNARY0: NO ENTRY WRITTEN. §19 Table 27 puts five
    // instructions in this cell and they disagree on BOTH surviving fields.
    // vmsbf.m/vmsof.m/vmsif.m (§15.4-§15.6) write a mask and read a mask, so
    // vd and vs2 are at EEW=1; viota.m (§15.8) reads a mask but writes a
    // prefix sum into SEW-wide elements ("The result value is zero-extended to
    // fill the destination element if SEW is wider than the result"); vid.v
    // (§15.9) writes SEW-wide elements and has no source operand at all -- its
    // "vs2 field must be set to v0, otherwise the encoding is reserved". A
    // row-level claim about vd would contradict three members or two, and a
    // row-level claim about vs2 would describe an operand vid.v does not
    // have. Left in the ledger with this reason.

    // Vector compress. §16.5: "The vector mask register specified by vs1
    // indicates which of the first vl elements of vector register group vs2
    // should be extracted" -- so vs1 is a MASK, EEW=1 by §5.2, while the data
    // in vs2 and vd stay at §5.2's default. This is the one cell in the whole
    // five-column table whose three operands take three different roles, and
    // the only OPMVV cell where `eew_vs1' differs from `eew_vs2'.

    // evidence_locator:      RVV v1.0 §19 (row 010111 x OPMVV = vcompress); §16.5; §5.2
    // restated from decode_ari_spec.coral_map_vcompress_mvv (lifted 2026-08-07 per ruling)
    rvvcore_decode_map_vcompress_mvv: assert property (@(posedge clk)
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst_valid &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[88:87] == 2'b10 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[69:67] == 3'b010 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[86:81] == 6'b010111 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd_valid
            |-> u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[41:39] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2) &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[44:42] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2) &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[47:45] == 3'd1);

    // Mask-register logical operations, all eight of them. §15.1: "Vector
    // mask-register logical operations operate on mask registers. Each element
    // in a mask register is a single bit, so these instructions all operate on
    // single vector registers regardless of the setting of the vlmul field in
    // vtype." Every operand and the result is a mask, so all three fields are
    // EEW=1 (§5.2) -- the only rows in this file where `eew_vs1' is a constant
    // independent of `sew'. A decoder that gave these SEW-wide operands would
    // read vlmul registers where the clause says one.
    //
    // §19 prints the pre-rename mnemonics `vmandnot' and `vmornot'; §15.1
    // renames them `vmandn.mm' and `vmorn.mm' and keeps the old spellings as
    // aliases. The labels below follow §19 so that a reader re-deriving the
    // column from the printed table finds the same names.

    // evidence_locator:      RVV v1.0 §19 (row 011000 x OPMVV = vmandnot); §15.1; §5.2
    // restated from decode_ari_spec.coral_map_vmandnot_mvv (lifted 2026-08-07 per ruling)
    rvvcore_decode_map_vmandnot_mvv: assert property (@(posedge clk)
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst_valid &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[88:87] == 2'b10 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[69:67] == 3'b010 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[86:81] == 6'b011000 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd_valid
            |-> u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[41:39] == 3'd1 &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[44:42] == 3'd1 &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[47:45] == 3'd1);

    // evidence_locator:      RVV v1.0 §19 (row 011001 x OPMVV = vmand); §15.1; §5.2
    // restated from decode_ari_spec.coral_map_vmand_mvv (lifted 2026-08-07 per ruling)
    rvvcore_decode_map_vmand_mvv: assert property (@(posedge clk)
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst_valid &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[88:87] == 2'b10 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[69:67] == 3'b010 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[86:81] == 6'b011001 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd_valid
            |-> u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[41:39] == 3'd1 &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[44:42] == 3'd1 &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[47:45] == 3'd1);

    // evidence_locator:      RVV v1.0 §19 (row 011010 x OPMVV = vmor); §15.1; §5.2
    // restated from decode_ari_spec.coral_map_vmor_mvv (lifted 2026-08-07 per ruling)
    rvvcore_decode_map_vmor_mvv: assert property (@(posedge clk)
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst_valid &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[88:87] == 2'b10 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[69:67] == 3'b010 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[86:81] == 6'b011010 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd_valid
            |-> u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[41:39] == 3'd1 &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[44:42] == 3'd1 &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[47:45] == 3'd1);

    // evidence_locator:      RVV v1.0 §19 (row 011011 x OPMVV = vmxor); §15.1; §5.2
    // restated from decode_ari_spec.coral_map_vmxor_mvv (lifted 2026-08-07 per ruling)
    rvvcore_decode_map_vmxor_mvv: assert property (@(posedge clk)
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst_valid &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[88:87] == 2'b10 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[69:67] == 3'b010 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[86:81] == 6'b011011 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd_valid
            |-> u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[41:39] == 3'd1 &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[44:42] == 3'd1 &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[47:45] == 3'd1);

    // evidence_locator:      RVV v1.0 §19 (row 011100 x OPMVV = vmornot); §15.1; §5.2
    // restated from decode_ari_spec.coral_map_vmornot_mvv (lifted 2026-08-07 per ruling)
    rvvcore_decode_map_vmornot_mvv: assert property (@(posedge clk)
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst_valid &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[88:87] == 2'b10 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[69:67] == 3'b010 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[86:81] == 6'b011100 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd_valid
            |-> u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[41:39] == 3'd1 &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[44:42] == 3'd1 &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[47:45] == 3'd1);

    // evidence_locator:      RVV v1.0 §19 (row 011101 x OPMVV = vmnand); §15.1; §5.2
    // restated from decode_ari_spec.coral_map_vmnand_mvv (lifted 2026-08-07 per ruling)
    rvvcore_decode_map_vmnand_mvv: assert property (@(posedge clk)
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst_valid &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[88:87] == 2'b10 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[69:67] == 3'b010 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[86:81] == 6'b011101 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd_valid
            |-> u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[41:39] == 3'd1 &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[44:42] == 3'd1 &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[47:45] == 3'd1);

    // evidence_locator:      RVV v1.0 §19 (row 011110 x OPMVV = vmnor); §15.1; §5.2
    // restated from decode_ari_spec.coral_map_vmnor_mvv (lifted 2026-08-07 per ruling)
    rvvcore_decode_map_vmnor_mvv: assert property (@(posedge clk)
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst_valid &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[88:87] == 2'b10 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[69:67] == 3'b010 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[86:81] == 6'b011110 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd_valid
            |-> u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[41:39] == 3'd1 &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[44:42] == 3'd1 &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[47:45] == 3'd1);

    // evidence_locator:      RVV v1.0 §19 (row 011111 x OPMVV = vmxnor); §15.1; §5.2
    // restated from decode_ari_spec.coral_map_vmxnor_mvv (lifted 2026-08-07 per ruling)
    rvvcore_decode_map_vmxnor_mvv: assert property (@(posedge clk)
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst_valid &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[88:87] == 2'b10 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[69:67] == 3'b010 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[86:81] == 6'b011111 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd_valid
            |-> u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[41:39] == 3'd1 &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[44:42] == 3'd1 &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[47:45] == 3'd1);

    // Integer divide (§11.11) and single-width multiply (§11.10). Both keep
    // the result in SEW bits -- the divide "equivalent to the RISC-V standard
    // scalar integer multiply/divides", the vmulh* forms returning the high
    // half of a 2*SEW product into an SEW destination -- so §5.2's default
    // holds for all three operands. vmulh returning a HIGH HALF at SEW is the
    // trap in this group: the product is double-width, the instruction is not.

    // evidence_locator:      RVV v1.0 §19 (row 100000 x OPMVV = vdivu); §11.11; §5.2
    // restated from decode_ari_spec.coral_map_vdivu_mvv (lifted 2026-08-07 per ruling)
    rvvcore_decode_map_vdivu_mvv: assert property (@(posedge clk)
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst_valid &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[88:87] == 2'b10 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[69:67] == 3'b010 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[86:81] == 6'b100000 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd_valid
            |-> u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[41:39] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2) &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[44:42] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2) &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[47:45] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 100001 x OPMVV = vdiv); §11.11; §5.2
    // restated from decode_ari_spec.coral_map_vdiv_mvv (lifted 2026-08-07 per ruling)
    rvvcore_decode_map_vdiv_mvv: assert property (@(posedge clk)
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst_valid &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[88:87] == 2'b10 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[69:67] == 3'b010 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[86:81] == 6'b100001 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd_valid
            |-> u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[41:39] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2) &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[44:42] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2) &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[47:45] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 100010 x OPMVV = vremu); §11.11; §5.2
    // restated from decode_ari_spec.coral_map_vremu_mvv (lifted 2026-08-07 per ruling)
    rvvcore_decode_map_vremu_mvv: assert property (@(posedge clk)
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst_valid &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[88:87] == 2'b10 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[69:67] == 3'b010 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[86:81] == 6'b100010 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd_valid
            |-> u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[41:39] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2) &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[44:42] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2) &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[47:45] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 100011 x OPMVV = vrem); §11.11; §5.2
    // restated from decode_ari_spec.coral_map_vrem_mvv (lifted 2026-08-07 per ruling)
    rvvcore_decode_map_vrem_mvv: assert property (@(posedge clk)
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst_valid &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[88:87] == 2'b10 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[69:67] == 3'b010 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[86:81] == 6'b100011 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd_valid
            |-> u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[41:39] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2) &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[44:42] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2) &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[47:45] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 100100 x OPMVV = vmulhu); §11.10; §5.2
    // restated from decode_ari_spec.coral_map_vmulhu_mvv (lifted 2026-08-07 per ruling)
    rvvcore_decode_map_vmulhu_mvv: assert property (@(posedge clk)
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst_valid &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[88:87] == 2'b10 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[69:67] == 3'b010 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[86:81] == 6'b100100 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd_valid
            |-> u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[41:39] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2) &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[44:42] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2) &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[47:45] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 100101 x OPMVV = vmul); §11.10; §5.2
    // restated from decode_ari_spec.coral_map_vmul_mvv (lifted 2026-08-07 per ruling)
    rvvcore_decode_map_vmul_mvv: assert property (@(posedge clk)
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst_valid &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[88:87] == 2'b10 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[69:67] == 3'b010 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[86:81] == 6'b100101 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd_valid
            |-> u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[41:39] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2) &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[44:42] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2) &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[47:45] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 100110 x OPMVV = vmulhsu); §11.10; §5.2
    // restated from decode_ari_spec.coral_map_vmulhsu_mvv (lifted 2026-08-07 per ruling)
    rvvcore_decode_map_vmulhsu_mvv: assert property (@(posedge clk)
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst_valid &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[88:87] == 2'b10 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[69:67] == 3'b010 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[86:81] == 6'b100110 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd_valid
            |-> u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[41:39] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2) &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[44:42] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2) &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[47:45] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 100111 x OPMVV = vmulh); §11.10; §5.2
    // restated from decode_ari_spec.coral_map_vmulh_mvv (lifted 2026-08-07 per ruling)
    rvvcore_decode_map_vmulh_mvv: assert property (@(posedge clk)
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst_valid &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[88:87] == 2'b10 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[69:67] == 3'b010 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[86:81] == 6'b100111 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd_valid
            |-> u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[41:39] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2) &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[44:42] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2) &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[47:45] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2));

    // Single-width multiply-add, §11.13. These are destructive: vd is a SOURCE
    // as well as the destination, and §11.13 keeps every one of the three at
    // SEW. The row pattern is worth naming because it is the half-empty half
    // of this column -- 101000, 101010, 101100 and 101110 are blank here and
    // carry the floating-point forms in the F column.

    // evidence_locator:      RVV v1.0 §19 (row 101001 x OPMVV = vmadd); §11.13; §5.2
    // restated from decode_ari_spec.coral_map_vmadd_mvv (lifted 2026-08-07 per ruling)
    rvvcore_decode_map_vmadd_mvv: assert property (@(posedge clk)
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst_valid &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[88:87] == 2'b10 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[69:67] == 3'b010 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[86:81] == 6'b101001 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd_valid
            |-> u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[41:39] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2) &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[44:42] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2) &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[47:45] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 101011 x OPMVV = vnmsub); §11.13; §5.2
    // restated from decode_ari_spec.coral_map_vnmsub_mvv (lifted 2026-08-07 per ruling)
    rvvcore_decode_map_vnmsub_mvv: assert property (@(posedge clk)
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst_valid &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[88:87] == 2'b10 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[69:67] == 3'b010 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[86:81] == 6'b101011 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd_valid
            |-> u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[41:39] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2) &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[44:42] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2) &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[47:45] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 101101 x OPMVV = vmacc); §11.13; §5.2
    // restated from decode_ari_spec.coral_map_vmacc_mvv (lifted 2026-08-07 per ruling)
    rvvcore_decode_map_vmacc_mvv: assert property (@(posedge clk)
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst_valid &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[88:87] == 2'b10 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[69:67] == 3'b010 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[86:81] == 6'b101101 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd_valid
            |-> u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[41:39] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2) &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[44:42] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2) &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[47:45] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 101111 x OPMVV = vnmsac); §11.13; §5.2
    // restated from decode_ari_spec.coral_map_vnmsac_mvv (lifted 2026-08-07 per ruling)
    rvvcore_decode_map_vnmsac_mvv: assert property (@(posedge clk)
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst_valid &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[88:87] == 2'b10 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[69:67] == 3'b010 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[86:81] == 6'b101111 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd_valid
            |-> u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[41:39] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2) &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[44:42] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2) &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[47:45] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2));

    // Widening add/subtract, §11.2, in its "2*SEW = SEW +/- SEW" form: both
    // sources narrow, the destination double-width.

    // evidence_locator:      RVV v1.0 §19 (row 110000 x OPMVV = vwaddu); §11.2; §5.2
    // restated from decode_ari_spec.coral_map_vwaddu_mvv (lifted 2026-08-07 per ruling)
    rvvcore_decode_map_vwaddu_mvv: assert property (@(posedge clk)
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst_valid &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[88:87] == 2'b10 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[69:67] == 3'b010 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[86:81] == 6'b110000 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd_valid
            |-> u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[41:39] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd3) &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[44:42] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2) &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[47:45] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 110001 x OPMVV = vwadd); §11.2; §5.2
    // restated from decode_ari_spec.coral_map_vwadd_mvv (lifted 2026-08-07 per ruling)
    rvvcore_decode_map_vwadd_mvv: assert property (@(posedge clk)
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst_valid &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[88:87] == 2'b10 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[69:67] == 3'b010 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[86:81] == 6'b110001 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd_valid
            |-> u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[41:39] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd3) &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[44:42] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2) &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[47:45] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 110010 x OPMVV = vwsubu); §11.2; §5.2
    // restated from decode_ari_spec.coral_map_vwsubu_mvv (lifted 2026-08-07 per ruling)
    rvvcore_decode_map_vwsubu_mvv: assert property (@(posedge clk)
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst_valid &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[88:87] == 2'b10 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[69:67] == 3'b010 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[86:81] == 6'b110010 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd_valid
            |-> u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[41:39] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd3) &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[44:42] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2) &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[47:45] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 110011 x OPMVV = vwsub); §11.2; §5.2
    // restated from decode_ari_spec.coral_map_vwsub_mvv (lifted 2026-08-07 per ruling)
    rvvcore_decode_map_vwsub_mvv: assert property (@(posedge clk)
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst_valid &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[88:87] == 2'b10 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[69:67] == 3'b010 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[86:81] == 6'b110011 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd_valid
            |-> u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[41:39] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd3) &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[44:42] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2) &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[47:45] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2));

    // The `.w' forms of the same clause, "2*SEW = 2*SEW +/- SEW": the FIRST
    // source is already double-width. §11.2 writes them `vwaddu.wv vd, vs2,
    // vs1', so the wide one is vs2 and the narrow one is vs1 -- four rows that
    // differ from the four above in exactly one width field, and the single
    // most likely place for a decoder to reuse the wrong arm.

    // evidence_locator:      RVV v1.0 §19 (row 110100 x OPMVV = vwaddu.w); §11.2; §5.2
    // restated from decode_ari_spec.coral_map_vwaddu_w_mvv (lifted 2026-08-07 per ruling)
    rvvcore_decode_map_vwaddu_w_mvv: assert property (@(posedge clk)
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst_valid &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[88:87] == 2'b10 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[69:67] == 3'b010 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[86:81] == 6'b110100 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd_valid
            |-> u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[41:39] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd3) &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[44:42] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd3) &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[47:45] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 110101 x OPMVV = vwadd.w); §11.2; §5.2
    // restated from decode_ari_spec.coral_map_vwadd_w_mvv (lifted 2026-08-07 per ruling)
    rvvcore_decode_map_vwadd_w_mvv: assert property (@(posedge clk)
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst_valid &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[88:87] == 2'b10 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[69:67] == 3'b010 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[86:81] == 6'b110101 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd_valid
            |-> u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[41:39] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd3) &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[44:42] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd3) &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[47:45] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 110110 x OPMVV = vwsubu.w); §11.2; §5.2
    // restated from decode_ari_spec.coral_map_vwsubu_w_mvv (lifted 2026-08-07 per ruling)
    rvvcore_decode_map_vwsubu_w_mvv: assert property (@(posedge clk)
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst_valid &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[88:87] == 2'b10 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[69:67] == 3'b010 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[86:81] == 6'b110110 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd_valid
            |-> u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[41:39] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd3) &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[44:42] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd3) &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[47:45] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 110111 x OPMVV = vwsub.w); §11.2; §5.2
    // restated from decode_ari_spec.coral_map_vwsub_w_mvv (lifted 2026-08-07 per ruling)
    rvvcore_decode_map_vwsub_w_mvv: assert property (@(posedge clk)
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst_valid &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[88:87] == 2'b10 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[69:67] == 3'b010 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[86:81] == 6'b110111 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd_valid
            |-> u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[41:39] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd3) &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[44:42] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd3) &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[47:45] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2));

    // Widening multiply (§11.12, "return the full 2*SEW-bit product from an
    // SEW-bit*SEW-bit multiply") and widening multiply-add (§11.14, "add the
    // full 2*SEW-bit product ... to a 2*SEW-bit value and produce a 2*SEW-bit
    // result"). In the multiply-add rows vd is again a source, and it is the
    // double-width one.

    // evidence_locator:      RVV v1.0 §19 (row 111000 x OPMVV = vwmulu); §11.12; §5.2
    // restated from decode_ari_spec.coral_map_vwmulu_mvv (lifted 2026-08-07 per ruling)
    rvvcore_decode_map_vwmulu_mvv: assert property (@(posedge clk)
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst_valid &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[88:87] == 2'b10 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[69:67] == 3'b010 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[86:81] == 6'b111000 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd_valid
            |-> u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[41:39] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd3) &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[44:42] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2) &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[47:45] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 111010 x OPMVV = vwmulsu); §11.12; §5.2
    // restated from decode_ari_spec.coral_map_vwmulsu_mvv (lifted 2026-08-07 per ruling)
    rvvcore_decode_map_vwmulsu_mvv: assert property (@(posedge clk)
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst_valid &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[88:87] == 2'b10 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[69:67] == 3'b010 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[86:81] == 6'b111010 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd_valid
            |-> u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[41:39] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd3) &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[44:42] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2) &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[47:45] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 111011 x OPMVV = vwmul); §11.12; §5.2
    // restated from decode_ari_spec.coral_map_vwmul_mvv (lifted 2026-08-07 per ruling)
    rvvcore_decode_map_vwmul_mvv: assert property (@(posedge clk)
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst_valid &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[88:87] == 2'b10 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[69:67] == 3'b010 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[86:81] == 6'b111011 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd_valid
            |-> u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[41:39] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd3) &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[44:42] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2) &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[47:45] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 111100 x OPMVV = vwmaccu); §11.14; §5.2
    // restated from decode_ari_spec.coral_map_vwmaccu_mvv (lifted 2026-08-07 per ruling)
    rvvcore_decode_map_vwmaccu_mvv: assert property (@(posedge clk)
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst_valid &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[88:87] == 2'b10 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[69:67] == 3'b010 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[86:81] == 6'b111100 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd_valid
            |-> u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[41:39] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd3) &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[44:42] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2) &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[47:45] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 111101 x OPMVV = vwmacc); §11.14; §5.2
    // restated from decode_ari_spec.coral_map_vwmacc_mvv (lifted 2026-08-07 per ruling)
    rvvcore_decode_map_vwmacc_mvv: assert property (@(posedge clk)
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst_valid &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[88:87] == 2'b10 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[69:67] == 3'b010 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[86:81] == 6'b111101 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd_valid
            |-> u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[41:39] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd3) &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[44:42] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2) &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[47:45] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 111111 x OPMVV = vwmaccsu); §11.14; §5.2
    // restated from decode_ari_spec.coral_map_vwmaccsu_mvv (lifted 2026-08-07 per ruling)
    rvvcore_decode_map_vwmaccsu_mvv: assert property (@(posedge clk)
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst_valid &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[88:87] == 2'b10 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[69:67] == 3'b010 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[86:81] == 6'b111111 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd_valid
            |-> u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[41:39] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd3) &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[44:42] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2) &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[47:45] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2));

    // ---- OPMVX COLUMN (funct3 = 3'b110), thirty-four occupied cells -------
    //
    // Added 2026-08-02 (PLAN-1f). The last column, and the second in which the
    // vs1 field is an x register (§5), so `eew_vs1' is unstated throughout for
    // the reason given at the head of the OPIVX column.
    //
    // The rows are the OPMVV rows minus the eight reductions and the eight
    // mask logicals -- neither has a vector-scalar form, which is why the
    // reserved-blank family's OPMVX representative below is row 000000 -- plus
    // two rows this column has and OPMVV does not: the slide-by-one pair, and
    // §19 Table 20's VRXUNARY0.

    // Averaging add/subtract against a scalar, §12.2.

    // evidence_locator:      RVV v1.0 §19 (row 001000 x OPMVX = vaaddu); §12.2; §5.2
    // restated from decode_ari_spec.coral_map_vaaddu_mvx (lifted 2026-08-07 per ruling)
    rvvcore_decode_map_vaaddu_mvx: assert property (@(posedge clk)
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst_valid &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[88:87] == 2'b10 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[69:67] == 3'b110 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[86:81] == 6'b001000 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd_valid
            |-> u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[41:39] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2) &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[44:42] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 001001 x OPMVX = vaadd); §12.2; §5.2
    // restated from decode_ari_spec.coral_map_vaadd_mvx (lifted 2026-08-07 per ruling)
    rvvcore_decode_map_vaadd_mvx: assert property (@(posedge clk)
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst_valid &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[88:87] == 2'b10 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[69:67] == 3'b110 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[86:81] == 6'b001001 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd_valid
            |-> u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[41:39] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2) &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[44:42] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 001010 x OPMVX = vasubu); §12.2; §5.2
    // restated from decode_ari_spec.coral_map_vasubu_mvx (lifted 2026-08-07 per ruling)
    rvvcore_decode_map_vasubu_mvx: assert property (@(posedge clk)
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst_valid &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[88:87] == 2'b10 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[69:67] == 3'b110 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[86:81] == 6'b001010 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd_valid
            |-> u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[41:39] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2) &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[44:42] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 001011 x OPMVX = vasub); §12.2; §5.2
    // restated from decode_ari_spec.coral_map_vasub_mvx (lifted 2026-08-07 per ruling)
    rvvcore_decode_map_vasub_mvx: assert property (@(posedge clk)
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst_valid &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[88:87] == 2'b10 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[69:67] == 3'b110 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[86:81] == 6'b001011 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd_valid
            |-> u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[41:39] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2) &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[44:42] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2));

    // Slide-by-one. §16.3.3 and §16.3.4 insert the x register argument at the
    // vacated element position and copy the rest one place along, all within
    // one register group: "If XLEN < SEW, the value is sign-extended to SEW
    // bits" is the clause saying the inserted element is an SEW-wide element,
    // and no clause moves vd or vs2 off §5.2's default. These two rows exist
    // ONLY in this column, which is what `coral_reserved_opmvv_quiet' below
    // asserts about their OPMVV blank.

    // evidence_locator:      RVV v1.0 §19 (row 001110 x OPMVX = vslide1up); §16.3.3; §5.2
    // restated from decode_ari_spec.coral_map_vslide1up_mvx (lifted 2026-08-07 per ruling)
    rvvcore_decode_map_vslide1up_mvx: assert property (@(posedge clk)
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst_valid &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[88:87] == 2'b10 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[69:67] == 3'b110 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[86:81] == 6'b001110 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd_valid
            |-> u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[41:39] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2) &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[44:42] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 001111 x OPMVX = vslide1down); §16.3.4; §5.2
    // restated from decode_ari_spec.coral_map_vslide1down_mvx (lifted 2026-08-07 per ruling)
    rvvcore_decode_map_vslide1down_mvx: assert property (@(posedge clk)
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst_valid &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[88:87] == 2'b10 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[69:67] == 3'b110 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[86:81] == 6'b001111 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd_valid
            |-> u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[41:39] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2) &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[44:42] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2));

    // ROW 010000 x OPMVX = VRXUNARY0, the destination only. §19 Table 20
    // assigns this space ONE instruction, vmv.s.x at vs2=00000, so unlike its
    // OPMVV neighbour VWXUNARY0 the cell holds a single instruction and can be
    // stated. §16.1: "The vmv.s.x instruction copies the scalar integer
    // register to element 0 of the destination vector register. If SEW < XLEN,
    // the least-significant bits are copied" -- the element written is
    // SEW-wide, so `eew_vd' is fixed. `eew_vs2' is not stated because there is
    // no vs2 OPERAND: the field is the constant that selects the instruction.

    // evidence_locator:      RVV v1.0 §19 (row 010000 x OPMVX = vmv.s.x); §16.1; §5.2
    // restated from decode_ari_spec.coral_map_vmv_s_x_mvx (lifted 2026-08-07 per ruling)
    rvvcore_decode_map_vmv_s_x_mvx: assert property (@(posedge clk)
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst_valid &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[88:87] == 2'b10 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[69:67] == 3'b110 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[86:81] == 6'b010000 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd_valid
            |-> u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[41:39] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2));

    // Integer divide (§11.11) and single-width multiply (§11.10) against a
    // scalar; single-width multiply-add (§11.13), where vd is also a source.

    // evidence_locator:      RVV v1.0 §19 (row 100000 x OPMVX = vdivu); §11.11; §5.2
    // restated from decode_ari_spec.coral_map_vdivu_mvx (lifted 2026-08-07 per ruling)
    rvvcore_decode_map_vdivu_mvx: assert property (@(posedge clk)
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst_valid &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[88:87] == 2'b10 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[69:67] == 3'b110 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[86:81] == 6'b100000 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd_valid
            |-> u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[41:39] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2) &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[44:42] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 100001 x OPMVX = vdiv); §11.11; §5.2
    // restated from decode_ari_spec.coral_map_vdiv_mvx (lifted 2026-08-07 per ruling)
    rvvcore_decode_map_vdiv_mvx: assert property (@(posedge clk)
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst_valid &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[88:87] == 2'b10 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[69:67] == 3'b110 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[86:81] == 6'b100001 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd_valid
            |-> u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[41:39] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2) &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[44:42] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 100010 x OPMVX = vremu); §11.11; §5.2
    // restated from decode_ari_spec.coral_map_vremu_mvx (lifted 2026-08-07 per ruling)
    rvvcore_decode_map_vremu_mvx: assert property (@(posedge clk)
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst_valid &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[88:87] == 2'b10 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[69:67] == 3'b110 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[86:81] == 6'b100010 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd_valid
            |-> u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[41:39] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2) &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[44:42] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 100011 x OPMVX = vrem); §11.11; §5.2
    // restated from decode_ari_spec.coral_map_vrem_mvx (lifted 2026-08-07 per ruling)
    rvvcore_decode_map_vrem_mvx: assert property (@(posedge clk)
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst_valid &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[88:87] == 2'b10 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[69:67] == 3'b110 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[86:81] == 6'b100011 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd_valid
            |-> u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[41:39] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2) &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[44:42] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 100100 x OPMVX = vmulhu); §11.10; §5.2
    // restated from decode_ari_spec.coral_map_vmulhu_mvx (lifted 2026-08-07 per ruling)
    rvvcore_decode_map_vmulhu_mvx: assert property (@(posedge clk)
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst_valid &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[88:87] == 2'b10 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[69:67] == 3'b110 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[86:81] == 6'b100100 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd_valid
            |-> u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[41:39] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2) &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[44:42] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 100101 x OPMVX = vmul); §11.10; §5.2
    // restated from decode_ari_spec.coral_map_vmul_mvx (lifted 2026-08-07 per ruling)
    rvvcore_decode_map_vmul_mvx: assert property (@(posedge clk)
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst_valid &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[88:87] == 2'b10 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[69:67] == 3'b110 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[86:81] == 6'b100101 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd_valid
            |-> u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[41:39] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2) &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[44:42] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 100110 x OPMVX = vmulhsu); §11.10; §5.2
    // restated from decode_ari_spec.coral_map_vmulhsu_mvx (lifted 2026-08-07 per ruling)
    rvvcore_decode_map_vmulhsu_mvx: assert property (@(posedge clk)
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst_valid &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[88:87] == 2'b10 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[69:67] == 3'b110 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[86:81] == 6'b100110 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd_valid
            |-> u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[41:39] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2) &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[44:42] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 100111 x OPMVX = vmulh); §11.10; §5.2
    // restated from decode_ari_spec.coral_map_vmulh_mvx (lifted 2026-08-07 per ruling)
    rvvcore_decode_map_vmulh_mvx: assert property (@(posedge clk)
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst_valid &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[88:87] == 2'b10 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[69:67] == 3'b110 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[86:81] == 6'b100111 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd_valid
            |-> u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[41:39] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2) &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[44:42] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 101001 x OPMVX = vmadd); §11.13; §5.2
    // restated from decode_ari_spec.coral_map_vmadd_mvx (lifted 2026-08-07 per ruling)
    rvvcore_decode_map_vmadd_mvx: assert property (@(posedge clk)
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst_valid &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[88:87] == 2'b10 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[69:67] == 3'b110 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[86:81] == 6'b101001 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd_valid
            |-> u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[41:39] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2) &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[44:42] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 101011 x OPMVX = vnmsub); §11.13; §5.2
    // restated from decode_ari_spec.coral_map_vnmsub_mvx (lifted 2026-08-07 per ruling)
    rvvcore_decode_map_vnmsub_mvx: assert property (@(posedge clk)
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst_valid &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[88:87] == 2'b10 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[69:67] == 3'b110 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[86:81] == 6'b101011 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd_valid
            |-> u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[41:39] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2) &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[44:42] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 101101 x OPMVX = vmacc); §11.13; §5.2
    // restated from decode_ari_spec.coral_map_vmacc_mvx (lifted 2026-08-07 per ruling)
    rvvcore_decode_map_vmacc_mvx: assert property (@(posedge clk)
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst_valid &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[88:87] == 2'b10 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[69:67] == 3'b110 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[86:81] == 6'b101101 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd_valid
            |-> u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[41:39] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2) &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[44:42] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 101111 x OPMVX = vnmsac); §11.13; §5.2
    // restated from decode_ari_spec.coral_map_vnmsac_mvx (lifted 2026-08-07 per ruling)
    rvvcore_decode_map_vnmsac_mvx: assert property (@(posedge clk)
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst_valid &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[88:87] == 2'b10 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[69:67] == 3'b110 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[86:81] == 6'b101111 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd_valid
            |-> u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[41:39] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2) &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[44:42] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2));

    // Widening add/subtract against a scalar, §11.2 "2*SEW = SEW +/- SEW",
    // then the `.w' forms of the same clause where vs2 is already 2*SEW.

    // evidence_locator:      RVV v1.0 §19 (row 110000 x OPMVX = vwaddu); §11.2; §5.2
    // restated from decode_ari_spec.coral_map_vwaddu_mvx (lifted 2026-08-07 per ruling)
    rvvcore_decode_map_vwaddu_mvx: assert property (@(posedge clk)
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst_valid &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[88:87] == 2'b10 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[69:67] == 3'b110 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[86:81] == 6'b110000 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd_valid
            |-> u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[41:39] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd3) &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[44:42] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 110001 x OPMVX = vwadd); §11.2; §5.2
    // restated from decode_ari_spec.coral_map_vwadd_mvx (lifted 2026-08-07 per ruling)
    rvvcore_decode_map_vwadd_mvx: assert property (@(posedge clk)
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst_valid &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[88:87] == 2'b10 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[69:67] == 3'b110 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[86:81] == 6'b110001 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd_valid
            |-> u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[41:39] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd3) &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[44:42] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 110010 x OPMVX = vwsubu); §11.2; §5.2
    // restated from decode_ari_spec.coral_map_vwsubu_mvx (lifted 2026-08-07 per ruling)
    rvvcore_decode_map_vwsubu_mvx: assert property (@(posedge clk)
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst_valid &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[88:87] == 2'b10 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[69:67] == 3'b110 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[86:81] == 6'b110010 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd_valid
            |-> u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[41:39] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd3) &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[44:42] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 110011 x OPMVX = vwsub); §11.2; §5.2
    // restated from decode_ari_spec.coral_map_vwsub_mvx (lifted 2026-08-07 per ruling)
    rvvcore_decode_map_vwsub_mvx: assert property (@(posedge clk)
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst_valid &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[88:87] == 2'b10 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[69:67] == 3'b110 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[86:81] == 6'b110011 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd_valid
            |-> u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[41:39] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd3) &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[44:42] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 110100 x OPMVX = vwaddu.w); §11.2; §5.2
    // restated from decode_ari_spec.coral_map_vwaddu_w_mvx (lifted 2026-08-07 per ruling)
    rvvcore_decode_map_vwaddu_w_mvx: assert property (@(posedge clk)
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst_valid &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[88:87] == 2'b10 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[69:67] == 3'b110 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[86:81] == 6'b110100 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd_valid
            |-> u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[41:39] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd3) &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[44:42] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd3));

    // evidence_locator:      RVV v1.0 §19 (row 110101 x OPMVX = vwadd.w); §11.2; §5.2
    // restated from decode_ari_spec.coral_map_vwadd_w_mvx (lifted 2026-08-07 per ruling)
    rvvcore_decode_map_vwadd_w_mvx: assert property (@(posedge clk)
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst_valid &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[88:87] == 2'b10 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[69:67] == 3'b110 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[86:81] == 6'b110101 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd_valid
            |-> u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[41:39] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd3) &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[44:42] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd3));

    // evidence_locator:      RVV v1.0 §19 (row 110110 x OPMVX = vwsubu.w); §11.2; §5.2
    // restated from decode_ari_spec.coral_map_vwsubu_w_mvx (lifted 2026-08-07 per ruling)
    rvvcore_decode_map_vwsubu_w_mvx: assert property (@(posedge clk)
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst_valid &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[88:87] == 2'b10 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[69:67] == 3'b110 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[86:81] == 6'b110110 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd_valid
            |-> u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[41:39] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd3) &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[44:42] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd3));

    // evidence_locator:      RVV v1.0 §19 (row 110111 x OPMVX = vwsub.w); §11.2; §5.2
    // restated from decode_ari_spec.coral_map_vwsub_w_mvx (lifted 2026-08-07 per ruling)
    rvvcore_decode_map_vwsub_w_mvx: assert property (@(posedge clk)
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst_valid &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[88:87] == 2'b10 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[69:67] == 3'b110 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[86:81] == 6'b110111 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd_valid
            |-> u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[41:39] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd3) &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[44:42] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd3));

    // Widening multiply (§11.12) and widening multiply-add (§11.14) against a
    // scalar. The last row is the one instruction of the whole listing that
    // exists in the X column and not the V column for a reason of MEANING
    // rather than of form: §11.14 defines vwmaccus only as
    // "vwmaccus.vx vd, rs1, vs2, vm # unsigned(x[rs1]) * signed(vs2[i])",
    // there being no vector-vector operand order that expresses it.

    // evidence_locator:      RVV v1.0 §19 (row 111000 x OPMVX = vwmulu); §11.12; §5.2
    // restated from decode_ari_spec.coral_map_vwmulu_mvx (lifted 2026-08-07 per ruling)
    rvvcore_decode_map_vwmulu_mvx: assert property (@(posedge clk)
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst_valid &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[88:87] == 2'b10 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[69:67] == 3'b110 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[86:81] == 6'b111000 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd_valid
            |-> u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[41:39] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd3) &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[44:42] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 111010 x OPMVX = vwmulsu); §11.12; §5.2
    // restated from decode_ari_spec.coral_map_vwmulsu_mvx (lifted 2026-08-07 per ruling)
    rvvcore_decode_map_vwmulsu_mvx: assert property (@(posedge clk)
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst_valid &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[88:87] == 2'b10 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[69:67] == 3'b110 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[86:81] == 6'b111010 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd_valid
            |-> u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[41:39] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd3) &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[44:42] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 111011 x OPMVX = vwmul); §11.12; §5.2
    // restated from decode_ari_spec.coral_map_vwmul_mvx (lifted 2026-08-07 per ruling)
    rvvcore_decode_map_vwmul_mvx: assert property (@(posedge clk)
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst_valid &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[88:87] == 2'b10 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[69:67] == 3'b110 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[86:81] == 6'b111011 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd_valid
            |-> u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[41:39] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd3) &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[44:42] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 111100 x OPMVX = vwmaccu); §11.14; §5.2
    // restated from decode_ari_spec.coral_map_vwmaccu_mvx (lifted 2026-08-07 per ruling)
    rvvcore_decode_map_vwmaccu_mvx: assert property (@(posedge clk)
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst_valid &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[88:87] == 2'b10 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[69:67] == 3'b110 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[86:81] == 6'b111100 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd_valid
            |-> u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[41:39] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd3) &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[44:42] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 111101 x OPMVX = vwmacc); §11.14; §5.2
    // restated from decode_ari_spec.coral_map_vwmacc_mvx (lifted 2026-08-07 per ruling)
    rvvcore_decode_map_vwmacc_mvx: assert property (@(posedge clk)
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst_valid &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[88:87] == 2'b10 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[69:67] == 3'b110 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[86:81] == 6'b111101 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd_valid
            |-> u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[41:39] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd3) &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[44:42] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 111110 x OPMVX = vwmaccus); §11.14; §5.2
    // restated from decode_ari_spec.coral_map_vwmaccus_mvx (lifted 2026-08-07 per ruling)
    rvvcore_decode_map_vwmaccus_mvx: assert property (@(posedge clk)
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst_valid &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[88:87] == 2'b10 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[69:67] == 3'b110 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[86:81] == 6'b111110 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd_valid
            |-> u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[41:39] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd3) &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[44:42] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 111111 x OPMVX = vwmaccsu); §11.14; §5.2
    // restated from decode_ari_spec.coral_map_vwmaccsu_mvx (lifted 2026-08-07 per ruling)
    rvvcore_decode_map_vwmaccsu_mvx: assert property (@(posedge clk)
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst_valid &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[88:87] == 2'b10 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[69:67] == 3'b110 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[86:81] == 6'b111111 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd_valid
            |-> u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[41:39] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd3) &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[44:42] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2));



    // ---------------------------------------------------------------------
    // RESTATED SECTION 2 of 6: response-causality -- ALREADY ABOVE.
    //
    // That section of `decode_ari_spec.sv' holds exactly one property,
    // `ari_lcmd_needs_inst', and it is the second PILOT entry at the top of
    // this block: `rvvcore_decode_lcmd_needs_inst'. The section is named here
    // so that the six sections of the decode file can be counted off against
    // the six of this block; its banner and its entry are not repeated.
    // ---------------------------------------------------------------------



    // ---------------------------------------------------------------------
    // RESTATED SECTION 3 of 6: configuration-legality.
    //
    // 3 of the section's 7 entries: the two Zve32x build-availability
    // assertions (no FP decode, no SEW=64 decode) and the vill refusal. The
    // other four are the assumptions `coral_valid_vsew_defined',
    // `coral_valid_lmul_supported', `coral_valid_lmul_supported_arch' and
    // `coral_vl_within_build_max', each marked EXCLUDED in place below.
    //
    // This is the section where the exclusion bites hardest, and it is worth
    // saying so. Those four are what tell the decode unit that its
    // architectural state is well formed; without them the three assertions
    // here are decided over an `arch_state' this boundary must show the
    // frontend actually produces. That is the point of restating them.
    // ---------------------------------------------------------------------

    // =====================================================================
    // build-configuration-legality
    //
    // Added 2026-08-01 (B5 coverage audit). Defined in the ISA is not the
    // same as available in THIS build -- the same split PLENA's
    // `isa_v_ele_op_available' had to be added for, here fixed by the
    // profile itself. RVV v1.0 §18.2 Table 19 gives Zve32x no FP32 and no
    // FP64, and §10.1 encodes the floating-point categories as
    // funct3 = 3'b001 (OPFVV) and 3'b101 (OPFVF). In this build those are
    // legal RVV encodings that must nevertheless not decode: with ZVE32F
    // off the decoder's OPFVV/OPFVF arms are compiled out and
    // `check_special' stays low for them
    // (rvv_backend_decode_unit_ari.sv:107-125, 2556ff), so
    // `inst_encoding_correct' -- and with it `lcmd_valid' -- stays low.
    //
    // Field placement per the header comment above: funct3 is inst[69:67]
    // (inst.bits[7:5], rvv_backend_decode_unit_ari.sv:98).
    //
    // TWO CLASSES SIT UNDER THIS BANNER since the 2026-08-01 ruling that split
    // `configuration-state-legality' (RUNTIME architectural vector state -- the
    // vill/vsew/vlmul/vl family, which coral carries and PLENA has no
    // equivalent of) out of `build-configuration-legality' (what THIS BUILD
    // implements, the box PLENA's `isa_v_ele_op_available' occupies). The two
    // Zve32x entries here -- no FP decode, no SEW=64 decode -- are the second
    // kind and keep this banner's class; the four vill/vsew/vlmul/vl entries
    // are the first kind. Rather than move statements around, EVERY property in
    // this section carries its own `semantic_class' line, so the reader and the
    // table script read the same answer without counting back to a banner.
    //
    // MERGED 2026-08-02 (17 -> 9): this section's class is now `configuration-legality'; the pre-merge name is kept as `semantic_subclass'.
    // semantic_class:        configuration-legality
    // semantic_subclass:     build-configuration-legality
    // semantic_domain:       configuration
    // evidence_origin:       external-normative-document
    // evidence_locator:      RVV v1.0 §18.2 Table 19 (Zve32x: FP32=N, FP64=N); §10.1 (funct3 encoding)
    // evidence_independence: true
    // reference_type:        R2
    // =====================================================================

    // semantic_class:        configuration-legality
    // semantic_subclass:     build-configuration-legality
    // restated from decode_ari_spec.coral_zve32x_no_fp_decode (lifted 2026-08-07 per ruling)
    rvvcore_decode_zve32x_no_fp_decode: assert property (@(posedge clk)
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst_valid &&
        (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[69:67] == 3'b001 ||
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[69:67] == 3'b101)
            |-> !u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd_valid);

    // RVV v1.0 §3.4.4 requires a vtype-dependent instruction to raise an
    // illegal-instruction exception while vill is set. `vill' is inst[29].
    // semantic_class:        configuration-legality
    // semantic_subclass:     configuration-state-legality
    // evidence_locator:      RVV v1.0 §3.4.4
    // restated from decode_ari_spec.coral_vill_rejects_arithmetic (lifted 2026-08-07 per ruling)
    rvvcore_decode_vill_rejects_arithmetic: assert property (@(posedge clk)
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst_valid &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[88:87] == 2'b10 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[69:67] != 3'b111 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[29]
            |-> !u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd_valid);

    // EXCLUDED, and left as a marker rather than closed over:
    //     decode_ari_spec.coral_valid_vsew_defined
    // is an `assume' and stays at the decode boundary. Restating it here
    // would turn a promise demanded of an external input into an
    // author-assumption over a net this design drives itself -- see this
    // block's banner. Its statement, its prose and its provenance are
    // unchanged there.

    // EXCLUDED, and left as a marker rather than closed over:
    //     decode_ari_spec.coral_valid_lmul_supported
    // is an `assume' and stays at the decode boundary. Restating it here
    // would turn a promise demanded of an external input into an
    // author-assumption over a net this design drives itself -- see this
    // block's banner. Its statement, its prose and its provenance are
    // unchanged there.

    // EXCLUDED, and left as a marker rather than closed over:
    //     decode_ari_spec.coral_valid_lmul_supported_arch
    // is an `assume' and stays at the decode boundary. Restating it here
    // would turn a promise demanded of an external input into an
    // author-assumption over a net this design drives itself -- see this
    // block's banner. Its statement, its prose and its provenance are
    // unchanged there.

    // EXCLUDED, and left as a marker rather than closed over:
    //     decode_ari_spec.coral_vl_within_build_max
    // is an `assume' and stays at the decode boundary. Restating it here
    // would turn a promise demanded of an external input into an
    // author-assumption over a net this design drives itself -- see this
    // block's banner. Its statement, its prose and its provenance are
    // unchanged there.

    // Zve32x supports EEW 8/16/32 only. A command presented under SEW=64
    // therefore cannot be accepted by this arithmetic decoder.
    // semantic_class:        configuration-legality
    // semantic_subclass:     build-configuration-legality
    // evidence_locator:      RVV v1.0 §18.2 Table 19
    // restated from decode_ari_spec.coral_zve32x_no_sew64_decode (lifted 2026-08-07 per ruling)
    rvvcore_decode_zve32x_no_sew64_decode: assert property (@(posedge clk)
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst_valid &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[88:87] == 2'b10 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[69:67] != 3'b111 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] == 3'b011
            |-> !u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd_valid);


    // ---------------------------------------------------------------------
    // RESTATED SECTION 4 of 6: instruction-legality / field-dependency.
    //
    // Both of the section's 2 entries, nothing excluded.
    // ---------------------------------------------------------------------

    // =====================================================================
    // field-dependency
    //
    // These are relationships between fields of otherwise recognizable
    // integer arithmetic encodings. They are assertions about refusal, not
    // assumptions that remove the reserved combinations from the input.
    //
    // MERGED 2026-08-02 (17 -> 9): this section's class is now `instruction-legality'; the pre-merge name is kept as `semantic_subclass'.
    // semantic_class:        instruction-legality
    // semantic_subclass:     field-dependency
    // semantic_domain:       ISA
    // evidence_origin:       external-normative-document
    // evidence_locator:      RVV v1.0 §11.4; §11.16
    // evidence_independence: true
    // reference_type:        R1
    // =====================================================================

    // vadc/vsbc always consume carry/borrow from v0 and are encoded vm=0;
    // the unmasked vm=1 forms are reserved.
    // restated from decode_ari_spec.coral_carry_requires_mask (lifted 2026-08-07 per ruling)
    rvvcore_decode_carry_requires_mask: assert property (@(posedge clk)
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst_valid &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[88:87] == 2'b10 &&
        ((u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[86:81] == 6'b010000 &&
        (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[69:67] == 3'b000 ||
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[69:67] == 3'b011 ||
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[69:67] == 3'b100)) ||
        (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[86:81] == 6'b010010 &&
        (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[69:67] == 3'b000 ||
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[69:67] == 3'b100))) &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[80] == 1'b1
            |-> !u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd_valid);

    // vmv.v.* shares funct6 with vmerge. In the vm=1 move form, vs2 must
    // contain v0; every other vs2 number is reserved.
    // restated from decode_ari_spec.coral_move_requires_v0_vs2 (lifted 2026-08-07 per ruling)
    rvvcore_decode_move_requires_v0_vs2: assert property (@(posedge clk)
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst_valid &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[88:87] == 2'b10 &&
        (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[69:67] == 3'b000 ||
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[69:67] == 3'b011 ||
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[69:67] == 3'b100) &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[86:81] == 6'b010111 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[80] == 1'b1 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[79:75] != 5'b00000
            |-> !u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd_valid);


    // ---------------------------------------------------------------------
    // RESTATED SECTION 5 of 6: operand-addressability.
    //
    // All 4 of the section's entries, nothing excluded -- and this is where
    // the surviving twin pair lands. `coral_vadd_group_alignment' (effective
    // LMUL, `inst[5:3]', design-declared) and `coral_vadd_group_alignment_arch'
    // (architectural `vtype.vlmul', `inst[2:0]', externally sourced) are
    // restated adjacently and with their full prose, including the 2026-08-01
    // provenance downgrade that explains why the weaker of the two is kept.
    // The `_arch' one is REFUTED at the decode boundary
    // (`docs/diagnostics/decode-20260803'); it is restated as written, because
    // a refutation is a finding and not a reason to soften the sentence.
    // ---------------------------------------------------------------------

    // =====================================================================
    // operand-addressability
    //
    // Added 2026-08-01 (B5 coverage audit). RVV v1.0 §5.3: "The destination
    // vector register group for a masked vector instruction cannot overlap
    // the source mask register (v0), unless the destination vector register
    // is being written with a mask value (e.g., compares) or the scalar
    // result of a reduction. These instruction encodings are reserved."
    //
    // Written narrowly, over one instruction family, so the standard's own
    // exception cannot be trampled: VADD.VV (funct3 = OPIVV = 3'b000,
    // funct6 = 6'b000000 per §11.1 and rvv_backend.svh:188) writes no mask
    // value, so a masked (vm=0) VADD.VV naming vd=v0 is reserved and must
    // not decode. The RTL enforces exactly this through
    // `check_vd_overlap_v0' (rvv_backend_decode_unit_ari.sv:2420, applied
    // to the VADD arm at :2581), and exempts the mask-writing compares just
    // as the clause does.
    //
    // Field placement: funct6 = inst[86:81], vm = inst[80], vd = inst[66:62].
    //
    // semantic_class:        operand-addressability
    // semantic_domain:       ISA
    // evidence_origin:       external-normative-document
    // evidence_locator:      RVV v1.0 §5.3 (masked vd/v0 overlap reserved); §11.1 (vadd encoding)
    // evidence_independence: true
    // reference_type:        R3
    // =====================================================================

    // restated from decode_ari_spec.coral_masked_vadd_vd_not_v0 (lifted 2026-08-07 per ruling)
    rvvcore_decode_masked_vadd_vd_not_v0: assert property (@(posedge clk)
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst_valid &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[69:67] == 3'b000 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[86:81] == 6'b000000 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[80] == 1'b0 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[66:62] == 5'b00000
            |-> !u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd_valid);

    // For a same-width VADD.VV all three vector operands use LMUL. Integer
    // groups of 2/4/8 registers must begin at a matching alignment.
    //
    // BIT DERIVATION (2026-08-01 repair; the vd terms named the group's high
    // bits, which alignment says nothing about). From the RVVCmd layout in
    // this file's header: `bits' occupies inst[86:62] and carries insn[31:7],
    // so insn[n] sits at inst[n + 55] -- check the ends, insn[31] -> inst[86]
    // and insn[7] -> inst[62]. The three register fields therefore land as
    //
    //     vd  = insn[11: 7] -> inst[66:62],  vd[j]  = inst[62 + j]
    //     vs1 = insn[19:15] -> inst[74:70],  vs1[j] = inst[70 + j]
    //     vs2 = insn[24:20] -> inst[79:75],  vs2[j] = inst[75 + j]
    //
    // A group of LMUL registers must start at a multiple of LMUL, i.e. the
    // low log2(LMUL) bits of the register NUMBER are zero; a violation is
    // those low bits being nonzero. Hence LMUL=2 tests bit [0] of each field
    // (inst[62]/inst[70]/inst[75]), LMUL=4 tests bits [1:0]
    // (inst[63:62]/inst[71:70]/inst[76:75]), LMUL=8 tests bits [2:0]
    // (inst[64:62]/inst[72:70]/inst[77:75]). vlmul is arch_state's low field,
    // inst[5:3], encoded per RVV §3.4.2 as 001=2, 010=4, 011=8.
    //
    // PROVENANCE DOWNGRADED 2026-08-01 (ruling E1), STATEMENT UNTOUCHED. The
    // selector below is inst[5:3], which this file's header shows is coral's
    // EFFECTIVE LMUL (reduced from vl, `REDUCE_LMUL' on, RvvFrontEnd.sv:250,254)
    // and not the architectural `vtype.vlmul' = lmul_orig = inst[2:0]. Alignment
    // stated against the reduced value is WEAKER than the clause asks: an
    // architectural LMUL=8 whose vl reduces the effective LMUL to 2 is checked
    // here for an even vd only. The entry is kept as written, because the
    // reduced value is what this decoder acts on and the design declares that it
    // computes it -- but its source is that declaration; §5.2 stays as
    // background for what group alignment means. The architectural reading is
    // the separate entry `coral_vadd_group_alignment_arch' below.
    // evidence_origin:       design-declaration
    // evidence_locator:      RvvFrontEnd.sv:250,254 (inst[5:3] = effective LMUL, REDUCE_LMUL=1); RVV v1.0 §5.2; §11.1 as background
    // evidence_independence: false
    // restated from decode_ari_spec.coral_vadd_group_alignment (lifted 2026-08-07 per ruling)
    rvvcore_decode_vadd_group_alignment: assert property (@(posedge clk)
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst_valid &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[88:87] == 2'b10 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[69:67] == 3'b000 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[86:81] == 6'b000000 &&
        ((u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[5:3] == 3'b001 &&
        (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[62] ||
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[70] ||
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[75])) ||
        (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[5:3] == 3'b010 &&
        (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[63:62] != 2'b00 ||
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[71:70] != 2'b00 ||
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[76:75] != 2'b00)) ||
        (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[5:3] == 3'b011 &&
        (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[64:62] != 3'b000 ||
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[72:70] != 3'b000 ||
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[77:75] != 3'b000)))
            |-> !u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd_valid);

    // Added 2026-08-01 (ruling E1): the same clause on the architectural field.
    // `vtype.vlmul' is `lmul_orig' = inst[2:0], the last member of
    // `RVVConfigState' (see this file's header), encoded per RVV §3.4.2 as
    // 001=2, 010=4, 011=8 -- the same three encodings, read one field lower.
    // The register bits tested are unchanged from the derivation above, because
    // alignment is a property of the register NUMBER and not of the LMUL
    // selector: LMUL=2 tests bit [0] of each field (inst[62]/inst[70]/inst[75]),
    // LMUL=4 bits [1:0] (inst[63:62]/inst[71:70]/inst[76:75]), LMUL=8 bits [2:0]
    // (inst[64:62]/inst[72:70]/inst[77:75]). This is the entry §3.4.2 and §5.2
    // actually support, and it is where `evidence_independence' belongs; the
    // effective-LMUL entry above is design-declared and weaker.
    // evidence_origin:       external-normative-document
    // evidence_locator:      RVV v1.0 §3.4.2 (vlmul encoding); §5.2 (register group alignment); §11.1 (vadd encoding)
    // evidence_independence: true
    // restated from decode_ari_spec.coral_vadd_group_alignment_arch (lifted 2026-08-07 per ruling)
    rvvcore_decode_vadd_group_alignment_arch: assert property (@(posedge clk)
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst_valid &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[88:87] == 2'b10 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[69:67] == 3'b000 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[86:81] == 6'b000000 &&
        ((u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[2:0] == 3'b001 &&
        (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[62] ||
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[70] ||
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[75])) ||
        (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[2:0] == 3'b010 &&
        (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[63:62] != 2'b00 ||
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[71:70] != 2'b00 ||
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[76:75] != 2'b00)) ||
        (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[2:0] == 3'b011 &&
        (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[64:62] != 3'b000 ||
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[72:70] != 3'b000 ||
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[77:75] != 3'b000)))
            |-> !u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd_valid);

    // vadc/vsbc reserve vd=v0 because v0 supplies carry/borrow.
    // evidence_locator:      RVV v1.0 §11.4
    // restated from decode_ari_spec.coral_carry_vd_not_v0 (lifted 2026-08-07 per ruling)
    rvvcore_decode_carry_vd_not_v0: assert property (@(posedge clk)
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst_valid &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[88:87] == 2'b10 &&
        ((u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[86:81] == 6'b010000 &&
        (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[69:67] == 3'b000 ||
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[69:67] == 3'b011 ||
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[69:67] == 3'b100)) ||
        (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[86:81] == 6'b010010 &&
        (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[69:67] == 3'b000 ||
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[69:67] == 3'b100))) &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[66:62] == 5'b00000
            |-> !u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd_valid);


    // ---------------------------------------------------------------------
    // RESTATED SECTION 6 of 6: illegal-encoding-inertness.
    //
    // All 5 of the section's entries, nothing excluded: one representative
    // blank per funct3 column of the §19 listing, as chosen there.
    // ---------------------------------------------------------------------

    // =====================================================================
    // illegal-encoding-inertness
    //
    // A concrete blank in each of two columns of the normative instruction
    // listing. These properties intentionally choose one representative
    // encoding each rather than inventing a detector over the whole table.
    //
    // Extended 2026-08-01 (PLAN-1c C2) to one representative per column. The
    // integer subset this build declares has five funct3 columns in the §19
    // listing -- OPIVV, OPIVX, OPIVI, OPMVV, OPMVX -- and the first two
    // properties covered OPIVV and OPIVI, so three columns had no
    // representative at all. Choosing one blank per column, and only one, is
    // the same self-imposed limit as before: it keeps each property a
    // checkable citation into the printed table rather than a home-made
    // decoder for it. Every encoding named below was read out of §19 and can
    // be found there by funct6 row and funct3 column.
    //
    // semantic_class:        illegal-encoding-inertness
    // semantic_domain:       ISA
    // evidence_origin:       external-normative-document
    // evidence_locator:      RVV v1.0 §19 Vector Instruction Listing
    // evidence_independence: true
    // reference_type:        R7
    // =====================================================================

    // funct6=010100 has no OPIVV instruction assigned.
    // restated from decode_ari_spec.coral_reserved_opivv_quiet (lifted 2026-08-07 per ruling)
    rvvcore_decode_reserved_opivv_quiet: assert property (@(posedge clk)
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst_valid &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[88:87] == 2'b10 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[69:67] == 3'b000 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[86:81] == 6'b010100
            |-> !u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd_valid);

    // vsub exists in OPIVV/OPIVX, but its OPIVI variant is unassigned.
    // restated from decode_ari_spec.coral_reserved_vsub_vi_quiet (lifted 2026-08-07 per ruling)
    rvvcore_decode_reserved_vsub_vi_quiet: assert property (@(posedge clk)
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst_valid &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[88:87] == 2'b10 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[69:67] == 3'b011 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[86:81] == 6'b000010
            |-> !u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd_valid);

    // OPIVX (funct3 = 3'b100). Row 110000 of the integer table carries
    // vwredsumu in the V column only, so the vector-scalar form of that row
    // is unassigned.
    // restated from decode_ari_spec.coral_reserved_opivx_quiet (lifted 2026-08-07 per ruling)
    rvvcore_decode_reserved_opivx_quiet: assert property (@(posedge clk)
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst_valid &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[88:87] == 2'b10 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[69:67] == 3'b100 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[86:81] == 6'b110000
            |-> !u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd_valid);

    // OPMVV (funct3 = 3'b010). Row 001110 carries vslide1up in the X column
    // only -- sliding by one element is defined for a scalar source and not
    // for a vector one -- so the OPMVV form of that row is unassigned.
    // restated from decode_ari_spec.coral_reserved_opmvv_quiet (lifted 2026-08-07 per ruling)
    rvvcore_decode_reserved_opmvv_quiet: assert property (@(posedge clk)
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst_valid &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[88:87] == 2'b10 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[69:67] == 3'b010 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[86:81] == 6'b001110
            |-> !u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd_valid);

    // OPMVX (funct3 = 3'b110). Row 000000 carries vredsum in the V column
    // only; a reduction has no vector-scalar form, so the OPMVX form of that
    // row is unassigned.
    // restated from decode_ari_spec.coral_reserved_opmvx_quiet (lifted 2026-08-07 per ruling)
    rvvcore_decode_reserved_opmvx_quiet: assert property (@(posedge clk)
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst_valid &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[88:87] == 2'b10 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[69:67] == 3'b110 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[86:81] == 6'b000000
            |-> !u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd_valid);


    // =====================================================================
    // ROUND 3 (2026-08-07): THE SUB-ENCODED CELLS OF THE §19 LISTING
    //
    // TEN NEW ENTRIES, AND THEY ARE NOT RESTATEMENTS. Every `rvvcore_decode_'
    // entry above carries a `restated from decode_ari_spec.<label>' line
    // because it is one of the 204 assertions lifted from that boundary.
    // These ten have no counterpart there: they are written here for the
    // first time, from the RVV audit's M-14 (manual rows 18-12, 18-14, 19-5,
    // 19-6, 19-7), and the absence of a `restated from' line is the marker
    // that says so.
    //
    // WHAT M-14 FOUND. The mapping family covers one cell of §19's funct6 x
    // funct3 grid per entry, and three of its OPMVV cells are not single
    // instructions at all: §19's Tables 21, 22 and 27 sub-encode them by the
    // vs1 field. The family left two of those three cells empty and filled
    // the third only at row level, and the reasons it recorded -- reproduced
    // verbatim above at rows 010000, 010010 and 010100 -- are that the
    // members of a cell "disagree on BOTH surviving fields", that "a
    // row-level claim about vd would contradict three members or two", and
    // that "splitting the cell on vs1 is barred by this family's own
    // near-duplicate rule (one entry per cell)".
    //
    // WHY THAT LAST REASON IS ANSWERED RATHER THAN OVERRULED, because it is
    // the only one of the three that this block has to move. The first two
    // are exactly right and are the ARGUMENT for splitting: a row whose
    // members disagree about every width field is a row that cannot be stated
    // as a row, so either it is split or the standard's sentences about those
    // instructions are unstateable here. The near-duplicate rule is a rule
    // about ONE TABLE -- the funct6 x funct3 grid, where a cell is the unit of
    // citation. Tables 20, 21, 22 and 27 are FOUR MORE PRINTED TABLES in the
    // same section, each with its own rows keyed on a register field, and an
    // entry citing a row of Table 27 is as checkable a citation into the
    // printed standard as an entry citing a cell of the grid. The precedent
    // is already in this file and was not noticed as one: the OPMVX cell
    // 010000 is stated as `rvvcore_decode_map_vmv_s_x_mvx' because "§19 Table
    // 20 assigns this space ONE instruction, vmv.s.x at vs2=00000" -- a
    // Table-20 citation, already accepted. What was barred is splitting a
    // cell ARBITRARILY; splitting it along the standard's own sub-encoding
    // table is not that. The rule keeps its force everywhere else and the
    // three notes above stay where they are, unedited.
    //
    // WHAT WAS CHECKED IN THE RTL BEFORE ANY ENTRY WAS WRITTEN, because the
    // round's instruction was to write a positive decode-map entry only where
    // the decode unit actually implements the mapping. `rvv_backend_decode_
    // unit_ari.sv:2132-2232' decodes VWRXUNARY0 by `vs1_opcode' into VCPOP,
    // VFIRST and VMV_X_S, and VMUNARY0 into VMSBF, VMSIF, VMSOF, VIOTA and
    // VID; `:2013-2041' decodes VXUNARY0 into the vf2 and vf4 forms. Those
    // eight selectors plus two extension forms are what is written below.
    //
    // THE TWO SKIPS, named rather than left to be discovered by counting.
    // §19's Table 22 rows `vs1=00010 vzext.vf8' and `vs1=00011 vsext.vf8'
    // have NO decode arm at all -- `rvv_backend.svh:287-303' defines
    // VZEXT_VF2/VF4 and VSEXT_VF2/VF4 and no VF8 constant exists -- so there
    // is no mapping to state positively, and the inertness side already
    // covers them: `rvvcore_inst_no_vf8_extension' in encoding-legality
    // forbids the supplier from offering either, on §11.3 and §18.2's Table
    // 19. A positive width contract for an encoding this build does not
    // decode would be a claim about a `lcmd' that is never produced.
    //
    // THE SIX FORMS OF TABLE 22 ARE FOUR ENTRIES, not six, and the reason is
    // the family's own criterion rather than economy: the family's subject is
    // the WIDTH CONTRACT a decoded command must carry, and vzext.vf2 and
    // vsext.vf2 have the identical one -- the sign of an extension is not an
    // element width. Two of the six are the skips above, and the remaining
    // four are two width contracts.
    //
    // PATH, LANE AND `disable iff' ARE THE RESTATED BLOCK'S, unchanged and
    // not re-argued: `u_decode_de1' is pure wiring, lane 0 only, and
    // `rvv_backend_decode_unit_ari' is combinational with no reset port, so
    // no abort condition can be carried into it. `inst' and `lcmd' bit
    // layouts are `decode_ari_spec.sv''s header's; the fields these entries
    // add to the ones already used are vs1 = insn[19:15] -> `inst[74:70]' and
    // vs2 = insn[24:20] -> `inst[79:75]', both of which entries above already
    // read (`rvvcore_decode_move_requires_v0_vs2' reads `inst[79:75]').
    // `EEW_e' is EEW_NONE=0, EEW1=1, EEW8=2, EEW16=3, EEW32=4
    // (rvv_backend.svh:128-134), which is why a SEW-wide operand is
    // `inst[8:6] + 3'd2', a mask operand is `3'd1', an SEW/2 operand is
    // `inst[8:6] + 3'd1' and an SEW/4 operand is `inst[8:6]'.
    //
    // semantic_class:        instruction-legality
    // semantic_subclass:     encoding-legality
    // semantic_domain:       ISA
    // evidence_origin:       external-normative-document
    // evidence_locator:      RVV v1.0 §19 Tables 21, 22 and 27 (the
    //                        sub-encoded OPMVV cells); §18.2 for
    //                        applicability (the per-entry lines name the
    //                        row and the clause each one is rooted in)
    // evidence_independence: true
    // reference_type:        R1
    //
    // The block above governs every entry down to the end of this file.
    // =====================================================================

    // ---- §19 TABLE 21: VWXUNARY0, OPMVV row 010000 -----------------------
    //
    // Three instructions, all writing a SCALAR x register, so `eew_vd' is not
    // a field any clause here speaks about and no entry claims one -- the
    // same restraint `coral_map_vmv_s_x_mvx' shows in the other direction.
    // What the clauses DO fix is the source: §16.1 makes vmv.x.s read an
    // SEW-wide element, while §15.2 and §15.3 make vs2 of vcpop.m and
    // vfirst.m a mask register, which §5.2 gives EEW=1. That disagreement is
    // precisely the reason the row could not be stated as a row, and it is
    // the content of the three entries below.

    // evidence_locator:      RVV v1.0 §19 Table 21 (VWXUNARY0, vs1=00000 vmv.x.s); §16.1 ("The vmv.x.s instruction copies a single SEW-wide element from index 0 of the source vector register to a destination integer register"); §18.2 (Zve32x implements the integer scalar moves; only §16.2's FP ones are excluded)
    rvvcore_decode_map_vmv_x_s_mvv: assert property (@(posedge clk)
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst_valid &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[88:87] == 2'b10 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[69:67] == 3'b010 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[86:81] == 6'b010000 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[74:70] == 5'b00000 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd_valid
            |-> u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[44:42] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2));

    // PRE-REGISTERED PREDICTION FOR THIS ENTRY AND THE NEXT: REFUTED, and by
    // a fact read out of the RTL before the run rather than after it.
    // `rvv_backend_decode_unit_ari.sv:2132-2155' gives VCPOP, VFIRST and
    // VMV_X_S ONE arm and sets `eew_vs2' from `csr_sew' for all three. That
    // is right for vmv.x.s and wrong for the other two: their vs2 holds mask
    // register values, which §5.2 gives EEW=1, and the same file uses EEW1
    // for exactly that operand elsewhere -- VMSBF/VMSIF/VMSOF and VIOTA all
    // get `eew_vs2 = EEW1' at :2177-2212. So the decoder is internally
    // inconsistent about what a mask source is, and the two entries below say
    // where. They are written as promised per PLAN-1b's direction rule: the
    // width a decoded command declares for a mask operand is a contract the
    // standard fixes, and a refutation of it is a finding rather than an
    // error in the sentence. ONE root cause, TWO properties, TWO clauses.
    // evidence_locator:      RVV v1.0 §19 Table 21 (VWXUNARY0, vs1=10000 vcpop, printed vpopc in the encoding space); §15.2 ("vcpop.m rd, vs2, vm # x[rd] = sum_i ( vs2[i].LSB && v0[i].LSB )", vs2 a mask register); §5.2 ("For the purpose of determining register group overlap constraints, mask elements have EEW=1"); §18.2 (all Zve* support all vector mask instructions)
    rvvcore_decode_map_vcpop_mvv: assert property (@(posedge clk)
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst_valid &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[88:87] == 2'b10 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[69:67] == 3'b010 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[86:81] == 6'b010000 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[74:70] == 5'b10000 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd_valid
            |-> u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[44:42] == 3'd1);

    // evidence_locator:      RVV v1.0 §19 Table 21 (VWXUNARY0, vs1=10001 vfirst); §15.3 ("vfirst.m rd, vs2, vm # x[rd] = first active set bit index", vs2 a mask register); §5.2 (mask elements have EEW=1); §18.2 (all Zve* support all vector mask instructions)
    rvvcore_decode_map_vfirst_mvv: assert property (@(posedge clk)
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst_valid &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[88:87] == 2'b10 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[69:67] == 3'b010 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[86:81] == 6'b010000 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[74:70] == 5'b10001 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd_valid
            |-> u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[44:42] == 3'd1);

    // ---- §19 TABLE 27: VMUNARY0, OPMVV row 010100 ------------------------
    //
    // Five instructions and three different width contracts, which is why the
    // row was left empty. vmsbf.m, vmsif.m and vmsof.m read a mask and write
    // a mask, so both fields are EEW=1; viota.m reads a mask and writes
    // SEW-wide elements; vid.v writes SEW-wide elements and has no source
    // operand at all, so only its destination is stated -- the same restraint
    // `rvvcore_decode_map_vxunary0_mvv' shows about ITS source, and the
    // reason `rvvcore_inst_vid_requires_v0_vs2' in field-dependency exists to
    // say what that field is instead.

    // evidence_locator:      RVV v1.0 §19 Table 27 (VMUNARY0, vs1=00001 vmsbf); §15.4 ("The vector mask set-before-first instruction ... The tail elements in the destination mask register are updated under a tail-agnostic policy" -- destination and source are mask registers); §15.1 (mask operands occupy a single vector register regardless of vlmul); §5.2 (mask elements have EEW=1)
    rvvcore_decode_map_vmsbf_mvv: assert property (@(posedge clk)
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst_valid &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[88:87] == 2'b10 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[69:67] == 3'b010 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[86:81] == 6'b010100 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[74:70] == 5'b00001 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd_valid
            |-> u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[41:39] == 3'd1 &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[44:42] == 3'd1);

    // evidence_locator:      RVV v1.0 §19 Table 27 (VMUNARY0, vs1=00010 vmsof); §15.6 (the vector mask set-only-first instruction; destination and source are mask registers); §15.1; §5.2 (mask elements have EEW=1)
    rvvcore_decode_map_vmsof_mvv: assert property (@(posedge clk)
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst_valid &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[88:87] == 2'b10 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[69:67] == 3'b010 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[86:81] == 6'b010100 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[74:70] == 5'b00010 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd_valid
            |-> u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[41:39] == 3'd1 &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[44:42] == 3'd1);

    // evidence_locator:      RVV v1.0 §19 Table 27 (VMUNARY0, vs1=00011 vmsif); §15.5 (the vector mask set-including-first instruction; destination and source are mask registers); §15.1; §5.2 (mask elements have EEW=1)
    rvvcore_decode_map_vmsif_mvv: assert property (@(posedge clk)
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst_valid &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[88:87] == 2'b10 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[69:67] == 3'b010 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[86:81] == 6'b010100 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[74:70] == 5'b00011 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd_valid
            |-> u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[41:39] == 3'd1 &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[44:42] == 3'd1);

    // The one member of the cell whose two operands differ from each other,
    // which is the whole reason a row-level entry could not be written: the
    // source is a mask at EEW=1 and the destination holds a prefix sum in
    // SEW-wide elements.
    // evidence_locator:      RVV v1.0 §19 Table 27 (VMUNARY0, vs1=10000 viota); §15.8 ("The viota.m instruction reads a source vector mask register and writes to each element of the destination vector register group the sum of all the bits of elements in the mask register whose index is less than the element ... The result value is zero-extended to fill the destination element if SEW is wider than the result"); §5.2 (mask elements have EEW=1)
    rvvcore_decode_map_viota_mvv: assert property (@(posedge clk)
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst_valid &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[88:87] == 2'b10 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[69:67] == 3'b010 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[86:81] == 6'b010100 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[74:70] == 5'b10000 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd_valid
            |-> u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[41:39] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2) &&
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[44:42] == 3'd1);

    // evidence_locator:      RVV v1.0 §19 Table 27 (VMUNARY0, vs1=10001 vid); §15.9 ("The vid.v instruction writes each element's index to the destination vector register group, from 0 to vl-1"; the value is zero-extended or truncated to SEW); §15.9 ("The vs2 field of the instruction must be set to v0, otherwise the encoding is reserved" -- so there is no source operand to give a width to)
    rvvcore_decode_map_vid_mvv: assert property (@(posedge clk)
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst_valid &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[88:87] == 2'b10 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[69:67] == 3'b010 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[86:81] == 6'b010100 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[74:70] == 5'b10001 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd_valid
            |-> u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[41:39] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd2));

    // ---- §19 TABLE 22: VXUNARY0, OPMVV row 010010 ------------------------
    //
    // `rvvcore_decode_map_vxunary0_mvv' above states the half of §11.3 that
    // is true of the whole row -- "The destination has EEW equal to SEW and
    // EMUL equal to LMUL" -- and its note says the other half is not a
    // property of the row because "§11.3 fixes their source width per form".
    // Per form is what these two entries are. The row-level entry is not
    // touched and is not superseded: it claims `eew_vd' for all six forms
    // including the two this build does not decode, which is a wider claim
    // than either entry below makes and remains worth having on its own.
    //
    // EACH ENTRY IS GUARDED TO THE SEW AT WHICH ITS SOURCE WIDTH EXISTS.
    // At SEW=8 a vf2 source would be EEW=4 and at SEW=8 or 16 a vf4 source
    // would be EEW=4 or 2 -- widths §18.2's Table 19 does not give this
    // profile, so §11.3 reserves those encodings and nothing is claimed
    // about them. `rvvcore_inst_extension_source_supported' in
    // encoding-legality is the entry that states that reservation as a
    // supplier obligation; these two state the width contract that holds
    // where the encoding is legal, and the two are meant to be read together.
    // evidence_locator:      RVV v1.0 §19 Table 22 (VXUNARY0, vs1=00110 vzext.vf2, 00111 vsext.vf2); §11.3 ("The EEW of the source is 1/2, 1/4, or 1/8 of SEW ... The destination has EEW equal to SEW and EMUL equal to LMUL"); §18.2 Table 19 (Zve32x supported EEW 8, 16, 32)
    rvvcore_decode_map_vzext_vsext_vf2_mvv: assert property (@(posedge clk)
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst_valid &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[88:87] == 2'b10 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[69:67] == 3'b010 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[86:81] == 6'b010010 &&
        (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[74:70] == 5'b00110 ||
         u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[74:70] == 5'b00111) &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] != 3'b000 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd_valid
            |-> u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[44:42] ==
                (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] + 3'd1));

    // evidence_locator:      RVV v1.0 §19 Table 22 (VXUNARY0, vs1=00100 vzext.vf4, 00101 vsext.vf4); §11.3 ("The EEW of the source is 1/2, 1/4, or 1/8 of SEW"); §18.2 Table 19 (Zve32x supported EEW 8, 16, 32, so a SEW/4 source exists only at SEW=32)
    rvvcore_decode_map_vzext_vsext_vf4_mvv: assert property (@(posedge clk)
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst_valid &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[88:87] == 2'b10 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[69:67] == 3'b010 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[86:81] == 6'b010010 &&
        (u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[74:70] == 5'b00100 ||
         u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[74:70] == 5'b00101) &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6] == 3'b010 &&
        u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd_valid
            |-> u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.lcmd[44:42] ==
                u_dut.backend.u_decode_de1.\DECODE_UNIT[0].u_decode_unit .u_ari_decode.inst[8:6]);
endmodule
