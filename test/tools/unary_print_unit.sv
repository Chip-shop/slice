// Known answers for PRINTING a property whose normal form nests two unary
// operators -- the shape that made three coral products unparseable.
//
// SHAPE PROVENANCE -- copied, not invented. The property is
// benchmark/coral-npu/spec/rvvcore_spec.sv:283, verbatim but for the signal
// widths:
//
//     rvvcore_reset_no_config_writeback: assert property (@(posedge clk)
//         !rstn |=> reg_write_valid == 4'b0000);
//
// and the child is the register it is about, RvvFrontEnd.sv:326-327:
//
//     always_ff @(posedge clk or negedge rstn) begin
//       if (!rstn) begin ... <= 0;
//
// instantiated the way RvvCore.sv:107-109 instantiates it, with the chip's
// own `rstn' passed straight down.
//
// WHY THE SHAPE MATTERS. The frontend normalises `!rstn |=> X' into
// `!(!rstn) || (always [1:1] X)', so the antecedent arrives at the printer as
// a not over a not. expr2verilog printed the pair without brackets -- `!!rstn'
// -- and the Verilog grammar takes a *primary* under a unary operator, so
// nothing could read the file back:
//
//     Result/coral-npuSpec/RvvFrontEnd_RvvCore_frontend_spec.sv line 181:
//     syntax error, unexpected ! before '!'
//
// A Tier-1 product is a compilable obligation; one a prover's frontend
// rejects is not one. Checked by test/tools/product_check.py section B, which
// feeds every generated .sv back through the frontend a prover would use.

// The register the property is about. Active-low asynchronous reset, the
// coral arm: on reset the write-valid bus is cleared, otherwise it follows
// its input.
module frontend_regs(input clk,
                     input rstn,
                     input [3:0] set_valid,
                     output logic [3:0] reg_write_valid_o);

    always_ff @(posedge clk or negedge rstn) begin
        if (!rstn)
            reg_write_valid_o <= 4'b0000;
        else
            reg_write_valid_o <= set_valid;
    end
endmodule

module unary_print_unit(input clk,
                        input rstn,
                        input [3:0] set_valid,
                        output logic [3:0] reg_write_valid);

    frontend_regs u_frontend(.clk(clk),
                             .rstn(rstn),
                             .set_valid(set_valid),
                             .reg_write_valid_o(reg_write_valid));

    // The negated antecedent. Both signals are ports of u_frontend, so this
    // carries whole and is printed there as a Tier-1 obligation.
    p_reset_no_writeback: assert property (@(posedge clk)
        !rstn |=> reg_write_valid == 4'b0000);

endmodule
