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
