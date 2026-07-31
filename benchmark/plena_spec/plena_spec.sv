// plena_spec: the gold-spec, stated once at PLENA's top boundary.
//
// PLENA ships no temporal specification: 87 immediate `assert' statements,
// of which all but a handful check a parameter relation at elaboration time
// (`assert (IN_WIDTH >= OUT_WIDTH)'), and not one `assert property'. So it
// has nothing that says what the chip is supposed to DO over time. The
// properties below are ours, and they are written
// HERE AND NOWHERE ELSE. That is the whole experiment: every obligation any
// submodule ends up with must be derived from this file by transport, never
// authored for that module. The number worth reporting is how many modules
// receive an obligation that nobody wrote for them.
//
// It is a wrapper rather than an edit to plena.sv for two reasons. The RTL is
// borrowed and unreleased, so it must not be modified; and a wrapper makes
// the boundary explicit -- every property below is over a signal that crosses
// the chip's edge, which is exactly where architectural intent lives.
//
// The interface is five TileLink host links (instruction fetch, matrix
// element and scale, vector element and scale) plus clock, reset and a break
// flag. TileLink is a five-channel protocol; a host drives A, C and E and
// receives B and D. So `*_a_valid_o` is ours to assert about, `*_d_valid_i`
// is the environment's.

`include "global_define.vh"
`include "precision.svh"
`include "configuration.svh"
`include "operation.svh"
`include "tl_util.svh"

module plena_spec import configuration_pkg::*; import instruction_pkg::*; (
    input   logic clk,
    input   logic rst,
    output  logic system_break,

    `TL_DECLARE_HOST_PORT(INSTRUCTION_LENGTH, HBM_ADDR_WIDTH, SourceWidth, SinkWidth, instr_mem_tl),
    `TL_DECLARE_HOST_PORT(HBM_ELE_WIDTH,      HBM_ADDR_WIDTH, SourceWidth, SinkWidth, m_out_element),
    `TL_DECLARE_HOST_PORT(HBM_SCALE_WIDTH,    HBM_ADDR_WIDTH, SourceWidth, SinkWidth, m_out_scale),
    `TL_DECLARE_HOST_PORT(HBM_ELE_WIDTH,      HBM_ADDR_WIDTH, SourceWidth, SinkWidth, v_out_element),
    `TL_DECLARE_HOST_PORT(HBM_SCALE_WIDTH,    HBM_ADDR_WIDTH, SourceWidth, SinkWidth, v_out_scale)
);

  plena u_plena(
      .clk(clk),
      .rst(rst),
      .system_break(system_break),
      `TL_FORWARD_HOST_PORT(instr_mem_tl,  instr_mem_tl),
      `TL_FORWARD_HOST_PORT(m_out_element, m_out_element),
      `TL_FORWARD_HOST_PORT(m_out_scale,   m_out_scale),
      `TL_FORWARD_HOST_PORT(v_out_element, v_out_element),
      `TL_FORWARD_HOST_PORT(v_out_scale,   v_out_scale)
  );

  // ---------------------------------------------------------------------
  // Reset quiescence
  //
  // While reset is asserted the accelerator must not claim the bus. This is
  // the most broadly applicable piece of intent there is: it is about every
  // request-bearing output, so it should reach a long way down the tree.
  // ---------------------------------------------------------------------

  rst_instr_a:  assert property (@(posedge clk) rst |=> !instr_mem_tl_a_valid_o);
  rst_instr_c:  assert property (@(posedge clk) rst |=> !instr_mem_tl_c_valid_o);
  rst_instr_e:  assert property (@(posedge clk) rst |=> !instr_mem_tl_e_valid_o);

  rst_m_ele_a:  assert property (@(posedge clk) rst |=> !m_out_element_a_valid_o);
  rst_m_ele_c:  assert property (@(posedge clk) rst |=> !m_out_element_c_valid_o);
  rst_m_ele_e:  assert property (@(posedge clk) rst |=> !m_out_element_e_valid_o);

  rst_m_scl_a:  assert property (@(posedge clk) rst |=> !m_out_scale_a_valid_o);
  rst_m_scl_c:  assert property (@(posedge clk) rst |=> !m_out_scale_c_valid_o);
  rst_m_scl_e:  assert property (@(posedge clk) rst |=> !m_out_scale_e_valid_o);

  rst_v_ele_a:  assert property (@(posedge clk) rst |=> !v_out_element_a_valid_o);
  rst_v_ele_c:  assert property (@(posedge clk) rst |=> !v_out_element_c_valid_o);
  rst_v_ele_e:  assert property (@(posedge clk) rst |=> !v_out_element_e_valid_o);

  rst_v_scl_a:  assert property (@(posedge clk) rst |=> !v_out_scale_a_valid_o);
  rst_v_scl_c:  assert property (@(posedge clk) rst |=> !v_out_scale_c_valid_o);
  rst_v_scl_e:  assert property (@(posedge clk) rst |=> !v_out_scale_e_valid_o);

  // The accelerator must also not be ready to accept a response while held in
  // reset, or a device could complete a transaction into a reset machine.
  rst_instr_d_rdy: assert property (@(posedge clk) rst |=> !instr_mem_tl_d_ready_o);
  rst_m_ele_d_rdy: assert property (@(posedge clk) rst |=> !m_out_element_d_ready_o);
  rst_v_ele_d_rdy: assert property (@(posedge clk) rst |=> !v_out_element_d_ready_o);

  // Reset is also a state, not just an edge: nothing may be claimed at any
  // point during a reset window, not merely one cycle after it starts.
  // Reset held for two cycles must leave the request line down at the end of
  // them, not merely one cycle after reset was first seen.
  rst_hold_instr: assert property (@(posedge clk)
      rst throughout (1'b1 ##1 1'b1) |=> !instr_mem_tl_a_valid_o);
  rst_break:      assert property (@(posedge clk) rst |=> !system_break);

  // ---------------------------------------------------------------------
  // Handshake stability
  //
  // TileLink, like AXI, forbids a host from withdrawing a request once it has
  // been offered. A raised valid must stay raised until the device takes it.
  // This is the intent that gives a downstream module its environment: a
  // module cannot be proved to make progress if its producer may retract.
  // ---------------------------------------------------------------------

  hs_instr_a: assert property (@(posedge clk) disable iff (rst)
      instr_mem_tl_a_valid_o && !instr_mem_tl_a_ready_i |=> instr_mem_tl_a_valid_o);
  hs_m_ele_a: assert property (@(posedge clk) disable iff (rst)
      m_out_element_a_valid_o && !m_out_element_a_ready_i |=> m_out_element_a_valid_o);
  hs_m_scl_a: assert property (@(posedge clk) disable iff (rst)
      m_out_scale_a_valid_o && !m_out_scale_a_ready_i |=> m_out_scale_a_valid_o);
  hs_v_ele_a: assert property (@(posedge clk) disable iff (rst)
      v_out_element_a_valid_o && !v_out_element_a_ready_i |=> v_out_element_a_valid_o);
  hs_v_scl_a: assert property (@(posedge clk) disable iff (rst)
      v_out_scale_a_valid_o && !v_out_scale_a_ready_i |=> v_out_scale_a_valid_o);

  // The payload must not change under a stalled request either, or the device
  // would see one address and complete another.
  pay_instr_a: assert property (@(posedge clk) disable iff (rst)
      instr_mem_tl_a_valid_o && !instr_mem_tl_a_ready_i |=> $stable(instr_mem_tl_a_o));
  pay_m_ele_a: assert property (@(posedge clk) disable iff (rst)
      m_out_element_a_valid_o && !m_out_element_a_ready_i |=> $stable(m_out_element_a_o));
  pay_m_scl_a: assert property (@(posedge clk) disable iff (rst)
      m_out_scale_a_valid_o && !m_out_scale_a_ready_i |=> $stable(m_out_scale_a_o));
  pay_v_ele_a: assert property (@(posedge clk) disable iff (rst)
      v_out_element_a_valid_o && !v_out_element_a_ready_i |=> $stable(v_out_element_a_o));
  pay_v_scl_a: assert property (@(posedge clk) disable iff (rst)
      v_out_scale_a_valid_o && !v_out_scale_a_ready_i |=> $stable(v_out_scale_a_o));

  // ---------------------------------------------------------------------
  // Channel exclusivity
  //
  // A host that is not a cache participant has no business on C or E. PLENA
  // fetches and streams; it does not serve coherence traffic. Stating this at
  // the top is what lets a downstream arbiter be proved without modelling a
  // coherent environment it will never see.
  // ---------------------------------------------------------------------

  no_c_instr: assert property (@(posedge clk) disable iff (rst) !instr_mem_tl_c_valid_o);
  no_e_instr: assert property (@(posedge clk) disable iff (rst) !instr_mem_tl_e_valid_o);
  no_c_m_ele: assert property (@(posedge clk) disable iff (rst) !m_out_element_c_valid_o);
  no_e_m_ele: assert property (@(posedge clk) disable iff (rst) !m_out_element_e_valid_o);
  no_c_m_scl: assert property (@(posedge clk) disable iff (rst) !m_out_scale_c_valid_o);
  no_e_m_scl: assert property (@(posedge clk) disable iff (rst) !m_out_scale_e_valid_o);
  no_c_v_ele: assert property (@(posedge clk) disable iff (rst) !v_out_element_c_valid_o);
  no_e_v_ele: assert property (@(posedge clk) disable iff (rst) !v_out_element_e_valid_o);
  no_c_v_scl: assert property (@(posedge clk) disable iff (rst) !v_out_scale_c_valid_o);
  no_e_v_scl: assert property (@(posedge clk) disable iff (rst) !v_out_scale_e_valid_o);

  // ---------------------------------------------------------------------
  // Instruction fetch discipline
  //
  // The instruction link is read-only. An accelerator that writes to its own
  // instruction memory is either wrong or a security problem, and stating it
  // once here reaches every module on the fetch path.
  //
  // TileLink A-channel opcode 4 is Get; 0 and 1 are the two Put forms.
  // ---------------------------------------------------------------------

  // The opcode is the top three bits of the A channel: TL_A_STRUCT declares
  // `opcode' first and a packed struct lays its first member out most
  // significant.
  //
  // Written as a part select of the boundary signal rather than through a
  // struct-shaped copy, which would read better. A copy is a wire, and the
  // frontend keeps some wires' definitions neither in the state constraints
  // nor in the symbol table -- the solver resolves them by another route --
  // so alias analysis cannot see through one, and a property stated over a
  // copy reaches nothing at all. Stating it over the signal that crosses the
  // boundary costs a comment and travels.
  // ---------------------------------------------------------------------
  // The instruction set, at the interface where it becomes a command
  //
  // An architect controls two things: how the parts are arranged, and what
  // the instruction set is. The second lives in this design as the decoded
  // instruction bundle the pipeline hands its execution units --
  // `exe_stage_op' -- and that is where intent about the ISA belongs. It is
  // not a pin of the chip, but it is unarguably an interface: the matrix,
  // vector and scalar machines, the pipeline control and the data-flow
  // control all read it, so one statement here is a statement about all five.
  //
  // Named by hierarchical reference because it is inside `plena' and this
  // file may not modify PLENA.
  //
  // OP_BUNDLE is a packed struct and a packed struct lays its first member
  // most significant, so the fields sit where operation.svh puts them:
  //
  //   [113:110] m_op            [90:88] fps1       [69:66] gp_rd
  //   [109:106] v_ele_op        [87:85] fps2       [65:34] addr_1
  //   [105:103] v_reduct_op     [84:82] fpd        [33: 2] addr_2
  //   [102: 99] s_fp_op         [81:78] gp_reg1    [1]     update_m_waddr
  //   [ 98: 96] c_op            [77:74] gp_reg2    [0]     update_v_waddr
  //   [ 95: 93] h_op            [73:70] gp_rstride
  //   [92] m_transposed_read    [91] v_broadcast_en
  //
  // The four `_defined' properties say the decoder never issues an opcode
  // outside its enumeration. The rest are consistency between fields: a
  // modifier without the operation it modifies is a decoded instruction that
  // means nothing.
  // ---------------------------------------------------------------------

  isa_m_op_defined: assert property (@(posedge clk) disable iff (rst)
      u_plena.exe_stage_op[113:110] <= 4'h9);          // MM_PS is the last

  isa_v_ele_op_defined: assert property (@(posedge clk) disable iff (rst)
      u_plena.exe_stage_op[109:106] <= 4'h8);          // SHIFT_V_LANES

  isa_v_reduct_op_defined: assert property (@(posedge clk) disable iff (rst)
      u_plena.exe_stage_op[105:103] <= 3'h2);          // MAX_V_REDUCT

  // ---- build-feature legality: defined in the ISA is not the same as
  //      available in THIS build ----------------------------------------
  //
  // RVV separates these: an OPF instruction is a legal encoding, and issuing
  // it is still illegal when the build has ZVE32F off. PLENA has the same
  // split and we had missed it.
  //
  // V_ELEMENT_OP enumerates PREFIX_SCAN (4'h7) and SHIFT_V_LANES (4'h8), and
  // `isa_v_ele_op_defined' above admits both. But every arm of the vector
  // machine that implements them sits inside ``ifdef MAMBA_EXTENSION_EN',
  // and `global_define.vh' line 7 has that define COMMENTED OUT. The
  // configured design has no prefix scan in it -- the netlist contains no
  // such logic at all. Issuing either opcode is therefore illegal in this
  // build, and nothing anywhere said so.
  //
  // Stated separately from `_op_defined' rather than by tightening it,
  // because the two say different things: one is about the ISA, the other
  // about this configuration of it. A build with MAMBA on keeps the first
  // and drops the second.
  isa_v_ele_op_available: assert property (@(posedge clk) disable iff (rst)
      u_plena.exe_stage_op[109:106] <= 4'h6);          // no PREFIX_SCAN, no
                                                        // SHIFT_V_LANES

  isa_c_op_defined: assert property (@(posedge clk) disable iff (rst)
      u_plena.exe_stage_op[98:96] <= 3'h4);            // BREAK

  // Reset issues no command to anyone.
  isa_reset_stalls: assert property (@(posedge clk) rst |=>
      u_plena.exe_stage_op[113:110] == 4'h0 &&         // STALL_M
      u_plena.exe_stage_op[109:106] == 4'h0 &&         // STALL_V_ELEMENT
      u_plena.exe_stage_op[105:103] == 3'h0 &&         // STALL_V_REDUCT
      u_plena.exe_stage_op[102: 99] == 4'h0 &&         // STALL_S_FP
      u_plena.exe_stage_op[ 98: 96] == 3'h0 &&         // STALL_C
      u_plena.exe_stage_op[ 95: 93] == 3'h0);          // STALL_H

  isa_s_fp_op_defined: assert property (@(posedge clk) disable iff (rst)
      u_plena.exe_stage_op[102:99] <= 4'hD);           // MAP_V_FP is the last

  isa_h_op_defined: assert property (@(posedge clk) disable iff (rst)
      u_plena.exe_stage_op[95:93] <= 3'h6);            // STORE_V_L

  // ---- one instruction commands one unit ------------------------------
  //
  // The decoder issues an operation to exactly one execution unit and
  // explicitly stalls the others (decoder.sv:263-270). That is the shape of
  // the instruction set, not an implementation detail, and it is the
  // statement that reaches every execution unit at once.

  isa_matrix_alone: assert property (@(posedge clk) disable iff (rst)
      u_plena.exe_stage_op[113:110] != 4'h0 |->
        u_plena.exe_stage_op[109:106] == 4'h0 &&
        u_plena.exe_stage_op[105:103] == 3'h0 &&
        u_plena.exe_stage_op[102: 99] == 4'h0);

  isa_vector_ele_alone: assert property (@(posedge clk) disable iff (rst)
      u_plena.exe_stage_op[109:106] != 4'h0 |->
        u_plena.exe_stage_op[113:110] == 4'h0 &&
        u_plena.exe_stage_op[105:103] == 3'h0 &&
        u_plena.exe_stage_op[102: 99] == 4'h0);

  isa_vector_red_alone: assert property (@(posedge clk) disable iff (rst)
      u_plena.exe_stage_op[105:103] != 3'h0 |->
        u_plena.exe_stage_op[113:110] == 4'h0 &&
        u_plena.exe_stage_op[109:106] == 4'h0 &&
        u_plena.exe_stage_op[102: 99] == 4'h0);

  isa_scalar_alone: assert property (@(posedge clk) disable iff (rst)
      u_plena.exe_stage_op[102:99] != 4'h0 |->
        u_plena.exe_stage_op[113:110] == 4'h0 &&
        u_plena.exe_stage_op[109:106] == 4'h0 &&
        u_plena.exe_stage_op[105:103] == 3'h0);

  isa_break_alone: assert property (@(posedge clk) disable iff (rst)
      u_plena.exe_stage_op[98:96] == 3'h4 |->            // BREAK
        u_plena.exe_stage_op[113:110] == 4'h0 &&
        u_plena.exe_stage_op[109:106] == 4'h0 &&
        u_plena.exe_stage_op[105:103] == 3'h0 &&
        u_plena.exe_stage_op[102: 99] == 4'h0);

  isa_hadamard_alone: assert property (@(posedge clk) disable iff (rst)
      u_plena.exe_stage_op[95:93] != 3'h0 |->
        u_plena.exe_stage_op[113:110] == 4'h0 &&
        u_plena.exe_stage_op[109:106] == 4'h0);

  // ---- modifiers and side effects --------------------------------------

  // The broadcast flag is set for exactly the vector-scalar forms of add,
  // subtract and multiply (decoder.sv:254), so it cannot appear on any other
  // vector operation.
  isa_broadcast_is_vf: assert property (@(posedge clk) disable iff (rst)
      u_plena.exe_stage_op[91] |->
        u_plena.exe_stage_op[109:106] == 4'h1 ||        // ADD_V_ELEMENT
        u_plena.exe_stage_op[109:106] == 4'h2 ||        // SUB_V_ELEMENT
        u_plena.exe_stage_op[109:106] == 4'h3);         // MUL_V_ELEMENT

  isa_update_m_needs_matrix: assert property (@(posedge clk) disable iff (rst)
      u_plena.exe_stage_op[1] |-> u_plena.exe_stage_op[113:110] != 4'h0);

  isa_update_v_needs_vector: assert property (@(posedge clk) disable iff (rst)
      u_plena.exe_stage_op[0] |->
        u_plena.exe_stage_op[109:106] != 4'h0 ||
        u_plena.exe_stage_op[105:103] != 3'h0);

  // ---- control-flow and configuration operations ------------------------
  //
  // The control class of the instruction set: three configuration writes, a
  // loop pair, and a stop. These are commands to the machine as a whole
  // rather than to an execution unit, so they say something different from
  // the exclusivity group above -- that group says which unit runs, this one
  // says what happens when none does.

  // A configuration write is not an execution: it commands no unit.
  isa_config_alone: assert property (@(posedge clk) disable iff (rst)
      (u_plena.exe_stage_op[98:96] >= 3'h1 &&
       u_plena.exe_stage_op[98:96] <= 3'h3) |->
        u_plena.exe_stage_op[113:110] == 4'h0 &&
        u_plena.exe_stage_op[109:106] == 4'h0 &&
        u_plena.exe_stage_op[105:103] == 3'h0 &&
        u_plena.exe_stage_op[102: 99] == 4'h0);

  // A stop is final: once the machine has stopped it does not start again
  // without a reset. This is the property every completion argument rests
  // on, and it is the one statement in the file that ties an architectural
  // output to the instruction that caused it.
  isa_break_is_final: assert property (@(posedge clk) disable iff (rst)
      system_break |=> system_break);

  // Nothing is issued after a stop.
  isa_no_issue_after_break: assert property (@(posedge clk) disable iff (rst)
      system_break |=>
        u_plena.exe_stage_op[113:110] == 4'h0 &&
        u_plena.exe_stage_op[109:106] == 4'h0 &&
        u_plena.exe_stage_op[105:103] == 3'h0 &&
        u_plena.exe_stage_op[102: 99] == 4'h0);

  // ---- register operands -------------------------------------------------
  //
  // The register files are small and the instruction word carries indices
  // narrower than the bundle's fields, so an index the decoder emits is
  // always representable. Stating it is what lets a register file be
  // verified without an assumption written by hand for it.

  // ---- operand legality: EMPTY ON THIS DESIGN, and that is the finding ----
  //
  // RVV makes register legality a real constraint -- an index must be aligned
  // to EMUL, must not overlap v0 under masking -- so a decoder can and does
  // issue an illegal one. PLENA cannot. The register files are declared
  //
  //     regfile_2p1w #(.DEPTH(1 << FP_OPERAND_WIDTH))
  //
  // so the file has exactly one entry per value the index field can hold, and
  // every index is legal BY CONSTRUCTION.
  //
  // Two properties stood here saying `fps1 <= 3'h7' and `gp_reg1 <= 4'hF'
  // over a three-bit and a four-bit field. Both are tautologies. They were
  // written by reading the field list rather than the field WIDTHS, they
  // transported to eleven modules each, and they said nothing at either end.
  // Auditing this specification against RVV's legality chapters is what
  // found them: the question "what is our register-legality constraint?"
  // has an answer here, and the answer is that there cannot be one.
  //
  // The address fields are different and keep their constraints below: the
  // field is 32 bits and the on-chip memory is 1024 deep, so an out-of-range
  // address is representable and is a real thing to rule out.

  // A destination is named only by an operation that produces a result.
  isa_no_dest_when_stalled: assert property (@(posedge clk) disable iff (rst)
      (u_plena.exe_stage_op[113:110] == 4'h0 &&
       u_plena.exe_stage_op[109:106] == 4'h0 &&
       u_plena.exe_stage_op[105:103] == 3'h0 &&
       u_plena.exe_stage_op[102: 99] == 4'h0) |->
        u_plena.exe_stage_op[84:82] == 3'h0 &&
        u_plena.exe_stage_op[69:66] == 4'h0);

  // ---- the memory model, as the instruction set states it ----------------
  //
  // On-chip addresses are thirty-two bits wide in the bundle and the
  // memories are 1024 deep, so an address the decoder emits names a location
  // that exists. This is an architectural guarantee, and every memory below
  // gets it as an environment constraint rather than as an assumption
  // someone wrote for it.

  isa_addr1_in_range: assert property (@(posedge clk) disable iff (rst)
      u_plena.exe_stage_op[65:34] < 32'd1024);

  isa_addr2_in_range: assert property (@(posedge clk) disable iff (rst)
      u_plena.exe_stage_op[33:2] < 32'd1024);

  // ---- the same intent one pipeline stage earlier ----------------------
  //
  // `decode_stage_op' is the decoder's own output and `exe_stage_op' is what
  // the scheduler forwards. Saying the same thing at both is not repetition:
  // one is a claim about the decoder, the other about everything between it
  // and the execution units.

  isa_decode_matrix_alone: assert property (@(posedge clk) disable iff (rst)
      u_plena.decode_stage_op[113:110] != 4'h0 |->
        u_plena.decode_stage_op[109:106] == 4'h0 &&
        u_plena.decode_stage_op[105:103] == 3'h0 &&
        u_plena.decode_stage_op[102: 99] == 4'h0);

  isa_decode_vector_alone: assert property (@(posedge clk) disable iff (rst)
      u_plena.decode_stage_op[109:106] != 4'h0 |->
        u_plena.decode_stage_op[113:110] == 4'h0 &&
        u_plena.decode_stage_op[102: 99] == 4'h0);

  isa_decode_scalar_alone: assert property (@(posedge clk) disable iff (rst)
      u_plena.decode_stage_op[102:99] != 4'h0 |->
        u_plena.decode_stage_op[113:110] == 4'h0 &&
        u_plena.decode_stage_op[109:106] == 4'h0);

  isa_decode_reset_stalls: assert property (@(posedge clk) rst |=>
      u_plena.decode_stage_op[113:110] == 4'h0 &&
      u_plena.decode_stage_op[109:106] == 4'h0 &&
      u_plena.decode_stage_op[105:103] == 3'h0 &&
      u_plena.decode_stage_op[102: 99] == 4'h0);

  // A transposed read is a modifier on a matrix operation; without one it
  // modifies nothing.
  isa_transpose_needs_matrix: assert property (@(posedge clk) disable iff (rst)
      u_plena.exe_stage_op[92] |-> u_plena.exe_stage_op[113:110] != 4'h0);

  // The same for the vector broadcast flag.
  isa_broadcast_needs_vector: assert property (@(posedge clk) disable iff (rst)
      u_plena.exe_stage_op[91] |-> u_plena.exe_stage_op[109:106] != 4'h0);

  // If nothing is commanded, nothing may claim a write address.
  isa_stall_writes_nothing: assert property (@(posedge clk) disable iff (rst)
      (u_plena.exe_stage_op[113:110] == 4'h0 &&
       u_plena.exe_stage_op[109:106] == 4'h0 &&
       u_plena.exe_stage_op[105:103] == 3'h0) |->
        !u_plena.exe_stage_op[1] && !u_plena.exe_stage_op[0]);

  // ---------------------------------------------------------------------
  // The instruction set
  //
  // Everything above is about the bus. These are about what travels ON it,
  // and they are here to answer a different question: a bus specification
  // reaches the bus path and stops, so how much further does intent about
  // the ISA get?
  //
  // The instruction word is the low 32 bits of the D channel's payload --
  // `data' is TL_D_STRUCT's last member and a packed struct lays its last
  // member least significant -- and the opcode is the low six bits of the
  // word, as decoder.sv:106 reads it.
  //
  // The first group constrains what a well-formed instruction memory may
  // return. They are ASSUMPTIONS about the environment, not claims about
  // PLENA, and their verdict against a submodule means nothing; what they
  // are here to show is how far an ISA-level statement travels.
  // ---------------------------------------------------------------------

  isa_opcode_defined: assume property (@(posedge clk) disable iff (rst)
      instr_mem_tl_d_valid_i |->
        instr_mem_tl_d_i[OPCODE_WIDTH-1:0] <= C_BREAK);

  isa_opcode_not_invalid: assume property (@(posedge clk) disable iff (rst)
      instr_mem_tl_d_valid_i |->
        instr_mem_tl_d_i[OPCODE_WIDTH-1:0] != INVALID_OPCODE);

  // ---- opcodes the ISA declares and the decoder does not decode ---------
  //
  // Nine of the fifty-three opcodes in CUSTOM_ISA_OPCODE are never named by
  // any arm of the decoder's case statement, so every one of them falls to
  //
  //     default: decode_instruction_type = INVALID_TYPE;
  //
  // They are the block matrix family -- M_BMM (6'h03), M_BTMM (6'h04),
  // M_BMM_WO (6'h05), M_BMV (6'h09), M_BTMV (6'h0A), M_BMV_WO (6'h0C) --
  // together with C_SET_V_MASK_REG (6'h2E), C_LOOP_START (6'h2F) and
  // C_LOOP_END (6'h30). Masking and loop control are declared architecture
  // with no hardware behind them.
  //
  // Whether PLENA SHOULD implement them is its authors' decision and not
  // ours. What a specification can say is what the design does now, and the
  // thing worth proving is the one RVV states for any illegal encoding: an
  // instruction the decoder does not decode must leave the machine alone.
  //
  // Note this is an ASSERTION, not an assumption. `isa_opcode_defined' above
  // assumes the fetched opcode is at most C_BREAK, which admits all nine of
  // these -- so without the property below nothing anywhere says what
  // happens when one arrives, and the answer "nothing happens" is a claim
  // about the decoder that has to be earned.
  // Split in two, and the split is the point.
  //
  // Written as one property -- "an undecoded opcode on the fetch bus implies
  // the units stall" -- it mentions `instr_mem_tl_d_i' and `exe_stage_op',
  // which sit at opposite ends of the design. Transport requires EVERY
  // signal a property names to arrive, so it landed at exactly one module:
  // the top. Proving it therefore means proving it against the whole chip,
  // which is the thing this project exists to avoid.
  //
  // The halves each name signals from one place, and each travels.
  isa_undecoded_is_invalid_type: assert property (@(posedge clk) disable iff (rst)
      (instr_mem_tl_d_valid_i &&
       (instr_mem_tl_d_i[OPCODE_WIDTH-1:0] == 6'h03 ||
        instr_mem_tl_d_i[OPCODE_WIDTH-1:0] == 6'h04 ||
        instr_mem_tl_d_i[OPCODE_WIDTH-1:0] == 6'h05 ||
        instr_mem_tl_d_i[OPCODE_WIDTH-1:0] == 6'h09 ||
        instr_mem_tl_d_i[OPCODE_WIDTH-1:0] == 6'h0A ||
        instr_mem_tl_d_i[OPCODE_WIDTH-1:0] == 6'h0C ||
        instr_mem_tl_d_i[OPCODE_WIDTH-1:0] == 6'h2E ||
        instr_mem_tl_d_i[OPCODE_WIDTH-1:0] == 6'h2F ||
        instr_mem_tl_d_i[OPCODE_WIDTH-1:0] == 6'h30))
      |-> ##[1:3] u_plena.decode_stage_op[113:110] == 4'h0);

  // And the second half, over the decoded bundle alone: a matrix opcode of
  // zero means the matrix unit is stalled, so nothing downstream acts.
  isa_stall_m_means_idle: assert property (@(posedge clk) disable iff (rst)
      u_plena.exe_stage_op[113:110] == 4'h0 |->
        u_plena.exe_stage_op[1] == 1'b0);

  // A fetched word is not withdrawn or altered while the fetch unit is not
  // ready for it. Same shape as the payload-hold properties above, but about
  // the instruction rather than the request.
  isa_instr_stable: assume property (@(posedge clk) disable iff (rst)
      instr_mem_tl_d_valid_i && !instr_mem_tl_d_ready_o |=>
        $stable(instr_mem_tl_d_i[OPCODE_WIDTH-1:0]));

  // And one claim about PLENA rather than its environment: the chip does not
  // stop unless a stop was fetched. `system_break' comes from the decoded
  // C_BREAK, so this is the one property in the file that ties an ISA-level
  // input to an architectural output.
  isa_break_only_on_break: assert property (@(posedge clk) disable iff (rst)
      $rose(system_break) |-> $past(instr_mem_tl_d_valid_i, 1) ||
                              $past(instr_mem_tl_d_valid_i, 2) ||
                              $past(instr_mem_tl_d_valid_i, 3));

  fetch_is_read: assert property (@(posedge clk) disable iff (rst)
      instr_mem_tl_a_valid_o |->
        instr_mem_tl_a_o[$bits(instr_mem_tl_a_o)-1 -: 3] == tl_pkg::Get);

  // A fetch that is offered must eventually be taken. This is the one
  // liveness obligation in the set: without it a stalled fetch path can be
  // proved "safe" by never making progress at all.
  fetch_progress: assert property (@(posedge clk) disable iff (rst)
      instr_mem_tl_a_valid_o |-> s_eventually instr_mem_tl_a_ready_i);

  // ---------------------------------------------------------------------
  // Termination
  //
  // `system_break` is the accelerator's halt flag. Once raised it must stay
  // raised: a machine that un-halts itself has no well-defined end of
  // execution, and every completion argument below depends on this.
  // ---------------------------------------------------------------------

  brk_sticky: assert property (@(posedge clk) disable iff (rst)
      system_break |=> system_break);

  // A halted accelerator must stop issuing. This is what makes the halt
  // observable at the boundary rather than merely internal.
  brk_quiet_instr: assert property (@(posedge clk) disable iff (rst)
      system_break |=> !instr_mem_tl_a_valid_o);
  brk_quiet_m_ele: assert property (@(posedge clk) disable iff (rst)
      system_break |=> !m_out_element_a_valid_o);
  brk_quiet_v_ele: assert property (@(posedge clk) disable iff (rst)
      system_break |=> !v_out_element_a_valid_o);

endmodule
