// Known answers for the DISCHARGE REPORT and the premise tiers.
//
// An assumption granted at one instance is only sound because the same
// property is DISCHARGED as an obligation at the instances that drive its
// signals. The tool has always performed that pairing; until the discharge
// report it never wrote it down, so a product could say `assumed here,
// discharged where it is asserted' about a property that was refuted three
// modules away and no file said so.
//
// This corpus produces all four classifications, both directions of the
// authored-assume guard, and all three premise tiers, on a design small
// enough to check by hand. EVERY ANSWER BELOW IS HAND-COMPUTED FROM THE TASK
// BOOK AND WRITTEN BEFORE THE TOOL WAS RUN.
//
// THREE LEVELS, as in test/tools/prove_verdicts_unit.sv and as in every
// benchmark: `discharge_unit' is the specification wrapper, `chain' is the
// design under study (so `u_dut' is the whole design and is not attempted),
// and `u_drv'/`u_rcv'/`u_snk' are the leaves inside it. Three leaves and not
// one, because a tier is a statement about what an attempt at ONE instance
// stood on, and telling `conditional-refuted' from `conditional-undecided'
// needs two instances whose premises differ.
//
// SHAPE PROVENANCE -- a request/grant handshake split across a driver and its
// consumers, which is the shape every benchmark boundary in this repository
// states properties over: coral's `d_rdy' pair and PLENA's decoded-bundle
// entries are both "one module drives it, another may rely on it".
//
// ---------------------------------------------------------------------------
// THE KNOWN ANSWERS, with `--prove' (k-induction, the default under --prove).
//
// The five obligations, by the instance that owes them:
//
//   p_gnt_needs_req    u_dut.u_drv   proved      gnt_o = req & !rst
//   p_gnt_holds        u_dut.u_drv   REFUTED     req may drop the next cycle
//   p_done_needs_gnt   u_dut.u_rcv   proved      done_o = gnt_o & req
//   p_hold_needs_tick  u_dut.u_snk   proved      hold_o = tick_o & req
//   p_tick_needs_req   u_dut         not attempted -- whole-design instance;
//                                    it lands nowhere else as an obligation,
//                                    because `tick_o' is driven by `chain's
//                                    own body and no leaf drives it
//
// The ten assumed landings, by classification (this is discharge.json):
//
//   proved       p_gnt_needs_req @ u_dut.u_rcv
//                  -- discharged at u_dut.u_drv: proved; the landing on
//                     u_dut is the second site and is undecided
//   REFUTED      p_gnt_holds @ u_dut.u_rcv
//                  -- refuted at u_dut.u_drv, and a refutation wins over
//                     every other site
//   undecided    p_tick_needs_req @ u_dut.u_snk
//                  -- its only asserted copy is the whole-design landing,
//                     which this tool does not attempt
//   host-promise a_no_reset  @ u_dut, u_dut.u_drv, u_dut.u_rcv, u_dut.u_snk
//                a_gnt_quiet @ u_dut, u_dut.u_drv, u_dut.u_rcv
//                  -- neither has an asserted copy anywhere: `a_no_reset'
//                     reads a chip input, and `a_gnt_quiet' was written
//                     `assume' so no instance was ever asked to assert it
//
//   4 host promises + 3 host promises = 7, plus one of each of the other
//   three: TEN records, and `a_gnt_quiet's three carry `internally_driven'.
//
//   TWO TRUSTED SENTENCES, ONE CLASSIFICATION (ruling, Leiqi, 2026-08-06).
//   The tool trusts the specification as written and neither of these is a
//   defect, but they are trusted for different reasons and the product says
//   which. `a_no_reset' is `trusted (host promise, no internal owner)' --
//   nothing inside the design drives `rst'. `a_gnt_quiet' is `trusted
//   (author's assumption)' -- u_drv DOES drive `gnt_o' and was never asked,
//   because the author wrote `assume'. Both stay `host-promise' in
//   discharge.json, and `internally_driven' is what tells them apart.
//
//   AND A THIRD SENTENCE SINCE 2026-08-10, on the landings where the module
//   the engine is asked about is itself the driver: `a_gnt_quiet' at `u_dut'
//   and at `u_dut.u_drv' read `trusted (author's assumption over a net this
//   instance drives)'. At `u_dut.u_rcv' it still reads `(author's
//   assumption)', because `gnt_o' arrives there through an input and the
//   sentence carries real information. `granted_over_driven' in
//   discharge.json is that distinction as a flag, and it is what the premise
//   tier is computed from.
//
// The four premise tiers (the decided verdicts, and only those):
//
//   conditional-granted    p_gnt_needs_req @ u_drv, p_gnt_holds @ u_drv
//                            -- u_drv's premises are `a_no_reset', over a
//                               chip input, which costs nothing; and
//                               `a_gnt_quiet', over `gnt_o', WHICH U_DRV
//                               DRIVES. The second would have been u_drv's
//                               own obligation had its author written
//                               `assert'; written `assume' it is a gift, and
//                               a verdict standing on a gift is not
//                               unconditional
//   conditional-refuted    p_done_needs_gnt @ u_rcv
//                            -- u_rcv is fed p_gnt_holds, which is REFUTED
//                               at its driver
//   conditional-undecided  p_hold_needs_tick @ u_snk
//                            -- u_snk is fed p_tick_needs_req, undecided,
//                               and nothing refuted
//
//   THESE TWO READ `unconditional' UNTIL 2026-08-10, and the change is
//   deliberate: see test/tools/relabel_unit.sv, where the same shape --
//   an authored `assume' over a net the checked instance drives -- erases a
//   refutation instead of restating a truth, and nothing in the record said
//   so. The tier is the disclosure; the classifications, the verdicts and the
//   premises fed to every attempt are all unchanged.
//
// THE GUARD fires exactly twice, on `a_gnt_quiet' at `u_dut' and at
// `u_dut.u_drv' -- the two landings where a signal it names is driven inside
// rather than received. It does NOT fire on `a_no_reset', whose only signal
// is a chip input at every landing, and it does not fire on
// `p_gnt_needs_req', which is assumed at u_rcv by DIRECTION rather than by
// the author's keyword. Nothing about the run changes: `a_gnt_quiet' stays an
// assumption at all three of its landings, and both leaves are still fed it.
// It is INFORMATION and not a defect (ruling, Leiqi, 2026-08-06) -- the tool
// trusts the specification as written -- and the run still exits 0. The two
// landings it fires on are exactly the two the discharge report now flags
// `granted_over_driven', which is the same fact read per landing instead of
// per warning: one of them decides a tier, the warning decides nothing.
//
// WITHOUT `--prove' (or on a regeneration with no verdict for these
// landings): the seven host promises are unchanged -- a host promise is a
// statement about the design, not about an engine -- and the other three
// records read `undecided', because no site was decided. No tier is written
// at all, because a tier qualifies a result and there is none.
// ---------------------------------------------------------------------------

// THE DRIVER. It owns `gnt_o', so every property over it is an obligation
// here and nowhere else.
module drv(input clk,
           input rst,
           input req,
           output logic gnt);

    assign gnt = req & !rst;
endmodule

// A CONSUMER of the grant. `gnt' arrives through an input, so a property over
// it is a constraint u_rcv may stand on -- and `done' is u_rcv's own, so a
// property over that is u_rcv's obligation.
module rcv(input clk,
           input rst,
           input req,
           input gnt,
           output logic done);

    assign done = gnt & req;
endmodule

// A SECOND CONSUMER, of a different signal. It never sees `gnt', which is
// what keeps the refuted premise away from it and lets its own obligation be
// `conditional-undecided' rather than `conditional-refuted'.
module snk(input clk,
           input rst,
           input req,
           input tick,
           output logic hold);

    assign hold = tick & req;
endmodule

// THE DESIGN UNDER STUDY. `tick_o' is driven by this module's OWN body rather
// than by a leaf, which is why the only asserted copy of a property over it
// is the whole-design landing -- the undecided case.
module chain(input clk,
             input rst,
             input req,
             output logic gnt_o,
             output logic tick_o,
             output logic done_o,
             output logic hold_o);

    assign tick_o = req & !rst;

    drv u_drv(.clk(clk), .rst(rst), .req(req), .gnt(gnt_o));

    rcv u_rcv(.clk(clk), .rst(rst), .req(req), .gnt(gnt_o), .done(done_o));

    snk u_snk(.clk(clk), .rst(rst), .req(req), .tick(tick_o), .hold(hold_o));
endmodule

// THE SPECIFICATION WRAPPER, as scripts/spec_skeleton.py writes one.
module discharge_unit(input clk,
                      input rst,
                      input req,
                      output logic gnt_o,
                      output logic tick_o,
                      output logic done_o,
                      output logic hold_o);

    chain u_dut(.clk(clk), .rst(rst), .req(req), .gnt_o(gnt_o),
                .tick_o(tick_o), .done_o(done_o), .hold_o(hold_o));

    // A HOST PROMISE, and the guard's negative case. `rst' is a chip input at
    // every landing, so nothing inside the design can be asked to establish
    // it and nothing inside drives it: no assert copy, no warning.
    a_no_reset: assume property (@(posedge clk) !rst);

    // THE GUARD'S POSITIVE CASE. Written `assume' by the author, over
    // `gnt_o', which `u_drv' drives. Had it been written `assert' it would
    // have been an obligation at u_drv and an engine would have been asked;
    // written `assume' it is granted at u_drv, at u_dut and at u_rcv, and
    // nobody is asked. That is what the warning says and all it says: the
    // tool trusts the specification as written, so the run is otherwise
    // identical and the product calls this the author's assumption.
    a_gnt_quiet: assume property (@(posedge clk) rst |-> !gnt_o);

    // DISCHARGED-PROVED. An obligation of u_drv, which drives `gnt_o'; a
    // constraint at u_rcv, which receives it.
    p_gnt_needs_req: assert property (@(posedge clk) gnt_o |-> req);

    // DISCHARGED-REFUTED. The same pair of roles, and the driver breaks it:
    // `req' may drop before the next edge, and then `gnt_o' is low. u_rcv is
    // nonetheless fed it, which is exactly why its own proof is
    // `conditional-refuted' rather than unconditional.
    p_gnt_holds: assert property (@(posedge clk) req |=> gnt_o);

    // UNDECIDED. `tick_o' is driven by `chain' itself, so the only instance
    // that could assert this is the whole design -- which this tool does not
    // attempt, by ruling. u_snk receives `tick_o' and is fed it as a premise
    // all the same.
    p_tick_needs_req: assert property (@(posedge clk) tick_o |-> req);

    // u_rcv's OWN obligation, decided under a refuted premise.
    p_done_needs_gnt: assert property (@(posedge clk) done_o |-> gnt_o);

    // u_snk's OWN obligation, decided under an undecided premise and no
    // refuted one.
    p_hold_needs_tick: assert property (@(posedge clk) hold_o |-> tick_o);

endmodule
