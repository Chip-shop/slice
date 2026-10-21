// Two assertions in one hierarchy, for the consflow_context pass refusals.
// Both monitors are the immutable fast_refute_unit assertions over the
// accumulator corpus (test/tools/sby_unit_design.v): the clear property in the
// top, the stream property inside an instance off the path. Composition first
// used by the 2026-10-21 review (experiment/consflow-review-20261021/
// two-properties.sv, stream-monitor.sv): a cut that removed the instance also
// removed its assertion and reported the original task proved.
module stream_monitor(input clk, rst, clear_accumulator,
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
      if ($past(system_top_valid && system_left_valid)) assert(acc_out);
    end
  end
endmodule

module two_assert_unit(input clk, rst, clear_accumulator,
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
      if ($past(clear_accumulator)) assert(!acc_out);
    end
  end
  stream_monitor stream_watch(.clk(clk), .rst(rst), .clear_accumulator(clear_accumulator),
                              .system_top_valid(system_top_valid), .system_left_valid(system_left_valid),
                              .elem(elem), .acc_out(), .seen());
endmodule
