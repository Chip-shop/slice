#!/usr/bin/env python3
"""Exercise pinned full-netlist instance closures, without resynthesizing RTL."""
from pathlib import Path
import argparse,re,subprocess,pyslang
R=Path(__file__).resolve().parents[2]
p=argparse.ArgumentParser();p.add_argument('--plena-study',type=Path,required=True);a=p.parse_args();study=a.plena_study.resolve()
out=R/'experiment/plena-spec-results-20261101/terra';out.mkdir(parents=True,exist_ok=True)
args=(f'--top plena_spec -I{study}/rtl/compat -I{study}/rtl/src/definitions -I{study}/rtl/src/memory/HBM/TileLink_Lib {study}/netlist/tl_pkg.sv {study}/netlist/design.v {R}/benchmark/PLENA_full/spec/plena_current_spec.sv')
d=pyslang.Driver();d.addStandardArgs();assert d.parseCommandLine('--timescale=1ns/1ps --single-unit --allow-use-before-declare --allow-dup-initial-drivers '+args);assert d.processOptions() and d.parseAllSources();c=d.createCompilation(); selected={}
def walk(inst):
 for m in inst.body:
  if isinstance(m,pyslang.InstanceSymbol):
   n=m.definition.name
   if n.startswith('fp_prefix_scan_syn$plena.vector_machine_init.prefix_scan_unit'):selected['prefix']=m
   if n.startswith('mxint_default_pe$plena.matrix_machine_init') and '.g_mini[0].mini.pe_row[0].pe_col[0].pe' in n:selected['pe']=m
   walk(m)
walk(c.getRoot().topInstances[0]);assert set(selected)=={'prefix','pe'}
names=set()
def closure(inst):
 names.add(inst.definition.name)
 for m in inst.body:
  if isinstance(m,pyslang.InstanceSymbol):closure(m)
for i in selected.values():closure(i)
full=(study/'netlist/design.v').read_text();mods={m[1].lstrip('\\'):m[0] for m in re.finditer(r'(?ms)^module\s+(\S+).*?^endmodule',full)}
(out/'dut.v').write_text('\n'.join(mods[n] for n in sorted(names)))
tb=f'''module tb;
reg clk=0;always #5 clk=~clk;reg rst=1,rstpe=1,pv=0,tv=0,lv=0;reg [95:0] vin=0;wire [95:0] vout;wire pout;reg [7:0] a=0,b=0;wire [17:0] result;wire done;
\\{selected['prefix'].definition.name} pre(.clk(clk),.rst(rst),.vin(vin),.vout(vout),.in_valid(pv),.out_valid(pout));
\\{selected['pe'].definition.name} pe(.clk(clk),.rst(rstpe),.in_top_element(a),.in_left_element(b),.in_top_scale(8'd127),.in_left_scale(8'd127),.in_top_valid(tv),.in_left_valid(lv),.out_int(result),.out_valid(done));
integer j,k;integer sum;reg [11:0] history[0:511];reg vhist[0:511];
initial begin repeat(2) @(negedge clk);rst=0;rstpe=0;sum=0;
for(j=0;j<500;j=j+1) begin
 pv=(j%5!=0);vin={{$random,$random,$random}};history[j]=vin[11:0];vhist[j]=pv;
 rstpe=(j%8==7);tv=(j%8<4);lv=tv;a=$random;b=$random;
 if(j%8==0) sum=0;
 if(tv) sum=sum+$signed(a)*$signed(b);
 @(posedge clk);#1;
 if(j>=3 && pout!==vhist[j-3]) $fatal(1,"prefix valid %d",j);
 if(j>=3 && vhist[j-3] && vout[11:0]!==history[j-3]) $fatal(1,"prefix lane0 %d",j);
 if(j%8==4 && (done!==1'b1 || $signed(result)!==sum)) $fatal(1,"dot cycle %d got %d expected %d valid %b",j,$signed(result),sum,done);
 @(negedge clk);
end
$display("PASS 62 signed four-product batches and 500 prefix lane-zero cycles");$finish;end endmodule
'''
(out/'tb.sv').write_text(tb);bins=Path.home()/'.local/oss-cad-suite/bin';q=subprocess.run([str(bins/'iverilog'),'-g2012','-s','tb','-o','sim.vvp','tb.sv','dut.v'],cwd=out,capture_output=True,text=True);(out/'compile.txt').write_text(q.stdout+q.stderr)
if q.returncode:raise SystemExit(q.stderr[:3000])
q=subprocess.run([str(bins/'vvp'),'sim.vvp'],cwd=out,capture_output=True,text=True);(out/'result.txt').write_text(q.stdout+q.stderr);print(q.stdout)
if q.returncode: raise SystemExit(q.returncode)
prefix_tb=f'''module tb;
reg clk=0; always #5 clk=~clk;reg rst=1,iv=0;reg [95:0] vin=0;wire [95:0] vout;wire ov;
\\{selected['prefix'].definition.name} pre(.clk(clk),.rst(rst),.vin(vin),.vout(vout),.in_valid(iv),.out_valid(ov));
reg [95:0] expq[0:399], inq[0:399];reg vq[0:399];integer j,k,n,sum,transactions,mismatches,valid_checks;reg [11:0] expected_lane;
function [11:0] enc(input integer x); integer p,exp;begin if(x==0) enc=0;else begin p=0;while ((1 << (p+1))<=x) p=p+1;exp=31+p;enc=(exp<<5)|((x-(1<<p))<<(5-p));end end endfunction
initial begin transactions=0;mismatches=0;valid_checks=0;for(j=0;j<400;j=j+1)vq[j]=0;
repeat(2) @(negedge clk);
for(j=0;j<320;j=j+1) begin
 rst=(j%89==0);iv=(j%4!=1);sum=0;vin=0;expq[j]=0;
 for(k=0;k<8;k=k+1) begin n=($random & 7);vin[k*12 +: 12]=enc(n);sum=sum+n;expq[j][k*12 +: 12]=enc(sum);end
 inq[j]=vin;vq[j]=iv && !rst;if(rst) for(k=0;k<4;k=k+1) if(j>=k) vq[j-k]=0;
 @(posedge clk);#1;
 if(j>=3) begin
  valid_checks=valid_checks+1;
  if(ov!==vq[j-3]) $fatal(1,"valid mismatch cycle %0d",j);
  if(vq[j-3]) begin transactions=transactions+1;
   for(k=0;k<8;k=k+1) if(vout[k*12 +: 12] !== expq[j-3][k*12 +: 12]) begin
    mismatches=mismatches+1;
    if(mismatches<=8) $display("MISMATCH cycle=%0d lane=%0d input=%h expected=%h actual=%h",j,k,inq[j-3],expq[j-3][k*12 +: 12],vout[k*12 +: 12]);
   end
  end
 end
 @(negedge clk);
end
$display("prefix transactions=%0d valid_checks=%0d lane_mismatches=%0d",transactions,valid_checks,mismatches);
if(transactions<100 || mismatches==0) $fatal(1,"unexpected scope or no mismatch");$finish;end endmodule
'''
(out/'prefix_tb.sv').write_text(prefix_tb)
q=subprocess.run([str(bins/'iverilog'),'-g2012','-s','tb','-o','prefix.vvp','prefix_tb.sv','dut.v'],cwd=out,capture_output=True,text=True);(out/'prefix_compile.txt').write_text(q.stdout+q.stderr)
if q.returncode:raise SystemExit(q.stderr[:3000])
q=subprocess.run([str(bins/'vvp'),'prefix.vvp'],cwd=out,capture_output=True,text=True);(out/'prefix_result.txt').write_text(q.stdout+q.stderr);print(q.stdout);raise SystemExit(q.returncode)

