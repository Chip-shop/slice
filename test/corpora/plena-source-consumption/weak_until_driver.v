// Test-only trace driver; CASE selects a finite distinguishing prefix then holds.
module weak_until_driver(input clk, input free_d_valid,
                        output rst, output m_out_element_d_valid_i,
                        output m_out_element_a_valid_o, output m_out_element_a_ready_i);
  localparam integer CASE = 0;
  reg [2:0] tick; initial tick = 0;
  always @(posedge clk) if (tick < 3) tick <= tick + 1;
  assign rst = tick == 0 || (CASE == 3 && tick == 2);
  assign m_out_element_d_valid_i = CASE == 4 ? free_d_valid :
      CASE == 1 ? tick >= 1 : CASE == 2 ? tick >= 1 : CASE == 3 ? tick >= 2 : 1'b0;
  assign m_out_element_a_valid_o = (CASE == 1 && tick >= 1) || (CASE == 2 && tick >= 2);
  assign m_out_element_a_ready_i = 1'b1;
endmodule
