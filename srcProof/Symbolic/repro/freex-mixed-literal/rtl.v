// Invented minimal shape: a mux whose unspecified branch is partly defined
// (upper nibble forced to 0, lower nibble don't-care), as RTL written with
// `default: y = {4'h0, 4'bx};` produces after synthesis.
module mixed(input [1:0] s, input [7:0] a, b, output reg [7:0] y);
  always @* case (s)
    2'd0: y = a;
    2'd1: y = b;
    default: y = {4'h0, 4'bxxxx};
  endcase
endmodule
