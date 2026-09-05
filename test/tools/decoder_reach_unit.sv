// Known answers for A CONSTRAINT THAT ONLY REACHES THE CHILD THROUGH DECODE
// -- SPEC-broadcast D7(a).
//
// This is the shape the whole project is about. An architect states an ISA
// constraint at the chip's boundary, in the ISA's own terms. The unit that
// has to rely on it never sees the instruction: the decode stage sees the
// instruction and hands the unit its own control signal. Port bindings alone
// carry nothing across that stage -- the unit's port is not the boundary's
// signal under another name, it is a DIFFERENT signal computed from it -- so
// binding-only transport reports the entry blocked at the unit, truthfully
// and uselessly.
//
// `--symeval' is the answer: the checked symbolic evaluator asks cvc5 whether
// the decode stage's own logic makes the unit's control signal an exact
// re-expression of the boundary's, discharges that as an obligation, and the
// constraint lands at the unit as a sentence about the DECODED signal.
//
// ---------------------------------------------------------------------------
// THE DESIGN, and every answer hand-computed from it before the tool was run.
// ---------------------------------------------------------------------------
//
//     instr[7]  --> mode      the ISA mode bit, named at the boundary
//     mode      --> u_decode.mode_i
//                   u_decode: unit_en_o = mode_i ? 1 : 0
//     unit_en   --> u_issue.unit_en_i
//                   u_issue: busy_o <= unit_en_i          (a register)
//
//   a_mode_legal @ u_decode    FULL by binding. `mode' is that instance's own
//                              input, so nothing has to be re-expressed.
//
//   a_mode_legal @ u_issue     with `--no-symeval': BLOCKED, and the record
//                              reason is NO-SAME-CYCLE-WITNESS. u_issue has
//                              no port bound to `mode'; what the attribution
//                              can say is that `mode' does reach this
//                              instance -- through u_decode and then this
//                              module's own register -- a cycle later, and
//                              that there is no same-cycle bit-source for
//                              it. True, and useless: a constraint the unit
//                              cannot state is a constraint it cannot use.
//
//                              with `--symeval': FULL, and `reach.json' says
//                              `via: symeval'. The product `issue_spec.sv'
//                              carries the constraint as a sentence about
//                              `unit_en_i' -- the DECODED signal, which is
//                              the only thing this module has -- under the
//                              derived monitor's name.
//
//   a_mode_legal @ u_spare     UNTOUCHED, with symeval on or off. Sigma has
//                              no entry for `mode' at u_spare at all, and
//                              the symbolic evaluator does not invent a
//                              route to an instance the entry has nothing to
//                              do with.
//
// The instruction word is wider than the mode bit on purpose: the boundary
// names a FIELD of it, and the rest of the word has nothing to do with this
// unit. `spare' and `spare_o' are there to give the design that fourth
// bucket.

module decode(input logic mode_i, output logic unit_en_o);
  // The decode stage's whole job, at one bit: the ISA's mode becomes this
  // machine's enable. A different signal, exactly determined by the first.
  assign unit_en_o = mode_i ? 1'b1 : 1'b0;
endmodule

module issue(input logic clk, input logic unit_en_i, output logic busy_o);
  always_ff @(posedge clk) busy_o <= unit_en_i;
endmodule

module spare_unit(input logic clk, input logic x_i, output logic y_o);
  always_ff @(posedge clk) y_o <= x_i;
endmodule

module decoder_reach_unit(input logic clk,
                          input logic [7:0] instr,
                          input logic spare,
                          output logic busy,
                          output logic spare_o);
  logic mode, unit_en;

  // The ISA field the boundary specification names.
  assign mode = instr[7];

  decode      u_decode(.mode_i(mode), .unit_en_o(unit_en));
  issue       u_issue(.clk(clk), .unit_en_i(unit_en), .busy_o(busy));
  spare_unit  u_spare(.clk(clk), .x_i(spare), .y_o(spare_o));

  a_mode_legal: assume property (@(posedge clk) mode);
endmodule
