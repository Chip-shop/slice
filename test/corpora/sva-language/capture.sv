// Reduced interface-capture shape from PLENA's frozen chip-decode rules.
// This fixture states a protocol requirement over free ports, not an ISA fact.
module capture(input clk, rst, req, done, input [3:0] data, result);
  property captured;
    logic [3:0] value;
    @(posedge clk) disable iff(rst)
      (req, value=data) |=> (done && result==value);
  endproperty
  p: assert property (captured);
endmodule
