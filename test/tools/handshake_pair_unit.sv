// Two landings of one source property at the same depth, for the experiment
// strategies of `veval check' (SPEC-benchmark-compatibility A2).
//
// SHAPE PROVENANCE -- copied, not invented, per Agent.md rule 5.
//
// The two pipeline stages are Coral's reduction ALU control registers,
// benchmark/coral-npu/rtl/src/hdl/verilog/rvv/design/
// rvv_backend_pmtrdt_unit_reduction.sv, lines 533-535 and 582-584:
//
//     handshake_ff #(.T(RDT_ALU_t)) rdt_alu_ctrl_t0_reg (.outdata(alu_ctrl_t1),
//         .outvalid(alu_t1_valid), .outready(alu_t1_ready),
//         .indata(alu_ctrl_t0), .invalid(alu_t0_valid), .inready(alu_t0_ready),
//         .c(trap_flush_rvv), .clk(clk), .rst_n(rst_n));
//     handshake_ff #(.T(RDT_ALU_t)) rdt_alu_ctrl_t1_reg (.outdata(alu_ctrl_t2),
//         .outvalid(alu_t2_valid), .outready(alu_t2_ready),
//         .indata(alu_ctrl_t1), .invalid(alu_t1_valid), .inready(alu_t1_ready),
//         .c(trap_flush_rvv), .clk(clk), .rst_n(rst_n));
//
// The link between them, `alu_t1_valid'/`alu_t1_ready', is driven in both
// directions: valid by the first stage, ready by the second. `cdffr' and
// `handshake_ff' are the shapes of test/tools/handshake_valid_unit.sv (see
// its provenance), with the same narrowing: T is `logic', the data path is
// dropped, the reset is synchronous and INIT is 0.
//
// KNOWN ANSWERS, computed by hand before any run.
//
// p_link_held mentions the link's valid (driven by t0, read by t1) and its
// ready (driven by t1, read by t0). Both stages represent it completely and
// both drive one of its signals, so with every landing kept (split
// placement) it lands at u_dut, u_dut.rdt_alu_ctrl_t0_reg and
// u_dut.rdt_alu_ctrl_t1_reg -- the last two at the same depth. Under the
// single-path rule the two siblings share it, so it stays at u_dut.
//
//   at t0_reg: valid && !ready gives inready = 0 and valid_en = 0, so the
//              flop holds; with rst_n high and c low (the disable condition)
//              outvalid is still 1. PROVED, with no assumption.
//   at t1_reg: the link valid is a free input there. REFUTED locally; that
//              counterexample is not a source answer.
//   at u_dut:  the first stage holds as above. PROVED.
//
// p_stage0_reset mentions rst_n and the first stage's valid, which is the
// q of its cdffr. With every landing kept it is asserted at u_dut, at
// rdt_alu_ctrl_t0_reg and at its valid_reg (depths 1, 2, 3); the second
// stage only reads that valid, so it is merely assumed there. cdffr's
// synchronous reset arm clears q at the next edge: PROVED at every landing.
// Deepest selects valid_reg for this branch; All depth also checks t0_reg.
module cdffr(input logic clk, input logic rst_n,
             input logic c, input logic e, input logic d,
             output logic q);
    always_ff @(posedge clk) begin
        if (!rst_n)   q <= 1'b0;
        else if (c)   q <= 1'b0;
        else if (e)   q <= d;
    end
endmodule

module handshake_ff(input logic clk, input logic rst_n,
                    input logic invalid, input logic outready,
                    input logic c,
                    output logic outvalid, output logic inready);
    logic valid_en;
    assign inready  = ~outvalid | outready;
    assign valid_en = invalid & inready | outvalid & outready;

    cdffr valid_reg(.clk(clk), .rst_n(rst_n), .c(c), .e(valid_en),
                    .d(invalid), .q(outvalid));
endmodule

module reduction_ctrl(input logic clk, input logic rst_n,
                      input logic trap_flush_rvv,
                      input logic alu_t0_valid, input logic alu_t2_ready,
                      output logic alu_t0_ready, output logic alu_t2_valid);
    logic alu_t1_valid, alu_t1_ready;

    handshake_ff rdt_alu_ctrl_t0_reg(.outvalid(alu_t1_valid), .outready(alu_t1_ready),
                                     .invalid(alu_t0_valid), .inready(alu_t0_ready),
                                     .c(trap_flush_rvv), .clk(clk), .rst_n(rst_n));
    handshake_ff rdt_alu_ctrl_t1_reg(.outvalid(alu_t2_valid), .outready(alu_t2_ready),
                                     .invalid(alu_t1_valid), .inready(alu_t1_ready),
                                     .c(trap_flush_rvv), .clk(clk), .rst_n(rst_n));
endmodule

module handshake_pair_unit(input logic clk, input logic rst_n,
                           input logic trap_flush_rvv,
                           input logic alu_t0_valid, input logic alu_t2_ready,
                           output logic alu_t0_ready, output logic alu_t2_valid);

    reduction_ctrl u_dut(.clk(clk), .rst_n(rst_n), .trap_flush_rvv(trap_flush_rvv),
                         .alu_t0_valid(alu_t0_valid), .alu_t2_ready(alu_t2_ready),
                         .alu_t0_ready(alu_t0_ready), .alu_t2_valid(alu_t2_valid));

    reset_contract_power_on: assume property (@(posedge clk) !rst_n);

    p_link_held: assert property (@(posedge clk) disable iff (!rst_n || trap_flush_rvv)
        (u_dut.alu_t1_valid && !u_dut.alu_t1_ready) |=> u_dut.alu_t1_valid);

    p_stage0_reset: assert property (@(posedge clk) !rst_n |=> !u_dut.alu_t1_valid);
endmodule
