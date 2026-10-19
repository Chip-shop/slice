// Immediate-assertion harness for the existing PLENA accumulator corpus.
// Hardware: sby_unit_design.v, sourced from mx_default_pe's control logic.
// Properties and assumption: prove_verdicts_unit.sv, p_clear_zeroes,
// p_stream_sets and a_no_reset. Only their safety-monitor encoding changes.
module fast_refute_unit(input clk, rst, clear_accumulator,
                       input system_top_valid, system_left_valid, elem,
                       output acc_out, seen);
  sby_acc_array dut(.clk(clk), .rst(rst), .clear_accumulator(clear_accumulator),
                   .system_top_valid(system_top_valid),
                   .system_left_valid(system_left_valid), .elem(elem),
                   .acc_out(acc_out), .seen(seen));
  reg past_valid = 0;
  always @(posedge clk) begin
    past_valid <= 1;
    assume(!rst);
    if (past_valid) begin
`ifdef STREAM
      if ($past(system_top_valid && system_left_valid)) assert(acc_out);
`else
      if ($past(clear_accumulator)) assert(!acc_out);
`endif
    end
  end
endmodule
