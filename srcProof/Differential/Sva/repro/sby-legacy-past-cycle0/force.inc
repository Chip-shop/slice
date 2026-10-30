  // TEST-ONLY trace forcing: ib low at cycle 0 only, ia always low.
  reg [3:0] tcnt = 0;
  always @(posedge clk) if (tcnt != 4'd15) tcnt <= tcnt + 1;
  always @* assume (ib == (tcnt != 4'd0));
  always @* assume (!ia);

