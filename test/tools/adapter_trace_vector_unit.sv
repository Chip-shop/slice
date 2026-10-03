// TEST ONLY: the adapter's scalar register trace unit, widened to a real bus.
// This deliberately false observation supplies an actual EBMC vector trace.
module trace_vector_reg(input clk,input[7:0] d,output logic[7:0] q);
 always @(posedge clk) q<=d;
endmodule
module adapter_trace_vector_unit(input clk,input[7:0] data,output[7:0] q);
 trace_vector_reg u_reg(.clk(clk),.d(data),.q(q));
 p_bad: assert property(@(posedge clk) q==8'hA5);
endmodule
