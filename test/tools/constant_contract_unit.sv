// Known answer for design-stated sigma tie-off contracts.
//
// The binding shape is copied from the PLENA whole-chip netlist, not made up
// for the classifier. At benchmark/PLENA_full/netlist/design.v:671230 the
// generated `data_reg_inst' has:
//
//     .stall(1'h0)
//
// and the same shape recurs throughout that pipeline. The three instances
// here pin the product partition: each module spec must contain its own
// `sigma_tie_0', rather than labels from a counter shared across instances.
// The third receives no broadcast property and pins that the tie-off alone
// is sufficient reason to create the product file.

module data_reg(input logic clk,
                input logic rst,
                input logic stall,
                input logic data_in,
                output logic data_out);
    always_ff @(posedge clk) begin
        if (rst)
            data_out <= 1'b0;
        else if (!stall)
            data_out <= data_in;
    end
endmodule

module constant_contract_unit(input logic clk,
                              input logic rst,
                              input logic data_first,
                              input logic data_second,
                              input logic data_contract_only,
                              output logic out_first,
                              output logic out_second,
                              output logic out_contract_only);
    data_reg u_first(.clk(clk), .rst(rst), .stall(1'h0),
                     .data_in(data_first), .data_out(out_first));
    data_reg u_second(.clk(clk), .rst(rst), .stall(1'h0),
                      .data_in(data_second), .data_out(out_second));
    data_reg u_contract_only(.clk(clk), .rst(rst), .stall(1'h0),
                             .data_in(data_contract_only),
                             .data_out(out_contract_only));

    p_first: assert property (@(posedge clk) !data_first);
    p_second: assert property (@(posedge clk) !data_second);
endmodule
