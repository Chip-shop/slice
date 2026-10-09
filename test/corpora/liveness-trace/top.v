// module: sby_acc_pe
// instance: unit.u_pe
module native_test(
input clk,
input rst,
input clear_accumulator,
input system_top_valid,
input system_left_valid,
input elem,
output acc_out);
  sby_acc_pe u_dut(.clk(clk),.rst(rst),.clear_accumulator(clear_accumulator),.system_top_valid(system_top_valid),.system_left_valid(system_left_valid),.elem(elem),.acc_out(acc_out));

  reg veval_sva_0_pending; initial veval_sva_0_pending = 1'b0;
  always @(posedge clk) veval_sva_0_pending <= !(rst) && !(acc_out) && (veval_sva_0_pending || (system_top_valid && system_left_valid));
  wire veval_sva_0_ok = !(veval_sva_0_pending);


  // p (assert)
  always @* if (1'b1) assert (s_eventually veval_sva_0_ok);
  // env (assume)
  always @* if (1'b1) assume ((!rst && !elem));

  // premise witnesses: each must be 1 in every timeframe of any
  // counterexample, or the engine answered a weaker question.
  (* keep *) wire veval_prem_0 = !(1'b1) || ((!rst && !elem));  // env
endmodule
