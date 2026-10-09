// Independent arithmetic oracle for the copied Coral carry cone.
// mode 3 chains 8-bit carries into 16-bit lanes; mode 4 into 32-bit lanes;
// every other selector leaves the 8-bit lanes independent. No assumptions.
// BAD_ORACLE is a deliberate test-only false claim, not a benchmark edit.
module coral_carry_check(input [31:0] a, input [127:0] b,
                        input [17:0] ctrl);
  wire [127:0] q;
  coral_carry_fragment dut(a, b, ctrl, q);
  for (genvar group = 0; group < 4; group = group + 1) begin
    always @* if (ctrl[7:5] == 4) begin
`ifdef BAD_ORACLE
      assert (q[group*32 +: 32] == a + b[group*32 +: 32] + 32'd1);
`else
      assert (q[group*32 +: 32] == a + b[group*32 +: 32]);
`endif
    end
    for (genvar half = 0; half < 2; half = half + 1) begin
      wire [15:0] expected16 = a[half*16 +: 16] + b[group*32+half*16 +: 16];
      always @* if (ctrl[7:5] == 3)
        assert (q[group*32+half*16 +: 16] == expected16);
    end
    for (genvar lane = 0; lane < 4; lane = lane + 1) begin
      wire [7:0] expected8 = a[lane*8 +: 8] + b[group*32+lane*8 +: 8];
      always @* if (ctrl[7:5] != 3 && ctrl[7:5] != 4)
        assert (q[group*32+lane*8 +: 8] == expected8);
    end
  end
endmodule
