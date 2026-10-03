// plena_spec: the gold-spec, stated once at PLENA's top boundary.
//
// PLENA ships no temporal specification: 87 immediate `assert' statements,
// of which all but a handful check a parameter relation at elaboration time
// (`assert (IN_WIDTH >= OUT_WIDTH)'), and not one `assert property'. So it
// has nothing that says what the chip is supposed to DO over time. The
// properties below are ours, and they are written HERE AND NOWHERE ELSE.
// That is the whole experiment: every obligation any submodule ends up with
// must be derived from this file by transport, never authored for that
// module. The number worth reporting is how many modules receive an
// obligation that nobody wrote for them.
//
// It is a wrapper rather than an edit to plena.sv for two reasons. The RTL is
// borrowed and unreleased, so it must not be modified; and a wrapper makes
// the boundary explicit -- every property below is over a signal that crosses
// the chip's edge, which is exactly where architectural intent lives.
//
// THE PROPERTIES ARE GROUPED BY KIND, one section per kind, and each
// section's banner carries the kind's provenance as `// field: value' lines.
// A line of the same shape above one property overrides the section's value
// for that property. This replaces `constraints.tsv', which was 82 rows
// carrying 11 distinct facts and a script to hold the two in sync: the
// inventory a paper table is built from is READ OFF this file, so it cannot
// drift from it. The tool reads none of it -- comments are stripped long
// before elaboration, which is what keeps the experiment's bookkeeping out
// of the tool.
//
// Facts shared by several kinds live here rather than being restated:
//
// THE INTERFACE is five TileLink host links (instruction fetch, matrix
// element and scale, vector element and scale) plus clock, reset and a break
// flag. TileLink is a five-channel protocol; a host drives A, C and E and
// receives B and D. So `*_a_valid_o' is ours to assert about, `*_d_valid_i'
// is the environment's.
//
// THE DECODED INSTRUCTION BUNDLE. An architect controls two things: how the
// parts are arranged, and what the instruction set is. The second lives in
// this design as the decoded bundle the pipeline hands its execution units --
// `exe_stage_op' -- and that is where intent about the ISA belongs. It is not
// a pin of the chip, but it is unarguably an interface: the matrix, vector
// and scalar machines, the pipeline control and the data-flow control all
// read it, so one statement there is a statement about all five. It is named
// by hierarchical reference because it is inside `plena' and this file may
// not modify PLENA.
//
// OP_BUNDLE is a packed struct and a packed struct lays its first member most
// significant, so the fields sit where operation.svh puts them:
//
//   [113:110] m_op            [90:88] fps1       [69:66] gp_rd
//   [109:106] v_ele_op        [87:85] fps2       [65:34] addr_1
//   [105:103] v_reduct_op     [84:82] fpd        [33: 2] addr_2
//   [102: 99] s_fp_op         [81:78] gp_reg1    [1]     update_m_waddr
//   [ 98: 96] c_op            [77:74] gp_reg2    [0]     update_v_waddr
//   [ 95: 93] h_op            [73:70] gp_rstride
//   [92] m_transposed_read    [91] v_broadcast_en
//
// `decode_stage_op' has the same layout one pipeline stage earlier: it is the
// decoder's own output, where `exe_stage_op' is what the scheduler forwards.
// Saying a thing at both is not repetition -- one is a claim about the
// decoder, the other about everything between it and the execution units.
//
// THE FETCHED INSTRUCTION WORD is the low 32 bits of the D channel's payload
// -- `data' is TL_D_STRUCT's last member and a packed struct lays its last
// member least significant -- and the opcode is the low six bits of the word,
// as decoder.sv:106 reads it.
//
// PART SELECTS RATHER THAN STRUCT-SHAPED COPIES, everywhere. A copy is a
// wire, and the frontend keeps some wires' definitions neither in the state
// constraints nor in the symbol table -- the solver resolves them by another
// route -- so alias analysis cannot see through one, and a property stated
// over a copy reaches nothing at all. Stating it over the signal that crosses
// the boundary costs a comment and travels.

`include "global_define.vh"
`include "precision.svh"
`include "configuration.svh"
`include "operation.svh"
`include "tl_util.svh"

// Test-only consumer observer; both assumptions below are original source text.
module unit_constant_consumption_unit(input clk, input rst,
  input instr_mem_tl_d_valid_i, input [137:0] instr_mem_tl_d_i);
  wire allowed;
  unit_constant_observer u_dut(.clk(clk), .rst(rst),
    .instr_mem_tl_d_valid_i(instr_mem_tl_d_valid_i), .instr_mem_tl_d_i(instr_mem_tl_d_i), .allowed(allowed));
  isa_opcode_defined: assume property (@(posedge clk) disable iff (rst)
      instr_mem_tl_d_valid_i |->
        instr_mem_tl_d_i[OPCODE_WIDTH-1:0] <= C_BREAK);
  isa_opcode_not_invalid: assume property (@(posedge clk) disable iff (rst)
      instr_mem_tl_d_valid_i |->
        instr_mem_tl_d_i[OPCODE_WIDTH-1:0] != INVALID_OPCODE);
  p_allowed: assert property (@(posedge clk) disable iff (rst) (instr_mem_tl_d_valid_i |-> (allowed && instr_mem_tl_d_i[5:0] <= C_BREAK)));
endmodule
