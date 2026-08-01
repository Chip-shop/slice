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
    // semantic_class:        build-configuration-legality
    // semantic_domain:       configuration
    // evidence_origin:       external-normative-document
    // evidence_locator:      RVV v1.0 §18.2 Table 19 (Zve32x: FP32=N, FP64=N); §10.1 (funct3 encoding)
    // evidence_independence: true
    // reference_type:        R2
    // =====================================================================

    coral_zve32x_no_fp_decode: assert property (@(posedge clk)
        inst_valid && (inst[69:67] == 3'b001 || inst[69:67] == 3'b101)
            |-> !lcmd_valid);

    // RVV v1.0 §3.4.4 requires a vtype-dependent instruction to raise an
    // illegal-instruction exception while vill is set. `vill' is inst[29].
    // evidence_locator:      RVV v1.0 §3.4.4
    coral_vill_rejects_arithmetic: assert property (@(posedge clk)
        inst_valid && inst[88:87] == 2'b10 &&
        inst[69:67] != 3'b111 && inst[29] |-> !lcmd_valid);

    // A non-vill architectural state cannot carry a reserved vsew value.
    // Table 3 reserves every encoding whose high bit is one.
    // evidence_locator:      RVV v1.0 §3.4.1 Table 3
    coral_valid_vsew_defined: assume property (@(posedge clk)
        inst_valid && !inst[29] |-> !inst[8]);

    // Zve32x has ELEN=32. Besides the universally reserved 3'b100, LMUL=1/8
    // is below SEWMIN/ELEN=1/4 and is reserved for this profile.
    // evidence_locator:      RVV v1.0 §3.4.2 (LMUL encodings and ELEN=32 minimum)
    coral_valid_lmul_supported: assume property (@(posedge clk)
        inst_valid && !inst[29]
            |-> inst[5:3] != 3'b100 && inst[5:3] != 3'b101);

    // vl never exceeds this build's largest possible VLMAX:
    // LMUL_max * VLEN / SEW_min = 8 * 128 / 8 = 128.
    // evidence_locator:      RVV v1.0 §6.3 rule 5(c); §3.4.2 (VLMAX)
    coral_vl_within_build_max: assume property (@(posedge clk)
        inst_valid |-> inst[28:21] <= 8'd128);

    // Zve32x supports EEW 8/16/32 only. A command presented under SEW=64
    // therefore cannot be accepted by this arithmetic decoder.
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
    // evidence_locator:      RVV v1.0 §3.4.2; §5.2; §11.1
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
