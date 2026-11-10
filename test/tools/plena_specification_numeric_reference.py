#!/usr/bin/env python3
"""Check FP12 source equations on extracted actual-instance netlist closures.

No default-parameter resynthesis and no solver. Uses pyslang and Icarus.
"""
from pathlib import Path
import re, subprocess, sys, pyslang
ROOT=Path(__file__).resolve().parents[2]
import argparse
parser=argparse.ArgumentParser(description="Simulate actual FP12 netlist subtrees against specification equations; no formal solver.")
parser.add_argument('--plena-study',type=Path,required=True)
parser.add_argument('--output',type=Path,default=ROOT/'experiment/specification-coverage-20261101')
a=parser.parse_args();study=a.plena_study.resolve();OUT=a.output.resolve()
if not OUT.is_relative_to(ROOT/'experiment'):parser.error('output must be under veval/experiment/')
OUT.mkdir(parents=True,exist_ok=True)
args=(f'--top plena_spec -I{study}/rtl/compat -I{study}/rtl/src/definitions '
      f'-I{study}/rtl/src/memory/HBM/TileLink_Lib {study}/netlist/tl_pkg.sv '
      f'{study}/netlist/design.v {ROOT}/benchmark/PLENA_full/spec/plena_current_spec.sv')
d=pyslang.Driver();d.addStandardArgs();d.parseCommandLine('--timescale=1ns/1ps --single-unit --allow-use-before-declare --allow-dup-initial-drivers '+args);d.processOptions();d.parseAllSources();c=d.createCompilation()
selected={}
def walk(inst):
 for m in inst.body:
  if isinstance(m,pyslang.InstanceSymbol):
   family=m.definition.name.split('$')[0]
   if family in ('fp_cp_mult','fp_cp_adder','fp_cp_sqrt') and family not in selected:selected[family]=m
   walk(m)
walk(c.getRoot().topInstances[0])
allmodules={}
full=(study/'netlist/design.v').read_text()
for match in re.finditer(r'(?ms)^module\s+(\S+).*?^endmodule',full):allmodules[match[1].lstrip('\\')]=match[0]
def closure(inst,names):
 names.add(inst.definition.name)
 for m in inst.body:
  if isinstance(m,pyslang.InstanceSymbol):closure(m,names)
names=set()
for i in selected.values():closure(i,names)
folder=OUT/'plena-numeric-check';folder.mkdir(exist_ok=True)
(folder/'dut.v').write_text('\n'.join(allmodules[n] for n in sorted(names)))
func='\n'.join(re.findall(r'  function automatic.*?  endfunction',(ROOT/'benchmark/PLENA_full/spec/plena_current_spec.sv').read_text(),re.S))
tb='''module tb;
reg clk=0;always #5 clk=~clk;reg rst=1,valid=0;
reg [11:0] a,b,ma,mb,x;wire [11:0] add,mul,sqr;wire av,mv;
'''+func+f'''
\\{selected['fp_cp_adder'].definition.name} dadd(.clk(clk),.rst(rst),.data_in_valid(valid),.data_a(a),.data_b(b),.data_out(add),.data_out_valid(av));
\\{selected['fp_cp_mult'].definition.name} dmul(.clk(clk),.rst(rst),.data_in_valid(valid),.data_a(ma),.data_b(mb),.data_out(mul),.data_out_valid(mv));
\\{selected['fp_cp_sqrt'].definition.name} dsqrt(.data_in(x),.data_out(sqr));
'''+'''
reg [11:0] addexp[0:4103],mulexp[0:4103];integer i,errors_add,errors_mul,errors_sqrt;
initial begin
 errors_add=0;errors_mul=0;errors_sqrt=0;a=0;b=0;ma=0;mb=0;x=0;
 repeat(2) @(negedge clk);rst=0;
 for(i=0;i<4102;i=i+1) begin
  valid=(i<4096);
  a={i[0],6'd31,i[5:1]};b={i[6],6'd31,i[11:7]};
  ma={i[0],6'd31,i[5:1]};mb={i[6],6'd31,i[11:7]};x=i[11:0];
  addexp[i]=cf_fp12_equal_exp_add(a,b);mulexp[i]=cf_fp12_mul(ma,mb);
  #1;
  if(i<4096 && sqr!==cf_fp12_sqrt(x)) begin
    if(errors_sqrt<5) $display("sqrt mismatch x=%h got=%h want=%h",x,sqr,cf_fp12_sqrt(x));errors_sqrt=errors_sqrt+1;
  end
  @(posedge clk);#1;
  if(i>=5 && i<4101 && (av!==1'b1 || add!==addexp[i-5])) begin
    if(errors_add<5) $display("add mismatch i=%d got=%h want=%h valid=%b",i,add,addexp[i-5],av);errors_add=errors_add+1;
  end
  if(i>=3 && i<4099 && (mv!==1'b1 || mul!==mulexp[i-3])) begin
    if(errors_mul<5) $display("mul mismatch i=%d got=%h want=%h valid=%b",i,mul,mulexp[i-3],mv);errors_mul=errors_mul+1;
  end
  @(negedge clk);
 end
 $display("4096 sqrt encodings; 4096 add sign/mantissa pairs; 4096 mul sign/mantissa pairs");
 $display("Disagreements: sqrt=%0d add=%0d mul=%0d",errors_sqrt,errors_add,errors_mul);
 if(errors_sqrt+errors_add+errors_mul!=0) $fatal(1,"Numerical reference or RTL mismatch; inspect result.txt");
 $finish;
end
endmodule
'''
(folder/'tb.sv').write_text(tb)
binpath=Path.home()/'.local/oss-cad-suite/bin'
compile=subprocess.run([str(binpath/'iverilog'),'-g2012','-s','tb','-o','test.vvp','tb.sv','dut.v'],cwd=folder,capture_output=True,text=True)
(folder/'compile.txt').write_text(compile.stdout+compile.stderr)
if compile.returncode:print(compile.stderr[:2000]);sys.exit(compile.returncode)
r=subprocess.run([str(binpath/'vvp'),'test.vvp'],cwd=folder,capture_output=True,text=True)
(folder/'result.txt').write_text(r.stdout+r.stderr);print(r.stdout);sys.exit(r.returncode)
