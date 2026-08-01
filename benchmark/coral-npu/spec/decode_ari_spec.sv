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
//     [29: 0]  arch_state  RVVConfigState -- vl, vstart, ma, ta, xrm,
//                          xsat, sew, lmul, lmul_orig
//
// Widths are computed from `rvv_backend.svh' and `rvv_backend_define.svh'
// under `VLEN_128'; the layout is stated here so a reader can check the bit
// numbers rather than trust them.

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

    // ---- encoding legality -------------------------------------------
    //
    // RVV v1.0 §5 "Vector Instruction Formats" defines three major opcode
    // categories for vector instructions, and coral encodes them in two bits
    // as LOAD=0, STORE=1, RVV=2. The fourth encoding is not a category the
    // standard defines.
    //
    // evidence_origin:       external-normative-document
    // evidence_locator:      RVV v1.0 §5
    // evidence_independence: true
    // No `disable iff (rst)': this decode unit is combinational and has no
    // reset port at all, so an abort condition naming one cannot be carried
    // into it -- exactly the DISABLE-IFF-INCOMPATIBLE refusal, met here on
    // the first property written for a new design. The same trade-off was
    // made for PLENA's memories: the clause is dropped rather than the
    // property, and the omission is stated rather than hidden.
    rvv_opcode_defined: assume property (@(posedge clk)
        inst_valid |-> inst[88:87] != 2'b11);

    // ---- decode discipline -------------------------------------------
    //
    // A decoded command is announced only when an instruction was offered.
    // Not an RVV clause -- this is interface discipline at coral's own
    // boundary, and it is labelled as such rather than dressed up as
    // architecture.
    //
    // evidence_origin:       rtl-inferred
    // evidence_independence: false
    ari_lcmd_needs_inst: assert property (@(posedge clk)
        lcmd_valid |-> inst_valid);

endmodule
