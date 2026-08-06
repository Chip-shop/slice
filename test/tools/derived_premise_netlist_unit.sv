// Known answer for the W2b clamp AS THE REAL NETLIST RENDERS IT, with the
// one piece test/tools/derived_premise_unit.sv leaves out.
//
// THE GAP THIS CLOSES. `derived_premise_unit.sv' already carries the netlist's
// spelling of coral's capacity clamp -- the widened comparison, the ternary,
// the alias chain -- copied line for line from benchmark/coral-npu/netlist/
// design.v:1090,1099,1153,1178, and it is recognised there. On the real
// netlist the same four lines fed NOTHING. The difference is not in the clamp
// at all: it is in WHERE THE COMPARED SIGNAL COMES FROM.
//
// In that corpus `remaining_count' is a free input of the design, so it is a
// symbol with no definition anywhere. In coral it is
// `remaining_count_cq2rvs', an OUTPUT OF A SIBLING INSTANCE
// (`\rvv_backend$RvvCore.backend', design.v:64015), and inside that instance
// it is driven from a bit-select:
//
//     design.v:64551   assign remaining_count_cq2rvs = _059_[3:0];
//
// Elaboration therefore puts TWO more equalities in the parent's invariant
// than the old corpus has: the output port binding (the parent's wire IS the
// child's port, a rename) and the bit-select inside the child. The clamp's
// else arm can be followed through both; the clamp's comparison operand is
// only followed as far as a name. Two different depths of the same net
// compared with each other is a clamp not recognised -- which is exactly what
// coral measured, and what this corpus reproduces in fourteen lines.
//
// SHAPE PROVENANCE -- copied, not invented, per Agent.md rule 5.
//
//   the clamp        benchmark/coral-npu/netlist/design.v:1090, 1099, 1153,
//                    1178, verbatim down to the wire names.
//   the producer     design.v:64015 and :64551 -- `remaining_count_cq2rvs' is
//                    an output port of the sibling instance, assigned there
//                    from a bit-select of a wider internal word.
//   the sink         RvvFrontEnd.sv:99-100, `assign queue_capacity_o =
//                    queue_capacity'. The subtraction at :102 is DELIBERATELY
//                    NOT COPIED, for the reason `derived_premise_unit.sv'
//                    gives: it is coral's own undecided counterexample.
//
// SOUNDNESS is unchanged and is still the whole point: the bound is a
// SYNTACTIC necessity of the driving expression -- the true arm IS the bound
// and the false arm IS the value the comparison just bounded -- and no
// argument about which values the producer can reach is made or needed. The
// `u_free' control has the same property in front of a free input and is
// refuted, which is what says the premise is being read rather than assumed.

// The child the capacity is handed to. As in `derived_premise_unit.sv'.
module capacity_sink(input  logic       clk,
                     input  logic [3:0] capacity_i,
                     output logic [3:0] capacity_o);
    assign capacity_o = capacity_i;
endmodule

// THE PRODUCER OF THE CLAMPED VALUE, which is what this corpus adds: the
// compared signal is not a free input of the design, it arrives through a
// sibling instance's output port and is a bit-select inside it.
module count_source(input  logic        clk,
                    input  logic [31:0] raw,
                    output logic [3:0]  remaining_count_cq2rvs);
    wire [7:0] _059_;
    assign _059_ = raw[7:0];
    assign remaining_count_cq2rvs = _059_[3:0];
endmodule

// THE DESIGN UNDER STUDY. It holds the clamp, exactly as RvvCore holds the
// clamp that RvvFrontEnd is verified under, and the producer beside it.
module derived_premise_netlist_design(input  logic        clk,
                                      input  logic [31:0] raw,
                                      input  logic [3:0]  loose_capacity,
                                      output logic [3:0]  netlist_capacity_o,
                                      output logic [3:0]  loose_capacity_o);

    wire [3:0] remaining_count_cq2rvs;

    count_source u_source(.clk(clk),
                          .raw(raw),
                          .remaining_count_cq2rvs(remaining_count_cq2rvs));

    // design.v:1090, 1099, 1153, 1178.
    wire        _04_;
    wire        _10_;
    wire [3:0]  _09_;
    wire [3:0]  _11_;
    wire [3:0]  queue_capacity_internal;
    assign _04_ = { 28'h0000000, remaining_count_cq2rvs } > 32'd8;
    assign _09_ = _10_ ? 4'h8 : remaining_count_cq2rvs;
    assign _10_ = _04_;
    assign _11_ = _09_;
    assign queue_capacity_internal = _11_;

    capacity_sink u_netlist(.clk(clk),
                            .capacity_i(queue_capacity_internal),
                            .capacity_o(netlist_capacity_o));

    // The control: the same module, the same property, no clamp in front.
    capacity_sink u_free(.clk(clk),
                         .capacity_i(loose_capacity),
                         .capacity_o(loose_capacity_o));
endmodule

module derived_premise_netlist_unit(input  logic        clk,
                                    input  logic [31:0] raw,
                                    input  logic [3:0]  loose_capacity,
                                    output logic [3:0]  netlist_capacity_o,
                                    output logic [3:0]  loose_capacity_o);

    derived_premise_netlist_design u_dut(
        .clk(clk),
        .raw(raw),
        .loose_capacity(loose_capacity),
        .netlist_capacity_o(netlist_capacity_o),
        .loose_capacity_o(loose_capacity_o));

    // =====================================================================
    // interface-protocol
    //
    // semantic_class:        interface-protocol
    // semantic_domain:       interface
    // evidence_origin:       design-declaration
    // evidence_locator:      RvvCore.sv:136-142 (the clamp), design.v:1090,
    //                        1099, 1153, 1178 (its netlist rendering),
    //                        design.v:64551 (the producer)
    // evidence_independence: false
    // reference_type:        T-interface
    // =====================================================================

    // W2b, on the netlist's own spelling of the clamp AND the netlist's own
    // provenance for the signal it compares.
    p_netlist_capacity: assert property (@(posedge clk)
        netlist_capacity_o <= 4'd8);

    // The control. The same sentence about the same module, with a free
    // input in front of it: it is refuted, and the refutation is honest.
    p_loose_capacity: assert property (@(posedge clk)
        loose_capacity_o <= 4'd8);

endmodule
