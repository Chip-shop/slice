// Unit corpus for the premise-validation pass (--validate-premises).
//
// One boundary, four levels, and every planted-premise shape the pass owes an
// obligation:
//
//   pv_in_small   an authored assume over a chip input, wired WHOLE down
//                 three levels: in_v -> u_mid.m_in -> u_inner.i. Its copies
//                 land at u_dut (justified at the top, in the run's own
//                 elaboration), at u_dut.u_mid (justified at the whole-design
//                 instance, same model) and at u_dut.u_mid.u_inner (justified
//                 in pv_mid's STANDALONE harness). All three obligations are
//                 expected PROVED: the netlist's own port equalities make
//                 each copy follow from its ancestor's. The authored entry
//                 itself is recorded as a host promise -- disclosed trust.
//   pv_live       a liveness-shaped assumption (s_eventually). Its copies are
//                 premises like any other, but their obligation has no
//                 finite-trace violation, so the pass must record them
//                 `unconstructible' -- never silently skip, never hand them
//                 to an engine.
//   the clamp     pv_mid drives u_leaf.a through `m_in > 9 ? 9 : m_in', so
//                 the environment derives `a <= 9' for the leaf (W2b). The
//                 obligation asserts `always (u_leaf.a <= 9)' in pv_mid's own
//                 model: the model the fact was read from.
//   the tie-off   pv_mid ties u_leaf.b to 1'b0 (W2a); same context, same
//                 expectation.
//   the reset     `reset_contract_power_on' lands wherever rst arrives; each
//   contract      copy's obligation is `always (ancestor rst -> this rst)'
//                 in the ancestor's model. The authored entry is disclosed
//                 trust, like every host promise.
//
// pv_out_low is an ordinary assert whose only job is to give every module a
// Tier-1 landing, so the derived premises at the leaf are in the planted
// population the pass validates.
//
// The BROKEN-transport case -- a copy whose claim does NOT follow -- cannot
// be produced by the transport machinery itself (a binding that inverts or
// otherwise computes is Blocked, so no copy exists to be wrong). It is built
// at the validation layer's input format instead, in
// src/artifacts/test_premise_validation.cpp, which hand-mutates one of THIS
// file's landings and expects the loud refutation.

module pv_inner(input logic clk, input logic [3:0] i, output logic [3:0] q);
  always_ff @(posedge clk) q <= i;
endmodule

module pv_leaf(input logic clk, input logic [3:0] a, input logic b,
               output logic [3:0] y);
  always_ff @(posedge clk) y <= b ? 4'd0 : a;
endmodule

module pv_mid(input logic clk, input logic rst, input logic [3:0] m_in,
              input logic done_i, output logic [3:0] m_out);
  logic [3:0] clamped;
  assign clamped = m_in > 4'd9 ? 4'd9 : m_in;
  logic [3:0] inner_q;
  pv_inner u_inner(.clk(clk), .i(m_in), .q(inner_q));
  pv_leaf u_leaf(.clk(clk), .a(clamped), .b(1'b0), .y(m_out));
endmodule

module pv_chip(input logic clk, input logic rst, input logic [3:0] in_v,
               input logic done, output logic [3:0] out_v);
  pv_mid u_mid(.clk(clk), .rst(rst), .m_in(in_v), .done_i(done),
               .m_out(out_v));
endmodule

module premise_validation_unit(input logic clk, input logic rst,
                               input logic [3:0] in_v, input logic done,
                               output logic [3:0] out_v);
  pv_chip u_dut(.clk(clk), .rst(rst), .in_v(in_v), .done(done),
                .out_v(out_v));

  pv_in_small: assume property (@(posedge clk) in_v <= 4'd12);
  pv_live: assume property (@(posedge clk) s_eventually done);
  reset_contract_power_on: assume property (@(posedge clk) rst);
  pv_out_low: assert property (@(posedge clk) out_v <= 4'd9);
endmodule
