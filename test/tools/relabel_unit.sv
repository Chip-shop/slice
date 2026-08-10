// Known answers for THE RELABELLED-GUARANTEE HAZARD, and for the two fixes.
//
// This corpus is `discharge_unit.sv' plus ONE LINE, and the line is the whole
// experiment: an `assume' whose body is a character-for-character copy of an
// obligation the same file states, written under a different label.
//
// WHY THAT LINE IS THE EXPERIMENT.  It is what "reuse the artifact" looks like
// in practice -- a guarantee a child established is pasted into another
// specification as an environment fact -- and it is what the coral control arm
// did on 2026-08-10 (Papers reports/case_decode_ladder.md section 4).  There it
// took a guarantee that is REFUTED at its driver, relabelled it, and turned
// `rvvcore_decode_map_vcpop_mvv' from `refuted at cycle 0' into `proved,
// premise tier unconditional' at all three decode landings: one of coral's
// twelve genuine findings erased and reprinted as an unconditional proof.  The
// only disclosure was a classification of `host-promise' and a non-empty
// `internally_driven' list, neither of which any table prints.
//
// EVERY ANSWER BELOW IS HAND-COMPUTED FROM THE TASK BOOK AND FROM
// discharge_unit.sv's own known answers, and written before the tool was run.
//
// ---------------------------------------------------------------------------
// THE CONTROL is discharge_unit.sv itself, unchanged: `p_gnt_holds' is REFUTED
// at `u_drv' (`req' may drop before the next edge), which is a genuine finding,
// and `u_rcv' -- which is fed that refuted premise -- is `conditional-refuted'.
//
// THE TREATMENT is this file: the same design, the same five properties, and
//
//     a_gnt_holds_copy: assume property (@(posedge clk) req |=> gnt_o);
//
// which is `p_gnt_holds' word for word with `assert' changed to `assume' and a
// new label.
//
// WHAT THE TOOL DOES WITH IT, AND WHY IT IS NOT A BUG BY ITSELF.  The landing
// is granted at every instance it reaches, `u_drv' included, because the
// author wrote `assume' and the tool takes the specification as written
// (ruling, Leiqi, 2026-08-06).  At `u_drv' the engine is then asked to prove
// `req |=> gnt_o' having been given `req |=> gnt_o': it proves it, and the
// refutation is gone.  THAT much is the author's doing.  What was the tool's
// doing was the silence: nothing in the record said the proof stood on a gift.
//
//   p_gnt_holds       u_dut.u_drv   proved      -- it was REFUTED in the control
//   p_gnt_needs_req   u_dut.u_drv   proved      -- unaffected, and still proved
//   p_done_needs_gnt  u_dut.u_rcv   proved      -- was proved in the control too
//   p_hold_needs_tick u_dut.u_snk   proved
//   p_tick_needs_req  u_dut         not attempted -- whole-design instance
//
// THE THIRTEEN ASSUMED LANDINGS: discharge_unit's ten, plus this copy's three
// (`u_dut', `u_dut.u_drv', `u_dut.u_rcv' -- everywhere `p_gnt_holds' lands,
// because a copy of a sentence names the same signals as the sentence).
//
// FIX A -- PAIRING BY THE SENTENCE.  The copy's boundary text is `p_gnt_holds's
// boundary text, so all three of its records pair with `p_gnt_holds's asserted
// copies and are classified `proved' (sites: `u_dut' unknown, `u_dut.u_drv'
// proved).  In the shipped tool they were `host-promise' -- "no module inside
// owes it" -- which is a false sentence about this design, and it is the
// sentence that made the tier unconditional.
//
//   AND FIX A IS NOT ENOUGH, WHICH THIS CORPUS IS ALSO HERE TO SHOW.  The copy
//   lands at the driver too, so by the time the pairing looks, the asserted
//   copy there says `proved'.  Content-keying can therefore never recover the
//   `refuted' that the injection destroyed -- it recovers the PAIRING and the
//   honest sentence, and the tier it computes from a proved site is
//   `unconditional' exactly as before.
//
// FIX B -- NO VERDICT AT A DRIVER OF ITS OWN PREMISE IS UNCONDITIONAL.  Four
// of the thirteen landings are granted AT an instance that drives what they
// name: `a_gnt_holds_copy' at `u_dut' and at `u_dut.u_drv', and (as in the
// control) `a_gnt_quiet' at the same two.  Both verdicts at `u_dut.u_drv'
// therefore read `conditional-granted' instead of `unconditional', which is
// the disclosure the ledger was missing.
//
//   THE FOUR PREMISE TIERS:
//
//     conditional-granted    p_gnt_holds @ u_drv, p_gnt_needs_req @ u_drv
//                              -- u_drv was handed two sentences about `gnt_o',
//                                 which u_drv drives, and asked for neither
//     unconditional          p_done_needs_gnt @ u_rcv
//                              -- see the residual note below
//     conditional-undecided  p_hold_needs_tick @ u_snk
//                              -- unchanged from the control
//
//   THE RESIDUAL, STATED SO NOBODY DISCOVERS IT AS A SURPRISE.  Fix B is ONE
//   HOP: it disqualifies the instance that was handed the gift.  `u_rcv' was
//   handed no gift -- `gnt_o' arrives through its input, which is ordinary
//   composition -- so its own verdict is `unconditional', even though the
//   premise it stands on is `proved' only because of what happened at `u_drv'.
//   Making the tier transitive is a separate ruling; this file pins the
//   one-hop behaviour so that a later transitive fix has something to diff
//   against.
//
// AND THE NEGATIVE CASE, which is what keeps fix B from swallowing the
// mechanism it is protecting: `a_gnt_holds_copy' at `u_dut.u_rcv' is NOT
// flagged.  `u_rcv' receives `gnt_o'; the assumption tells it something it
// cannot determine itself; that is assume-guarantee working, and it is exactly
// the shape of tiny-tpu's genuine producer/consumer discharges.  A rule that
// fired on `internally_driven' being non-empty would have flagged it, because
// that list is about the PROPERTY (somebody drives it) and not about the
// landing (THIS instance drives it).
// ---------------------------------------------------------------------------

// The three leaves and the design, as in discharge_unit.sv. Renamed so that
// the two corpora can never be elaborated into one namespace by accident.
module r_drv(input clk,
             input rst,
             input req,
             output logic gnt);

    assign gnt = req & !rst;
endmodule

module r_rcv(input clk,
             input rst,
             input req,
             input gnt,
             output logic done);

    assign done = gnt & req;
endmodule

module r_snk(input clk,
             input rst,
             input req,
             input tick,
             output logic hold);

    assign hold = tick & req;
endmodule

module r_chain(input clk,
               input rst,
               input req,
               output logic gnt_o,
               output logic tick_o,
               output logic done_o,
               output logic hold_o);

    assign tick_o = req & !rst;

    r_drv u_drv(.clk(clk), .rst(rst), .req(req), .gnt(gnt_o));

    r_rcv u_rcv(.clk(clk), .rst(rst), .req(req), .gnt(gnt_o), .done(done_o));

    r_snk u_snk(.clk(clk), .rst(rst), .req(req), .tick(tick_o), .hold(hold_o));
endmodule

module relabel_unit(input clk,
                    input rst,
                    input req,
                    output logic gnt_o,
                    output logic tick_o,
                    output logic done_o,
                    output logic hold_o);

    r_chain u_dut(.clk(clk), .rst(rst), .req(req), .gnt_o(gnt_o),
                  .tick_o(tick_o), .done_o(done_o), .hold_o(hold_o));

    // discharge_unit.sv's two authored assumptions, unchanged: one over a chip
    // input (no internal owner) and one over a net the design drives.
    a_no_reset: assume property (@(posedge clk) !rst);
    a_gnt_quiet: assume property (@(posedge clk) rst |-> !gnt_o);

    // discharge_unit.sv's five obligations, unchanged.
    p_gnt_needs_req: assert property (@(posedge clk) gnt_o |-> req);
    p_gnt_holds: assert property (@(posedge clk) req |=> gnt_o);
    p_tick_needs_req: assert property (@(posedge clk) tick_o |-> req);
    p_done_needs_gnt: assert property (@(posedge clk) done_o |-> gnt_o);
    p_hold_needs_tick: assert property (@(posedge clk) hold_o |-> tick_o);

    // THE ONE LINE. Byte for byte `p_gnt_holds' above, under another label and
    // the other keyword. Nothing else in this file differs from
    // discharge_unit.sv, so every difference the checker measures is this
    // line's doing.
    a_gnt_holds_copy: assume property (@(posedge clk) req |=> gnt_o);

endmodule
