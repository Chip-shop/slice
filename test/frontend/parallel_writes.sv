// Controlled scheduling regression: repeated partial writes create the shared
// update chains used by the PLENA array frontend. Siblings share no mutable
// state; sliced port bindings exercise the parent/child synthesis boundary.
module parallel_write_leaf(input logic clk, input logic [7:0] din,
                           output logic [7:0] dout);
  logic [7:0] partial;
  always_comb begin
    partial = 0;
    for (integer i=0; i<8; i=i+1)
      partial[i] = din[7-i];
  end
  always_ff @(posedge clk) dout <= partial;
endmodule

module parallel_writes(input logic clk, input logic [63:0] data,
                       output wire [63:0] result);
  for (genvar i=0; i<8; i=i+1) begin: lane
    parallel_write_leaf u_leaf(clk, data[i*8+:8], result[i*8+:8]);
  end
  p_reverse: assert property (@(posedge clk) data[0] |=> result[7]);
endmodule
