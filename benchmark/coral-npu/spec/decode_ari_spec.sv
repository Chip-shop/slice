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
    // semantic_class:        encoding-legality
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
    //
    // semantic_class:        encoding-legality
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

    // =====================================================================
    // response-causality
    //
    // A decoded command is announced only when an instruction was offered.
    // Not an RVV clause -- this is interface discipline at coral's own
    // boundary, and it is labelled as such rather than dressed up as
    // architecture.
    //
    // semantic_class:        response-causality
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
    // semantic_class:        build-configuration-legality
    // semantic_domain:       configuration
    // evidence_origin:       external-normative-document
    // evidence_locator:      RVV v1.0 §18.2 Table 19 (Zve32x: FP32=N, FP64=N); §10.1 (funct3 encoding)
    // evidence_independence: true
    // reference_type:        R2
    // =====================================================================

    // semantic_class:        build-configuration-legality
    coral_zve32x_no_fp_decode: assert property (@(posedge clk)
        inst_valid && (inst[69:67] == 3'b001 || inst[69:67] == 3'b101)
            |-> !lcmd_valid);

    // RVV v1.0 §3.4.4 requires a vtype-dependent instruction to raise an
    // illegal-instruction exception while vill is set. `vill' is inst[29].
    // semantic_class:        configuration-state-legality
    // evidence_locator:      RVV v1.0 §3.4.4
    coral_vill_rejects_arithmetic: assert property (@(posedge clk)
        inst_valid && inst[88:87] == 2'b10 &&
        inst[69:67] != 3'b111 && inst[29] |-> !lcmd_valid);

    // A non-vill architectural state cannot carry a reserved vsew value.
    // Table 3 reserves every encoding whose high bit is one.
    // semantic_class:        configuration-state-legality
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
    // semantic_class:        configuration-state-legality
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
    // semantic_class:        configuration-state-legality
    // evidence_origin:       external-normative-document
    // evidence_locator:      RVV v1.0 §3.4.2 (vlmul encodings; LMUL < SEWMIN/ELEN reserved)
    // evidence_independence: true
    coral_valid_lmul_supported_arch: assume property (@(posedge clk)
        inst_valid && !inst[29]
            |-> inst[2:0] != 3'b100 && inst[2:0] != 3'b101);

    // vl never exceeds this build's largest possible VLMAX:
    // LMUL_max * VLEN / SEW_min = 8 * 128 / 8 = 128.
    // semantic_class:        configuration-state-legality
    // evidence_locator:      RVV v1.0 §6.3 rule 5(c); §3.4.2 (VLMAX)
    coral_vl_within_build_max: assume property (@(posedge clk)
        inst_valid |-> inst[28:21] <= 8'd128);

    // Zve32x supports EEW 8/16/32 only. A command presented under SEW=64
    // therefore cannot be accepted by this arithmetic decoder.
    // semantic_class:        build-configuration-legality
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
    // semantic_class:        field-dependency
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
