// Independently rooted actual mac module; see experiment/propagation-expansion-20261103/coral/README.md.
module coral_mac_contract_spec(input logic clk, input logic rstn, input logic trap_flush_rvv, input logic mac_pipe_vld_en, input logic mac_pipe_data_en, output logic mac2rob_uop_valid, output logic [147:0] mac2rob_uop_data, input logic rs2mac_uop_valid, input logic [405:0] rs2mac_uop_data);
  \rvv_backend_mac_unit$RvvCore.backend.u_mulmac.INST_MAC[0].u_mac  u_dut (
    .clk(clk),
    .rst_n(rstn),
    .trap_flush_rvv(trap_flush_rvv),
    .mac_pipe_vld_en(mac_pipe_vld_en),
    .mac_pipe_data_en(mac_pipe_data_en),
    .mac2rob_uop_valid(mac2rob_uop_valid),
    .mac2rob_uop_data(mac2rob_uop_data),
    .rs2mac_uop_valid(rs2mac_uop_valid),
    .rs2mac_uop_data(rs2mac_uop_data));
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


  wire [127:0] cf_reference_3 = cf_rvv_result8(rs2mac_uop_data[402:397],rs2mac_uop_data[396:394],rs2mac_uop_data[261:134],rs2mac_uop_data[391:264],rs2mac_uop_data[129:2],rs2mac_uop_data[393:392]);
  wire [127:0] cf_reference_4 = cf_rvv_result16(rs2mac_uop_data[402:397],rs2mac_uop_data[396:394],rs2mac_uop_data[261:134],rs2mac_uop_data[391:264],rs2mac_uop_data[129:2],rs2mac_uop_data[393:392]);
  wire [127:0] cf_reference_5 = cf_rvv_result32(rs2mac_uop_data[402:397],rs2mac_uop_data[396:394],rs2mac_uop_data[261:134],rs2mac_uop_data[391:264],rs2mac_uop_data[129:2],rs2mac_uop_data[393:392]);
  // Original rvvcore_spec.sv:15183; re-rooted source identity.
  rvv_rules_result_vmulhu_e8: assert property (@(posedge clk) disable iff (!rstn || trap_flush_rvv) rs2mac_uop_valid && mac_pipe_vld_en && mac_pipe_data_en && rs2mac_uop_data[132:130]==3'd2 && rs2mac_uop_data[402:397]==6'd36 && (rs2mac_uop_data[396:394]==3'd2 || rs2mac_uop_data[396:394]==3'd6) |=> mac2rob_uop_valid && mac2rob_uop_data[144:17]==$past(cf_reference_3));
  // Original rvvcore_spec.sv:15194; re-rooted source identity.
  rvv_rules_result_vmul_e8: assert property (@(posedge clk) disable iff (!rstn || trap_flush_rvv) rs2mac_uop_valid && mac_pipe_vld_en && mac_pipe_data_en && rs2mac_uop_data[132:130]==3'd2 && rs2mac_uop_data[402:397]==6'd37 && (rs2mac_uop_data[396:394]==3'd2 || rs2mac_uop_data[396:394]==3'd6) |=> mac2rob_uop_valid && mac2rob_uop_data[144:17]==$past(cf_reference_3));
  // Original rvvcore_spec.sv:15205; re-rooted source identity.
  rvv_rules_result_vmulhsu_e8: assert property (@(posedge clk) disable iff (!rstn || trap_flush_rvv) rs2mac_uop_valid && mac_pipe_vld_en && mac_pipe_data_en && rs2mac_uop_data[132:130]==3'd2 && rs2mac_uop_data[402:397]==6'd38 && (rs2mac_uop_data[396:394]==3'd2 || rs2mac_uop_data[396:394]==3'd6) |=> mac2rob_uop_valid && mac2rob_uop_data[144:17]==$past(cf_reference_3));
  // Original rvvcore_spec.sv:15216; re-rooted source identity.
  rvv_rules_result_vmulh_e8: assert property (@(posedge clk) disable iff (!rstn || trap_flush_rvv) rs2mac_uop_valid && mac_pipe_vld_en && mac_pipe_data_en && rs2mac_uop_data[132:130]==3'd2 && rs2mac_uop_data[402:397]==6'd39 && (rs2mac_uop_data[396:394]==3'd2 || rs2mac_uop_data[396:394]==3'd6) |=> mac2rob_uop_valid && mac2rob_uop_data[144:17]==$past(cf_reference_3));
  // Original rvvcore_spec.sv:15227; re-rooted source identity.
  rvv_rules_result_vmadd_e8: assert property (@(posedge clk) disable iff (!rstn || trap_flush_rvv) rs2mac_uop_valid && mac_pipe_vld_en && mac_pipe_data_en && rs2mac_uop_data[132:130]==3'd2 && rs2mac_uop_data[402:397]==6'd41 && (rs2mac_uop_data[396:394]==3'd2 || rs2mac_uop_data[396:394]==3'd6) |=> mac2rob_uop_valid && mac2rob_uop_data[144:17]==$past(cf_reference_3));
  // Original rvvcore_spec.sv:15238; re-rooted source identity.
  rvv_rules_result_vnmsub_e8: assert property (@(posedge clk) disable iff (!rstn || trap_flush_rvv) rs2mac_uop_valid && mac_pipe_vld_en && mac_pipe_data_en && rs2mac_uop_data[132:130]==3'd2 && rs2mac_uop_data[402:397]==6'd43 && (rs2mac_uop_data[396:394]==3'd2 || rs2mac_uop_data[396:394]==3'd6) |=> mac2rob_uop_valid && mac2rob_uop_data[144:17]==$past(cf_reference_3));
  // Original rvvcore_spec.sv:15249; re-rooted source identity.
  rvv_rules_result_vmacc_e8: assert property (@(posedge clk) disable iff (!rstn || trap_flush_rvv) rs2mac_uop_valid && mac_pipe_vld_en && mac_pipe_data_en && rs2mac_uop_data[132:130]==3'd2 && rs2mac_uop_data[402:397]==6'd45 && (rs2mac_uop_data[396:394]==3'd2 || rs2mac_uop_data[396:394]==3'd6) |=> mac2rob_uop_valid && mac2rob_uop_data[144:17]==$past(cf_reference_3));
  // Original rvvcore_spec.sv:15260; re-rooted source identity.
  rvv_rules_result_vnmsac_e8: assert property (@(posedge clk) disable iff (!rstn || trap_flush_rvv) rs2mac_uop_valid && mac_pipe_vld_en && mac_pipe_data_en && rs2mac_uop_data[132:130]==3'd2 && rs2mac_uop_data[402:397]==6'd47 && (rs2mac_uop_data[396:394]==3'd2 || rs2mac_uop_data[396:394]==3'd6) |=> mac2rob_uop_valid && mac2rob_uop_data[144:17]==$past(cf_reference_3));
  // Original rvvcore_spec.sv:15271; re-rooted source identity.
  rvv_rules_result_vsmul_e8: assert property (@(posedge clk) disable iff (!rstn || trap_flush_rvv) rs2mac_uop_valid && mac_pipe_vld_en && mac_pipe_data_en && rs2mac_uop_data[132:130]==3'd2 && rs2mac_uop_data[402:397]==6'd39 && (rs2mac_uop_data[396:394]==3'd0 || rs2mac_uop_data[396:394]==3'd4) |=> mac2rob_uop_valid && mac2rob_uop_data[144:17]==$past(cf_reference_3));
  // Original rvvcore_spec.sv:15282; re-rooted source identity.
  rvv_rules_result_vmulhu_e16: assert property (@(posedge clk) disable iff (!rstn || trap_flush_rvv) rs2mac_uop_valid && mac_pipe_vld_en && mac_pipe_data_en && rs2mac_uop_data[132:130]==3'd3 && rs2mac_uop_data[402:397]==6'd36 && (rs2mac_uop_data[396:394]==3'd2 || rs2mac_uop_data[396:394]==3'd6) |=> mac2rob_uop_valid && mac2rob_uop_data[144:17]==$past(cf_reference_4));
  // Original rvvcore_spec.sv:15293; re-rooted source identity.
  rvv_rules_result_vmul_e16: assert property (@(posedge clk) disable iff (!rstn || trap_flush_rvv) rs2mac_uop_valid && mac_pipe_vld_en && mac_pipe_data_en && rs2mac_uop_data[132:130]==3'd3 && rs2mac_uop_data[402:397]==6'd37 && (rs2mac_uop_data[396:394]==3'd2 || rs2mac_uop_data[396:394]==3'd6) |=> mac2rob_uop_valid && mac2rob_uop_data[144:17]==$past(cf_reference_4));
  // Original rvvcore_spec.sv:15304; re-rooted source identity.
  rvv_rules_result_vmulhsu_e16: assert property (@(posedge clk) disable iff (!rstn || trap_flush_rvv) rs2mac_uop_valid && mac_pipe_vld_en && mac_pipe_data_en && rs2mac_uop_data[132:130]==3'd3 && rs2mac_uop_data[402:397]==6'd38 && (rs2mac_uop_data[396:394]==3'd2 || rs2mac_uop_data[396:394]==3'd6) |=> mac2rob_uop_valid && mac2rob_uop_data[144:17]==$past(cf_reference_4));
  // Original rvvcore_spec.sv:15315; re-rooted source identity.
  rvv_rules_result_vmulh_e16: assert property (@(posedge clk) disable iff (!rstn || trap_flush_rvv) rs2mac_uop_valid && mac_pipe_vld_en && mac_pipe_data_en && rs2mac_uop_data[132:130]==3'd3 && rs2mac_uop_data[402:397]==6'd39 && (rs2mac_uop_data[396:394]==3'd2 || rs2mac_uop_data[396:394]==3'd6) |=> mac2rob_uop_valid && mac2rob_uop_data[144:17]==$past(cf_reference_4));
  // Original rvvcore_spec.sv:15326; re-rooted source identity.
  rvv_rules_result_vmadd_e16: assert property (@(posedge clk) disable iff (!rstn || trap_flush_rvv) rs2mac_uop_valid && mac_pipe_vld_en && mac_pipe_data_en && rs2mac_uop_data[132:130]==3'd3 && rs2mac_uop_data[402:397]==6'd41 && (rs2mac_uop_data[396:394]==3'd2 || rs2mac_uop_data[396:394]==3'd6) |=> mac2rob_uop_valid && mac2rob_uop_data[144:17]==$past(cf_reference_4));
  // Original rvvcore_spec.sv:15337; re-rooted source identity.
  rvv_rules_result_vnmsub_e16: assert property (@(posedge clk) disable iff (!rstn || trap_flush_rvv) rs2mac_uop_valid && mac_pipe_vld_en && mac_pipe_data_en && rs2mac_uop_data[132:130]==3'd3 && rs2mac_uop_data[402:397]==6'd43 && (rs2mac_uop_data[396:394]==3'd2 || rs2mac_uop_data[396:394]==3'd6) |=> mac2rob_uop_valid && mac2rob_uop_data[144:17]==$past(cf_reference_4));
  // Original rvvcore_spec.sv:15348; re-rooted source identity.
  rvv_rules_result_vmacc_e16: assert property (@(posedge clk) disable iff (!rstn || trap_flush_rvv) rs2mac_uop_valid && mac_pipe_vld_en && mac_pipe_data_en && rs2mac_uop_data[132:130]==3'd3 && rs2mac_uop_data[402:397]==6'd45 && (rs2mac_uop_data[396:394]==3'd2 || rs2mac_uop_data[396:394]==3'd6) |=> mac2rob_uop_valid && mac2rob_uop_data[144:17]==$past(cf_reference_4));
  // Original rvvcore_spec.sv:15359; re-rooted source identity.
  rvv_rules_result_vnmsac_e16: assert property (@(posedge clk) disable iff (!rstn || trap_flush_rvv) rs2mac_uop_valid && mac_pipe_vld_en && mac_pipe_data_en && rs2mac_uop_data[132:130]==3'd3 && rs2mac_uop_data[402:397]==6'd47 && (rs2mac_uop_data[396:394]==3'd2 || rs2mac_uop_data[396:394]==3'd6) |=> mac2rob_uop_valid && mac2rob_uop_data[144:17]==$past(cf_reference_4));
  // Original rvvcore_spec.sv:15370; re-rooted source identity.
  rvv_rules_result_vsmul_e16: assert property (@(posedge clk) disable iff (!rstn || trap_flush_rvv) rs2mac_uop_valid && mac_pipe_vld_en && mac_pipe_data_en && rs2mac_uop_data[132:130]==3'd3 && rs2mac_uop_data[402:397]==6'd39 && (rs2mac_uop_data[396:394]==3'd0 || rs2mac_uop_data[396:394]==3'd4) |=> mac2rob_uop_valid && mac2rob_uop_data[144:17]==$past(cf_reference_4));
  // Original rvvcore_spec.sv:15381; re-rooted source identity.
  rvv_rules_result_vmulhu_e32: assert property (@(posedge clk) disable iff (!rstn || trap_flush_rvv) rs2mac_uop_valid && mac_pipe_vld_en && mac_pipe_data_en && rs2mac_uop_data[132:130]==3'd4 && rs2mac_uop_data[402:397]==6'd36 && (rs2mac_uop_data[396:394]==3'd2 || rs2mac_uop_data[396:394]==3'd6) |=> mac2rob_uop_valid && mac2rob_uop_data[144:17]==$past(cf_reference_5));
  // Original rvvcore_spec.sv:15392; re-rooted source identity.
  rvv_rules_result_vmul_e32: assert property (@(posedge clk) disable iff (!rstn || trap_flush_rvv) rs2mac_uop_valid && mac_pipe_vld_en && mac_pipe_data_en && rs2mac_uop_data[132:130]==3'd4 && rs2mac_uop_data[402:397]==6'd37 && (rs2mac_uop_data[396:394]==3'd2 || rs2mac_uop_data[396:394]==3'd6) |=> mac2rob_uop_valid && mac2rob_uop_data[144:17]==$past(cf_reference_5));
  // Original rvvcore_spec.sv:15403; re-rooted source identity.
  rvv_rules_result_vmulhsu_e32: assert property (@(posedge clk) disable iff (!rstn || trap_flush_rvv) rs2mac_uop_valid && mac_pipe_vld_en && mac_pipe_data_en && rs2mac_uop_data[132:130]==3'd4 && rs2mac_uop_data[402:397]==6'd38 && (rs2mac_uop_data[396:394]==3'd2 || rs2mac_uop_data[396:394]==3'd6) |=> mac2rob_uop_valid && mac2rob_uop_data[144:17]==$past(cf_reference_5));
  // Original rvvcore_spec.sv:15414; re-rooted source identity.
  rvv_rules_result_vmulh_e32: assert property (@(posedge clk) disable iff (!rstn || trap_flush_rvv) rs2mac_uop_valid && mac_pipe_vld_en && mac_pipe_data_en && rs2mac_uop_data[132:130]==3'd4 && rs2mac_uop_data[402:397]==6'd39 && (rs2mac_uop_data[396:394]==3'd2 || rs2mac_uop_data[396:394]==3'd6) |=> mac2rob_uop_valid && mac2rob_uop_data[144:17]==$past(cf_reference_5));
  // Original rvvcore_spec.sv:15425; re-rooted source identity.
  rvv_rules_result_vmadd_e32: assert property (@(posedge clk) disable iff (!rstn || trap_flush_rvv) rs2mac_uop_valid && mac_pipe_vld_en && mac_pipe_data_en && rs2mac_uop_data[132:130]==3'd4 && rs2mac_uop_data[402:397]==6'd41 && (rs2mac_uop_data[396:394]==3'd2 || rs2mac_uop_data[396:394]==3'd6) |=> mac2rob_uop_valid && mac2rob_uop_data[144:17]==$past(cf_reference_5));
  // Original rvvcore_spec.sv:15436; re-rooted source identity.
  rvv_rules_result_vnmsub_e32: assert property (@(posedge clk) disable iff (!rstn || trap_flush_rvv) rs2mac_uop_valid && mac_pipe_vld_en && mac_pipe_data_en && rs2mac_uop_data[132:130]==3'd4 && rs2mac_uop_data[402:397]==6'd43 && (rs2mac_uop_data[396:394]==3'd2 || rs2mac_uop_data[396:394]==3'd6) |=> mac2rob_uop_valid && mac2rob_uop_data[144:17]==$past(cf_reference_5));
  // Original rvvcore_spec.sv:15447; re-rooted source identity.
  rvv_rules_result_vmacc_e32: assert property (@(posedge clk) disable iff (!rstn || trap_flush_rvv) rs2mac_uop_valid && mac_pipe_vld_en && mac_pipe_data_en && rs2mac_uop_data[132:130]==3'd4 && rs2mac_uop_data[402:397]==6'd45 && (rs2mac_uop_data[396:394]==3'd2 || rs2mac_uop_data[396:394]==3'd6) |=> mac2rob_uop_valid && mac2rob_uop_data[144:17]==$past(cf_reference_5));
  // Original rvvcore_spec.sv:15458; re-rooted source identity.
  rvv_rules_result_vnmsac_e32: assert property (@(posedge clk) disable iff (!rstn || trap_flush_rvv) rs2mac_uop_valid && mac_pipe_vld_en && mac_pipe_data_en && rs2mac_uop_data[132:130]==3'd4 && rs2mac_uop_data[402:397]==6'd47 && (rs2mac_uop_data[396:394]==3'd2 || rs2mac_uop_data[396:394]==3'd6) |=> mac2rob_uop_valid && mac2rob_uop_data[144:17]==$past(cf_reference_5));
  // Original rvvcore_spec.sv:15469; re-rooted source identity.
  rvv_rules_result_vsmul_e32: assert property (@(posedge clk) disable iff (!rstn || trap_flush_rvv) rs2mac_uop_valid && mac_pipe_vld_en && mac_pipe_data_en && rs2mac_uop_data[132:130]==3'd4 && rs2mac_uop_data[402:397]==6'd39 && (rs2mac_uop_data[396:394]==3'd0 || rs2mac_uop_data[396:394]==3'd4) |=> mac2rob_uop_valid && mac2rob_uop_data[144:17]==$past(cf_reference_5));
  // Upstream contract: Upstream asserts data enable exactly when the selected MAC input is valid
  // Source: Saved netlist design.v rvv_backend_mulmac$RvvCore.backend.u_mulmac: assign mac_pipe_data_en = mac_valid; lane 0 connects these to mac_pipe_data_en and rs2mac_uop_valid of selected u_mac
  coral_mac_data_enable_matches_valid: assume property (@(posedge clk) mac_pipe_data_en == rs2mac_uop_valid);
  // Upstream contract: A valid selected MAC input always enables the MAC valid pipeline
  // Source: Saved netlist design.v rvv_backend_mulmac$RvvCore.backend.u_mulmac: mac_pipe_vld_en = mac_valid | (res_valid_ex2rob & res_ready_rob2ex); lane 0 port connections
  coral_mac_valid_enable_when_input_valid: assume property (@(posedge clk) rs2mac_uop_valid |-> mac_pipe_vld_en);
endmodule
