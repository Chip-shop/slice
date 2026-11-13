// Netlist-style leaf (Yosys writes don't-cares literally: `assign _05_ = 1'hx;'
// -- see src/frontend/UndrivenSignals.h). Request/grant shape as in
// test/tools/discharge_unit.sv (coral's d_rdy pair): the leaf drives the
// request, receives the grant, and reports whether a grant was seen.
module arb(input clk, input gnt_i, output req_o, output gnt_seen_o);
  wire _05_;
  assign _05_ = 1'hx;
  assign req_o = _05_;
  assign gnt_seen_o = gnt_i;
endmodule

module chip(input clk, input gnt, output req, output gnt_seen);
  arb u_arb(.clk(clk), .gnt_i(gnt), .req_o(req), .gnt_seen_o(gnt_seen));
endmodule
