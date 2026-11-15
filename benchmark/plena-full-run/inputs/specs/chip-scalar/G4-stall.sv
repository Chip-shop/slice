// Correction 2 (2026-11-15): constrain only the history prefix since reset.
// Chip input contract: decoder never emits ST_IN_FP (B) or MV_FP (C).
// pipeline_control.sv:89-94,176 blocks a following compute (1..7) or LD_OUT_FP (9)
// while fp_stall_req is high or the preceding operation is a compute.
// The existing sequence, including its three-sample LOAD drain, is unchanged.
// No assume added; FP references remain RTL-derived and N=8-specific where noted.
// G4: observe FP registers and results only at chip-top interfaces.
// ISA: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#floating-point-operations
// Encoding/timing: frozen RTL 0cb63778, scalar_machine.sv:87-281,
// fp_alu.sv:49-139 and fp_sfu.sv:43-165; chip connections plena.sv:409-431.
// Fields: s_fp_op[143:140], fps1[130:128], fps2[127:125], fpd[124:122], addr_1[105:74].
// fp_s_in is the scalar unit's fp_out. LD_OUT_FP=9 reads fps2 in two sampled cycles.
// Reference functions below are copied unchanged from the previous scalar FP12 specification.
// They encode the hardware FP12 convention, not an independent IEEE arithmetic standard.
// Protocol windows are antecedents, not new environment assumptions. Each operation's register
// result is read back; internal valid/write-enable/data equalities are no longer observed separately.
module plena_isa_chip_fp(input logic clk, input logic rst, output logic system_break, input logic instr_mem_tl_a_ready_i, output logic instr_mem_tl_a_valid_o, output logic [179:0] instr_mem_tl_a_o, output logic instr_mem_tl_b_ready_o, input logic instr_mem_tl_b_valid_i, input logic [142:0] instr_mem_tl_b_i, input logic instr_mem_tl_c_ready_i, output logic instr_mem_tl_c_valid_o, output logic [175:0] instr_mem_tl_c_o, output logic instr_mem_tl_d_ready_o, input logic instr_mem_tl_d_valid_i, input logic [49:0] instr_mem_tl_d_i, input logic instr_mem_tl_e_ready_i, output logic instr_mem_tl_e_valid_o, output logic instr_mem_tl_e_o, input logic m_out_element_a_ready_i, output logic m_out_element_a_valid_o, output logic [215:0] m_out_element_a_o, output logic m_out_element_b_ready_o, input logic m_out_element_b_valid_i, input logic [142:0] m_out_element_b_i, input logic m_out_element_c_ready_i, output logic m_out_element_c_valid_o, output logic [207:0] m_out_element_c_o, output logic m_out_element_d_ready_o, input logic m_out_element_d_valid_i, input logic [81:0] m_out_element_d_i, input logic m_out_element_e_ready_i, output logic m_out_element_e_valid_o, output logic m_out_element_e_o, input logic m_out_scale_a_ready_i, output logic m_out_scale_a_valid_o, output logic [152:0] m_out_scale_a_o, output logic m_out_scale_b_ready_o, input logic m_out_scale_b_valid_i, input logic [142:0] m_out_scale_b_i, input logic m_out_scale_c_ready_i, output logic m_out_scale_c_valid_o, output logic [151:0] m_out_scale_c_o, output logic m_out_scale_d_ready_o, input logic m_out_scale_d_valid_i, input logic [25:0] m_out_scale_d_i, input logic m_out_scale_e_ready_i, output logic m_out_scale_e_valid_o, output logic m_out_scale_e_o, input logic v_out_element_a_ready_i, output logic v_out_element_a_valid_o, output logic [215:0] v_out_element_a_o, output logic v_out_element_b_ready_o, input logic v_out_element_b_valid_i, input logic [142:0] v_out_element_b_i, input logic v_out_element_c_ready_i, output logic v_out_element_c_valid_o, output logic [207:0] v_out_element_c_o, output logic v_out_element_d_ready_o, input logic v_out_element_d_valid_i, input logic [81:0] v_out_element_d_i, input logic v_out_element_e_ready_i, output logic v_out_element_e_valid_o, output logic v_out_element_e_o, input logic v_out_scale_a_ready_i, output logic v_out_scale_a_valid_o, output logic [152:0] v_out_scale_a_o, output logic v_out_scale_b_ready_o, input logic v_out_scale_b_valid_i, input logic [142:0] v_out_scale_b_i, input logic v_out_scale_c_ready_i, output logic v_out_scale_c_valid_o, output logic [151:0] v_out_scale_c_o, output logic v_out_scale_d_ready_o, input logic v_out_scale_d_valid_i, input logic [25:0] v_out_scale_d_i, input logic v_out_scale_e_ready_i, output logic v_out_scale_e_valid_o, output logic v_out_scale_e_o, output logic [95:0] debug_vsram_data, input logic debug_vsram_en, input logic [31:0] debug_row);
  \plena  u_dut (
    .clk(clk),
    .rst(rst),
    .system_break(system_break),
    .instr_mem_tl_a_ready_i(instr_mem_tl_a_ready_i),
    .instr_mem_tl_a_valid_o(instr_mem_tl_a_valid_o),
    .instr_mem_tl_a_o(instr_mem_tl_a_o),
    .instr_mem_tl_b_ready_o(instr_mem_tl_b_ready_o),
    .instr_mem_tl_b_valid_i(instr_mem_tl_b_valid_i),
    .instr_mem_tl_b_i(instr_mem_tl_b_i),
    .instr_mem_tl_c_ready_i(instr_mem_tl_c_ready_i),
    .instr_mem_tl_c_valid_o(instr_mem_tl_c_valid_o),
    .instr_mem_tl_c_o(instr_mem_tl_c_o),
    .instr_mem_tl_d_ready_o(instr_mem_tl_d_ready_o),
    .instr_mem_tl_d_valid_i(instr_mem_tl_d_valid_i),
    .instr_mem_tl_d_i(instr_mem_tl_d_i),
    .instr_mem_tl_e_ready_i(instr_mem_tl_e_ready_i),
    .instr_mem_tl_e_valid_o(instr_mem_tl_e_valid_o),
    .instr_mem_tl_e_o(instr_mem_tl_e_o),
    .m_out_element_a_ready_i(m_out_element_a_ready_i),
    .m_out_element_a_valid_o(m_out_element_a_valid_o),
    .m_out_element_a_o(m_out_element_a_o),
    .m_out_element_b_ready_o(m_out_element_b_ready_o),
    .m_out_element_b_valid_i(m_out_element_b_valid_i),
    .m_out_element_b_i(m_out_element_b_i),
    .m_out_element_c_ready_i(m_out_element_c_ready_i),
    .m_out_element_c_valid_o(m_out_element_c_valid_o),
    .m_out_element_c_o(m_out_element_c_o),
    .m_out_element_d_ready_o(m_out_element_d_ready_o),
    .m_out_element_d_valid_i(m_out_element_d_valid_i),
    .m_out_element_d_i(m_out_element_d_i),
    .m_out_element_e_ready_i(m_out_element_e_ready_i),
    .m_out_element_e_valid_o(m_out_element_e_valid_o),
    .m_out_element_e_o(m_out_element_e_o),
    .m_out_scale_a_ready_i(m_out_scale_a_ready_i),
    .m_out_scale_a_valid_o(m_out_scale_a_valid_o),
    .m_out_scale_a_o(m_out_scale_a_o),
    .m_out_scale_b_ready_o(m_out_scale_b_ready_o),
    .m_out_scale_b_valid_i(m_out_scale_b_valid_i),
    .m_out_scale_b_i(m_out_scale_b_i),
    .m_out_scale_c_ready_i(m_out_scale_c_ready_i),
    .m_out_scale_c_valid_o(m_out_scale_c_valid_o),
    .m_out_scale_c_o(m_out_scale_c_o),
    .m_out_scale_d_ready_o(m_out_scale_d_ready_o),
    .m_out_scale_d_valid_i(m_out_scale_d_valid_i),
    .m_out_scale_d_i(m_out_scale_d_i),
    .m_out_scale_e_ready_i(m_out_scale_e_ready_i),
    .m_out_scale_e_valid_o(m_out_scale_e_valid_o),
    .m_out_scale_e_o(m_out_scale_e_o),
    .v_out_element_a_ready_i(v_out_element_a_ready_i),
    .v_out_element_a_valid_o(v_out_element_a_valid_o),
    .v_out_element_a_o(v_out_element_a_o),
    .v_out_element_b_ready_o(v_out_element_b_ready_o),
    .v_out_element_b_valid_i(v_out_element_b_valid_i),
    .v_out_element_b_i(v_out_element_b_i),
    .v_out_element_c_ready_i(v_out_element_c_ready_i),
    .v_out_element_c_valid_o(v_out_element_c_valid_o),
    .v_out_element_c_o(v_out_element_c_o),
    .v_out_element_d_ready_o(v_out_element_d_ready_o),
    .v_out_element_d_valid_i(v_out_element_d_valid_i),
    .v_out_element_d_i(v_out_element_d_i),
    .v_out_element_e_ready_i(v_out_element_e_ready_i),
    .v_out_element_e_valid_o(v_out_element_e_valid_o),
    .v_out_element_e_o(v_out_element_e_o),
    .v_out_scale_a_ready_i(v_out_scale_a_ready_i),
    .v_out_scale_a_valid_o(v_out_scale_a_valid_o),
    .v_out_scale_a_o(v_out_scale_a_o),
    .v_out_scale_b_ready_o(v_out_scale_b_ready_o),
    .v_out_scale_b_valid_i(v_out_scale_b_valid_i),
    .v_out_scale_b_i(v_out_scale_b_i),
    .v_out_scale_c_ready_i(v_out_scale_c_ready_i),
    .v_out_scale_c_valid_o(v_out_scale_c_valid_o),
    .v_out_scale_c_o(v_out_scale_c_o),
    .v_out_scale_d_ready_o(v_out_scale_d_ready_o),
    .v_out_scale_d_valid_i(v_out_scale_d_valid_i),
    .v_out_scale_d_i(v_out_scale_d_i),
    .v_out_scale_e_ready_i(v_out_scale_e_ready_i),
    .v_out_scale_e_valid_o(v_out_scale_e_valid_o),
    .v_out_scale_e_o(v_out_scale_e_o),
    .debug_vsram_data(debug_vsram_data),
    .debug_vsram_en(debug_vsram_en),
    .debug_row(debug_row));



  function automatic logic [11:0] fp12_add_reference(
      input logic [11:0] a, input logic [11:0] b);
    logic signed [6:0] ea, eb, em, ma, mb;
    logic signed [11:0] aa, bb;
    logic signed [12:0] total;
    logic [12:0] magnitude, normalized;
    logic [11:0] fraction, narrowed_fraction;
    logic [7:0] exp_normal;
    logic [5:0] exp_final;
    logic [14:0] subnormal, shifted;
    logic [12:0] rounded12;
    logic [5:0] rounded5;
    logic carry12, carry5, boundary_round;
    logic found;
    integer difference, zeros, exp_integer;
    begin
      ea = (a[10:5] == 0 ? 7'sd1 : $signed({1'b0,a[10:5]})) - 7'sd31;
      eb = (b[10:5] == 0 ? 7'sd1 : $signed({1'b0,b[10:5]})) - 7'sd31;
      ma = a[10:5] == 0 ? $signed({2'b00,a[4:0]}) : $signed({2'b01,a[4:0]});
      mb = b[10:5] == 0 ? $signed({2'b00,b[4:0]}) : $signed({2'b01,b[4:0]});
      if (a[11]) ma = -ma;
      if (b[11]) mb = -mb;
      // Explicit sign extension fixes the shift's evaluation width.
      aa = $signed({{5{ma[6]}},ma}) <<< 5;
      bb = $signed({{5{mb[6]}},mb}) <<< 5;
      if (ea > eb) begin
        difference = int'(ea) - int'(eb);
        bb = bb >>> difference;
        em = ea;
      end else begin
        difference = int'(eb) - int'(ea);
        aa = aa >>> difference;
        em = eb;
      end
      total = $signed({aa[11],aa}) + $signed({bb[11],bb});
      magnitude = total[12] ? -total : total;
      zeros = 13;
      found = 1'b0;
      for (int bit_index=12; bit_index>=0; bit_index=bit_index-1) begin
        if (!found && magnitude[bit_index]) begin
          zeros = 12-bit_index;
          found = 1'b1;
        end
      end
      normalized = magnitude << (zeros-1);
      fraction = {normalized[10:0],1'b0};
      exp_integer = int'(em) - (zeros-2) + 127;
      exp_normal = total == 0 ? 8'd0 : 8'(exp_integer);

      // fp_ieee_exponent_casting: E8 -> E6, fraction width 12.
      // Bounds are 96 and 158; six-bit exponent rebias is modulo 64.
      subnormal = {exp_normal != 0,fraction,2'b00};
      shifted = '0;
      if (exp_normal <= 8'd96 && (96-int'(exp_normal)) < 15)
        shifted = subnormal >> (96-int'(exp_normal));
      carry12 = shifted[1] && (shifted[2] || shifted[0]);
      rounded12 = {1'b0,shifted[13:2]} + {12'd0,carry12};
      narrowed_fraction = rounded12[12] ? 12'hfff : rounded12[11:0];
      boundary_round = subnormal[13] && (|narrowed_fraction);
      if (exp_normal < 8'd96) begin
        exp_final = 6'd0;
      end else if (exp_normal == 8'd96) begin
        exp_final = boundary_round ? 6'd1 : 6'd0;
        if (boundary_round) narrowed_fraction = '0;
      end else if (exp_normal > 8'd158) begin
        exp_final = 6'd62;
        narrowed_fraction = 12'hfff;
      end else begin
        exp_final = 6'(exp_normal - 8'd96);
        narrowed_fraction = fraction;
      end
      // fp_ieee_mantissa_casting: fraction12 -> fraction5.
      carry5 = narrowed_fraction[6] &&
               (narrowed_fraction[7] || narrowed_fraction[5]);
      rounded5 = {1'b0,narrowed_fraction[11:7]} + {5'd0,carry5};
      fp12_add_reference = {total[12],exp_final,
                           (rounded5[5] ? 5'h1f : rounded5[4:0])};
    end
  endfunction

  function automatic logic [95:0] fp12_vector_add_reference(
      input logic [95:0] a, input logic [95:0] b);
    for (int lane=0; lane<8; lane=lane+1)
      fp12_vector_add_reference[lane*12 +: 12] =
          fp12_add_reference(a[lane*12 +: 12],b[lane*12 +: 12]);
  endfunction
// Pure FP12 arithmetic reference. Timing is specified separately in SVA.
// Numeric convention: frozen RTL 0cb63778, explicitly authorized by Leiqi.
// No private DUT state, simulation of the DUT, or solver outcomes are used.
function automatic longint unsigned ref_mask(input integer width);
  return (64'd1 << width)-1;
endfunction
function automatic longint signed ref_signed(input longint unsigned x, input integer width);
  x = x & ref_mask(width);
  return x[width-1] ? longint'(x)-(64'sd1<<width) : longint'(x);
endfunction
function automatic longint unsigned ref_round(input longint unsigned x,
                                              input integer iw, input integer ow);
  integer drop;
  longint unsigned z;
  bit carry;
  drop=iw-ow;
  x=x & ref_mask(iw);
  carry=drop>0 && x[drop-1] && (x[drop] || (drop>1 && x[drop-2]));
  z=(x>>drop)+longint'(carry);
  return z>ref_mask(ow) ? ref_mask(ow) : z;
endfunction
function automatic logic [11:0] ref_normalize_cast(input longint signed value,
    input longint signed exponent, input integer fw, input integer frac,
    input integer ew);
  integer zeros, e, bias, lower, upper, shift;
  longint unsigned mag, norm, fraction, sub, rounded;
  logic signbit;
  logic [5:0] out_e;
  value=ref_signed(value,fw); signbit=value<0;
  mag=(signbit ? -value : value) & ref_mask(fw);
  zeros=fw;
  for(integer k=fw-1;k>=0;k--) if(mag[k] && zeros==fw) zeros=fw-1-k;
  norm=(mag<<(zeros-1)) & ref_mask(fw);
  fraction=(norm & ref_mask(fw-2))<<1;
  bias=(1<<ew)-1;
  e=mag==0 ? 0 : (int'(ref_signed(exponent,ew))-(zeros-1-(fw-frac-2))+bias)&int'(ref_mask(ew+1));
  lower=bias-31; upper=bias+31;
  sub=((longint'(e!=0)<<(fw-1))|fraction)<<2;
  shift=lower-e;
  rounded=shift>=0 && shift<fw+2 ? ref_round((sub>>shift)&ref_mask(fw+1),fw+1,fw-1):0;
  if(e<lower) begin out_e=0; fraction=rounded; end
  else if(e==lower) begin
    out_e=sub[fw] && rounded!=0 ? 1:0;
    fraction=out_e!=0 ? 0:rounded;
  end else if(e>upper) begin out_e=62; fraction=ref_mask(fw-1); end
  else out_e=6'(e-(bias-31));
  return {signbit,out_e,5'(ref_round(fraction,fw-1,5))};
endfunction
function automatic integer ref_exp(input logic [11:0] a);
  return (a[10:5]==0 ? 1 : int'(a[10:5]))-31;
endfunction
function automatic integer ref_mant(input logic [11:0] a);
  integer m;
  m=(a[10:5]==0 ? 0:32)+int'(a[4:0]);
  return a[11] ? -m:m;
endfunction
function automatic logic [11:0] fp12_mul_reference(input logic [11:0] a,b);
  return ref_normalize_cast(ref_mant(a)*ref_mant(b),ref_exp(a)+ref_exp(b),13,10,8);
endfunction
function automatic logic [11:0] fp12_max_reference(input logic [11:0] a,b);
  if(a[11]!=b[11]) return a[11] ? b:a;
  if(a[11]) return a[10:0]<=b[10:0] ? a:b;
  return a[10:0]>=b[10:0] ? a:b;
endfunction
function automatic logic [11:0] fp12_sqrt_reference(input logic [11:0] a);
  integer m,e,rad,root,bexp;
  m=ref_mant(a);e=ref_exp(a);
  if(a[11] || m==0) return 12'b0;
  rad=(m << (e&1)) << 7;
  root=0;
  for(integer bitno=6;bitno>=0;bitno--)
    if((root+(1<<bitno))*(root+(1<<bitno))<=rad) root=root+(1<<bitno);
  bexp=(e>>>1)+31;
  return {1'b0,6'(bexp),5'((root+1)>>1)};
endfunction
function automatic logic [11:0] fp12_reci_reference(input logic [11:0] a);
  integer m,e,zeros,unclamped,out_e,shift;
  longint unsigned quotient,scaled,rounded;
  longint signed result_m;
  m=ref_mant(a);e=ref_exp(a);
  quotient=m==0 ? 4096 : 8192/(m<0 ? -m:m);
  zeros=14;
  for(integer bitno=13;bitno>=0;bitno--)
    if(quotient[bitno] && zeros==14) zeros=13-bitno;
  unclamped=int'(ref_signed(-e+5-zeros,7));
  out_e=unclamped>31 ? 31 : (unclamped< -32 ? -32:unclamped);
  shift=int'(ref_signed(zeros+unclamped-out_e,7));
  scaled=quotient==0 ? 0 : (shift<0 || shift>=14 || (quotient<<shift)>ref_mask(14) ? ref_mask(14):(quotient<<shift));
  rounded=ref_round(scaled,14,6);
  result_m=m<0 ? -longint'(rounded):longint'(rounded);
  return ref_normalize_cast(result_m,out_e,7,5,6);
endfunction
function automatic logic [11:0] fp12_exp_reference(input logic [11:0] a);
  integer m,e,ip;
  longint unsigned logm,abslog,shifted,frac,t1,t2,t3,total;
  longint signed signedlog,fp;
  m=ref_mant(a);e=int'(ref_signed(ref_exp(a)+1,7));
  logm=ref_round((m<0 ? -m:m)*32*92,19,12);
  signedlog=ref_signed(m<0 ? -longint'(logm):longint'(logm),12);
  abslog=signedlog<0 ? -signedlog:signedlog;
  shifted=e>=0 ? (abslog==0 ? 0 : (e>=22 || (abslog<<e)>ref_mask(22) ? ref_mask(22):(abslog<<e))) :
                 (-e>=12 ? 0:abslog>>(-e));
  fp=ref_signed(signedlog<0 ? -longint'(shifted):longint'(shifted),22);
  frac=fp & 1023; ip=int'(ref_signed(fp>>10,6));
  t1=ref_round(frac*22,15,10);
  t2=ref_round(t1*t1,20,10)>>1;
  t3=ref_round(ref_round(t2*t1,20,10)*341,20,10);
  total=(1024+t1+t2+t3)&8191;
  return ref_normalize_cast(ref_signed(total>>5,8),ip,8,5,6);
endfunction
function automatic logic [11:0] fp12_reduce_reference(input integer op,
    input logic [107:0] inputs_);
  logic [11:0] items[9];
  integer n;
  for(integer i=0;i<9;i++) items[i]=inputs_[i*12+:12];
  n=9;
  for(integer layer=0;layer<4;layer++) begin
    for(integer i=0;i<4;i++)
      if(2*i+1<n) items[i]=op==1 ? fp12_add_reference(items[2*i],items[2*i+1]):fp12_max_reference(items[2*i],items[2*i+1]);
    if(n%2) items[n/2]=items[n-1];
    n=(n+1)/2;
  end
  return items[0];
endfunction
function automatic logic [11:0] fp12_op_reference(input integer op,input logic [11:0] a,b);
  case(op)
    1:return fp12_add_reference(a,b);
    2:return fp12_add_reference(a,{~b[11],b[10:0]});
    3:return fp12_mul_reference(a,b);
    4:return fp12_exp_reference(a);
    5:return fp12_reci_reference(a);
    6:return fp12_max_reference(a,b);
    7:return fp12_sqrt_reference(a);
    9:return fp12_add_reference(b,{~a[11],a[10:0]});
    default:return 'x;
  endcase
endfunction
function automatic logic [95:0] fp12_vector_reference(input integer op,
    input logic [95:0] a,b);
  for(integer lane=0;lane<8;lane++)
    fp12_vector_reference[lane*12+:12]=fp12_op_reference(op,a[lane*12+:12],b[lane*12+:12]);
endfunction
// s_add_fp__chip_result; replaces: plena_isa_scalar.s_add_fp__fp_destination;plena_isa_scalar_fp12.s_add_fp__fp12_result
// Source: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#s_add_fp
// Read A at t0/t1 (visible t2), B at t2/t3 (visible t4), issue at t4.
// Registered execution starts t5; result latency is 7 from there.
// Read rd at t13/t14; compare at t15.
// Source addresses remain stable during execution, needed by the EXP datapath.
  property relation_s_add_fp__chip_result;
    @(posedge clk) disable iff (rst)
    ($past(rst) && ((u_dut.exe_stage_op[143:140]!=4'hb && u_dut.exe_stage_op[143:140]!=4'hc) && !((u_dut.stall_req_from_fp || $past((u_dut.exe_stage_op[143:140]>=4'h1 && u_dut.exe_stage_op[143:140]<=4'h7))) && ((u_dut.exe_stage_op[143:140]>=4'h1 && u_dut.exe_stage_op[143:140]<=4'h7) || u_dut.exe_stage_op[143:140]==4'h9))))
    ##1 ((u_dut.exe_stage_op[143:140]!=4'hb && u_dut.exe_stage_op[143:140]!=4'hc) && !((u_dut.stall_req_from_fp || $past((u_dut.exe_stage_op[143:140]>=4'h1 && u_dut.exe_stage_op[143:140]<=4'h7))) && ((u_dut.exe_stage_op[143:140]>=4'h1 && u_dut.exe_stage_op[143:140]<=4'h7) || u_dut.exe_stage_op[143:140]==4'h9)))[*0:$]
    ##1 (u_dut.exe_stage_op[143:140]==4'h0 && !u_dut.v_s_out_valid)
    ##1 (u_dut.exe_stage_op[143:140]==4'h0 && !u_dut.v_s_out_valid)
    ##1 (u_dut.exe_stage_op[143:140]==4'h0 && !u_dut.v_s_out_valid)
    ##1 (u_dut.exe_stage_op[143:140]==4'h9 && !u_dut.stall_req_from_fp &&
     !u_dut.fp_sram_stall_req && !u_dut.v_s_out_valid)
    ##1 (u_dut.exe_stage_op[143:140]==4'h9 &&
         u_dut.exe_stage_op[127:125]==$past(u_dut.exe_stage_op[127:125]) && !u_dut.v_s_out_valid)
    ##1 (u_dut.exe_stage_op[143:140]==4'h9 && !u_dut.v_s_out_valid)
    ##1 (u_dut.exe_stage_op[143:140]==4'h9 &&
         u_dut.exe_stage_op[127:125]==$past(u_dut.exe_stage_op[127:125]) && !u_dut.v_s_out_valid)
    ##1 (u_dut.exe_stage_op[143:140]==4'h1 && u_dut.exe_stage_op[124:122]!=3'd0 &&
         u_dut.exe_stage_op[130:128]==$past(u_dut.exe_stage_op[127:125],4) &&
         u_dut.exe_stage_op[127:125]==$past(u_dut.exe_stage_op[127:125],2) &&
         !u_dut.stall_req_from_fp && !u_dut.v_s_out_valid)
    ##1 (u_dut.exe_stage_op[143:140]==4'h0 && !u_dut.v_s_out_valid &&
         $stable(u_dut.exe_stage_op[130:128]) && $stable(u_dut.exe_stage_op[127:125]))[*8]
    ##1 (u_dut.exe_stage_op[143:140]==4'h9 && !u_dut.v_s_out_valid &&
         u_dut.exe_stage_op[127:125]==$past(u_dut.exe_stage_op[124:122],9))
    ##1 (u_dut.exe_stage_op[143:140]==4'h9 && !u_dut.v_s_out_valid &&
         u_dut.exe_stage_op[127:125]==$past(u_dut.exe_stage_op[127:125]))
    |=> (u_dut.fp_s_in==fp12_op_reference(1,$past(u_dut.fp_s_in,13),$past(u_dut.fp_s_in,11)));
  endproperty
  s_add_fp__chip_result: assert property (relation_s_add_fp__chip_result);

// s_sub_fp__chip_result; replaces: plena_isa_scalar.s_sub_fp__fp_destination;plena_isa_scalar_fp12.s_sub_fp__fp12_result
// Source: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#s_sub_fp
// Read A at t0/t1 (visible t2), B at t2/t3 (visible t4), issue at t4.
// Registered execution starts t5; result latency is 7 from there.
// Read rd at t13/t14; compare at t15.
// Source addresses remain stable during execution, needed by the EXP datapath.
  property relation_s_sub_fp__chip_result;
    @(posedge clk) disable iff (rst)
    ($past(rst) && ((u_dut.exe_stage_op[143:140]!=4'hb && u_dut.exe_stage_op[143:140]!=4'hc) && !((u_dut.stall_req_from_fp || $past((u_dut.exe_stage_op[143:140]>=4'h1 && u_dut.exe_stage_op[143:140]<=4'h7))) && ((u_dut.exe_stage_op[143:140]>=4'h1 && u_dut.exe_stage_op[143:140]<=4'h7) || u_dut.exe_stage_op[143:140]==4'h9))))
    ##1 ((u_dut.exe_stage_op[143:140]!=4'hb && u_dut.exe_stage_op[143:140]!=4'hc) && !((u_dut.stall_req_from_fp || $past((u_dut.exe_stage_op[143:140]>=4'h1 && u_dut.exe_stage_op[143:140]<=4'h7))) && ((u_dut.exe_stage_op[143:140]>=4'h1 && u_dut.exe_stage_op[143:140]<=4'h7) || u_dut.exe_stage_op[143:140]==4'h9)))[*0:$]
    ##1 (u_dut.exe_stage_op[143:140]==4'h0 && !u_dut.v_s_out_valid)
    ##1 (u_dut.exe_stage_op[143:140]==4'h0 && !u_dut.v_s_out_valid)
    ##1 (u_dut.exe_stage_op[143:140]==4'h0 && !u_dut.v_s_out_valid)
    ##1 (u_dut.exe_stage_op[143:140]==4'h9 && !u_dut.stall_req_from_fp &&
     !u_dut.fp_sram_stall_req && !u_dut.v_s_out_valid)
    ##1 (u_dut.exe_stage_op[143:140]==4'h9 &&
         u_dut.exe_stage_op[127:125]==$past(u_dut.exe_stage_op[127:125]) && !u_dut.v_s_out_valid)
    ##1 (u_dut.exe_stage_op[143:140]==4'h9 && !u_dut.v_s_out_valid)
    ##1 (u_dut.exe_stage_op[143:140]==4'h9 &&
         u_dut.exe_stage_op[127:125]==$past(u_dut.exe_stage_op[127:125]) && !u_dut.v_s_out_valid)
    ##1 (u_dut.exe_stage_op[143:140]==4'h2 && u_dut.exe_stage_op[124:122]!=3'd0 &&
         u_dut.exe_stage_op[130:128]==$past(u_dut.exe_stage_op[127:125],4) &&
         u_dut.exe_stage_op[127:125]==$past(u_dut.exe_stage_op[127:125],2) &&
         !u_dut.stall_req_from_fp && !u_dut.v_s_out_valid)
    ##1 (u_dut.exe_stage_op[143:140]==4'h0 && !u_dut.v_s_out_valid &&
         $stable(u_dut.exe_stage_op[130:128]) && $stable(u_dut.exe_stage_op[127:125]))[*8]
    ##1 (u_dut.exe_stage_op[143:140]==4'h9 && !u_dut.v_s_out_valid &&
         u_dut.exe_stage_op[127:125]==$past(u_dut.exe_stage_op[124:122],9))
    ##1 (u_dut.exe_stage_op[143:140]==4'h9 && !u_dut.v_s_out_valid &&
         u_dut.exe_stage_op[127:125]==$past(u_dut.exe_stage_op[127:125]))
    |=> (u_dut.fp_s_in==fp12_op_reference(2,$past(u_dut.fp_s_in,13),$past(u_dut.fp_s_in,11)));
  endproperty
  s_sub_fp__chip_result: assert property (relation_s_sub_fp__chip_result);

// s_max_fp__chip_result; replaces: plena_isa_scalar.s_max_fp__fp_destination;plena_isa_scalar_fp12.s_max_fp__fp12_result
// Source: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#s_max_fp
// Read A at t0/t1 (visible t2), B at t2/t3 (visible t4), issue at t4.
// Registered execution starts t5; result latency is 1 from there.
// Read rd at t7/t8; compare at t9.
// Source addresses remain stable during execution, needed by the EXP datapath.
  property relation_s_max_fp__chip_result;
    @(posedge clk) disable iff (rst)
    ($past(rst) && ((u_dut.exe_stage_op[143:140]!=4'hb && u_dut.exe_stage_op[143:140]!=4'hc) && !((u_dut.stall_req_from_fp || $past((u_dut.exe_stage_op[143:140]>=4'h1 && u_dut.exe_stage_op[143:140]<=4'h7))) && ((u_dut.exe_stage_op[143:140]>=4'h1 && u_dut.exe_stage_op[143:140]<=4'h7) || u_dut.exe_stage_op[143:140]==4'h9))))
    ##1 ((u_dut.exe_stage_op[143:140]!=4'hb && u_dut.exe_stage_op[143:140]!=4'hc) && !((u_dut.stall_req_from_fp || $past((u_dut.exe_stage_op[143:140]>=4'h1 && u_dut.exe_stage_op[143:140]<=4'h7))) && ((u_dut.exe_stage_op[143:140]>=4'h1 && u_dut.exe_stage_op[143:140]<=4'h7) || u_dut.exe_stage_op[143:140]==4'h9)))[*0:$]
    ##1 (u_dut.exe_stage_op[143:140]==4'h0 && !u_dut.v_s_out_valid)
    ##1 (u_dut.exe_stage_op[143:140]==4'h0 && !u_dut.v_s_out_valid)
    ##1 (u_dut.exe_stage_op[143:140]==4'h0 && !u_dut.v_s_out_valid)
    ##1 (u_dut.exe_stage_op[143:140]==4'h9 && !u_dut.stall_req_from_fp &&
     !u_dut.fp_sram_stall_req && !u_dut.v_s_out_valid)
    ##1 (u_dut.exe_stage_op[143:140]==4'h9 &&
         u_dut.exe_stage_op[127:125]==$past(u_dut.exe_stage_op[127:125]) && !u_dut.v_s_out_valid)
    ##1 (u_dut.exe_stage_op[143:140]==4'h9 && !u_dut.v_s_out_valid)
    ##1 (u_dut.exe_stage_op[143:140]==4'h9 &&
         u_dut.exe_stage_op[127:125]==$past(u_dut.exe_stage_op[127:125]) && !u_dut.v_s_out_valid)
    ##1 (u_dut.exe_stage_op[143:140]==4'h3 && u_dut.exe_stage_op[124:122]!=3'd0 &&
         u_dut.exe_stage_op[130:128]==$past(u_dut.exe_stage_op[127:125],4) &&
         u_dut.exe_stage_op[127:125]==$past(u_dut.exe_stage_op[127:125],2) &&
         !u_dut.stall_req_from_fp && !u_dut.v_s_out_valid)
    ##1 (u_dut.exe_stage_op[143:140]==4'h0 && !u_dut.v_s_out_valid &&
         $stable(u_dut.exe_stage_op[130:128]) && $stable(u_dut.exe_stage_op[127:125]))[*2]
    ##1 (u_dut.exe_stage_op[143:140]==4'h9 && !u_dut.v_s_out_valid &&
         u_dut.exe_stage_op[127:125]==$past(u_dut.exe_stage_op[124:122],3))
    ##1 (u_dut.exe_stage_op[143:140]==4'h9 && !u_dut.v_s_out_valid &&
         u_dut.exe_stage_op[127:125]==$past(u_dut.exe_stage_op[127:125]))
    |=> (u_dut.fp_s_in==fp12_op_reference(6,$past(u_dut.fp_s_in,7),$past(u_dut.fp_s_in,5)));
  endproperty
  s_max_fp__chip_result: assert property (relation_s_max_fp__chip_result);

// s_mul_fp__chip_result; replaces: plena_isa_scalar.s_mul_fp__fp_destination;plena_isa_scalar_fp12.s_mul_fp__fp12_result
// Source: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#s_mul_fp
// Read A at t0/t1 (visible t2), B at t2/t3 (visible t4), issue at t4.
// Registered execution starts t5; result latency is 5 from there.
// Read rd at t11/t12; compare at t13.
// Source addresses remain stable during execution, needed by the EXP datapath.
  property relation_s_mul_fp__chip_result;
    @(posedge clk) disable iff (rst)
    ($past(rst) && ((u_dut.exe_stage_op[143:140]!=4'hb && u_dut.exe_stage_op[143:140]!=4'hc) && !((u_dut.stall_req_from_fp || $past((u_dut.exe_stage_op[143:140]>=4'h1 && u_dut.exe_stage_op[143:140]<=4'h7))) && ((u_dut.exe_stage_op[143:140]>=4'h1 && u_dut.exe_stage_op[143:140]<=4'h7) || u_dut.exe_stage_op[143:140]==4'h9))))
    ##1 ((u_dut.exe_stage_op[143:140]!=4'hb && u_dut.exe_stage_op[143:140]!=4'hc) && !((u_dut.stall_req_from_fp || $past((u_dut.exe_stage_op[143:140]>=4'h1 && u_dut.exe_stage_op[143:140]<=4'h7))) && ((u_dut.exe_stage_op[143:140]>=4'h1 && u_dut.exe_stage_op[143:140]<=4'h7) || u_dut.exe_stage_op[143:140]==4'h9)))[*0:$]
    ##1 (u_dut.exe_stage_op[143:140]==4'h0 && !u_dut.v_s_out_valid)
    ##1 (u_dut.exe_stage_op[143:140]==4'h0 && !u_dut.v_s_out_valid)
    ##1 (u_dut.exe_stage_op[143:140]==4'h0 && !u_dut.v_s_out_valid)
    ##1 (u_dut.exe_stage_op[143:140]==4'h9 && !u_dut.stall_req_from_fp &&
     !u_dut.fp_sram_stall_req && !u_dut.v_s_out_valid)
    ##1 (u_dut.exe_stage_op[143:140]==4'h9 &&
         u_dut.exe_stage_op[127:125]==$past(u_dut.exe_stage_op[127:125]) && !u_dut.v_s_out_valid)
    ##1 (u_dut.exe_stage_op[143:140]==4'h9 && !u_dut.v_s_out_valid)
    ##1 (u_dut.exe_stage_op[143:140]==4'h9 &&
         u_dut.exe_stage_op[127:125]==$past(u_dut.exe_stage_op[127:125]) && !u_dut.v_s_out_valid)
    ##1 (u_dut.exe_stage_op[143:140]==4'h4 && u_dut.exe_stage_op[124:122]!=3'd0 &&
         u_dut.exe_stage_op[130:128]==$past(u_dut.exe_stage_op[127:125],4) &&
         u_dut.exe_stage_op[127:125]==$past(u_dut.exe_stage_op[127:125],2) &&
         !u_dut.stall_req_from_fp && !u_dut.v_s_out_valid)
    ##1 (u_dut.exe_stage_op[143:140]==4'h0 && !u_dut.v_s_out_valid &&
         $stable(u_dut.exe_stage_op[130:128]) && $stable(u_dut.exe_stage_op[127:125]))[*6]
    ##1 (u_dut.exe_stage_op[143:140]==4'h9 && !u_dut.v_s_out_valid &&
         u_dut.exe_stage_op[127:125]==$past(u_dut.exe_stage_op[124:122],7))
    ##1 (u_dut.exe_stage_op[143:140]==4'h9 && !u_dut.v_s_out_valid &&
         u_dut.exe_stage_op[127:125]==$past(u_dut.exe_stage_op[127:125]))
    |=> (u_dut.fp_s_in==fp12_op_reference(3,$past(u_dut.fp_s_in,11),$past(u_dut.fp_s_in,9)));
  endproperty
  s_mul_fp__chip_result: assert property (relation_s_mul_fp__chip_result);

// s_exp_fp__chip_result; replaces: plena_isa_scalar.s_exp_fp__fp_destination;plena_isa_scalar_fp12.s_exp_fp__fp12_result
// Source: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#s_exp_fp
// Read A at t0/t1 (visible t2), B at t2/t3 (visible t4), issue at t4.
// Registered execution starts t5; result latency is 18 from there.
// Read rd at t24/t25; compare at t26.
// Source addresses remain stable during execution, needed by the EXP datapath.
  property relation_s_exp_fp__chip_result;
    @(posedge clk) disable iff (rst)
    ($past(rst) && ((u_dut.exe_stage_op[143:140]!=4'hb && u_dut.exe_stage_op[143:140]!=4'hc) && !((u_dut.stall_req_from_fp || $past((u_dut.exe_stage_op[143:140]>=4'h1 && u_dut.exe_stage_op[143:140]<=4'h7))) && ((u_dut.exe_stage_op[143:140]>=4'h1 && u_dut.exe_stage_op[143:140]<=4'h7) || u_dut.exe_stage_op[143:140]==4'h9))))
    ##1 ((u_dut.exe_stage_op[143:140]!=4'hb && u_dut.exe_stage_op[143:140]!=4'hc) && !((u_dut.stall_req_from_fp || $past((u_dut.exe_stage_op[143:140]>=4'h1 && u_dut.exe_stage_op[143:140]<=4'h7))) && ((u_dut.exe_stage_op[143:140]>=4'h1 && u_dut.exe_stage_op[143:140]<=4'h7) || u_dut.exe_stage_op[143:140]==4'h9)))[*0:$]
    ##1 (u_dut.exe_stage_op[143:140]==4'h0 && !u_dut.v_s_out_valid)
    ##1 (u_dut.exe_stage_op[143:140]==4'h0 && !u_dut.v_s_out_valid)
    ##1 (u_dut.exe_stage_op[143:140]==4'h0 && !u_dut.v_s_out_valid)
    ##1 (u_dut.exe_stage_op[143:140]==4'h9 && !u_dut.stall_req_from_fp &&
     !u_dut.fp_sram_stall_req && !u_dut.v_s_out_valid)
    ##1 (u_dut.exe_stage_op[143:140]==4'h9 &&
         u_dut.exe_stage_op[127:125]==$past(u_dut.exe_stage_op[127:125]) && !u_dut.v_s_out_valid)
    ##1 (u_dut.exe_stage_op[143:140]==4'h9 && !u_dut.v_s_out_valid)
    ##1 (u_dut.exe_stage_op[143:140]==4'h9 &&
         u_dut.exe_stage_op[127:125]==$past(u_dut.exe_stage_op[127:125]) && !u_dut.v_s_out_valid)
    ##1 (u_dut.exe_stage_op[143:140]==4'h5 && u_dut.exe_stage_op[124:122]!=3'd0 &&
         u_dut.exe_stage_op[130:128]==$past(u_dut.exe_stage_op[127:125],4) &&
         u_dut.exe_stage_op[127:125]==$past(u_dut.exe_stage_op[127:125],2) &&
         !u_dut.stall_req_from_fp && !u_dut.v_s_out_valid)
    ##1 (u_dut.exe_stage_op[143:140]==4'h0 && !u_dut.v_s_out_valid &&
         $stable(u_dut.exe_stage_op[130:128]) && $stable(u_dut.exe_stage_op[127:125]))[*19]
    ##1 (u_dut.exe_stage_op[143:140]==4'h9 && !u_dut.v_s_out_valid &&
         u_dut.exe_stage_op[127:125]==$past(u_dut.exe_stage_op[124:122],20))
    ##1 (u_dut.exe_stage_op[143:140]==4'h9 && !u_dut.v_s_out_valid &&
         u_dut.exe_stage_op[127:125]==$past(u_dut.exe_stage_op[127:125]))
    |=> (u_dut.fp_s_in==fp12_op_reference(4,$past(u_dut.fp_s_in,24),$past(u_dut.fp_s_in,22)));
  endproperty
  s_exp_fp__chip_result: assert property (relation_s_exp_fp__chip_result);

// s_reci_fp__chip_result; replaces: plena_isa_scalar.s_reci_fp__fp_destination;plena_isa_scalar_fp12.s_reci_fp__fp12_result
// Source: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#s_reci_fp
// Read A at t0/t1 (visible t2), B at t2/t3 (visible t4), issue at t4.
// Registered execution starts t5; result latency is 7 from there.
// Read rd at t13/t14; compare at t15.
// Source addresses remain stable during execution, needed by the EXP datapath.
  property relation_s_reci_fp__chip_result;
    @(posedge clk) disable iff (rst)
    ($past(rst) && ((u_dut.exe_stage_op[143:140]!=4'hb && u_dut.exe_stage_op[143:140]!=4'hc) && !((u_dut.stall_req_from_fp || $past((u_dut.exe_stage_op[143:140]>=4'h1 && u_dut.exe_stage_op[143:140]<=4'h7))) && ((u_dut.exe_stage_op[143:140]>=4'h1 && u_dut.exe_stage_op[143:140]<=4'h7) || u_dut.exe_stage_op[143:140]==4'h9))))
    ##1 ((u_dut.exe_stage_op[143:140]!=4'hb && u_dut.exe_stage_op[143:140]!=4'hc) && !((u_dut.stall_req_from_fp || $past((u_dut.exe_stage_op[143:140]>=4'h1 && u_dut.exe_stage_op[143:140]<=4'h7))) && ((u_dut.exe_stage_op[143:140]>=4'h1 && u_dut.exe_stage_op[143:140]<=4'h7) || u_dut.exe_stage_op[143:140]==4'h9)))[*0:$]
    ##1 (u_dut.exe_stage_op[143:140]==4'h0 && !u_dut.v_s_out_valid)
    ##1 (u_dut.exe_stage_op[143:140]==4'h0 && !u_dut.v_s_out_valid)
    ##1 (u_dut.exe_stage_op[143:140]==4'h0 && !u_dut.v_s_out_valid)
    ##1 (u_dut.exe_stage_op[143:140]==4'h9 && !u_dut.stall_req_from_fp &&
     !u_dut.fp_sram_stall_req && !u_dut.v_s_out_valid)
    ##1 (u_dut.exe_stage_op[143:140]==4'h9 &&
         u_dut.exe_stage_op[127:125]==$past(u_dut.exe_stage_op[127:125]) && !u_dut.v_s_out_valid)
    ##1 (u_dut.exe_stage_op[143:140]==4'h9 && !u_dut.v_s_out_valid)
    ##1 (u_dut.exe_stage_op[143:140]==4'h9 &&
         u_dut.exe_stage_op[127:125]==$past(u_dut.exe_stage_op[127:125]) && !u_dut.v_s_out_valid)
    ##1 (u_dut.exe_stage_op[143:140]==4'h6 && u_dut.exe_stage_op[124:122]!=3'd0 &&
         u_dut.exe_stage_op[130:128]==$past(u_dut.exe_stage_op[127:125],4) &&
         u_dut.exe_stage_op[127:125]==$past(u_dut.exe_stage_op[127:125],2) &&
         !u_dut.stall_req_from_fp && !u_dut.v_s_out_valid)
    ##1 (u_dut.exe_stage_op[143:140]==4'h0 && !u_dut.v_s_out_valid &&
         $stable(u_dut.exe_stage_op[130:128]) && $stable(u_dut.exe_stage_op[127:125]))[*8]
    ##1 (u_dut.exe_stage_op[143:140]==4'h9 && !u_dut.v_s_out_valid &&
         u_dut.exe_stage_op[127:125]==$past(u_dut.exe_stage_op[124:122],9))
    ##1 (u_dut.exe_stage_op[143:140]==4'h9 && !u_dut.v_s_out_valid &&
         u_dut.exe_stage_op[127:125]==$past(u_dut.exe_stage_op[127:125]))
    |=> (u_dut.fp_s_in==fp12_op_reference(5,$past(u_dut.fp_s_in,13),$past(u_dut.fp_s_in,11)));
  endproperty
  s_reci_fp__chip_result: assert property (relation_s_reci_fp__chip_result);

// s_sqrt_fp__chip_result; replaces: plena_isa_scalar.s_sqrt_fp__fp_destination;plena_isa_scalar_fp12.s_sqrt_fp__fp12_result
// Source: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#s_sqrt_fp
// Read A at t0/t1 (visible t2), B at t2/t3 (visible t4), issue at t4.
// Registered execution starts t5; result latency is 3 from there.
// Read rd at t9/t10; compare at t11.
// Source addresses remain stable during execution, needed by the EXP datapath.
  property relation_s_sqrt_fp__chip_result;
    @(posedge clk) disable iff (rst)
    ($past(rst) && ((u_dut.exe_stage_op[143:140]!=4'hb && u_dut.exe_stage_op[143:140]!=4'hc) && !((u_dut.stall_req_from_fp || $past((u_dut.exe_stage_op[143:140]>=4'h1 && u_dut.exe_stage_op[143:140]<=4'h7))) && ((u_dut.exe_stage_op[143:140]>=4'h1 && u_dut.exe_stage_op[143:140]<=4'h7) || u_dut.exe_stage_op[143:140]==4'h9))))
    ##1 ((u_dut.exe_stage_op[143:140]!=4'hb && u_dut.exe_stage_op[143:140]!=4'hc) && !((u_dut.stall_req_from_fp || $past((u_dut.exe_stage_op[143:140]>=4'h1 && u_dut.exe_stage_op[143:140]<=4'h7))) && ((u_dut.exe_stage_op[143:140]>=4'h1 && u_dut.exe_stage_op[143:140]<=4'h7) || u_dut.exe_stage_op[143:140]==4'h9)))[*0:$]
    ##1 (u_dut.exe_stage_op[143:140]==4'h0 && !u_dut.v_s_out_valid)
    ##1 (u_dut.exe_stage_op[143:140]==4'h0 && !u_dut.v_s_out_valid)
    ##1 (u_dut.exe_stage_op[143:140]==4'h0 && !u_dut.v_s_out_valid)
    ##1 (u_dut.exe_stage_op[143:140]==4'h9 && !u_dut.stall_req_from_fp &&
     !u_dut.fp_sram_stall_req && !u_dut.v_s_out_valid)
    ##1 (u_dut.exe_stage_op[143:140]==4'h9 &&
         u_dut.exe_stage_op[127:125]==$past(u_dut.exe_stage_op[127:125]) && !u_dut.v_s_out_valid)
    ##1 (u_dut.exe_stage_op[143:140]==4'h9 && !u_dut.v_s_out_valid)
    ##1 (u_dut.exe_stage_op[143:140]==4'h9 &&
         u_dut.exe_stage_op[127:125]==$past(u_dut.exe_stage_op[127:125]) && !u_dut.v_s_out_valid)
    ##1 (u_dut.exe_stage_op[143:140]==4'h7 && u_dut.exe_stage_op[124:122]!=3'd0 &&
         u_dut.exe_stage_op[130:128]==$past(u_dut.exe_stage_op[127:125],4) &&
         u_dut.exe_stage_op[127:125]==$past(u_dut.exe_stage_op[127:125],2) &&
         !u_dut.stall_req_from_fp && !u_dut.v_s_out_valid)
    ##1 (u_dut.exe_stage_op[143:140]==4'h0 && !u_dut.v_s_out_valid &&
         $stable(u_dut.exe_stage_op[130:128]) && $stable(u_dut.exe_stage_op[127:125]))[*4]
    ##1 (u_dut.exe_stage_op[143:140]==4'h9 && !u_dut.v_s_out_valid &&
         u_dut.exe_stage_op[127:125]==$past(u_dut.exe_stage_op[124:122],5))
    ##1 (u_dut.exe_stage_op[143:140]==4'h9 && !u_dut.v_s_out_valid &&
         u_dut.exe_stage_op[127:125]==$past(u_dut.exe_stage_op[127:125]))
    |=> (u_dut.fp_s_in==fp12_op_reference(7,$past(u_dut.fp_s_in,9),$past(u_dut.fp_s_in,7)));
  endproperty
  s_sqrt_fp__chip_result: assert property (relation_s_sqrt_fp__chip_result);

// Replaces the observable read-port-2 part of plena_isa_scalar.s_add_fp__fp_zero.
// ISA zero-register intent, exposed through LD_OUT_FP (the same observation route as above).
  property relation_fp0__chip_zero;
    @(posedge clk) disable iff (rst)
    (u_dut.exe_stage_op[143:140]==4'h9 && u_dut.exe_stage_op[127:125]==3'd0)
    ##1 (u_dut.exe_stage_op[143:140]==4'h9 && u_dut.exe_stage_op[127:125]==3'd0)
    |=> u_dut.fp_s_in==12'd0;
  endproperty
  fp0__chip_zero: assert property (relation_fp0__chip_zero);

// Replaces the observable combined effect of s_st_fp__fp_store_source and s_ld_fp__fp_load_writeback.
// Sources: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#s_st_fp and #s_ld_fp.
// Read source at t0/t1, observe at t2 and STORE; LOAD t4, read rd t6/t7, compare t8.
// This does not establish the value of the hidden physical SRAM address or request wire.
  property relation_s_st_ld_fp__chip_readback;
    @(posedge clk) disable iff (rst)
    (u_dut.exe_stage_op[143:140]==4'h0 && !u_dut.v_s_out_valid)
    ##1 (u_dut.exe_stage_op[143:140]==4'h0 && !u_dut.v_s_out_valid)
    ##1 (u_dut.exe_stage_op[143:140]==4'h0 && !u_dut.v_s_out_valid)
    ##1 (u_dut.exe_stage_op[143:140]==4'h9 && !u_dut.stall_req_from_fp &&
     !u_dut.fp_sram_stall_req && !u_dut.v_s_out_valid)
    ##1 (u_dut.exe_stage_op[143:140]==4'h9 && !u_dut.v_s_out_valid &&
         u_dut.exe_stage_op[127:125]==$past(u_dut.exe_stage_op[127:125]))
    ##1 (u_dut.exe_stage_op[143:140]==4'ha && !u_dut.v_s_out_valid &&
         u_dut.exe_stage_op[124:122]==$past(u_dut.exe_stage_op[127:125],2))
    ##1 (u_dut.exe_stage_op[143:140]==4'h0 && !u_dut.v_s_out_valid)
    ##1 (u_dut.exe_stage_op[143:140]==4'h8 && !u_dut.v_s_out_valid &&
         u_dut.exe_stage_op[82:74]==$past(u_dut.exe_stage_op[82:74],2) && u_dut.exe_stage_op[124:122]!=0)
    ##1 (u_dut.exe_stage_op[143:140]==4'h0 && !u_dut.v_s_out_valid)
    ##1 (u_dut.exe_stage_op[143:140]==4'h9 && !u_dut.v_s_out_valid &&
         u_dut.exe_stage_op[127:125]==$past(u_dut.exe_stage_op[124:122],2))
    ##1 (u_dut.exe_stage_op[143:140]==4'h9 && !u_dut.v_s_out_valid &&
         u_dut.exe_stage_op[127:125]==$past(u_dut.exe_stage_op[127:125]))
    |=> u_dut.fp_s_in==$past(u_dut.fp_s_in,6);
  endproperty
  s_st_ld_fp__chip_readback: assert property (relation_s_st_ld_fp__chip_readback);

// Related old rule: plena_isa_scalar.s_map_v_fp__copy_first_address.
// Source: https://aicrosssim.github.io/PLENA_Doc/isa_spec.html#s_map_v_fp
// Re-express the first-element copy effect, not equality of the hidden address wire.
// STORE a known readout at t2; MAP the same 9-bit address at t5; VLEN=8 completes at t15.
  property relation_s_map_v_fp__chip_first_element;
    @(posedge clk) disable iff (rst)
    (u_dut.exe_stage_op[143:140]==4'h0 && !u_dut.v_s_out_valid)
    ##1 (u_dut.exe_stage_op[143:140]==4'h0 && !u_dut.v_s_out_valid)
    ##1 (u_dut.exe_stage_op[143:140]==4'h0 && !u_dut.v_s_out_valid)
    ##1 (u_dut.exe_stage_op[143:140]==4'h9 && !u_dut.stall_req_from_fp &&
     !u_dut.fp_sram_stall_req && !u_dut.v_s_out_valid)
    ##1 (u_dut.exe_stage_op[143:140]==4'h9 && !u_dut.v_s_out_valid &&
         u_dut.exe_stage_op[127:125]==$past(u_dut.exe_stage_op[127:125]))
    ##1 (u_dut.exe_stage_op[143:140]==4'ha && !u_dut.v_s_out_valid &&
         u_dut.exe_stage_op[124:122]==$past(u_dut.exe_stage_op[127:125],2))
    ##1 (u_dut.exe_stage_op[143:140]==4'h0 && !u_dut.v_s_out_valid)[*2]
    ##1 (u_dut.exe_stage_op[143:140]==4'hd && !u_dut.v_s_out_valid &&
         u_dut.exe_stage_op[82:74]==$past(u_dut.exe_stage_op[82:74],3))
    ##1 (u_dut.exe_stage_op[143:140]==4'h0 && !u_dut.v_s_out_valid)[*9]
    |=> (u_dut.s_map_v_valid && u_dut.fp_s_vector_out[11:0]==$past(u_dut.fp_s_in,13));
  endproperty
  s_map_v_fp__chip_first_element: assert property (relation_s_map_v_fp__chip_first_element);

  reset_contract_power_on: assume property (@(posedge clk) rst);
endmodule
