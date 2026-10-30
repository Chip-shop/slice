// Whole-design oracle, read by yosys-slang (independent of hw-cbmc): the
// properties of param_unit.sv as immediate assertions.
// Bug: the product instantiates the child WITHOUT the instance's parameter
// overrides (ModuleSpec.cpp writes `<module> u_dut(' only), so the child is
// elaborated with its defaults -- Agent.md rule 6's fp_sfu hazard, inside the
// product. Shape: register_slice_wo_hs #(.DATA_WIDTH(...)) in
// benchmark/PLENA_fp_sfu/rtl/src/src/basic_components/fp_operation/rtl/fp_cp_mult.sv.
module register_slice_wo_hs #(parameter DATA_WIDTH = 4) (
  input logic clk, input logic rst, input logic [DATA_WIDTH-1:0] data_in, input logic data_in_valid,
  output logic [DATA_WIDTH-1:0] data_out, output logic data_out_valid);
  always_ff @(posedge clk) begin
    if (rst) begin data_out <= '0; data_out_valid <= 1'b0; end
    else begin data_out_valid <= data_in_valid; if (data_in_valid) data_out <= data_in; end
  end
endmodule
module param_unit(input clk, input rst, input [7:0] d, input v, output [7:0] q, output qv);
  register_slice_wo_hs #(.DATA_WIDTH(8)) u_dut(.clk(clk), .rst(rst), .data_in(d), .data_in_valid(v), .data_out(q), .data_out_valid(qv));
  // FALSE in the design (DATA_WIDTH = 8); true of the default 4-bit child.
  always @* n_w: assert(q < 8'd16);
endmodule
