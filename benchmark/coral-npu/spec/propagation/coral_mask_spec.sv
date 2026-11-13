// Independently rooted actual mask module; see experiment/propagation-expansion-20261103/coral/README.md.
module coral_mask_spec(input logic clk, input logic rstn, output logic result_valid, output logic [147:0] result, input logic [563:0] alu_uop, input logic alu_uop_valid);
  \rvv_backend_alu_unit_mask$RvvCore.backend.u_alu.u_alu_cmp_unit.u_alu_mask  u_dut (
    .result_valid(result_valid),
    .result(result),
    .alu_uop(alu_uop),
    .alu_uop_valid(alu_uop_valid));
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


  wire [127:0] cf_reference_0 = cf_rvv_result8(alu_uop[560:555], alu_uop[554:552], alu_uop[136:9], alu_uop[266:139], 128'd0, alu_uop[534:533]);
  wire [127:0] cf_reference_1 = cf_rvv_result16(alu_uop[560:555], alu_uop[554:552], alu_uop[136:9], alu_uop[266:139], 128'd0, alu_uop[534:533]);
  wire [127:0] cf_reference_2 = cf_rvv_result32(alu_uop[560:555], alu_uop[554:552], alu_uop[136:9], alu_uop[266:139], 128'd0, alu_uop[534:533]);
  // Original rvvcore_spec.sv:14534; re-rooted source identity.
  rvv_rules_result_vand_e8: assert property (@(posedge clk) disable iff (!rstn) alu_uop_valid && alu_uop[7:5] == 3'd2 && alu_uop[274:272] == 3'd2 && alu_uop[535] && alu_uop[543:536] == 8'd16 && alu_uop[550:544] == 0 && alu_uop[2:0] == 0 && alu_uop[560:555] == 6'd9 && (alu_uop[554:552] == 3'd0 || alu_uop[554:552] == 3'd3 || alu_uop[554:552] == 3'd4) |-> result_valid && result[144:17] == cf_reference_0);
  // Original rvvcore_spec.sv:14546; re-rooted source identity.
  rvv_rules_result_vor_e8: assert property (@(posedge clk) disable iff (!rstn) alu_uop_valid && alu_uop[7:5] == 3'd2 && alu_uop[274:272] == 3'd2 && alu_uop[535] && alu_uop[543:536] == 8'd16 && alu_uop[550:544] == 0 && alu_uop[2:0] == 0 && alu_uop[560:555] == 6'd10 && (alu_uop[554:552] == 3'd0 || alu_uop[554:552] == 3'd3 || alu_uop[554:552] == 3'd4) |-> result_valid && result[144:17] == cf_reference_0);
  // Original rvvcore_spec.sv:14558; re-rooted source identity.
  rvv_rules_result_vxor_e8: assert property (@(posedge clk) disable iff (!rstn) alu_uop_valid && alu_uop[7:5] == 3'd2 && alu_uop[274:272] == 3'd2 && alu_uop[535] && alu_uop[543:536] == 8'd16 && alu_uop[550:544] == 0 && alu_uop[2:0] == 0 && alu_uop[560:555] == 6'd11 && (alu_uop[554:552] == 3'd0 || alu_uop[554:552] == 3'd3 || alu_uop[554:552] == 3'd4) |-> result_valid && result[144:17] == cf_reference_0);
  // Original rvvcore_spec.sv:14810; re-rooted source identity.
  rvv_rules_result_vand_e16: assert property (@(posedge clk) disable iff (!rstn) alu_uop_valid && alu_uop[7:5] == 3'd3 && alu_uop[274:272] == 3'd3 && alu_uop[535] && alu_uop[543:536] == 8'd8 && alu_uop[550:544] == 0 && alu_uop[2:0] == 0 && alu_uop[560:555] == 6'd9 && (alu_uop[554:552] == 3'd0 || alu_uop[554:552] == 3'd3 || alu_uop[554:552] == 3'd4) |-> result_valid && result[144:17] == cf_reference_1);
  // Original rvvcore_spec.sv:14822; re-rooted source identity.
  rvv_rules_result_vor_e16: assert property (@(posedge clk) disable iff (!rstn) alu_uop_valid && alu_uop[7:5] == 3'd3 && alu_uop[274:272] == 3'd3 && alu_uop[535] && alu_uop[543:536] == 8'd8 && alu_uop[550:544] == 0 && alu_uop[2:0] == 0 && alu_uop[560:555] == 6'd10 && (alu_uop[554:552] == 3'd0 || alu_uop[554:552] == 3'd3 || alu_uop[554:552] == 3'd4) |-> result_valid && result[144:17] == cf_reference_1);
  // Original rvvcore_spec.sv:14834; re-rooted source identity.
  rvv_rules_result_vxor_e16: assert property (@(posedge clk) disable iff (!rstn) alu_uop_valid && alu_uop[7:5] == 3'd3 && alu_uop[274:272] == 3'd3 && alu_uop[535] && alu_uop[543:536] == 8'd8 && alu_uop[550:544] == 0 && alu_uop[2:0] == 0 && alu_uop[560:555] == 6'd11 && (alu_uop[554:552] == 3'd0 || alu_uop[554:552] == 3'd3 || alu_uop[554:552] == 3'd4) |-> result_valid && result[144:17] == cf_reference_1);
  // Original rvvcore_spec.sv:15086; re-rooted source identity.
  rvv_rules_result_vand_e32: assert property (@(posedge clk) disable iff (!rstn) alu_uop_valid && alu_uop[7:5] == 3'd4 && alu_uop[274:272] == 3'd4 && alu_uop[535] && alu_uop[543:536] == 8'd4 && alu_uop[550:544] == 0 && alu_uop[2:0] == 0 && alu_uop[560:555] == 6'd9 && (alu_uop[554:552] == 3'd0 || alu_uop[554:552] == 3'd3 || alu_uop[554:552] == 3'd4) |-> result_valid && result[144:17] == cf_reference_2);
  // Original rvvcore_spec.sv:15098; re-rooted source identity.
  rvv_rules_result_vor_e32: assert property (@(posedge clk) disable iff (!rstn) alu_uop_valid && alu_uop[7:5] == 3'd4 && alu_uop[274:272] == 3'd4 && alu_uop[535] && alu_uop[543:536] == 8'd4 && alu_uop[550:544] == 0 && alu_uop[2:0] == 0 && alu_uop[560:555] == 6'd10 && (alu_uop[554:552] == 3'd0 || alu_uop[554:552] == 3'd3 || alu_uop[554:552] == 3'd4) |-> result_valid && result[144:17] == cf_reference_2);
  // Original rvvcore_spec.sv:15110; re-rooted source identity.
  rvv_rules_result_vxor_e32: assert property (@(posedge clk) disable iff (!rstn) alu_uop_valid && alu_uop[7:5] == 3'd4 && alu_uop[274:272] == 3'd4 && alu_uop[535] && alu_uop[543:536] == 8'd4 && alu_uop[550:544] == 0 && alu_uop[2:0] == 0 && alu_uop[560:555] == 6'd11 && (alu_uop[554:552] == 3'd0 || alu_uop[554:552] == 3'd3 || alu_uop[554:552] == 3'd4) |-> result_valid && result[144:17] == cf_reference_2);
  // Original rvvcore_spec.sv:15646; re-rooted source identity.
  rvv_rules_result_vmandn: assert property (@(posedge clk) disable iff (!rstn) alu_uop_valid && alu_uop[554:552]==2 && alu_uop[560:555]==6'd24 && alu_uop[543:536]==128 && alu_uop[550:544]==0 && alu_uop[535] |-> result_valid && result[144:17]==(alu_uop[136:9]&~alu_uop[266:139]));
  // Original rvvcore_spec.sv:15656; re-rooted source identity.
  rvv_rules_result_vmand: assert property (@(posedge clk) disable iff (!rstn) alu_uop_valid && alu_uop[554:552]==2 && alu_uop[560:555]==6'd25 && alu_uop[543:536]==128 && alu_uop[550:544]==0 && alu_uop[535] |-> result_valid && result[144:17]==(alu_uop[136:9]&alu_uop[266:139]));
  // Original rvvcore_spec.sv:15666; re-rooted source identity.
  rvv_rules_result_vmor: assert property (@(posedge clk) disable iff (!rstn) alu_uop_valid && alu_uop[554:552]==2 && alu_uop[560:555]==6'd26 && alu_uop[543:536]==128 && alu_uop[550:544]==0 && alu_uop[535] |-> result_valid && result[144:17]==(alu_uop[136:9]|alu_uop[266:139]));
  // Original rvvcore_spec.sv:15676; re-rooted source identity.
  rvv_rules_result_vmxor: assert property (@(posedge clk) disable iff (!rstn) alu_uop_valid && alu_uop[554:552]==2 && alu_uop[560:555]==6'd27 && alu_uop[543:536]==128 && alu_uop[550:544]==0 && alu_uop[535] |-> result_valid && result[144:17]==(alu_uop[136:9]^alu_uop[266:139]));
  // Original rvvcore_spec.sv:15686; re-rooted source identity.
  rvv_rules_result_vmorn: assert property (@(posedge clk) disable iff (!rstn) alu_uop_valid && alu_uop[554:552]==2 && alu_uop[560:555]==6'd28 && alu_uop[543:536]==128 && alu_uop[550:544]==0 && alu_uop[535] |-> result_valid && result[144:17]==(alu_uop[136:9]|~alu_uop[266:139]));
  // Original rvvcore_spec.sv:15696; re-rooted source identity.
  rvv_rules_result_vmnand: assert property (@(posedge clk) disable iff (!rstn) alu_uop_valid && alu_uop[554:552]==2 && alu_uop[560:555]==6'd29 && alu_uop[543:536]==128 && alu_uop[550:544]==0 && alu_uop[535] |-> result_valid && result[144:17]==(~(alu_uop[136:9]&alu_uop[266:139])));
  // Original rvvcore_spec.sv:15706; re-rooted source identity.
  rvv_rules_result_vmnor: assert property (@(posedge clk) disable iff (!rstn) alu_uop_valid && alu_uop[554:552]==2 && alu_uop[560:555]==6'd30 && alu_uop[543:536]==128 && alu_uop[550:544]==0 && alu_uop[535] |-> result_valid && result[144:17]==(~(alu_uop[136:9]|alu_uop[266:139])));
  // Original rvvcore_spec.sv:15716; re-rooted source identity.
  rvv_rules_result_vmxnor: assert property (@(posedge clk) disable iff (!rstn) alu_uop_valid && alu_uop[554:552]==2 && alu_uop[560:555]==6'd31 && alu_uop[543:536]==128 && alu_uop[550:544]==0 && alu_uop[535] |-> result_valid && result[144:17]==(~(alu_uop[136:9]^alu_uop[266:139])));
  // Original rvvcore_spec.sv:15726; re-rooted source identity.
  rvv_rules_result_vid_e8: assert property (@(posedge clk) disable iff (!rstn) alu_uop_valid && alu_uop[554:552]==2 && alu_uop[560:555]==6'd20 && alu_uop[271:267]==5'd17 && alu_uop[274:272]==2 && alu_uop[2:0]==0 && alu_uop[535] |-> result_valid && result[144:17]==128'h0f0e0d0c0b0a09080706050403020100);
  // Original rvvcore_spec.sv:15746; re-rooted source identity.
  rvv_rules_result_vid_e16: assert property (@(posedge clk) disable iff (!rstn) alu_uop_valid && alu_uop[554:552]==2 && alu_uop[560:555]==6'd20 && alu_uop[271:267]==5'd17 && alu_uop[274:272]==3 && alu_uop[2:0]==0 && alu_uop[535] |-> result_valid && result[144:17]==128'h00070006000500040003000200010000);
  // Original rvvcore_spec.sv:15766; re-rooted source identity.
  rvv_rules_result_vid_e32: assert property (@(posedge clk) disable iff (!rstn) alu_uop_valid && alu_uop[554:552]==2 && alu_uop[560:555]==6'd20 && alu_uop[271:267]==5'd17 && alu_uop[274:272]==4 && alu_uop[2:0]==0 && alu_uop[535] |-> result_valid && result[144:17]==128'h00000003000000020000000100000000);
endmodule
