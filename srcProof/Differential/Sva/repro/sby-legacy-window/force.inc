  // TEST-ONLY trace forcing, inserted ahead of the product's properties:
  // ib is low at cycle 1 only and high at every other cycle; ia is always low.
  reg [3:0] tcnt = 0;
  always @(posedge clk) if (tcnt != 4'd15) tcnt <= tcnt + 1;
  always @* assume (ib == (tcnt != 4'd1));
  always @* assume (!ia);

