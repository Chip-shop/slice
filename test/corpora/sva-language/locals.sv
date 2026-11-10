// Controlled semantic cases for IEEE 1800 local-variable matching. Capture,
// until and slice assembly are reduced forms of the frozen PLENA ISA rules;
// branching and unbounded antecedents exercise the language independently.
module locals(input clk, rst, req, accept, a, b, stop,
              input [3:0] data, result);
  property fixed;
    bit [3:0] v;
    (req,v=data) |=> result==v;
  endproperty
  fixed_p: assert property (@(posedge clk) disable iff(rst) fixed);
  past_p: assert property (@(posedge clk) disable iff(rst) req |=> result==$past(data));
  property ranged;
    bit [3:0] v;
    (req,v=data) ##[1:$] (accept,v=v+data) |=> result==v;
  endproperty
  ranged_p: assert property (@(posedge clk) ranged);
  property branches;
    bit [3:0] v;
    (req,v=data) ##1 ((a,v=v+1) or (b,v=v+2)) |=> result==v;
  endproperty
  branches_p: assert property (@(posedge clk) branches);
  property held;
    bit [3:0] v;
    (req,v=data) |=> ((result==v) until stop);
  endproperty
  held_p: assert property (@(posedge clk) disable iff(rst) held);
  sequence captured_match;
    bit [3:0] v;
    (req,v=data) ##1 (accept && result==v);
  endsequence
  sequence_p: assert property (@(posedge clk) captured_match |=> a);
  property initialized;
    bit [3:0] v = data;
    req |=> result==v;
  endproperty
  initialized_p: assert property (@(posedge clk) disable iff(rst) initialized);
  property assembled;
    bit [3:0] v;
    req |-> ##1 (1'b1,v[1:0]=data[1:0]) ##1 (1'b1,v[3:2]=data[1:0])
        ##1 result==v;
  endproperty
  assembled_p: assert property (@(posedge clk) disable iff(rst) assembled);
  property bad_alternative;
    bit [3:0] v;
    (req,v=data) |=> ##[1:$] (result==v);
  endproperty
  alternative_p: assert property (@(posedge clk) bad_alternative);
  assumed: assume property (@(posedge clk) fixed);
  property unassigned;
    bit [3:0] v;
    req |=> result==v;
  endproperty
  unassigned_p: assert property (@(posedge clk) unassigned);
  property two_requirements;
    bit [3:0] v;
    (req,v=data) |=> (a ##1 result==v);
  endproperty
  two_p: assert property (@(posedge clk) disable iff(rst) two_requirements);
endmodule
