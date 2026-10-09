// TEST ONLY: static element observations over the sourced address mapper shape.
// Element-distinct sentinels deliberately reveal a reversed element binding.
module array_spec(input clk,rst,we,input [2:0] index,input [127:0] data);
 wire [127:0] o0,o1,o2,o3;
 array_desc d(.clk(clk),.rst(rst),.we(we),.write_operand(index),.read_operand(index),.data(data),.out(o0));
 array_asc a(.clk(clk),.rst(rst),.we(we),.write_operand(index),.read_operand(index),.data(data),.out(o1));
 array_desc_offset dn(.clk(clk),.rst(rst),.we(we),.write_operand({1'b1,index[1:0]}),.read_operand({1'b1,index[1:0]}),.data(data),.out(o2));
 array_asc_offset an(.clk(clk),.rst(rst),.we(we),.write_operand({1'b1,index[1:0]}),.read_operand({1'b1,index[1:0]}),.data(data),.out(o3));
 p_d0: assert property (@(posedge clk) d.hbm_addr[0][127:64] == 64'h11);
 p_d1: assert property (@(posedge clk) d.hbm_addr[1][127:64] == 64'h22);
 p_d7: assert property (@(posedge clk) d.hbm_addr[7][127:64] == 64'h88);
 p_a0: assert property (@(posedge clk) a.hbm_addr[0][127:64] == 64'h11);
 p_a7: assert property (@(posedge clk) a.hbm_addr[7][127:64] == 64'h88);
 p_dn8: assert property (@(posedge clk) dn.hbm_addr[8][127:64] == 64'h11);
 p_dn11: assert property (@(posedge clk) dn.hbm_addr[11][127:64] == 64'h44);
 p_an8: assert property (@(posedge clk) an.hbm_addr[8][127:64] == 64'h11);
 p_an11: assert property (@(posedge clk) an.hbm_addr[11][127:64] == 64'h44);
 p_dynamic: assert property (@(posedge clk) d.hbm_addr[index][127:64] == 64'h11);
endmodule
