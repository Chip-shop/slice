// Compare the bounded-loop compatibility patch with NVIDIA's original
// NV_DW_lsd.v, nvdlav1 8e06b1b9. Production instances use widths 36 and 44.
// The original module is compiled as NV_DW_lsd_original by check_compat.sh.
module compare_lsd #(parameter W=8, parameter EXHAUSTIVE=0)(output reg done=0);
  localparam E = W <= 2 ? 1 : W <= 4 ? 2 : W <= 8 ? 3 :
                 W <= 16 ? 4 : W <= 32 ? 5 : W <= 64 ? 6 : W <= 128 ? 7 : 8;
  reg [W-1:0] a;
  wire [W-1:0] old_dec, new_dec;
  wire [E-1:0] old_enc, new_enc;
  integer i;
  reg [63:0] state=64'h9e3779b97f4a7c15;
  NV_DW_lsd_original #(.a_width(W)) original(a, old_dec, old_enc);
  NV_DW_lsd #(.a_width(W)) bounded(a, new_dec, new_enc);
  task compare;
    begin
      #1;
      if ({old_dec,old_enc} !== {new_dec,new_enc})
        $fatal(1,"NV_DW_lsd mismatch W=%0d a=%h old=%h/%h new=%h/%h",
               W,a,old_dec,old_enc,new_dec,new_enc);
    end
  endtask
  initial begin
    a=0; compare();
    a={W{1'b1}}; compare();
    for (i=0;i<W;i=i+1) begin
      a=({W{1'b1}} << i); compare();
      a=~a; compare();
      a=({{(W-1){1'b0}},1'b1} << i); compare();
      a=~a; compare();
    end
    if (EXHAUSTIVE) begin
      for (i=0;i<(1<<W);i=i+1) begin a=i; compare(); end
    end else begin
      for (i=0;i<10000;i=i+1) begin
        state=state^(state<<13); state=state^(state>>7); state=state^(state<<17);
        a=state; compare();
      end
    end
    $display("NV_DW_lsd W=%0d: original and bounded outputs agree",W);
    done=1;
  end
endmodule

module lsd_test;
  wire d8,d16,d36,d44;
  compare_lsd #(.W(8),.EXHAUSTIVE(1)) c8(d8);
  compare_lsd #(.W(16),.EXHAUSTIVE(1)) c16(d16);
  compare_lsd #(.W(36)) c36(d36);
  compare_lsd #(.W(44)) c44(d44);
  initial begin wait(d8&&d16&&d36&&d44); $display("PASS"); $finish; end
endmodule
