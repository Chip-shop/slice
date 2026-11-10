// Controlled four-bit instance of the pure reference-function pattern in
// experiment/plena-isa-1107/authored/plena_isa_scalar_fp12.sv (11-07).
// The reference result is a truncated three-term sum; no design observation
// is read from inside the function. The test enumerates the result separately.
module functions(input clk, input [3:0] a, b, y);
  function automatic logic [3:0] add(input logic [3:0] x, z);
    add = x + z;
  endfunction
  function automatic logic [3:0] ref_result(input logic [3:0] x, z);
    logic [3:0] sum;
    sum = x;
    for (integer i=0; i<3; i=i+1) sum = add(sum,z);
    ref_result = sum;
  endfunction
  p: assert property (@(posedge clk) y == ref_result(a,b));
endmodule
