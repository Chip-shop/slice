// The same monitor module at two instance paths, for the consflow_context
// pass: an assertion inventory that counts module definitions sees one
// assertion here, an inventory that counts instances sees two. Both instances
// are the unchanged stream_monitor from test/tools/fast_refute_two_asserts.sv
// (hardware and property: the sourced PLENA accumulator corpus). This wrapper
// adds no RTL logic or assertions: one instance ties clear=0, elem=1, so its
// property holds; the other keeps the original free inputs, so the original
// task is refuted. Wiring first used by the 2026-10-21 second review
// (experiment/consflow-review2-20261021/shared-monitor.sv), where keeping only
// the good instance reported the task proved with smtbmc and with abc pdr.
module shared_monitor_top(input clk, rst, clear_accumulator,
                          input system_top_valid, system_left_valid, elem,
                          output good_acc, bad_acc);
  stream_monitor good(.clk(clk), .rst(1'b0), .clear_accumulator(1'b0),
                      .system_top_valid(system_top_valid),
                      .system_left_valid(system_left_valid), .elem(1'b1),
                      .acc_out(good_acc), .seen());
  stream_monitor bad(.clk(clk), .rst(rst), .clear_accumulator(clear_accumulator),
                     .system_top_valid(system_top_valid),
                     .system_left_valid(system_left_valid), .elem(elem),
                     .acc_out(bad_acc), .seen());
endmodule
