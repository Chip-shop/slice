// Independently rooted actual div16 module; see experiment/propagation-expansion-20261103/coral/README.md.
module coral_div16_spec(input logic clk, input logic rstn, input logic trap_flush_rvv, output logic result_valid, input logic result_ready, input logic opcode, input logic div_valid, output logic div_ready, input logic [15:0] src2_dividend, input logic [15:0] src1_divisor, output logic [15:0] result_quotient, output logic [15:0] result_remainder);
  \rvv_backend_div_unit_divider$RvvCore.backend.u_div.DIV_UNIT[0].u_div_unit.DIVIDER16[0].divider_16bit  u_dut (
    .clk(clk),
    .rst_n(rstn),
    .trap_flush_rvv(trap_flush_rvv),
    .result_valid(result_valid),
    .result_ready(result_ready),
    .opcode(opcode),
    .div_valid(div_valid),
    .div_ready(div_ready),
    .src2_dividend(src2_dividend),
    .src1_divisor(src1_divisor),
    .result_quotient(result_quotient),
    .result_remainder(result_remainder));
  function automatic [63:0] cf_round(input [63:0] bits,
      input integer shift, input [1:0] mode, input bit is_signed);
    reg [63:0] base, lost_mask;
    reg increment;
    begin
      base = is_signed ? $unsigned($signed(bits) >>> shift) : (bits >> shift);
      lost_mask = (64'd1 << shift) - 64'd1;
      increment = 1'b0;
      if (shift > 0) begin
        case (mode)
          2'd0: increment = bits[shift-1];
          2'd1: increment = bits[shift-1] && ((bits & (lost_mask >> 1)) != 0 || base[0]);
          2'd2: increment = 1'b0;
          2'd3: increment = !base[0] && ((bits & lost_mask) != 0);
        endcase
      end
      cf_round = base + {63'd0, increment};
    end
  endfunction

  function automatic [127:0] cf_rvv_result8(input [5:0] op,
      input [2:0] form, input [127:0] src2, src1, old_dst,
      input [1:0] vxrm);
    reg [63:0] a, b, d, value, product, rounded;
    reg signed [63:0] sa, sb, sd, signed_value;
    reg [127:0] output_data;
    integer i, shift;
    begin
      output_data = 128'd0;
      for (i = 0; i < 16; i = i + 1) begin
        a = { 56'd0 , src2[i*8 +: 8]};
        b = (form == 3'd0 || form == 3'd2) ? { 56'd0 , src1[i*8 +: 8]} :
            (form == 3'd3 ? ({{59{src1[4]}}, src1[4:0]} & 64'd255) : (src1[31:0] & 64'd255));
        d = { 56'd0 , old_dst[i*8 +: 8]};
        sa = $signed(a[7:0]); sb = $signed(b[7:0]); sd = $signed(d[7:0]);
        value = 0; product = 0; rounded = 0; signed_value = 0; shift = b & 7;
        if (form == 3'd0 || form == 3'd3 || form == 3'd4) begin
          case (op)
            6'd0: value = a + b;
            6'd2: value = a - b;
            6'd3: value = b - a;
            6'd4: value = a < b ? a : b;
            6'd5: value = sa < sb ? a : b;
            6'd6: value = a > b ? a : b;
            6'd7: value = sa > sb ? a : b;
            6'd9: value = a & b;
            6'd10: value = a | b;
            6'd11: value = a ^ b;
            6'd32: value = (a+b > 64'd255) ? 64'd255 : a+b;
            6'd33: begin
              signed_value = sa + sb;
              value = signed_value > 64'sd127 ? 64'sd127 : (signed_value < (-64'sd128) ? 64'd128 : signed_value);
            end
            6'd34: value = a < b ? 0 : a-b;
            6'd35: begin
              signed_value = sa - sb;
              value = signed_value > 64'sd127 ? 64'sd127 : (signed_value < (-64'sd128) ? 64'd128 : signed_value);
            end
            6'd37: value = a << shift;
            6'd39: begin
              signed_value = sa * sb;
              rounded = cf_round($unsigned(signed_value), 7, vxrm, 1'b1);
              value = $signed(rounded) > 64'sd127 ? 64'sd127 : rounded;
            end
            6'd40: value = a >> shift;
            6'd41: value = sa >>> shift;
            6'd42: value = cf_round(a, shift, vxrm, 1'b0);
            6'd43: value = cf_round($unsigned(sa), shift, vxrm, 1'b1);
          endcase
        end else if (form == 3'd2 || form == 3'd6) begin
          case (op)
            6'd8: value = cf_round(a+b, 1, vxrm, 1'b0);
            6'd9: value = cf_round($unsigned(sa+sb), 1, vxrm, 1'b1);
            6'd10: value = cf_round(a-b, 1, vxrm, 1'b0);
            6'd11: value = cf_round($unsigned(sa-sb), 1, vxrm, 1'b1);
            6'd32: value = b == 0 ? 64'd255 : a/b;
            6'd33: value = b == 0 ? 64'd255 : (sa == (-64'sd128) && sb == -1 ? a : $unsigned(sa/sb));
            6'd34: value = b == 0 ? a : a%b;
            6'd35: value = b == 0 ? a : (sa == (-64'sd128) && sb == -1 ? 0 : $unsigned(sa%sb));
            6'd36: begin product = a*b; value = product >> 8; end
            6'd37: value = a*b;
            6'd38: begin signed_value = sa*$signed(b); value = signed_value >>> 8; end
            6'd39: begin signed_value = sa*sb; value = signed_value >>> 8; end
            6'd41: value = b*d+a;
            6'd43: value = a-b*d;
            6'd45: value = a*b+d;
            6'd47: value = d-a*b;
          endcase
        end
        output_data[i*8 +: 8] = value[7:0];
      end
      cf_rvv_result8 = output_data;
    end
  endfunction

  function automatic [127:0] cf_rvv_result16(input [5:0] op,
      input [2:0] form, input [127:0] src2, src1, old_dst,
      input [1:0] vxrm);
    reg [63:0] a, b, d, value, product, rounded;
    reg signed [63:0] sa, sb, sd, signed_value;
    reg [127:0] output_data;
    integer i, shift;
    begin
      output_data = 128'd0;
      for (i = 0; i < 8; i = i + 1) begin
        a = { 48'd0 , src2[i*16 +: 16]};
        b = (form == 3'd0 || form == 3'd2) ? { 48'd0 , src1[i*16 +: 16]} :
            (form == 3'd3 ? ({{59{src1[4]}}, src1[4:0]} & 64'd65535) : (src1[31:0] & 64'd65535));
        d = { 48'd0 , old_dst[i*16 +: 16]};
        sa = $signed(a[15:0]); sb = $signed(b[15:0]); sd = $signed(d[15:0]);
        value = 0; product = 0; rounded = 0; signed_value = 0; shift = b & 15;
        if (form == 3'd0 || form == 3'd3 || form == 3'd4) begin
          case (op)
            6'd0: value = a + b;
            6'd2: value = a - b;
            6'd3: value = b - a;
            6'd4: value = a < b ? a : b;
            6'd5: value = sa < sb ? a : b;
            6'd6: value = a > b ? a : b;
            6'd7: value = sa > sb ? a : b;
            6'd9: value = a & b;
            6'd10: value = a | b;
            6'd11: value = a ^ b;
            6'd32: value = (a+b > 64'd65535) ? 64'd65535 : a+b;
            6'd33: begin
              signed_value = sa + sb;
              value = signed_value > 64'sd32767 ? 64'sd32767 : (signed_value < (-64'sd32768) ? 64'd32768 : signed_value);
            end
            6'd34: value = a < b ? 0 : a-b;
            6'd35: begin
              signed_value = sa - sb;
              value = signed_value > 64'sd32767 ? 64'sd32767 : (signed_value < (-64'sd32768) ? 64'd32768 : signed_value);
            end
            6'd37: value = a << shift;
            6'd39: begin
              signed_value = sa * sb;
              rounded = cf_round($unsigned(signed_value), 15, vxrm, 1'b1);
              value = $signed(rounded) > 64'sd32767 ? 64'sd32767 : rounded;
            end
            6'd40: value = a >> shift;
            6'd41: value = sa >>> shift;
            6'd42: value = cf_round(a, shift, vxrm, 1'b0);
            6'd43: value = cf_round($unsigned(sa), shift, vxrm, 1'b1);
          endcase
        end else if (form == 3'd2 || form == 3'd6) begin
          case (op)
            6'd8: value = cf_round(a+b, 1, vxrm, 1'b0);
            6'd9: value = cf_round($unsigned(sa+sb), 1, vxrm, 1'b1);
            6'd10: value = cf_round(a-b, 1, vxrm, 1'b0);
            6'd11: value = cf_round($unsigned(sa-sb), 1, vxrm, 1'b1);
            6'd32: value = b == 0 ? 64'd65535 : a/b;
            6'd33: value = b == 0 ? 64'd65535 : (sa == (-64'sd32768) && sb == -1 ? a : $unsigned(sa/sb));
            6'd34: value = b == 0 ? a : a%b;
            6'd35: value = b == 0 ? a : (sa == (-64'sd32768) && sb == -1 ? 0 : $unsigned(sa%sb));
            6'd36: begin product = a*b; value = product >> 16; end
            6'd37: value = a*b;
            6'd38: begin signed_value = sa*$signed(b); value = signed_value >>> 16; end
            6'd39: begin signed_value = sa*sb; value = signed_value >>> 16; end
            6'd41: value = b*d+a;
            6'd43: value = a-b*d;
            6'd45: value = a*b+d;
            6'd47: value = d-a*b;
          endcase
        end
        output_data[i*16 +: 16] = value[15:0];
      end
      cf_rvv_result16 = output_data;
    end
  endfunction

  function automatic [127:0] cf_rvv_result32(input [5:0] op,
      input [2:0] form, input [127:0] src2, src1, old_dst,
      input [1:0] vxrm);
    reg [63:0] a, b, d, value, product, rounded;
    reg signed [63:0] sa, sb, sd, signed_value;
    reg [127:0] output_data;
    integer i, shift;
    begin
      output_data = 128'd0;
      for (i = 0; i < 4; i = i + 1) begin
        a = { 32'd0 , src2[i*32 +: 32]};
        b = (form == 3'd0 || form == 3'd2) ? { 32'd0 , src1[i*32 +: 32]} :
            (form == 3'd3 ? ({{59{src1[4]}}, src1[4:0]} & 64'd4294967295) : (src1[31:0] & 64'd4294967295));
        d = { 32'd0 , old_dst[i*32 +: 32]};
        sa = $signed(a[31:0]); sb = $signed(b[31:0]); sd = $signed(d[31:0]);
        value = 0; product = 0; rounded = 0; signed_value = 0; shift = b & 31;
        if (form == 3'd0 || form == 3'd3 || form == 3'd4) begin
          case (op)
            6'd0: value = a + b;
            6'd2: value = a - b;
            6'd3: value = b - a;
            6'd4: value = a < b ? a : b;
            6'd5: value = sa < sb ? a : b;
            6'd6: value = a > b ? a : b;
            6'd7: value = sa > sb ? a : b;
            6'd9: value = a & b;
            6'd10: value = a | b;
            6'd11: value = a ^ b;
            6'd32: value = (a+b > 64'd4294967295) ? 64'd4294967295 : a+b;
            6'd33: begin
              signed_value = sa + sb;
              value = signed_value > 64'sd2147483647 ? 64'sd2147483647 : (signed_value < (-64'sd2147483648) ? 64'd2147483648 : signed_value);
            end
            6'd34: value = a < b ? 0 : a-b;
            6'd35: begin
              signed_value = sa - sb;
              value = signed_value > 64'sd2147483647 ? 64'sd2147483647 : (signed_value < (-64'sd2147483648) ? 64'd2147483648 : signed_value);
            end
            6'd37: value = a << shift;
            6'd39: begin
              signed_value = sa * sb;
              rounded = cf_round($unsigned(signed_value), 31, vxrm, 1'b1);
              value = $signed(rounded) > 64'sd2147483647 ? 64'sd2147483647 : rounded;
            end
            6'd40: value = a >> shift;
            6'd41: value = sa >>> shift;
            6'd42: value = cf_round(a, shift, vxrm, 1'b0);
            6'd43: value = cf_round($unsigned(sa), shift, vxrm, 1'b1);
          endcase
        end else if (form == 3'd2 || form == 3'd6) begin
          case (op)
            6'd8: value = cf_round(a+b, 1, vxrm, 1'b0);
            6'd9: value = cf_round($unsigned(sa+sb), 1, vxrm, 1'b1);
            6'd10: value = cf_round(a-b, 1, vxrm, 1'b0);
            6'd11: value = cf_round($unsigned(sa-sb), 1, vxrm, 1'b1);
            6'd32: value = b == 0 ? 64'd4294967295 : a/b;
            6'd33: value = b == 0 ? 64'd4294967295 : (sa == (-64'sd2147483648) && sb == -1 ? a : $unsigned(sa/sb));
            6'd34: value = b == 0 ? a : a%b;
            6'd35: value = b == 0 ? a : (sa == (-64'sd2147483648) && sb == -1 ? 0 : $unsigned(sa%sb));
            6'd36: begin product = a*b; value = product >> 32; end
            6'd37: value = a*b;
            6'd38: begin signed_value = sa*$signed(b); value = signed_value >>> 32; end
            6'd39: begin signed_value = sa*sb; value = signed_value >>> 32; end
            6'd41: value = b*d+a;
            6'd43: value = a-b*d;
            6'd45: value = a*b+d;
            6'd47: value = d-a*b;
          endcase
        end
        output_data[i*32 +: 32] = value[31:0];
      end
      cf_rvv_result32 = output_data;
    end
  endfunction


  reg [15:0] cf_div16_a, cf_div16_b;
  reg cf_div16_signed, cf_div16_active;
  always @(posedge clk) begin
    if (!rstn || trap_flush_rvv) begin
      cf_div16_a<=0; cf_div16_b<=0; cf_div16_signed<=0; cf_div16_active<=0;
    end else if (div_valid && div_ready) begin
      cf_div16_a<=src2_dividend; cf_div16_b<=src1_divisor;
      cf_div16_signed<=(opcode==1'b0); cf_div16_active<=1;
    end else if (result_valid && result_ready) cf_div16_active<=0;
  end

  wire [127:0] cf_reference_10 = cf_rvv_result16(6'd32,3'd2,{8{cf_div16_a}},{8{cf_div16_b}},128'd0,2'd0);
  wire [127:0] cf_reference_11 = cf_rvv_result16(6'd33,3'd2,{8{cf_div16_a}},{8{cf_div16_b}},128'd0,2'd0);
  wire [127:0] cf_reference_12 = cf_rvv_result16(6'd34,3'd2,{8{cf_div16_a}},{8{cf_div16_b}},128'd0,2'd0);
  wire [127:0] cf_reference_13 = cf_rvv_result16(6'd35,3'd2,{8{cf_div16_a}},{8{cf_div16_b}},128'd0,2'd0);
  // Original rvvcore_spec.sv:15546; re-rooted source identity.
  rvv_rules_result_divu_e16: assert property (@(posedge clk) disable iff (!rstn || trap_flush_rvv) cf_div16_active && result_valid && !cf_div16_signed |-> {8{result_quotient}}==cf_reference_10);
  // Original rvvcore_spec.sv:15557; re-rooted source identity.
  rvv_rules_result_div_e16: assert property (@(posedge clk) disable iff (!rstn || trap_flush_rvv) cf_div16_active && result_valid && cf_div16_signed |-> {8{result_quotient}}==cf_reference_11);
  // Original rvvcore_spec.sv:15568; re-rooted source identity.
  rvv_rules_result_remu_e16: assert property (@(posedge clk) disable iff (!rstn || trap_flush_rvv) cf_div16_active && result_valid && !cf_div16_signed |-> {8{result_remainder}}==cf_reference_12);
  // Original rvvcore_spec.sv:15579; re-rooted source identity.
  rvv_rules_result_rem_e16: assert property (@(posedge clk) disable iff (!rstn || trap_flush_rvv) cf_div16_active && result_valid && cf_div16_signed |-> {8{result_remainder}}==cf_reference_13);
endmodule
