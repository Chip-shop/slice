// TEST ONLY: unpacked address register/reset/dynamic write/read shape copied from
// benchmark/PLENA_full/rtl/src/src/memory/HBM/rtl/address_mapper.sv:42-60.
// Four range declarations exercise the typed-layout boundary on that real shape.
module array_desc(input clk,rst,we,input [2:0] write_operand,read_operand,
 input [127:0] data,output [127:0] out);
 reg [127:0] hbm_addr [7:0];
 always @(posedge clk) begin
  if(rst) for(integer i=0;i<8;i=i+1) hbm_addr[i]<=0;
  else if(we) hbm_addr[write_operand]<=data;
 end
 assign out=hbm_addr[read_operand];
endmodule
module array_asc(input clk,rst,we,input [2:0] write_operand,read_operand,
 input [127:0] data,output [127:0] out);
 reg [127:0] hbm_addr [0:7];
 always @(posedge clk) begin
  if(rst) for(integer i=0;i<8;i=i+1) hbm_addr[i]<=0;
  else if(we) hbm_addr[write_operand]<=data;
 end
 assign out=hbm_addr[read_operand];
endmodule
module array_desc_offset(input clk,rst,we,input [3:0] write_operand,read_operand,
 input [127:0] data,output [127:0] out);
 reg [127:0] hbm_addr [11:8];
 always @(posedge clk) begin
  if(rst) for(integer i=8;i<12;i=i+1) hbm_addr[i]<=0;
  else if(we) hbm_addr[write_operand]<=data;
 end
 assign out=hbm_addr[read_operand];
endmodule
module array_asc_offset(input clk,rst,we,input [3:0] write_operand,read_operand,
 input [127:0] data,output [127:0] out);
 reg [127:0] hbm_addr [8:11];
 always @(posedge clk) begin
  if(rst) for(integer i=8;i<12;i=i+1) hbm_addr[i]<=0;
  else if(we) hbm_addr[write_operand]<=data;
 end
 assign out=hbm_addr[read_operand];
endmodule
