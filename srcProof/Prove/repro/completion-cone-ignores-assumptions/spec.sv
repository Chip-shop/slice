module cone_unit(input clk, input gnt, output req, output gnt_seen);
  chip u_dut(.clk(clk), .gnt(gnt), .req(req), .gnt_seen(gnt_seen));
  // Host promise: no grant without a request.
  a_req_gates_gnt: assume property (@(posedge clk) !req |-> !gnt);
  p_no_gnt: assert property (@(posedge clk) !gnt_seen);
endmodule
