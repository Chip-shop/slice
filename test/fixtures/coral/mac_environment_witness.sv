// Witness for the three new MAC-valid interface requirements on real RTL.
// Exercises dispatch, a stalled output, and an enabled bubble; no assertions
// are added to the benchmark design and no implementation is substituted.
module mac_environment_witness;
  reg clk = 0;
  reg rst_n = 0;
  reg trap_flush_rvv = 0;
  reg [811:0] mac_uop_rs2ex = 0;
  reg [1:0] uop_valid_rs2ex = 0;
  reg [1:0] res_ready_rob2ex = 0;
  wire [1:0] pop, res_valid_ex2rob;
  wire [295:0] res_ex2rob;
  \rvv_backend_mulmac$RvvCore.backend.u_mulmac dut (
    .clk(clk), .rst_n(rst_n), .trap_flush_rvv(trap_flush_rvv),
    .mac_uop_rs2ex(mac_uop_rs2ex), .uop_valid_rs2ex(uop_valid_rs2ex),
    .res_ready_rob2ex(res_ready_rob2ex), .pop(pop),
    .res_valid_ex2rob(res_valid_ex2rob), .res_ex2rob(res_ex2rob));
  task check_environment;
    begin
      if (dut.mac_pipe_data_en[0] !== dut.mac_valid[0]) $fatal(1, "data-enable promise failed");
      if (dut.mac_valid[0] && !dut.mac_pipe_vld_en[0]) $fatal(1, "valid-enable promise failed");
    end
  endtask
  initial begin
    #2; clk = 1; #2; clk = 0; rst_n = 1;
    // A valid input must really dispatch, not make the implication vacuous.
    uop_valid_rs2ex = 1; #2;
    check_environment;
    if (dut.mac_valid[0] !== 1 || dut.mac_pipe_vld_en[0] !== 1) $fatal(1, "no dispatch witness");
    clk = 1; #2;
    if (res_valid_ex2rob[0] !== 1) $fatal(1, "dispatch not captured");
    clk = 0; uop_valid_rs2ex = 0; #2;
    check_environment;
    if (dut.mac_pipe_vld_en[0] !== 0) $fatal(1, "no stall witness");
    clk = 1; #2;
    if (res_valid_ex2rob[0] !== 1) $fatal(1, "stall did not retain valid");
    clk = 0; res_ready_rob2ex = 1; #2;
    check_environment;
    if (dut.mac_pipe_vld_en[0] !== 1 || dut.mac_valid[0] !== 0) $fatal(1, "no bubble witness");
    clk = 1; #2;
    if (res_valid_ex2rob[0] !== 0) $fatal(1, "bubble did not clear valid");
    $display("PASS: real MULMAC dispatch / stall / bubble witnesses; both parent promises hold.");
    $finish;
  end
endmodule
