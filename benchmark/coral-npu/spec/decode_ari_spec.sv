// Boundary specification for coral-npu's arithmetic decode unit.
//
// The point of this file is not the properties. It is where they come from.
//
// Every root constraint in the PLENA corpus has `evidence_independence =
// false': 110 of its 157 were read out of the RTL by us, and the rest come
// from the design's own headers, packages and one embedded assertion -- all
// inside the very design being checked. A rule derived from an
// implementation and then proved against that implementation is close to
// circular, and no amount of relabelling fixes it, because PLENA shipped no
// architecture document.
//
// RVV v1.0 is a published standard. Its legality rules exist independently of
// coral-npu, they have clause numbers, and a reader can check them without
// our say-so. Each property below therefore carries the clause it comes from,
// and `evidence_independence = true' is claimable here for the first time.
//
// WITH TWO EXCEPTIONS, ADDED 2026-08-01 and marked at the properties
// themselves: `coral_valid_lmul_supported' and `coral_vadd_group_alignment'
// read a field this design DERIVES (its reduced effective LMUL) rather than
// the architectural one, so their source is the design's own declaration and
// they carry `evidence_independence = false'. The clause each of them was
// written from is stated over the architectural field instead, by the two
// `_arch' entries added beside them. Keeping both, rather than repairing the
// old pair in place, is what lets the file stay honest about which of the two
// values a reader is being shown.
//
// SCOPE. The declared subset is the integer configuration this build
// implements: `VLEN_128', `ZVE32F_ON' off, so the floating-point instruction
// families are not merely unimplemented, they are absent from the encoding
// (`EXE_UNIT_e' has no FMA/FCVT/FCMP/FDIV members at all). Clauses about them
// are `inapplicable-by-configuration', not failures -- the same distinction
// the RVV audit of PLENA made visible, and the reason `isa_v_ele_op_available'
// had to exist there.
//
// THE BOUNDARY. `rvv_backend_decode_unit_ari' takes `inst[88:0]' and
// `inst_valid', and produces `lcmd[136:0]' and `lcmd_valid'. `inst' is an
// `RVVCmd', a packed struct whose first-declared member occupies the most
// significant bits (`TB_SUPPORT' is off, so `inst_pc' is absent):
//
//     [88:87]  opcode      RVVOpCode, 2 bits
//     [86:62]  bits        25 bits of encoded instruction
//     [61:30]  rs1         32 bits, already read from the scalar file
//     [29: 0]  arch_state  RVVConfigState -- vill, vl, vstart, ma, ta,
//                          xrm, xsat, sew, lmul, lmul_orig
//
// Widths are computed from `rvv_backend.svh' and `rvv_backend_define.svh'
// under `VLEN_128'; the layout is stated here so a reader can check the bit
// numbers rather than trust them.
//
// `arch_state' is itself a packed struct (`RVVConfigState',
// `rvv_backend.svh:65-80'), and a packed struct lays its FIRST-declared member
// in the MOST significant bits. With `VLEN_128' the widths are `VL_WIDTH =
// $clog2(128)+1 = 8' and `VSTART_WIDTH = $clog2(128) = 7'
// (`rvv_backend_define.svh:153-154'), and `ZVE32F_ON' is off so `frm' is
// compiled out. Summing from the top gives the thirty bits:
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
//                          30  = the declared width of `arch_state', which is
//                                the check.
//
// ONE TRAP WORTH STATING LOUDLY, and it is the reason two entries below exist
// in two versions. The RVV architectural field `vtype.vlmul' is `lmul_orig',
// i.e. **[2:0]**. `lmul' at [5:3] is coral's own EFFECTIVE LMUL, recomputed
// from `vl' when `REDUCE_LMUL' is on -- it is on, and the recomputation is
// `RvvFrontEnd.sv:250' (lmul := lmul_orig) followed by `:254' onwards (reduce
// it against vl). An entry stated over [5:3] is therefore about a value the
// DESIGN declares it computes; only an entry stated over [2:0] is about the
// architectural field a clause of the standard speaks of. The RVVLMUL encoding
// is the standard's signed vlmul (RVV v1.0 §3.4.2): 000=1, 001=2, 010=4,
// 011=8, 100=reserved, 101=1/8, 110=1/4, 111=1/2. The same trap is stated in
// `rvvcore_spec.sv''s header, where every vtype entry reads [2:0].
//
// THE PROPERTIES ARE GROUPED BY KIND, one section per kind, and each
// section's banner carries the kind's provenance as `// field: value' lines,
// exactly as in the PLENA specs. A line of the same shape above one property
// overrides the section's value for that property.
//
// NO `disable iff (rst)' ANYWHERE IN THIS FILE: this decode unit is
// combinational and has no reset port at all, so an abort condition naming
// one cannot be carried into it -- exactly the DISABLE-IFF-INCOMPATIBLE
// refusal, met here on the first property written for a new design. The same
// trade-off was made for PLENA's memories: the clause is dropped rather than
// the property, and the omission is stated rather than hidden.

module decode_ari_spec(
    input logic clk,
    input logic inst_valid,
    input logic [88:0] inst,
    output logic lcmd_valid,
    output logic [136:0] lcmd
);

    \rvv_backend_decode_unit_ari$RvvCore.backend.u_decode_de1.DECODE_UNIT[0].u_decode_unit.u_ari_decode
    u_dut(
        .inst_valid(inst_valid),
        .inst(inst),
        .lcmd_valid(lcmd_valid),
        .lcmd(lcmd)
    );

    // =====================================================================
    // encoding-legality
    //
    // RVV v1.0 §5 "Vector Instruction Formats" defines three major opcode
    // categories for vector instructions, and coral encodes them in two bits
    // as LOAD=0, STORE=1, RVV=2. The fourth encoding is not a category the
    // standard defines.
    //
    // MERGED 2026-08-02 (17 -> 9): this section's class is now `instruction-legality'; the pre-merge name is kept as `semantic_subclass'.
    // semantic_class:        instruction-legality
    // semantic_subclass:     encoding-legality
    // semantic_domain:       ISA
    // evidence_origin:       external-normative-document
    // evidence_locator:      RVV v1.0 §5
    // evidence_independence: true
    // reference_type:        R1
    // =====================================================================

    rvv_opcode_defined: assume property (@(posedge clk)
        inst_valid |-> inst[88:87] != 2'b11);

    // Configuration-setting instructions use OPCFG and update vl/vtype;
    // they are not arithmetic commands for this boundary. Qualifying the
    // rule with the RVV major category keeps LOAD/STORE payload bits out of
    // an arithmetic-format judgement.
    // evidence_locator:      RVV v1.0 §6; §10.1 Table 15 (OPCFG=3'b111)
    coral_no_config_in_arithmetic: assume property (@(posedge clk)
        inst_valid && inst[88:87] == 2'b10
            |-> inst[69:67] != 3'b111);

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
    coral_map_vadd: assert property (@(posedge clk)
        inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b000 &&
        inst[86:81] == 6'b000000 && lcmd_valid
            |-> lcmd[41:39] == (inst[8:6] + 3'd2) &&
                lcmd[44:42] == (inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 000010 x OPIVV = vsub); §11.1; §5.2
    coral_map_vsub: assert property (@(posedge clk)
        inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b000 &&
        inst[86:81] == 6'b000010 && lcmd_valid
            |-> lcmd[41:39] == (inst[8:6] + 3'd2) &&
                lcmd[44:42] == (inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 000100 x OPIVV = vminu); §11.9; §5.2
    coral_map_vminu: assert property (@(posedge clk)
        inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b000 &&
        inst[86:81] == 6'b000100 && lcmd_valid
            |-> lcmd[41:39] == (inst[8:6] + 3'd2) &&
                lcmd[44:42] == (inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 000101 x OPIVV = vmin); §11.9; §5.2
    coral_map_vmin: assert property (@(posedge clk)
        inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b000 &&
        inst[86:81] == 6'b000101 && lcmd_valid
            |-> lcmd[41:39] == (inst[8:6] + 3'd2) &&
                lcmd[44:42] == (inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 000110 x OPIVV = vmaxu); §11.9; §5.2
    coral_map_vmaxu: assert property (@(posedge clk)
        inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b000 &&
        inst[86:81] == 6'b000110 && lcmd_valid
            |-> lcmd[41:39] == (inst[8:6] + 3'd2) &&
                lcmd[44:42] == (inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 000111 x OPIVV = vmax); §11.9; §5.2
    coral_map_vmax: assert property (@(posedge clk)
        inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b000 &&
        inst[86:81] == 6'b000111 && lcmd_valid
            |-> lcmd[41:39] == (inst[8:6] + 3'd2) &&
                lcmd[44:42] == (inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 001001 x OPIVV = vand); §11.5; §5.2
    coral_map_vand: assert property (@(posedge clk)
        inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b000 &&
        inst[86:81] == 6'b001001 && lcmd_valid
            |-> lcmd[41:39] == (inst[8:6] + 3'd2) &&
                lcmd[44:42] == (inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 001010 x OPIVV = vor); §11.5; §5.2
    coral_map_vor: assert property (@(posedge clk)
        inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b000 &&
        inst[86:81] == 6'b001010 && lcmd_valid
            |-> lcmd[41:39] == (inst[8:6] + 3'd2) &&
                lcmd[44:42] == (inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 001011 x OPIVV = vxor); §11.5; §5.2
    coral_map_vxor: assert property (@(posedge clk)
        inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b000 &&
        inst[86:81] == 6'b001011 && lcmd_valid
            |-> lcmd[41:39] == (inst[8:6] + 3'd2) &&
                lcmd[44:42] == (inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 010000 x OPIVV = vadc); §11.4; §5.2
    coral_map_vadc: assert property (@(posedge clk)
        inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b000 &&
        inst[86:81] == 6'b010000 && lcmd_valid
            |-> lcmd[41:39] == (inst[8:6] + 3'd2) &&
                lcmd[44:42] == (inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 010010 x OPIVV = vsbc); §11.4; §5.2
    coral_map_vsbc: assert property (@(posedge clk)
        inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b000 &&
        inst[86:81] == 6'b010010 && lcmd_valid
            |-> lcmd[41:39] == (inst[8:6] + 3'd2) &&
                lcmd[44:42] == (inst[8:6] + 3'd2));

    // This row is two instructions selected by vm -- vmerge reads vs2, the
    // vm=1 move form does not -- so what the row fixes for BOTH is the
    // destination, and only the destination is stated. Naming vs2 here would
    // be reading the row as if it held one instruction.
    // evidence_locator:      RVV v1.0 §19 (row 010111 x OPIVV = vmerge/vmv); §11.15; §11.16; §5.2
    coral_map_vmerge_vmv: assert property (@(posedge clk)
        inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b000 &&
        inst[86:81] == 6'b010111 && lcmd_valid
            |-> lcmd[41:39] == (inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 100000 x OPIVV = vsaddu); §12.1; §5.2
    coral_map_vsaddu: assert property (@(posedge clk)
        inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b000 &&
        inst[86:81] == 6'b100000 && lcmd_valid
            |-> lcmd[41:39] == (inst[8:6] + 3'd2) &&
                lcmd[44:42] == (inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 100001 x OPIVV = vsadd); §12.1; §5.2
    coral_map_vsadd: assert property (@(posedge clk)
        inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b000 &&
        inst[86:81] == 6'b100001 && lcmd_valid
            |-> lcmd[41:39] == (inst[8:6] + 3'd2) &&
                lcmd[44:42] == (inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 100010 x OPIVV = vssubu); §12.1; §5.2
    coral_map_vssubu: assert property (@(posedge clk)
        inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b000 &&
        inst[86:81] == 6'b100010 && lcmd_valid
            |-> lcmd[41:39] == (inst[8:6] + 3'd2) &&
                lcmd[44:42] == (inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 100011 x OPIVV = vssub); §12.1; §5.2
    coral_map_vssub: assert property (@(posedge clk)
        inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b000 &&
        inst[86:81] == 6'b100011 && lcmd_valid
            |-> lcmd[41:39] == (inst[8:6] + 3'd2) &&
                lcmd[44:42] == (inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 100101 x OPIVV = vsll); §11.6; §5.2
    coral_map_vsll: assert property (@(posedge clk)
        inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b000 &&
        inst[86:81] == 6'b100101 && lcmd_valid
            |-> lcmd[41:39] == (inst[8:6] + 3'd2) &&
                lcmd[44:42] == (inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 100111 x OPIVV = vsmul); §12.3; §5.2
    coral_map_vsmul: assert property (@(posedge clk)
        inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b000 &&
        inst[86:81] == 6'b100111 && lcmd_valid
            |-> lcmd[41:39] == (inst[8:6] + 3'd2) &&
                lcmd[44:42] == (inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 101000 x OPIVV = vsrl); §11.6; §5.2
    coral_map_vsrl: assert property (@(posedge clk)
        inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b000 &&
        inst[86:81] == 6'b101000 && lcmd_valid
            |-> lcmd[41:39] == (inst[8:6] + 3'd2) &&
                lcmd[44:42] == (inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 101001 x OPIVV = vsra); §11.6; §5.2
    coral_map_vsra: assert property (@(posedge clk)
        inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b000 &&
        inst[86:81] == 6'b101001 && lcmd_valid
            |-> lcmd[41:39] == (inst[8:6] + 3'd2) &&
                lcmd[44:42] == (inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 101010 x OPIVV = vssrl); §12.4; §5.2
    coral_map_vssrl: assert property (@(posedge clk)
        inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b000 &&
        inst[86:81] == 6'b101010 && lcmd_valid
            |-> lcmd[41:39] == (inst[8:6] + 3'd2) &&
                lcmd[44:42] == (inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 101011 x OPIVV = vssra); §12.4; §5.2
    coral_map_vssra: assert property (@(posedge clk)
        inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b000 &&
        inst[86:81] == 6'b101011 && lcmd_valid
            |-> lcmd[41:39] == (inst[8:6] + 3'd2) &&
                lcmd[44:42] == (inst[8:6] + 3'd2));

    // ---- register gather: the index operand is the whole point -----------
    //
    // §16.4: "The vrgather.vv form uses SEW/LMUL for both the data and
    // indices. The vrgatherei16.vv form uses SEW/LMUL for the data in vs2
    // but EEW=16 ... for the indices in vs1." Two adjacent rows that differ
    // in exactly one width field, which is why both are written and why
    // these are the two entries in this family that name `eew_vs1'.

    // evidence_locator:      RVV v1.0 §19 (row 001100 x OPIVV = vrgather); §16.4
    coral_map_vrgather: assert property (@(posedge clk)
        inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b000 &&
        inst[86:81] == 6'b001100 && lcmd_valid
            |-> lcmd[41:39] == (inst[8:6] + 3'd2) &&
                lcmd[44:42] == (inst[8:6] + 3'd2) &&
                lcmd[47:45] == (inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 001110 x OPIVV = vrgatherei16); §16.4
    coral_map_vrgatherei16: assert property (@(posedge clk)
        inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b000 &&
        inst[86:81] == 6'b001110 && lcmd_valid
            |-> lcmd[41:39] == (inst[8:6] + 3'd2) &&
                lcmd[44:42] == (inst[8:6] + 3'd2) &&
                lcmd[47:45] == 3'd3);

    // ---- rows whose destination is a mask: vd at EEW=1 --------------------
    //
    // §5.2: "For the purpose of determining register group overlap
    // constraints, mask elements have EEW=1." §11.8 gives the compares a mask
    // destination and §11.4 gives the carry-out instructions one. A decoder
    // that reported these as single-width would be describing a different
    // instruction: the destination is a mask register, not a vector of
    // elements.

    // evidence_locator:      RVV v1.0 §19 (row 010001 x OPIVV = vmadc); §11.4; §5.2
    coral_map_vmadc: assert property (@(posedge clk)
        inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b000 &&
        inst[86:81] == 6'b010001 && lcmd_valid
            |-> lcmd[41:39] == 3'd1 &&
                lcmd[44:42] == (inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 010011 x OPIVV = vmsbc); §11.4; §5.2
    coral_map_vmsbc: assert property (@(posedge clk)
        inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b000 &&
        inst[86:81] == 6'b010011 && lcmd_valid
            |-> lcmd[41:39] == 3'd1 &&
                lcmd[44:42] == (inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 011000 x OPIVV = vmseq); §11.8; §5.2
    coral_map_vmseq: assert property (@(posedge clk)
        inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b000 &&
        inst[86:81] == 6'b011000 && lcmd_valid
            |-> lcmd[41:39] == 3'd1 &&
                lcmd[44:42] == (inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 011001 x OPIVV = vmsne); §11.8; §5.2
    coral_map_vmsne: assert property (@(posedge clk)
        inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b000 &&
        inst[86:81] == 6'b011001 && lcmd_valid
            |-> lcmd[41:39] == 3'd1 &&
                lcmd[44:42] == (inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 011010 x OPIVV = vmsltu); §11.8; §5.2
    coral_map_vmsltu: assert property (@(posedge clk)
        inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b000 &&
        inst[86:81] == 6'b011010 && lcmd_valid
            |-> lcmd[41:39] == 3'd1 &&
                lcmd[44:42] == (inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 011011 x OPIVV = vmslt); §11.8; §5.2
    coral_map_vmslt: assert property (@(posedge clk)
        inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b000 &&
        inst[86:81] == 6'b011011 && lcmd_valid
            |-> lcmd[41:39] == 3'd1 &&
                lcmd[44:42] == (inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 011100 x OPIVV = vmsleu); §11.8; §5.2
    coral_map_vmsleu: assert property (@(posedge clk)
        inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b000 &&
        inst[86:81] == 6'b011100 && lcmd_valid
            |-> lcmd[41:39] == 3'd1 &&
                lcmd[44:42] == (inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 011101 x OPIVV = vmsle); §11.8; §5.2
    coral_map_vmsle: assert property (@(posedge clk)
        inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b000 &&
        inst[86:81] == 6'b011101 && lcmd_valid
            |-> lcmd[41:39] == 3'd1 &&
                lcmd[44:42] == (inst[8:6] + 3'd2));

    // ---- narrowing rows: the source is the double-width one ---------------
    //
    // §5.2: "Narrowing instructions have a source operand that has
    // EEW=2*SEW ... but with a destination where EEW=SEW." These four rows
    // are the integer and fixed-point narrowings this profile mandates; the
    // asymmetry between vd and vs2 IS the instruction, so both fields are
    // named.

    // evidence_locator:      RVV v1.0 §19 (row 101100 x OPIVV = vnsrl); §11.7; §5.2
    coral_map_vnsrl: assert property (@(posedge clk)
        inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b000 &&
        inst[86:81] == 6'b101100 && lcmd_valid
            |-> lcmd[41:39] == (inst[8:6] + 3'd2) &&
                lcmd[44:42] == (inst[8:6] + 3'd3));

    // evidence_locator:      RVV v1.0 §19 (row 101101 x OPIVV = vnsra); §11.7; §5.2
    coral_map_vnsra: assert property (@(posedge clk)
        inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b000 &&
        inst[86:81] == 6'b101101 && lcmd_valid
            |-> lcmd[41:39] == (inst[8:6] + 3'd2) &&
                lcmd[44:42] == (inst[8:6] + 3'd3));

    // evidence_locator:      RVV v1.0 §19 (row 101110 x OPIVV = vnclipu); §12.5; §5.2
    coral_map_vnclipu: assert property (@(posedge clk)
        inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b000 &&
        inst[86:81] == 6'b101110 && lcmd_valid
            |-> lcmd[41:39] == (inst[8:6] + 3'd2) &&
                lcmd[44:42] == (inst[8:6] + 3'd3));

    // evidence_locator:      RVV v1.0 §19 (row 101111 x OPIVV = vnclip); §12.5; §5.2
    coral_map_vnclip: assert property (@(posedge clk)
        inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b000 &&
        inst[86:81] == 6'b101111 && lcmd_valid
            |-> lcmd[41:39] == (inst[8:6] + 3'd2) &&
                lcmd[44:42] == (inst[8:6] + 3'd3));

    // ---- widening reductions: the destination is the double-width one -----
    //
    // §14.2, in the standard's own comment: "vwredsumu.vs vd, vs2, vs1, vm #
    // 2*SEW = 2*SEW + sum(zero-extend(SEW))" -- the vector source is read at
    // SEW and the accumulator and result are 2*SEW. The mirror image of the
    // narrowing rows, and the last two occupied rows of this column.

    // evidence_locator:      RVV v1.0 §19 (row 110000 x OPIVV = vwredsumu); §14.2; §5.2
    coral_map_vwredsumu: assert property (@(posedge clk)
        inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b000 &&
        inst[86:81] == 6'b110000 && lcmd_valid
            |-> lcmd[41:39] == (inst[8:6] + 3'd3) &&
                lcmd[44:42] == (inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 110001 x OPIVV = vwredsum); §14.2; §5.2
    coral_map_vwredsum: assert property (@(posedge clk)
        inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b000 &&
        inst[86:81] == 6'b110001 && lcmd_valid
            |-> lcmd[41:39] == (inst[8:6] + 3'd3) &&
                lcmd[44:42] == (inst[8:6] + 3'd2));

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
    coral_map_vadd_vx: assert property (@(posedge clk)
        inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b100 &&
        inst[86:81] == 6'b000000 && lcmd_valid
            |-> lcmd[41:39] == (inst[8:6] + 3'd2) &&
                lcmd[44:42] == (inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 000010 x OPIVX = vsub); §11.1; §5.2
    coral_map_vsub_vx: assert property (@(posedge clk)
        inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b100 &&
        inst[86:81] == 6'b000010 && lcmd_valid
            |-> lcmd[41:39] == (inst[8:6] + 3'd2) &&
                lcmd[44:42] == (inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 000011 x OPIVX = vrsub); §11.1; §5.2
    coral_map_vrsub_vx: assert property (@(posedge clk)
        inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b100 &&
        inst[86:81] == 6'b000011 && lcmd_valid
            |-> lcmd[41:39] == (inst[8:6] + 3'd2) &&
                lcmd[44:42] == (inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 000100 x OPIVX = vminu); §11.9; §5.2
    coral_map_vminu_vx: assert property (@(posedge clk)
        inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b100 &&
        inst[86:81] == 6'b000100 && lcmd_valid
            |-> lcmd[41:39] == (inst[8:6] + 3'd2) &&
                lcmd[44:42] == (inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 000101 x OPIVX = vmin); §11.9; §5.2
    coral_map_vmin_vx: assert property (@(posedge clk)
        inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b100 &&
        inst[86:81] == 6'b000101 && lcmd_valid
            |-> lcmd[41:39] == (inst[8:6] + 3'd2) &&
                lcmd[44:42] == (inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 000110 x OPIVX = vmaxu); §11.9; §5.2
    coral_map_vmaxu_vx: assert property (@(posedge clk)
        inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b100 &&
        inst[86:81] == 6'b000110 && lcmd_valid
            |-> lcmd[41:39] == (inst[8:6] + 3'd2) &&
                lcmd[44:42] == (inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 000111 x OPIVX = vmax); §11.9; §5.2
    coral_map_vmax_vx: assert property (@(posedge clk)
        inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b100 &&
        inst[86:81] == 6'b000111 && lcmd_valid
            |-> lcmd[41:39] == (inst[8:6] + 3'd2) &&
                lcmd[44:42] == (inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 001001 x OPIVX = vand); §11.5; §5.2
    coral_map_vand_vx: assert property (@(posedge clk)
        inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b100 &&
        inst[86:81] == 6'b001001 && lcmd_valid
            |-> lcmd[41:39] == (inst[8:6] + 3'd2) &&
                lcmd[44:42] == (inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 001010 x OPIVX = vor); §11.5; §5.2
    coral_map_vor_vx: assert property (@(posedge clk)
        inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b100 &&
        inst[86:81] == 6'b001010 && lcmd_valid
            |-> lcmd[41:39] == (inst[8:6] + 3'd2) &&
                lcmd[44:42] == (inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 001011 x OPIVX = vxor); §11.5; §5.2
    coral_map_vxor_vx: assert property (@(posedge clk)
        inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b100 &&
        inst[86:81] == 6'b001011 && lcmd_valid
            |-> lcmd[41:39] == (inst[8:6] + 3'd2) &&
                lcmd[44:42] == (inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 010000 x OPIVX = vadc); §11.4; §5.2
    coral_map_vadc_vx: assert property (@(posedge clk)
        inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b100 &&
        inst[86:81] == 6'b010000 && lcmd_valid
            |-> lcmd[41:39] == (inst[8:6] + 3'd2) &&
                lcmd[44:42] == (inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 010010 x OPIVX = vsbc); §11.4; §5.2
    coral_map_vsbc_vx: assert property (@(posedge clk)
        inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b100 &&
        inst[86:81] == 6'b010010 && lcmd_valid
            |-> lcmd[41:39] == (inst[8:6] + 3'd2) &&
                lcmd[44:42] == (inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 100000 x OPIVX = vsaddu); §12.1; §5.2
    coral_map_vsaddu_vx: assert property (@(posedge clk)
        inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b100 &&
        inst[86:81] == 6'b100000 && lcmd_valid
            |-> lcmd[41:39] == (inst[8:6] + 3'd2) &&
                lcmd[44:42] == (inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 100001 x OPIVX = vsadd); §12.1; §5.2
    coral_map_vsadd_vx: assert property (@(posedge clk)
        inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b100 &&
        inst[86:81] == 6'b100001 && lcmd_valid
            |-> lcmd[41:39] == (inst[8:6] + 3'd2) &&
                lcmd[44:42] == (inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 100010 x OPIVX = vssubu); §12.1; §5.2
    coral_map_vssubu_vx: assert property (@(posedge clk)
        inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b100 &&
        inst[86:81] == 6'b100010 && lcmd_valid
            |-> lcmd[41:39] == (inst[8:6] + 3'd2) &&
                lcmd[44:42] == (inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 100011 x OPIVX = vssub); §12.1; §5.2
    coral_map_vssub_vx: assert property (@(posedge clk)
        inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b100 &&
        inst[86:81] == 6'b100011 && lcmd_valid
            |-> lcmd[41:39] == (inst[8:6] + 3'd2) &&
                lcmd[44:42] == (inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 100101 x OPIVX = vsll); §11.6; §5.2
    coral_map_vsll_vx: assert property (@(posedge clk)
        inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b100 &&
        inst[86:81] == 6'b100101 && lcmd_valid
            |-> lcmd[41:39] == (inst[8:6] + 3'd2) &&
                lcmd[44:42] == (inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 100111 x OPIVX = vsmul); §12.3; §5.2
    coral_map_vsmul_vx: assert property (@(posedge clk)
        inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b100 &&
        inst[86:81] == 6'b100111 && lcmd_valid
            |-> lcmd[41:39] == (inst[8:6] + 3'd2) &&
                lcmd[44:42] == (inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 101000 x OPIVX = vsrl); §11.6; §5.2
    coral_map_vsrl_vx: assert property (@(posedge clk)
        inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b100 &&
        inst[86:81] == 6'b101000 && lcmd_valid
            |-> lcmd[41:39] == (inst[8:6] + 3'd2) &&
                lcmd[44:42] == (inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 101001 x OPIVX = vsra); §11.6; §5.2
    coral_map_vsra_vx: assert property (@(posedge clk)
        inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b100 &&
        inst[86:81] == 6'b101001 && lcmd_valid
            |-> lcmd[41:39] == (inst[8:6] + 3'd2) &&
                lcmd[44:42] == (inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 101010 x OPIVX = vssrl); §12.4; §5.2
    coral_map_vssrl_vx: assert property (@(posedge clk)
        inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b100 &&
        inst[86:81] == 6'b101010 && lcmd_valid
            |-> lcmd[41:39] == (inst[8:6] + 3'd2) &&
                lcmd[44:42] == (inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 101011 x OPIVX = vssra); §12.4; §5.2
    coral_map_vssra_vx: assert property (@(posedge clk)
        inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b100 &&
        inst[86:81] == 6'b101011 && lcmd_valid
            |-> lcmd[41:39] == (inst[8:6] + 3'd2) &&
                lcmd[44:42] == (inst[8:6] + 3'd2));

    // permutation rows whose scalar operand is an INDEX or an OFFSET, not a
    // datum. §16.4 for the vector-scalar gather: "These read one element from
    // the source vector at the given index" -- the data stay at SEW/LMUL and
    // only the index moved into the x register. §16.3.1/§16.3.2 move elements
    // within one register group, so source and destination are the same width;
    // neither clause states an exception to §5.2's default, and an exception is
    // what §5.2 requires before a width departs from SEW.

    // evidence_locator:      RVV v1.0 §19 (row 001100 x OPIVX = vrgather); §16.4; §5.2
    coral_map_vrgather_vx: assert property (@(posedge clk)
        inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b100 &&
        inst[86:81] == 6'b001100 && lcmd_valid
            |-> lcmd[41:39] == (inst[8:6] + 3'd2) &&
                lcmd[44:42] == (inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 001110 x OPIVX = vslideup); §16.3.1; §5.2
    coral_map_vslideup_vx: assert property (@(posedge clk)
        inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b100 &&
        inst[86:81] == 6'b001110 && lcmd_valid
            |-> lcmd[41:39] == (inst[8:6] + 3'd2) &&
                lcmd[44:42] == (inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 001111 x OPIVX = vslidedown); §16.3.2; §5.2
    coral_map_vslidedown_vx: assert property (@(posedge clk)
        inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b100 &&
        inst[86:81] == 6'b001111 && lcmd_valid
            |-> lcmd[41:39] == (inst[8:6] + 3'd2) &&
                lcmd[44:42] == (inst[8:6] + 3'd2));

    // The vm bit splits this row into vmerge.vxm (§11.15, reads vs2) and
    // vmv.v.x (§11.16, does not), exactly as in the OPIVV column, so only the
    // destination is common to both and only the destination is stated.

    // evidence_locator:      RVV v1.0 §19 (row 010111 x OPIVX = vmerge/vmv); §11.15; §11.16; §5.2
    coral_map_vmerge_vmv_vx: assert property (@(posedge clk)
        inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b100 &&
        inst[86:81] == 6'b010111 && lcmd_valid
            |-> lcmd[41:39] == (inst[8:6] + 3'd2));

    // rows whose destination is a mask: vd at EEW=1 (§5.2), vs2 at SEW.
    // §11.4 for the carry-out pair, §11.8 for the compares. Note that this
    // column carries two compares the V column does not have at all -- vmsgtu
    // and vmsgt exist only against a scalar or an immediate, because the
    // vector-vector case is covered by reversing the operands of vmslt.

    // evidence_locator:      RVV v1.0 §19 (row 010001 x OPIVX = vmadc); §11.4; §5.2
    coral_map_vmadc_vx: assert property (@(posedge clk)
        inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b100 &&
        inst[86:81] == 6'b010001 && lcmd_valid
            |-> lcmd[41:39] == 3'd1 &&
                lcmd[44:42] == (inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 010011 x OPIVX = vmsbc); §11.4; §5.2
    coral_map_vmsbc_vx: assert property (@(posedge clk)
        inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b100 &&
        inst[86:81] == 6'b010011 && lcmd_valid
            |-> lcmd[41:39] == 3'd1 &&
                lcmd[44:42] == (inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 011000 x OPIVX = vmseq); §11.8; §5.2
    coral_map_vmseq_vx: assert property (@(posedge clk)
        inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b100 &&
        inst[86:81] == 6'b011000 && lcmd_valid
            |-> lcmd[41:39] == 3'd1 &&
                lcmd[44:42] == (inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 011001 x OPIVX = vmsne); §11.8; §5.2
    coral_map_vmsne_vx: assert property (@(posedge clk)
        inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b100 &&
        inst[86:81] == 6'b011001 && lcmd_valid
            |-> lcmd[41:39] == 3'd1 &&
                lcmd[44:42] == (inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 011010 x OPIVX = vmsltu); §11.8; §5.2
    coral_map_vmsltu_vx: assert property (@(posedge clk)
        inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b100 &&
        inst[86:81] == 6'b011010 && lcmd_valid
            |-> lcmd[41:39] == 3'd1 &&
                lcmd[44:42] == (inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 011011 x OPIVX = vmslt); §11.8; §5.2
    coral_map_vmslt_vx: assert property (@(posedge clk)
        inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b100 &&
        inst[86:81] == 6'b011011 && lcmd_valid
            |-> lcmd[41:39] == 3'd1 &&
                lcmd[44:42] == (inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 011100 x OPIVX = vmsleu); §11.8; §5.2
    coral_map_vmsleu_vx: assert property (@(posedge clk)
        inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b100 &&
        inst[86:81] == 6'b011100 && lcmd_valid
            |-> lcmd[41:39] == 3'd1 &&
                lcmd[44:42] == (inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 011101 x OPIVX = vmsle); §11.8; §5.2
    coral_map_vmsle_vx: assert property (@(posedge clk)
        inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b100 &&
        inst[86:81] == 6'b011101 && lcmd_valid
            |-> lcmd[41:39] == 3'd1 &&
                lcmd[44:42] == (inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 011110 x OPIVX = vmsgtu); §11.8; §5.2
    coral_map_vmsgtu_vx: assert property (@(posedge clk)
        inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b100 &&
        inst[86:81] == 6'b011110 && lcmd_valid
            |-> lcmd[41:39] == 3'd1 &&
                lcmd[44:42] == (inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 011111 x OPIVX = vmsgt); §11.8; §5.2
    coral_map_vmsgt_vx: assert property (@(posedge clk)
        inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b100 &&
        inst[86:81] == 6'b011111 && lcmd_valid
            |-> lcmd[41:39] == 3'd1 &&
                lcmd[44:42] == (inst[8:6] + 3'd2));

    // narrowing rows: vs2 at 2*SEW, vd at SEW (§5.2's narrowing sentence).

    // evidence_locator:      RVV v1.0 §19 (row 101100 x OPIVX = vnsrl); §11.7; §5.2
    coral_map_vnsrl_vx: assert property (@(posedge clk)
        inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b100 &&
        inst[86:81] == 6'b101100 && lcmd_valid
            |-> lcmd[41:39] == (inst[8:6] + 3'd2) &&
                lcmd[44:42] == (inst[8:6] + 3'd3));

    // evidence_locator:      RVV v1.0 §19 (row 101101 x OPIVX = vnsra); §11.7; §5.2
    coral_map_vnsra_vx: assert property (@(posedge clk)
        inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b100 &&
        inst[86:81] == 6'b101101 && lcmd_valid
            |-> lcmd[41:39] == (inst[8:6] + 3'd2) &&
                lcmd[44:42] == (inst[8:6] + 3'd3));

    // evidence_locator:      RVV v1.0 §19 (row 101110 x OPIVX = vnclipu); §12.5; §5.2
    coral_map_vnclipu_vx: assert property (@(posedge clk)
        inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b100 &&
        inst[86:81] == 6'b101110 && lcmd_valid
            |-> lcmd[41:39] == (inst[8:6] + 3'd2) &&
                lcmd[44:42] == (inst[8:6] + 3'd3));

    // evidence_locator:      RVV v1.0 §19 (row 101111 x OPIVX = vnclip); §12.5; §5.2
    coral_map_vnclip_vx: assert property (@(posedge clk)
        inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b100 &&
        inst[86:81] == 6'b101111 && lcmd_valid
            |-> lcmd[41:39] == (inst[8:6] + 3'd2) &&
                lcmd[44:42] == (inst[8:6] + 3'd3));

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
    coral_map_vadd_vi: assert property (@(posedge clk)
        inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b011 &&
        inst[86:81] == 6'b000000 && lcmd_valid
            |-> lcmd[41:39] == (inst[8:6] + 3'd2) &&
                lcmd[44:42] == (inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 000011 x OPIVI = vrsub); §11.1; §5.2
    coral_map_vrsub_vi: assert property (@(posedge clk)
        inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b011 &&
        inst[86:81] == 6'b000011 && lcmd_valid
            |-> lcmd[41:39] == (inst[8:6] + 3'd2) &&
                lcmd[44:42] == (inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 001001 x OPIVI = vand); §11.5; §5.2
    coral_map_vand_vi: assert property (@(posedge clk)
        inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b011 &&
        inst[86:81] == 6'b001001 && lcmd_valid
            |-> lcmd[41:39] == (inst[8:6] + 3'd2) &&
                lcmd[44:42] == (inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 001010 x OPIVI = vor); §11.5; §5.2
    coral_map_vor_vi: assert property (@(posedge clk)
        inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b011 &&
        inst[86:81] == 6'b001010 && lcmd_valid
            |-> lcmd[41:39] == (inst[8:6] + 3'd2) &&
                lcmd[44:42] == (inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 001011 x OPIVI = vxor); §11.5; §5.2
    coral_map_vxor_vi: assert property (@(posedge clk)
        inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b011 &&
        inst[86:81] == 6'b001011 && lcmd_valid
            |-> lcmd[41:39] == (inst[8:6] + 3'd2) &&
                lcmd[44:42] == (inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 010000 x OPIVI = vadc); §11.4; §5.2
    coral_map_vadc_vi: assert property (@(posedge clk)
        inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b011 &&
        inst[86:81] == 6'b010000 && lcmd_valid
            |-> lcmd[41:39] == (inst[8:6] + 3'd2) &&
                lcmd[44:42] == (inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 100000 x OPIVI = vsaddu); §12.1; §5.2
    coral_map_vsaddu_vi: assert property (@(posedge clk)
        inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b011 &&
        inst[86:81] == 6'b100000 && lcmd_valid
            |-> lcmd[41:39] == (inst[8:6] + 3'd2) &&
                lcmd[44:42] == (inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 100001 x OPIVI = vsadd); §12.1; §5.2
    coral_map_vsadd_vi: assert property (@(posedge clk)
        inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b011 &&
        inst[86:81] == 6'b100001 && lcmd_valid
            |-> lcmd[41:39] == (inst[8:6] + 3'd2) &&
                lcmd[44:42] == (inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 100101 x OPIVI = vsll); §11.6; §5.2
    coral_map_vsll_vi: assert property (@(posedge clk)
        inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b011 &&
        inst[86:81] == 6'b100101 && lcmd_valid
            |-> lcmd[41:39] == (inst[8:6] + 3'd2) &&
                lcmd[44:42] == (inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 101000 x OPIVI = vsrl); §11.6; §5.2
    coral_map_vsrl_vi: assert property (@(posedge clk)
        inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b011 &&
        inst[86:81] == 6'b101000 && lcmd_valid
            |-> lcmd[41:39] == (inst[8:6] + 3'd2) &&
                lcmd[44:42] == (inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 101001 x OPIVI = vsra); §11.6; §5.2
    coral_map_vsra_vi: assert property (@(posedge clk)
        inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b011 &&
        inst[86:81] == 6'b101001 && lcmd_valid
            |-> lcmd[41:39] == (inst[8:6] + 3'd2) &&
                lcmd[44:42] == (inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 101010 x OPIVI = vssrl); §12.4; §5.2
    coral_map_vssrl_vi: assert property (@(posedge clk)
        inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b011 &&
        inst[86:81] == 6'b101010 && lcmd_valid
            |-> lcmd[41:39] == (inst[8:6] + 3'd2) &&
                lcmd[44:42] == (inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 101011 x OPIVI = vssra); §12.4; §5.2
    coral_map_vssra_vi: assert property (@(posedge clk)
        inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b011 &&
        inst[86:81] == 6'b101011 && lcmd_valid
            |-> lcmd[41:39] == (inst[8:6] + 3'd2) &&
                lcmd[44:42] == (inst[8:6] + 3'd2));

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
    coral_map_vrgather_vi: assert property (@(posedge clk)
        inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b011 &&
        inst[86:81] == 6'b001100 && lcmd_valid
            |-> lcmd[41:39] == (inst[8:6] + 3'd2) &&
                lcmd[44:42] == (inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 001110 x OPIVI = vslideup); §16.3.1; §5.2
    coral_map_vslideup_vi: assert property (@(posedge clk)
        inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b011 &&
        inst[86:81] == 6'b001110 && lcmd_valid
            |-> lcmd[41:39] == (inst[8:6] + 3'd2) &&
                lcmd[44:42] == (inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 001111 x OPIVI = vslidedown); §16.3.2; §5.2
    coral_map_vslidedown_vi: assert property (@(posedge clk)
        inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b011 &&
        inst[86:81] == 6'b001111 && lcmd_valid
            |-> lcmd[41:39] == (inst[8:6] + 3'd2) &&
                lcmd[44:42] == (inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 100111 x OPIVI = vmv<nr>r); §16.6
    coral_map_vmvnrr_vi: assert property (@(posedge clk)
        inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b011 &&
        inst[86:81] == 6'b100111 && lcmd_valid
            |-> lcmd[41:39] == (inst[8:6] + 3'd2) &&
                lcmd[44:42] == (inst[8:6] + 3'd2));

    // vmerge.vim / vmv.v.i: two instructions under one vm bit, destination
    // only, for the reason given in the V and X columns.

    // evidence_locator:      RVV v1.0 §19 (row 010111 x OPIVI = vmerge/vmv); §11.15; §11.16; §5.2
    coral_map_vmerge_vmv_vi: assert property (@(posedge clk)
        inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b011 &&
        inst[86:81] == 6'b010111 && lcmd_valid
            |-> lcmd[41:39] == (inst[8:6] + 3'd2));

    // mask-destination rows: vd at EEW=1, vs2 at SEW.

    // evidence_locator:      RVV v1.0 §19 (row 010001 x OPIVI = vmadc); §11.4; §5.2
    coral_map_vmadc_vi: assert property (@(posedge clk)
        inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b011 &&
        inst[86:81] == 6'b010001 && lcmd_valid
            |-> lcmd[41:39] == 3'd1 &&
                lcmd[44:42] == (inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 011000 x OPIVI = vmseq); §11.8; §5.2
    coral_map_vmseq_vi: assert property (@(posedge clk)
        inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b011 &&
        inst[86:81] == 6'b011000 && lcmd_valid
            |-> lcmd[41:39] == 3'd1 &&
                lcmd[44:42] == (inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 011001 x OPIVI = vmsne); §11.8; §5.2
    coral_map_vmsne_vi: assert property (@(posedge clk)
        inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b011 &&
        inst[86:81] == 6'b011001 && lcmd_valid
            |-> lcmd[41:39] == 3'd1 &&
                lcmd[44:42] == (inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 011100 x OPIVI = vmsleu); §11.8; §5.2
    coral_map_vmsleu_vi: assert property (@(posedge clk)
        inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b011 &&
        inst[86:81] == 6'b011100 && lcmd_valid
            |-> lcmd[41:39] == 3'd1 &&
                lcmd[44:42] == (inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 011101 x OPIVI = vmsle); §11.8; §5.2
    coral_map_vmsle_vi: assert property (@(posedge clk)
        inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b011 &&
        inst[86:81] == 6'b011101 && lcmd_valid
            |-> lcmd[41:39] == 3'd1 &&
                lcmd[44:42] == (inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 011110 x OPIVI = vmsgtu); §11.8; §5.2
    coral_map_vmsgtu_vi: assert property (@(posedge clk)
        inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b011 &&
        inst[86:81] == 6'b011110 && lcmd_valid
            |-> lcmd[41:39] == 3'd1 &&
                lcmd[44:42] == (inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 011111 x OPIVI = vmsgt); §11.8; §5.2
    coral_map_vmsgt_vi: assert property (@(posedge clk)
        inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b011 &&
        inst[86:81] == 6'b011111 && lcmd_valid
            |-> lcmd[41:39] == 3'd1 &&
                lcmd[44:42] == (inst[8:6] + 3'd2));

    // narrowing rows: vs2 at 2*SEW, vd at SEW.

    // evidence_locator:      RVV v1.0 §19 (row 101100 x OPIVI = vnsrl); §11.7; §5.2
    coral_map_vnsrl_vi: assert property (@(posedge clk)
        inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b011 &&
        inst[86:81] == 6'b101100 && lcmd_valid
            |-> lcmd[41:39] == (inst[8:6] + 3'd2) &&
                lcmd[44:42] == (inst[8:6] + 3'd3));

    // evidence_locator:      RVV v1.0 §19 (row 101101 x OPIVI = vnsra); §11.7; §5.2
    coral_map_vnsra_vi: assert property (@(posedge clk)
        inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b011 &&
        inst[86:81] == 6'b101101 && lcmd_valid
            |-> lcmd[41:39] == (inst[8:6] + 3'd2) &&
                lcmd[44:42] == (inst[8:6] + 3'd3));

    // evidence_locator:      RVV v1.0 §19 (row 101110 x OPIVI = vnclipu); §12.5; §5.2
    coral_map_vnclipu_vi: assert property (@(posedge clk)
        inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b011 &&
        inst[86:81] == 6'b101110 && lcmd_valid
            |-> lcmd[41:39] == (inst[8:6] + 3'd2) &&
                lcmd[44:42] == (inst[8:6] + 3'd3));

    // evidence_locator:      RVV v1.0 §19 (row 101111 x OPIVI = vnclip); §12.5; §5.2
    coral_map_vnclip_vi: assert property (@(posedge clk)
        inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b011 &&
        inst[86:81] == 6'b101111 && lcmd_valid
            |-> lcmd[41:39] == (inst[8:6] + 3'd2) &&
                lcmd[44:42] == (inst[8:6] + 3'd3));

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
    coral_map_vredsum_mvv: assert property (@(posedge clk)
        inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b010 &&
        inst[86:81] == 6'b000000 && lcmd_valid
            |-> lcmd[41:39] == (inst[8:6] + 3'd2) &&
                lcmd[44:42] == (inst[8:6] + 3'd2) &&
                lcmd[47:45] == (inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 000001 x OPMVV = vredand); §14.1; §5.2
    coral_map_vredand_mvv: assert property (@(posedge clk)
        inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b010 &&
        inst[86:81] == 6'b000001 && lcmd_valid
            |-> lcmd[41:39] == (inst[8:6] + 3'd2) &&
                lcmd[44:42] == (inst[8:6] + 3'd2) &&
                lcmd[47:45] == (inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 000010 x OPMVV = vredor); §14.1; §5.2
    coral_map_vredor_mvv: assert property (@(posedge clk)
        inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b010 &&
        inst[86:81] == 6'b000010 && lcmd_valid
            |-> lcmd[41:39] == (inst[8:6] + 3'd2) &&
                lcmd[44:42] == (inst[8:6] + 3'd2) &&
                lcmd[47:45] == (inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 000011 x OPMVV = vredxor); §14.1; §5.2
    coral_map_vredxor_mvv: assert property (@(posedge clk)
        inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b010 &&
        inst[86:81] == 6'b000011 && lcmd_valid
            |-> lcmd[41:39] == (inst[8:6] + 3'd2) &&
                lcmd[44:42] == (inst[8:6] + 3'd2) &&
                lcmd[47:45] == (inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 000100 x OPMVV = vredminu); §14.1; §5.2
    coral_map_vredminu_mvv: assert property (@(posedge clk)
        inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b010 &&
        inst[86:81] == 6'b000100 && lcmd_valid
            |-> lcmd[41:39] == (inst[8:6] + 3'd2) &&
                lcmd[44:42] == (inst[8:6] + 3'd2) &&
                lcmd[47:45] == (inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 000101 x OPMVV = vredmin); §14.1; §5.2
    coral_map_vredmin_mvv: assert property (@(posedge clk)
        inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b010 &&
        inst[86:81] == 6'b000101 && lcmd_valid
            |-> lcmd[41:39] == (inst[8:6] + 3'd2) &&
                lcmd[44:42] == (inst[8:6] + 3'd2) &&
                lcmd[47:45] == (inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 000110 x OPMVV = vredmaxu); §14.1; §5.2
    coral_map_vredmaxu_mvv: assert property (@(posedge clk)
        inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b010 &&
        inst[86:81] == 6'b000110 && lcmd_valid
            |-> lcmd[41:39] == (inst[8:6] + 3'd2) &&
                lcmd[44:42] == (inst[8:6] + 3'd2) &&
                lcmd[47:45] == (inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 000111 x OPMVV = vredmax); §14.1; §5.2
    coral_map_vredmax_mvv: assert property (@(posedge clk)
        inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b010 &&
        inst[86:81] == 6'b000111 && lcmd_valid
            |-> lcmd[41:39] == (inst[8:6] + 3'd2) &&
                lcmd[44:42] == (inst[8:6] + 3'd2) &&
                lcmd[47:45] == (inst[8:6] + 3'd2));

    // Averaging add/subtract, vector-vector form. §12.2 shifts the result
    // right by one and rounds it; nothing widens, so §5.2's default stands for
    // all three operands.

    // evidence_locator:      RVV v1.0 §19 (row 001000 x OPMVV = vaaddu); §12.2; §5.2
    coral_map_vaaddu_mvv: assert property (@(posedge clk)
        inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b010 &&
        inst[86:81] == 6'b001000 && lcmd_valid
            |-> lcmd[41:39] == (inst[8:6] + 3'd2) &&
                lcmd[44:42] == (inst[8:6] + 3'd2) &&
                lcmd[47:45] == (inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 001001 x OPMVV = vaadd); §12.2; §5.2
    coral_map_vaadd_mvv: assert property (@(posedge clk)
        inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b010 &&
        inst[86:81] == 6'b001001 && lcmd_valid
            |-> lcmd[41:39] == (inst[8:6] + 3'd2) &&
                lcmd[44:42] == (inst[8:6] + 3'd2) &&
                lcmd[47:45] == (inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 001010 x OPMVV = vasubu); §12.2; §5.2
    coral_map_vasubu_mvv: assert property (@(posedge clk)
        inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b010 &&
        inst[86:81] == 6'b001010 && lcmd_valid
            |-> lcmd[41:39] == (inst[8:6] + 3'd2) &&
                lcmd[44:42] == (inst[8:6] + 3'd2) &&
                lcmd[47:45] == (inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 001011 x OPMVV = vasub); §12.2; §5.2
    coral_map_vasub_mvv: assert property (@(posedge clk)
        inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b010 &&
        inst[86:81] == 6'b001011 && lcmd_valid
            |-> lcmd[41:39] == (inst[8:6] + 3'd2) &&
                lcmd[44:42] == (inst[8:6] + 3'd2) &&
                lcmd[47:45] == (inst[8:6] + 3'd2));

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
    coral_map_vxunary0_mvv: assert property (@(posedge clk)
        inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b010 &&
        inst[86:81] == 6'b010010 && lcmd_valid
            |-> lcmd[41:39] == (inst[8:6] + 3'd2));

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
    coral_map_vcompress_mvv: assert property (@(posedge clk)
        inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b010 &&
        inst[86:81] == 6'b010111 && lcmd_valid
            |-> lcmd[41:39] == (inst[8:6] + 3'd2) &&
                lcmd[44:42] == (inst[8:6] + 3'd2) &&
                lcmd[47:45] == 3'd1);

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
    coral_map_vmandnot_mvv: assert property (@(posedge clk)
        inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b010 &&
        inst[86:81] == 6'b011000 && lcmd_valid
            |-> lcmd[41:39] == 3'd1 &&
                lcmd[44:42] == 3'd1 &&
                lcmd[47:45] == 3'd1);

    // evidence_locator:      RVV v1.0 §19 (row 011001 x OPMVV = vmand); §15.1; §5.2
    coral_map_vmand_mvv: assert property (@(posedge clk)
        inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b010 &&
        inst[86:81] == 6'b011001 && lcmd_valid
            |-> lcmd[41:39] == 3'd1 &&
                lcmd[44:42] == 3'd1 &&
                lcmd[47:45] == 3'd1);

    // evidence_locator:      RVV v1.0 §19 (row 011010 x OPMVV = vmor); §15.1; §5.2
    coral_map_vmor_mvv: assert property (@(posedge clk)
        inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b010 &&
        inst[86:81] == 6'b011010 && lcmd_valid
            |-> lcmd[41:39] == 3'd1 &&
                lcmd[44:42] == 3'd1 &&
                lcmd[47:45] == 3'd1);

    // evidence_locator:      RVV v1.0 §19 (row 011011 x OPMVV = vmxor); §15.1; §5.2
    coral_map_vmxor_mvv: assert property (@(posedge clk)
        inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b010 &&
        inst[86:81] == 6'b011011 && lcmd_valid
            |-> lcmd[41:39] == 3'd1 &&
                lcmd[44:42] == 3'd1 &&
                lcmd[47:45] == 3'd1);

    // evidence_locator:      RVV v1.0 §19 (row 011100 x OPMVV = vmornot); §15.1; §5.2
    coral_map_vmornot_mvv: assert property (@(posedge clk)
        inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b010 &&
        inst[86:81] == 6'b011100 && lcmd_valid
            |-> lcmd[41:39] == 3'd1 &&
                lcmd[44:42] == 3'd1 &&
                lcmd[47:45] == 3'd1);

    // evidence_locator:      RVV v1.0 §19 (row 011101 x OPMVV = vmnand); §15.1; §5.2
    coral_map_vmnand_mvv: assert property (@(posedge clk)
        inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b010 &&
        inst[86:81] == 6'b011101 && lcmd_valid
            |-> lcmd[41:39] == 3'd1 &&
                lcmd[44:42] == 3'd1 &&
                lcmd[47:45] == 3'd1);

    // evidence_locator:      RVV v1.0 §19 (row 011110 x OPMVV = vmnor); §15.1; §5.2
    coral_map_vmnor_mvv: assert property (@(posedge clk)
        inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b010 &&
        inst[86:81] == 6'b011110 && lcmd_valid
            |-> lcmd[41:39] == 3'd1 &&
                lcmd[44:42] == 3'd1 &&
                lcmd[47:45] == 3'd1);

    // evidence_locator:      RVV v1.0 §19 (row 011111 x OPMVV = vmxnor); §15.1; §5.2
    coral_map_vmxnor_mvv: assert property (@(posedge clk)
        inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b010 &&
        inst[86:81] == 6'b011111 && lcmd_valid
            |-> lcmd[41:39] == 3'd1 &&
                lcmd[44:42] == 3'd1 &&
                lcmd[47:45] == 3'd1);

    // Integer divide (§11.11) and single-width multiply (§11.10). Both keep
    // the result in SEW bits -- the divide "equivalent to the RISC-V standard
    // scalar integer multiply/divides", the vmulh* forms returning the high
    // half of a 2*SEW product into an SEW destination -- so §5.2's default
    // holds for all three operands. vmulh returning a HIGH HALF at SEW is the
    // trap in this group: the product is double-width, the instruction is not.

    // evidence_locator:      RVV v1.0 §19 (row 100000 x OPMVV = vdivu); §11.11; §5.2
    coral_map_vdivu_mvv: assert property (@(posedge clk)
        inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b010 &&
        inst[86:81] == 6'b100000 && lcmd_valid
            |-> lcmd[41:39] == (inst[8:6] + 3'd2) &&
                lcmd[44:42] == (inst[8:6] + 3'd2) &&
                lcmd[47:45] == (inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 100001 x OPMVV = vdiv); §11.11; §5.2
    coral_map_vdiv_mvv: assert property (@(posedge clk)
        inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b010 &&
        inst[86:81] == 6'b100001 && lcmd_valid
            |-> lcmd[41:39] == (inst[8:6] + 3'd2) &&
                lcmd[44:42] == (inst[8:6] + 3'd2) &&
                lcmd[47:45] == (inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 100010 x OPMVV = vremu); §11.11; §5.2
    coral_map_vremu_mvv: assert property (@(posedge clk)
        inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b010 &&
        inst[86:81] == 6'b100010 && lcmd_valid
            |-> lcmd[41:39] == (inst[8:6] + 3'd2) &&
                lcmd[44:42] == (inst[8:6] + 3'd2) &&
                lcmd[47:45] == (inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 100011 x OPMVV = vrem); §11.11; §5.2
    coral_map_vrem_mvv: assert property (@(posedge clk)
        inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b010 &&
        inst[86:81] == 6'b100011 && lcmd_valid
            |-> lcmd[41:39] == (inst[8:6] + 3'd2) &&
                lcmd[44:42] == (inst[8:6] + 3'd2) &&
                lcmd[47:45] == (inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 100100 x OPMVV = vmulhu); §11.10; §5.2
    coral_map_vmulhu_mvv: assert property (@(posedge clk)
        inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b010 &&
        inst[86:81] == 6'b100100 && lcmd_valid
            |-> lcmd[41:39] == (inst[8:6] + 3'd2) &&
                lcmd[44:42] == (inst[8:6] + 3'd2) &&
                lcmd[47:45] == (inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 100101 x OPMVV = vmul); §11.10; §5.2
    coral_map_vmul_mvv: assert property (@(posedge clk)
        inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b010 &&
        inst[86:81] == 6'b100101 && lcmd_valid
            |-> lcmd[41:39] == (inst[8:6] + 3'd2) &&
                lcmd[44:42] == (inst[8:6] + 3'd2) &&
                lcmd[47:45] == (inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 100110 x OPMVV = vmulhsu); §11.10; §5.2
    coral_map_vmulhsu_mvv: assert property (@(posedge clk)
        inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b010 &&
        inst[86:81] == 6'b100110 && lcmd_valid
            |-> lcmd[41:39] == (inst[8:6] + 3'd2) &&
                lcmd[44:42] == (inst[8:6] + 3'd2) &&
                lcmd[47:45] == (inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 100111 x OPMVV = vmulh); §11.10; §5.2
    coral_map_vmulh_mvv: assert property (@(posedge clk)
        inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b010 &&
        inst[86:81] == 6'b100111 && lcmd_valid
            |-> lcmd[41:39] == (inst[8:6] + 3'd2) &&
                lcmd[44:42] == (inst[8:6] + 3'd2) &&
                lcmd[47:45] == (inst[8:6] + 3'd2));

    // Single-width multiply-add, §11.13. These are destructive: vd is a SOURCE
    // as well as the destination, and §11.13 keeps every one of the three at
    // SEW. The row pattern is worth naming because it is the half-empty half
    // of this column -- 101000, 101010, 101100 and 101110 are blank here and
    // carry the floating-point forms in the F column.

    // evidence_locator:      RVV v1.0 §19 (row 101001 x OPMVV = vmadd); §11.13; §5.2
    coral_map_vmadd_mvv: assert property (@(posedge clk)
        inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b010 &&
        inst[86:81] == 6'b101001 && lcmd_valid
            |-> lcmd[41:39] == (inst[8:6] + 3'd2) &&
                lcmd[44:42] == (inst[8:6] + 3'd2) &&
                lcmd[47:45] == (inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 101011 x OPMVV = vnmsub); §11.13; §5.2
    coral_map_vnmsub_mvv: assert property (@(posedge clk)
        inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b010 &&
        inst[86:81] == 6'b101011 && lcmd_valid
            |-> lcmd[41:39] == (inst[8:6] + 3'd2) &&
                lcmd[44:42] == (inst[8:6] + 3'd2) &&
                lcmd[47:45] == (inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 101101 x OPMVV = vmacc); §11.13; §5.2
    coral_map_vmacc_mvv: assert property (@(posedge clk)
        inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b010 &&
        inst[86:81] == 6'b101101 && lcmd_valid
            |-> lcmd[41:39] == (inst[8:6] + 3'd2) &&
                lcmd[44:42] == (inst[8:6] + 3'd2) &&
                lcmd[47:45] == (inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 101111 x OPMVV = vnmsac); §11.13; §5.2
    coral_map_vnmsac_mvv: assert property (@(posedge clk)
        inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b010 &&
        inst[86:81] == 6'b101111 && lcmd_valid
            |-> lcmd[41:39] == (inst[8:6] + 3'd2) &&
                lcmd[44:42] == (inst[8:6] + 3'd2) &&
                lcmd[47:45] == (inst[8:6] + 3'd2));

    // Widening add/subtract, §11.2, in its "2*SEW = SEW +/- SEW" form: both
    // sources narrow, the destination double-width.

    // evidence_locator:      RVV v1.0 §19 (row 110000 x OPMVV = vwaddu); §11.2; §5.2
    coral_map_vwaddu_mvv: assert property (@(posedge clk)
        inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b010 &&
        inst[86:81] == 6'b110000 && lcmd_valid
            |-> lcmd[41:39] == (inst[8:6] + 3'd3) &&
                lcmd[44:42] == (inst[8:6] + 3'd2) &&
                lcmd[47:45] == (inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 110001 x OPMVV = vwadd); §11.2; §5.2
    coral_map_vwadd_mvv: assert property (@(posedge clk)
        inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b010 &&
        inst[86:81] == 6'b110001 && lcmd_valid
            |-> lcmd[41:39] == (inst[8:6] + 3'd3) &&
                lcmd[44:42] == (inst[8:6] + 3'd2) &&
                lcmd[47:45] == (inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 110010 x OPMVV = vwsubu); §11.2; §5.2
    coral_map_vwsubu_mvv: assert property (@(posedge clk)
        inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b010 &&
        inst[86:81] == 6'b110010 && lcmd_valid
            |-> lcmd[41:39] == (inst[8:6] + 3'd3) &&
                lcmd[44:42] == (inst[8:6] + 3'd2) &&
                lcmd[47:45] == (inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 110011 x OPMVV = vwsub); §11.2; §5.2
    coral_map_vwsub_mvv: assert property (@(posedge clk)
        inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b010 &&
        inst[86:81] == 6'b110011 && lcmd_valid
            |-> lcmd[41:39] == (inst[8:6] + 3'd3) &&
                lcmd[44:42] == (inst[8:6] + 3'd2) &&
                lcmd[47:45] == (inst[8:6] + 3'd2));

    // The `.w' forms of the same clause, "2*SEW = 2*SEW +/- SEW": the FIRST
    // source is already double-width. §11.2 writes them `vwaddu.wv vd, vs2,
    // vs1', so the wide one is vs2 and the narrow one is vs1 -- four rows that
    // differ from the four above in exactly one width field, and the single
    // most likely place for a decoder to reuse the wrong arm.

    // evidence_locator:      RVV v1.0 §19 (row 110100 x OPMVV = vwaddu.w); §11.2; §5.2
    coral_map_vwaddu_w_mvv: assert property (@(posedge clk)
        inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b010 &&
        inst[86:81] == 6'b110100 && lcmd_valid
            |-> lcmd[41:39] == (inst[8:6] + 3'd3) &&
                lcmd[44:42] == (inst[8:6] + 3'd3) &&
                lcmd[47:45] == (inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 110101 x OPMVV = vwadd.w); §11.2; §5.2
    coral_map_vwadd_w_mvv: assert property (@(posedge clk)
        inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b010 &&
        inst[86:81] == 6'b110101 && lcmd_valid
            |-> lcmd[41:39] == (inst[8:6] + 3'd3) &&
                lcmd[44:42] == (inst[8:6] + 3'd3) &&
                lcmd[47:45] == (inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 110110 x OPMVV = vwsubu.w); §11.2; §5.2
    coral_map_vwsubu_w_mvv: assert property (@(posedge clk)
        inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b010 &&
        inst[86:81] == 6'b110110 && lcmd_valid
            |-> lcmd[41:39] == (inst[8:6] + 3'd3) &&
                lcmd[44:42] == (inst[8:6] + 3'd3) &&
                lcmd[47:45] == (inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 110111 x OPMVV = vwsub.w); §11.2; §5.2
    coral_map_vwsub_w_mvv: assert property (@(posedge clk)
        inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b010 &&
        inst[86:81] == 6'b110111 && lcmd_valid
            |-> lcmd[41:39] == (inst[8:6] + 3'd3) &&
                lcmd[44:42] == (inst[8:6] + 3'd3) &&
                lcmd[47:45] == (inst[8:6] + 3'd2));

    // Widening multiply (§11.12, "return the full 2*SEW-bit product from an
    // SEW-bit*SEW-bit multiply") and widening multiply-add (§11.14, "add the
    // full 2*SEW-bit product ... to a 2*SEW-bit value and produce a 2*SEW-bit
    // result"). In the multiply-add rows vd is again a source, and it is the
    // double-width one.

    // evidence_locator:      RVV v1.0 §19 (row 111000 x OPMVV = vwmulu); §11.12; §5.2
    coral_map_vwmulu_mvv: assert property (@(posedge clk)
        inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b010 &&
        inst[86:81] == 6'b111000 && lcmd_valid
            |-> lcmd[41:39] == (inst[8:6] + 3'd3) &&
                lcmd[44:42] == (inst[8:6] + 3'd2) &&
                lcmd[47:45] == (inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 111010 x OPMVV = vwmulsu); §11.12; §5.2
    coral_map_vwmulsu_mvv: assert property (@(posedge clk)
        inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b010 &&
        inst[86:81] == 6'b111010 && lcmd_valid
            |-> lcmd[41:39] == (inst[8:6] + 3'd3) &&
                lcmd[44:42] == (inst[8:6] + 3'd2) &&
                lcmd[47:45] == (inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 111011 x OPMVV = vwmul); §11.12; §5.2
    coral_map_vwmul_mvv: assert property (@(posedge clk)
        inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b010 &&
        inst[86:81] == 6'b111011 && lcmd_valid
            |-> lcmd[41:39] == (inst[8:6] + 3'd3) &&
                lcmd[44:42] == (inst[8:6] + 3'd2) &&
                lcmd[47:45] == (inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 111100 x OPMVV = vwmaccu); §11.14; §5.2
    coral_map_vwmaccu_mvv: assert property (@(posedge clk)
        inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b010 &&
        inst[86:81] == 6'b111100 && lcmd_valid
            |-> lcmd[41:39] == (inst[8:6] + 3'd3) &&
                lcmd[44:42] == (inst[8:6] + 3'd2) &&
                lcmd[47:45] == (inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 111101 x OPMVV = vwmacc); §11.14; §5.2
    coral_map_vwmacc_mvv: assert property (@(posedge clk)
        inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b010 &&
        inst[86:81] == 6'b111101 && lcmd_valid
            |-> lcmd[41:39] == (inst[8:6] + 3'd3) &&
                lcmd[44:42] == (inst[8:6] + 3'd2) &&
                lcmd[47:45] == (inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 111111 x OPMVV = vwmaccsu); §11.14; §5.2
    coral_map_vwmaccsu_mvv: assert property (@(posedge clk)
        inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b010 &&
        inst[86:81] == 6'b111111 && lcmd_valid
            |-> lcmd[41:39] == (inst[8:6] + 3'd3) &&
                lcmd[44:42] == (inst[8:6] + 3'd2) &&
                lcmd[47:45] == (inst[8:6] + 3'd2));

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
    coral_map_vaaddu_mvx: assert property (@(posedge clk)
        inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b110 &&
        inst[86:81] == 6'b001000 && lcmd_valid
            |-> lcmd[41:39] == (inst[8:6] + 3'd2) &&
                lcmd[44:42] == (inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 001001 x OPMVX = vaadd); §12.2; §5.2
    coral_map_vaadd_mvx: assert property (@(posedge clk)
        inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b110 &&
        inst[86:81] == 6'b001001 && lcmd_valid
            |-> lcmd[41:39] == (inst[8:6] + 3'd2) &&
                lcmd[44:42] == (inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 001010 x OPMVX = vasubu); §12.2; §5.2
    coral_map_vasubu_mvx: assert property (@(posedge clk)
        inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b110 &&
        inst[86:81] == 6'b001010 && lcmd_valid
            |-> lcmd[41:39] == (inst[8:6] + 3'd2) &&
                lcmd[44:42] == (inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 001011 x OPMVX = vasub); §12.2; §5.2
    coral_map_vasub_mvx: assert property (@(posedge clk)
        inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b110 &&
        inst[86:81] == 6'b001011 && lcmd_valid
            |-> lcmd[41:39] == (inst[8:6] + 3'd2) &&
                lcmd[44:42] == (inst[8:6] + 3'd2));

    // Slide-by-one. §16.3.3 and §16.3.4 insert the x register argument at the
    // vacated element position and copy the rest one place along, all within
    // one register group: "If XLEN < SEW, the value is sign-extended to SEW
    // bits" is the clause saying the inserted element is an SEW-wide element,
    // and no clause moves vd or vs2 off §5.2's default. These two rows exist
    // ONLY in this column, which is what `coral_reserved_opmvv_quiet' below
    // asserts about their OPMVV blank.

    // evidence_locator:      RVV v1.0 §19 (row 001110 x OPMVX = vslide1up); §16.3.3; §5.2
    coral_map_vslide1up_mvx: assert property (@(posedge clk)
        inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b110 &&
        inst[86:81] == 6'b001110 && lcmd_valid
            |-> lcmd[41:39] == (inst[8:6] + 3'd2) &&
                lcmd[44:42] == (inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 001111 x OPMVX = vslide1down); §16.3.4; §5.2
    coral_map_vslide1down_mvx: assert property (@(posedge clk)
        inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b110 &&
        inst[86:81] == 6'b001111 && lcmd_valid
            |-> lcmd[41:39] == (inst[8:6] + 3'd2) &&
                lcmd[44:42] == (inst[8:6] + 3'd2));

    // ROW 010000 x OPMVX = VRXUNARY0, the destination only. §19 Table 20
    // assigns this space ONE instruction, vmv.s.x at vs2=00000, so unlike its
    // OPMVV neighbour VWXUNARY0 the cell holds a single instruction and can be
    // stated. §16.1: "The vmv.s.x instruction copies the scalar integer
    // register to element 0 of the destination vector register. If SEW < XLEN,
    // the least-significant bits are copied" -- the element written is
    // SEW-wide, so `eew_vd' is fixed. `eew_vs2' is not stated because there is
    // no vs2 OPERAND: the field is the constant that selects the instruction.

    // evidence_locator:      RVV v1.0 §19 (row 010000 x OPMVX = vmv.s.x); §16.1; §5.2
    coral_map_vmv_s_x_mvx: assert property (@(posedge clk)
        inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b110 &&
        inst[86:81] == 6'b010000 && lcmd_valid
            |-> lcmd[41:39] == (inst[8:6] + 3'd2));

    // Integer divide (§11.11) and single-width multiply (§11.10) against a
    // scalar; single-width multiply-add (§11.13), where vd is also a source.

    // evidence_locator:      RVV v1.0 §19 (row 100000 x OPMVX = vdivu); §11.11; §5.2
    coral_map_vdivu_mvx: assert property (@(posedge clk)
        inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b110 &&
        inst[86:81] == 6'b100000 && lcmd_valid
            |-> lcmd[41:39] == (inst[8:6] + 3'd2) &&
                lcmd[44:42] == (inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 100001 x OPMVX = vdiv); §11.11; §5.2
    coral_map_vdiv_mvx: assert property (@(posedge clk)
        inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b110 &&
        inst[86:81] == 6'b100001 && lcmd_valid
            |-> lcmd[41:39] == (inst[8:6] + 3'd2) &&
                lcmd[44:42] == (inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 100010 x OPMVX = vremu); §11.11; §5.2
    coral_map_vremu_mvx: assert property (@(posedge clk)
        inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b110 &&
        inst[86:81] == 6'b100010 && lcmd_valid
            |-> lcmd[41:39] == (inst[8:6] + 3'd2) &&
                lcmd[44:42] == (inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 100011 x OPMVX = vrem); §11.11; §5.2
    coral_map_vrem_mvx: assert property (@(posedge clk)
        inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b110 &&
        inst[86:81] == 6'b100011 && lcmd_valid
            |-> lcmd[41:39] == (inst[8:6] + 3'd2) &&
                lcmd[44:42] == (inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 100100 x OPMVX = vmulhu); §11.10; §5.2
    coral_map_vmulhu_mvx: assert property (@(posedge clk)
        inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b110 &&
        inst[86:81] == 6'b100100 && lcmd_valid
            |-> lcmd[41:39] == (inst[8:6] + 3'd2) &&
                lcmd[44:42] == (inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 100101 x OPMVX = vmul); §11.10; §5.2
    coral_map_vmul_mvx: assert property (@(posedge clk)
        inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b110 &&
        inst[86:81] == 6'b100101 && lcmd_valid
            |-> lcmd[41:39] == (inst[8:6] + 3'd2) &&
                lcmd[44:42] == (inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 100110 x OPMVX = vmulhsu); §11.10; §5.2
    coral_map_vmulhsu_mvx: assert property (@(posedge clk)
        inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b110 &&
        inst[86:81] == 6'b100110 && lcmd_valid
            |-> lcmd[41:39] == (inst[8:6] + 3'd2) &&
                lcmd[44:42] == (inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 100111 x OPMVX = vmulh); §11.10; §5.2
    coral_map_vmulh_mvx: assert property (@(posedge clk)
        inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b110 &&
        inst[86:81] == 6'b100111 && lcmd_valid
            |-> lcmd[41:39] == (inst[8:6] + 3'd2) &&
                lcmd[44:42] == (inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 101001 x OPMVX = vmadd); §11.13; §5.2
    coral_map_vmadd_mvx: assert property (@(posedge clk)
        inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b110 &&
        inst[86:81] == 6'b101001 && lcmd_valid
            |-> lcmd[41:39] == (inst[8:6] + 3'd2) &&
                lcmd[44:42] == (inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 101011 x OPMVX = vnmsub); §11.13; §5.2
    coral_map_vnmsub_mvx: assert property (@(posedge clk)
        inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b110 &&
        inst[86:81] == 6'b101011 && lcmd_valid
            |-> lcmd[41:39] == (inst[8:6] + 3'd2) &&
                lcmd[44:42] == (inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 101101 x OPMVX = vmacc); §11.13; §5.2
    coral_map_vmacc_mvx: assert property (@(posedge clk)
        inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b110 &&
        inst[86:81] == 6'b101101 && lcmd_valid
            |-> lcmd[41:39] == (inst[8:6] + 3'd2) &&
                lcmd[44:42] == (inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 101111 x OPMVX = vnmsac); §11.13; §5.2
    coral_map_vnmsac_mvx: assert property (@(posedge clk)
        inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b110 &&
        inst[86:81] == 6'b101111 && lcmd_valid
            |-> lcmd[41:39] == (inst[8:6] + 3'd2) &&
                lcmd[44:42] == (inst[8:6] + 3'd2));

    // Widening add/subtract against a scalar, §11.2 "2*SEW = SEW +/- SEW",
    // then the `.w' forms of the same clause where vs2 is already 2*SEW.

    // evidence_locator:      RVV v1.0 §19 (row 110000 x OPMVX = vwaddu); §11.2; §5.2
    coral_map_vwaddu_mvx: assert property (@(posedge clk)
        inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b110 &&
        inst[86:81] == 6'b110000 && lcmd_valid
            |-> lcmd[41:39] == (inst[8:6] + 3'd3) &&
                lcmd[44:42] == (inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 110001 x OPMVX = vwadd); §11.2; §5.2
    coral_map_vwadd_mvx: assert property (@(posedge clk)
        inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b110 &&
        inst[86:81] == 6'b110001 && lcmd_valid
            |-> lcmd[41:39] == (inst[8:6] + 3'd3) &&
                lcmd[44:42] == (inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 110010 x OPMVX = vwsubu); §11.2; §5.2
    coral_map_vwsubu_mvx: assert property (@(posedge clk)
        inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b110 &&
        inst[86:81] == 6'b110010 && lcmd_valid
            |-> lcmd[41:39] == (inst[8:6] + 3'd3) &&
                lcmd[44:42] == (inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 110011 x OPMVX = vwsub); §11.2; §5.2
    coral_map_vwsub_mvx: assert property (@(posedge clk)
        inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b110 &&
        inst[86:81] == 6'b110011 && lcmd_valid
            |-> lcmd[41:39] == (inst[8:6] + 3'd3) &&
                lcmd[44:42] == (inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 110100 x OPMVX = vwaddu.w); §11.2; §5.2
    coral_map_vwaddu_w_mvx: assert property (@(posedge clk)
        inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b110 &&
        inst[86:81] == 6'b110100 && lcmd_valid
            |-> lcmd[41:39] == (inst[8:6] + 3'd3) &&
                lcmd[44:42] == (inst[8:6] + 3'd3));

    // evidence_locator:      RVV v1.0 §19 (row 110101 x OPMVX = vwadd.w); §11.2; §5.2
    coral_map_vwadd_w_mvx: assert property (@(posedge clk)
        inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b110 &&
        inst[86:81] == 6'b110101 && lcmd_valid
            |-> lcmd[41:39] == (inst[8:6] + 3'd3) &&
                lcmd[44:42] == (inst[8:6] + 3'd3));

    // evidence_locator:      RVV v1.0 §19 (row 110110 x OPMVX = vwsubu.w); §11.2; §5.2
    coral_map_vwsubu_w_mvx: assert property (@(posedge clk)
        inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b110 &&
        inst[86:81] == 6'b110110 && lcmd_valid
            |-> lcmd[41:39] == (inst[8:6] + 3'd3) &&
                lcmd[44:42] == (inst[8:6] + 3'd3));

    // evidence_locator:      RVV v1.0 §19 (row 110111 x OPMVX = vwsub.w); §11.2; §5.2
    coral_map_vwsub_w_mvx: assert property (@(posedge clk)
        inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b110 &&
        inst[86:81] == 6'b110111 && lcmd_valid
            |-> lcmd[41:39] == (inst[8:6] + 3'd3) &&
                lcmd[44:42] == (inst[8:6] + 3'd3));

    // Widening multiply (§11.12) and widening multiply-add (§11.14) against a
    // scalar. The last row is the one instruction of the whole listing that
    // exists in the X column and not the V column for a reason of MEANING
    // rather than of form: §11.14 defines vwmaccus only as
    // "vwmaccus.vx vd, rs1, vs2, vm # unsigned(x[rs1]) * signed(vs2[i])",
    // there being no vector-vector operand order that expresses it.

    // evidence_locator:      RVV v1.0 §19 (row 111000 x OPMVX = vwmulu); §11.12; §5.2
    coral_map_vwmulu_mvx: assert property (@(posedge clk)
        inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b110 &&
        inst[86:81] == 6'b111000 && lcmd_valid
            |-> lcmd[41:39] == (inst[8:6] + 3'd3) &&
                lcmd[44:42] == (inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 111010 x OPMVX = vwmulsu); §11.12; §5.2
    coral_map_vwmulsu_mvx: assert property (@(posedge clk)
        inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b110 &&
        inst[86:81] == 6'b111010 && lcmd_valid
            |-> lcmd[41:39] == (inst[8:6] + 3'd3) &&
                lcmd[44:42] == (inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 111011 x OPMVX = vwmul); §11.12; §5.2
    coral_map_vwmul_mvx: assert property (@(posedge clk)
        inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b110 &&
        inst[86:81] == 6'b111011 && lcmd_valid
            |-> lcmd[41:39] == (inst[8:6] + 3'd3) &&
                lcmd[44:42] == (inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 111100 x OPMVX = vwmaccu); §11.14; §5.2
    coral_map_vwmaccu_mvx: assert property (@(posedge clk)
        inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b110 &&
        inst[86:81] == 6'b111100 && lcmd_valid
            |-> lcmd[41:39] == (inst[8:6] + 3'd3) &&
                lcmd[44:42] == (inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 111101 x OPMVX = vwmacc); §11.14; §5.2
    coral_map_vwmacc_mvx: assert property (@(posedge clk)
        inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b110 &&
        inst[86:81] == 6'b111101 && lcmd_valid
            |-> lcmd[41:39] == (inst[8:6] + 3'd3) &&
                lcmd[44:42] == (inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 111110 x OPMVX = vwmaccus); §11.14; §5.2
    coral_map_vwmaccus_mvx: assert property (@(posedge clk)
        inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b110 &&
        inst[86:81] == 6'b111110 && lcmd_valid
            |-> lcmd[41:39] == (inst[8:6] + 3'd3) &&
                lcmd[44:42] == (inst[8:6] + 3'd2));

    // evidence_locator:      RVV v1.0 §19 (row 111111 x OPMVX = vwmaccsu); §11.14; §5.2
    coral_map_vwmaccsu_mvx: assert property (@(posedge clk)
        inst_valid && inst[88:87] == 2'b10 && inst[69:67] == 3'b110 &&
        inst[86:81] == 6'b111111 && lcmd_valid
            |-> lcmd[41:39] == (inst[8:6] + 3'd3) &&
                lcmd[44:42] == (inst[8:6] + 3'd2));


    // =====================================================================
    // response-causality
    //
    // A decoded command is announced only when an instruction was offered.
    // Not an RVV clause -- this is interface discipline at coral's own
    // boundary, and it is labelled as such rather than dressed up as
    // architecture.
    //
    // MERGED 2026-08-02 (17 -> 9): this section's class is now `interface-protocol'; the pre-merge name is kept as `semantic_subclass'.
    // semantic_class:        interface-protocol
    // semantic_subclass:     response-causality
    // semantic_domain:       interface
    // evidence_origin:       rtl-inferred
    // evidence_locator:      no document supplied
    // evidence_independence: false
    // reference_type:        T-causality
    // =====================================================================

    ari_lcmd_needs_inst: assert property (@(posedge clk)
        lcmd_valid |-> inst_valid);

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
    coral_zve32x_no_fp_decode: assert property (@(posedge clk)
        inst_valid && (inst[69:67] == 3'b001 || inst[69:67] == 3'b101)
            |-> !lcmd_valid);

    // RVV v1.0 §3.4.4 requires a vtype-dependent instruction to raise an
    // illegal-instruction exception while vill is set. `vill' is inst[29].
    // semantic_class:        configuration-legality
    // semantic_subclass:     configuration-state-legality
    // evidence_locator:      RVV v1.0 §3.4.4
    coral_vill_rejects_arithmetic: assert property (@(posedge clk)
        inst_valid && inst[88:87] == 2'b10 &&
        inst[69:67] != 3'b111 && inst[29] |-> !lcmd_valid);

    // A non-vill architectural state cannot carry a reserved vsew value.
    // Table 3 reserves every encoding whose high bit is one.
    // semantic_class:        configuration-legality
    // semantic_subclass:     configuration-state-legality
    // evidence_locator:      RVV v1.0 §3.4.1 Table 3
    coral_valid_vsew_defined: assume property (@(posedge clk)
        inst_valid && !inst[29] |-> !inst[8]);

    // Zve32x has ELEN=32. Besides the universally reserved 3'b100, LMUL=1/8
    // is below SEWMIN/ELEN=1/4 and is reserved for this profile.
    //
    // PROVENANCE DOWNGRADED 2026-08-01 (ruling E1), STATEMENT UNTOUCHED. The
    // field selected here is inst[5:3], and per this file's header that is NOT
    // the architectural `vtype.vlmul': it is coral's EFFECTIVE LMUL, reduced
    // from vl because `REDUCE_LMUL' is on (RvvFrontEnd.sv:250 assigns
    // lmul := lmul_orig, :254 onwards reduces it). What this entry constrains
    // is therefore a value the DESIGN declares it computes, and the design's
    // declaration is its source; RVV §3.4.2 remains as background for why those
    // two encodings are reserved at all, not as the clause this entry cites.
    // The architectural reading of the same clause is the separate entry
    // `coral_valid_lmul_supported_arch' below, which does carry §3.4.2 and
    // claims independence.
    // semantic_class:        configuration-legality
    // semantic_subclass:     configuration-state-legality
    // evidence_origin:       design-declaration
    // evidence_locator:      RvvFrontEnd.sv:250,254 (lmul = effective LMUL, REDUCE_LMUL=1); RVV v1.0 §3.4.2 as background
    // evidence_independence: false
    coral_valid_lmul_supported: assume property (@(posedge clk)
        inst_valid && !inst[29]
            |-> inst[5:3] != 3'b100 && inst[5:3] != 3'b101);

    // Added 2026-08-01 (ruling E1). The same clause read on the architectural
    // field: `vtype.vlmul' is `lmul_orig' = inst[2:0], the last member of
    // `RVVConfigState' and the one the standard speaks of. 3'b100 is reserved
    // outright; 3'b101 is LMUL=1/8, below SEWMIN/ELEN = 8/32 = 1/4, so it is
    // reserved for a Zve32x build too. This is a new entry rather than a repair
    // of the one above because the two select two DIFFERENT VALUES of the same
    // command -- what the architecture configured, and what this decoder will
    // act on -- and constraining one says nothing about the other.
    // semantic_class:        configuration-legality
    // semantic_subclass:     configuration-state-legality
    // evidence_origin:       external-normative-document
    // evidence_locator:      RVV v1.0 §3.4.2 (vlmul encodings; LMUL < SEWMIN/ELEN reserved)
    // evidence_independence: true
    coral_valid_lmul_supported_arch: assume property (@(posedge clk)
        inst_valid && !inst[29]
            |-> inst[2:0] != 3'b100 && inst[2:0] != 3'b101);

    // vl never exceeds this build's largest possible VLMAX:
    // LMUL_max * VLEN / SEW_min = 8 * 128 / 8 = 128.
    // semantic_class:        configuration-legality
    // semantic_subclass:     configuration-state-legality
    // evidence_locator:      RVV v1.0 §6.3 rule 5(c); §3.4.2 (VLMAX)
    coral_vl_within_build_max: assume property (@(posedge clk)
        inst_valid |-> inst[28:21] <= 8'd128);

    // Zve32x supports EEW 8/16/32 only. A command presented under SEW=64
    // therefore cannot be accepted by this arithmetic decoder.
    // semantic_class:        configuration-legality
    // semantic_subclass:     build-configuration-legality
    // evidence_locator:      RVV v1.0 §18.2 Table 19
    coral_zve32x_no_sew64_decode: assert property (@(posedge clk)
        inst_valid && inst[88:87] == 2'b10 &&
        inst[69:67] != 3'b111 && inst[8:6] == 3'b011
            |-> !lcmd_valid);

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
    coral_carry_requires_mask: assert property (@(posedge clk)
        inst_valid && inst[88:87] == 2'b10 &&
        ((inst[86:81] == 6'b010000 &&
          (inst[69:67] == 3'b000 || inst[69:67] == 3'b011 ||
           inst[69:67] == 3'b100)) ||
         (inst[86:81] == 6'b010010 &&
          (inst[69:67] == 3'b000 || inst[69:67] == 3'b100))) &&
        inst[80] == 1'b1 |-> !lcmd_valid);

    // vmv.v.* shares funct6 with vmerge. In the vm=1 move form, vs2 must
    // contain v0; every other vs2 number is reserved.
    coral_move_requires_v0_vs2: assert property (@(posedge clk)
        inst_valid && inst[88:87] == 2'b10 &&
        (inst[69:67] == 3'b000 || inst[69:67] == 3'b011 ||
         inst[69:67] == 3'b100) &&
        inst[86:81] == 6'b010111 && inst[80] == 1'b1 &&
        inst[79:75] != 5'b00000 |-> !lcmd_valid);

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

    coral_masked_vadd_vd_not_v0: assert property (@(posedge clk)
        inst_valid && inst[69:67] == 3'b000 && inst[86:81] == 6'b000000
                   && inst[80] == 1'b0 && inst[66:62] == 5'b00000
            |-> !lcmd_valid);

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
    coral_vadd_group_alignment: assert property (@(posedge clk)
        inst_valid && inst[88:87] == 2'b10 &&
        inst[69:67] == 3'b000 && inst[86:81] == 6'b000000 &&
        ((inst[5:3] == 3'b001 &&
          (inst[62] || inst[70] || inst[75])) ||
         (inst[5:3] == 3'b010 &&
          (inst[63:62] != 2'b00 || inst[71:70] != 2'b00 ||
           inst[76:75] != 2'b00)) ||
         (inst[5:3] == 3'b011 &&
          (inst[64:62] != 3'b000 || inst[72:70] != 3'b000 ||
           inst[77:75] != 3'b000))) |-> !lcmd_valid);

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
    coral_vadd_group_alignment_arch: assert property (@(posedge clk)
        inst_valid && inst[88:87] == 2'b10 &&
        inst[69:67] == 3'b000 && inst[86:81] == 6'b000000 &&
        ((inst[2:0] == 3'b001 &&
          (inst[62] || inst[70] || inst[75])) ||
         (inst[2:0] == 3'b010 &&
          (inst[63:62] != 2'b00 || inst[71:70] != 2'b00 ||
           inst[76:75] != 2'b00)) ||
         (inst[2:0] == 3'b011 &&
          (inst[64:62] != 3'b000 || inst[72:70] != 3'b000 ||
           inst[77:75] != 3'b000))) |-> !lcmd_valid);

    // vadc/vsbc reserve vd=v0 because v0 supplies carry/borrow.
    // evidence_locator:      RVV v1.0 §11.4
    coral_carry_vd_not_v0: assert property (@(posedge clk)
        inst_valid && inst[88:87] == 2'b10 &&
        ((inst[86:81] == 6'b010000 &&
          (inst[69:67] == 3'b000 || inst[69:67] == 3'b011 ||
           inst[69:67] == 3'b100)) ||
         (inst[86:81] == 6'b010010 &&
          (inst[69:67] == 3'b000 || inst[69:67] == 3'b100))) &&
        inst[66:62] == 5'b00000 |-> !lcmd_valid);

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
    coral_reserved_opivv_quiet: assert property (@(posedge clk)
        inst_valid && inst[88:87] == 2'b10 &&
        inst[69:67] == 3'b000 && inst[86:81] == 6'b010100
            |-> !lcmd_valid);

    // vsub exists in OPIVV/OPIVX, but its OPIVI variant is unassigned.
    coral_reserved_vsub_vi_quiet: assert property (@(posedge clk)
        inst_valid && inst[88:87] == 2'b10 &&
        inst[69:67] == 3'b011 && inst[86:81] == 6'b000010
            |-> !lcmd_valid);

    // OPIVX (funct3 = 3'b100). Row 110000 of the integer table carries
    // vwredsumu in the V column only, so the vector-scalar form of that row
    // is unassigned.
    coral_reserved_opivx_quiet: assert property (@(posedge clk)
        inst_valid && inst[88:87] == 2'b10 &&
        inst[69:67] == 3'b100 && inst[86:81] == 6'b110000
            |-> !lcmd_valid);

    // OPMVV (funct3 = 3'b010). Row 001110 carries vslide1up in the X column
    // only -- sliding by one element is defined for a scalar source and not
    // for a vector one -- so the OPMVV form of that row is unassigned.
    coral_reserved_opmvv_quiet: assert property (@(posedge clk)
        inst_valid && inst[88:87] == 2'b10 &&
        inst[69:67] == 3'b010 && inst[86:81] == 6'b001110
            |-> !lcmd_valid);

    // OPMVX (funct3 = 3'b110). Row 000000 carries vredsum in the V column
    // only; a reduction has no vector-scalar form, so the OPMVX form of that
    // row is unassigned.
    coral_reserved_opmvx_quiet: assert property (@(posedge clk)
        inst_valid && inst[88:87] == 2'b10 &&
        inst[69:67] == 3'b110 && inst[86:81] == 6'b000000
            |-> !lcmd_valid);

endmodule
