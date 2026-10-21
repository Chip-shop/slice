// Memory shape for the consflow_context pass. Hardware: array_desc copied
// from test/corpora/array-observation/array-design.sv (itself copied from
// benchmark/PLENA_full/rtl/src/src/memory/HBM/rtl/address_mapper.sv:42-60),
// the p_d0 observation of test/corpora/array-observation/array-spec.sv on the
// fixed read index, and sby_acc_sink from test/tools/sby_unit_design.v as the
// instance to keep. Shape first used by the 2026-10-21 review of the pass
// (experiment/consflow-review-20261021/memory-review.sv): with the memory
// unpacked, the write ports have no output wires, and a cut that dropped them
// froze the memory and proved a property the original refutes.
module array_desc(input clk,rst,we,input [2:0] write_operand,read_operand,
 input [127:0] data,output [127:0] out);
 reg [127:0] hbm_addr [7:0];
 always @(posedge clk) begin
  if(rst) for(integer i=0;i<8;i=i+1) hbm_addr[i]<=0;
  else if(we) hbm_addr[write_operand]<=data;
 end
 assign out=hbm_addr[read_operand];
  (* keep *) sby_acc_sink keep_sink(.clear_accumulator(rst), .acc_out(out[0]), .seen());
  always @* begin
    assume(read_operand == 0);
    if ($initstate) assume(out[127:64] == 64'h11);
  end
  always @(posedge clk) assert(out[127:64] == 64'h11);
endmodule
