// Known answers for the DERIVED INPUT FACTS (PLAN-3a W2, ruling D1 (2)).
//
// The second half of the free-environment problem. A module cut out of its
// chip has free INPUTS as well as a free power-on state, so a property that
// is true of how the design actually uses the module is refuted by an input
// value the design can never present. coral's `capacity_within_interface' is
// the case on record: the counterexample sets `queue_capacity_i = 9', while
// the parent drives that port through a clamp that cannot exceed 8
// (report.md, section 11 addendum).
//
// The ruling is that such facts are read MECHANICALLY off the parent's real
// logic and fed to the child's attempts -- never written by hand at module
// level. Two kinds, and this corpus pins both against a control instance
// that has neither, so each pair differs in exactly the fact under test:
//
//   W2a  a tie-off        `u_tied' has `stall' bound to a constant, `u_untied'
//                         has it from a free input. The same property is
//                         decided at the first and refuted at the second.
//   W2b  a clamp          `u_clamped' gets its capacity through the parent's
//                         min-clamp as the elaborator renders the authored
//                         source, `u_netlist' through the same clamp as the
//                         NETLIST spells it, and `u_free' straight from a
//                         free input. Same again, twice.
//
// SOUNDNESS, which is the whole point of the pairing: the clamp fact is a
// SYNTACTIC necessity of the driving expression -- the true arm is the bound
// and the false arm is the value the comparison just bounded, so the result
// is at most the bound whatever the state of the design. Nothing here needs
// an argument about which values `remaining_count' can reach, and the tool
// makes no such argument: a driving expression it does not recognise feeds
// nothing at all, which is what `u_free' demonstrates.
//
// SHAPE PROVENANCE -- copied, not invented, per Agent.md rule 5.
//
//   the tie-off and       benchmark/PLENA_full/netlist/design.v:671230, the
//   the register          generated `data_reg_inst' with `.stall(1'h0)' and
//                         the register it feeds:
//                             if (rst) data_out <= 1'b0;
//                             else if (!stall) data_out <= data_in;
//                         the same shape test/tools/constant_contract_unit.sv
//                         already carries, and for the same reason.
//   the clamp             benchmark/coral-npu/rtl/src/hdl/verilog/rvv/design/
//                         RvvCore.sv:136-142:
//                             if (remaining_count_cq2rvs > 2*N)
//                                 queue_capacity_internal = 2*N;
//                             else
//                                 queue_capacity_internal =
//                                     remaining_count_cq2rvs;
//                         with N = 4, so the bound is 8. The netlist the tool
//                         actually reads renders it as a ternary through an
//                         alias chain (benchmark/coral-npu/netlist/
//                         design.v:1090,1099,1153,1178), which is the form
//                         the recogniser has to resolve; the authored form is
//                         written here because the elaborator's own rendering
//                         of it is what a corpus should exercise.
//   the sink              RvvFrontEnd.sv:99-100, `assign queue_capacity_o =
//                         queue_capacity'. The subtraction at :102
//                         (`queue_capacity_i - valid_inst_count_q', a 4-bit
//                         subtraction with no underflow guard) is
//                         DELIBERATELY NOT COPIED: it is coral's undecided
//                         second counterexample, and a corpus whose known
//                         answer depended on it would be pinning an open
//                         question.

// The child the capacity is handed to.
module capacity_sink(input  logic       clk,
                     input  logic [3:0] capacity_i,
                     output logic [3:0] capacity_o);
    assign capacity_o = capacity_i;
endmodule

// The child the tie-off is handed to.
module data_reg(input  logic clk,
                input  logic rst,
                input  logic stall,
                input  logic data_in,
                output logic data_out);
    always_ff @(posedge clk) begin
        if (rst)
            data_out <= 1'b0;
        else if (!stall)
            data_out <= data_in;
    end
endmodule

// THE DESIGN UNDER STUDY. It holds the clamp and the tie-offs, exactly as
// RvvCore holds the clamp that RvvFrontEnd is verified under.
module derived_premise_design(input  logic       clk,
                              input  logic       rst,
                              input  logic [3:0] remaining_count,
                              input  logic [3:0] loose_capacity,
                              input  logic       data_tied_in,
                              input  logic       data_untied_in,
                              input  logic       stall_in,
                              output logic [3:0] clamped_capacity_o,
                              output logic [3:0] netlist_capacity_o,
                              output logic [3:0] loose_capacity_o,
                              output logic       tied_out,
                              output logic       untied_out);

    logic [3:0] capacity_internal;

    // RvvCore.sv:136-142.
    always_comb begin
        if (remaining_count > 4'd8) begin
            capacity_internal = 4'd8;
        end else begin
            capacity_internal = remaining_count;
        end
    end

    capacity_sink u_clamped(.clk(clk),
                            .capacity_i(capacity_internal),
                            .capacity_o(clamped_capacity_o));

    // THE SAME CLAMP AS THE NETLIST WRITES IT. benchmark/coral-npu/netlist/
    // design.v:1090, 1099, 1153, 1178, verbatim down to the wire names: the
    // comparison is widened to 32 bits by a zero concatenation, the select is
    // a ternary, and three renames stand between it and the port. This is the
    // form the tool reads when it runs on coral, so it is the form the
    // recogniser has to resolve; the authored `always_comb' above is what the
    // elaborator makes of RvvCore.sv:136-142 when the tool reads sources.
    wire        _04_;
    wire        _10_;
    wire [3:0]  _09_;
    wire [3:0]  _11_;
    wire [3:0]  netlist_capacity_internal;
    assign _04_ = { 28'h0000000, remaining_count } > 32'd8;
    assign _09_ = _10_ ? 4'h8 : remaining_count;
    assign _10_ = _04_;
    assign _11_ = _09_;
    assign netlist_capacity_internal = _11_;

    capacity_sink u_netlist(.clk(clk),
                            .capacity_i(netlist_capacity_internal),
                            .capacity_o(netlist_capacity_o));

    // The control: the same module, the same property, no clamp in front.
    capacity_sink u_free(.clk(clk),
                         .capacity_i(loose_capacity),
                         .capacity_o(loose_capacity_o));

    data_reg u_tied(.clk(clk), .rst(rst), .stall(1'h0),
                    .data_in(data_tied_in), .data_out(tied_out));

    // The control again: `stall' from a free input rather than from the
    // design's own constant.
    data_reg u_untied(.clk(clk), .rst(rst), .stall(stall_in),
                      .data_in(data_untied_in), .data_out(untied_out));
endmodule

module derived_premise_unit(input  logic       clk,
                            input  logic       rst,
                            input  logic [3:0] remaining_count,
                            input  logic [3:0] loose_capacity,
                            input  logic       data_tied_in,
                            input  logic       data_untied_in,
                            input  logic       stall_in,
                            output logic [3:0] clamped_capacity_o,
                            output logic [3:0] netlist_capacity_o,
                            output logic [3:0] loose_capacity_o,
                            output logic       tied_out,
                            output logic       untied_out);

    derived_premise_design u_dut(.clk(clk),
                                 .rst(rst),
                                 .remaining_count(remaining_count),
                                 .loose_capacity(loose_capacity),
                                 .data_tied_in(data_tied_in),
                                 .data_untied_in(data_untied_in),
                                 .stall_in(stall_in),
                                 .clamped_capacity_o(clamped_capacity_o),
                                 .netlist_capacity_o(netlist_capacity_o),
                                 .loose_capacity_o(loose_capacity_o),
                                 .tied_out(tied_out),
                                 .untied_out(untied_out));

    // =====================================================================
    // interface-protocol
    //
    // semantic_class:        interface-protocol
    // semantic_domain:       interface
    // evidence_origin:       design-declaration
    // evidence_locator:      RvvCore.sv:136-142 (the clamp), design.v:671230
    //                        (the tie-off)
    // evidence_independence: false
    // reference_type:        T-interface
    // =====================================================================

    // W2b. True of `u_clamped' because of the clamp in front of it, and of
    // nothing else about that module.
    p_clamped_capacity: assert property (@(posedge clk)
        clamped_capacity_o <= 4'd8);

    // W2b again, on the netlist's own spelling of the same clamp.
    p_netlist_capacity: assert property (@(posedge clk)
        netlist_capacity_o <= 4'd8);

    // The control. The same sentence about the same module, with a free
    // input in front of it: it is refuted, and the refutation is honest.
    p_loose_capacity: assert property (@(posedge clk)
        loose_capacity_o <= 4'd8);

    // W2a. True of `u_tied' because the design ties its `stall' to zero.
    p_tied_follows: assert property (@(posedge clk)
        !rst && !data_tied_in |=> !tied_out);

    // The control again.
    p_untied_follows: assert property (@(posedge clk)
        !rst && !data_untied_in |=> !untied_out);

endmodule
