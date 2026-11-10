#!/usr/bin/env python3
"""Compare the authored inline MAC expressions with the original SV reference.

Development test only: uses the original functions as an independent oracle,
all supported instruction forms and rounding modes, boundary and random data.
No hardware-correctness verdict is inferred from this authoring check.
"""
import os
from pathlib import Path
import re
import shutil
import subprocess

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / 'experiment/coral-source-scope-20261103/mac-reference'
OUT.mkdir(parents=True, exist_ok=True)
old = (ROOT / 'benchmark/coral-npu/spec/rvvcore_spec.sv').read_text()
new = (ROOT / 'benchmark/coral-npu/spec/assumption-propagation/coral_assume_mulmac_spec.sv').read_text()
functions = old[old.index('  function automatic [63:0] cf_round'):old.index('  // rule: RVV.result.vadd.e8')]
entries = re.findall(r'\b(rvv_rules_result_\w+)\s*:\s*assert\s+property\s*(.*?);', new, re.S)
assert len(entries) == 27
codes = dict(vmulhu=36, vmul=37, vmulhsu=38, vmulh=39, vmadd=41, vnmsub=43, vmacc=45, vnmsac=47, vsmul=39)
tb = ['module reference_check;', functions,
      'reg [127:0] mac_uop_vs2_data, mac_uop_vs1_data, mac_uop_vs3_data;',
      'reg [2:0] mac_uop_funct3; reg [1:0] mac_uop_xrm;',
      'integer sample, form, rounding, word; integer count=0; reg [31:0] prng=32\'h1ad0beef;',
      'task random_word; begin prng=prng^(prng<<13); prng=prng^(prng>>17); prng=prng^(prng<<5); end endtask']
# Pack the oracle operands according to assignments in the real MAC RTL,
# independently of the author's parent-field replacement table.
net = (ROOT/'benchmark/coral-npu/netlist/design.v').read_text()
start = net.index('module \\rvv_backend_mac_unit$RvvCore.backend.u_mulmac.INST_MAC[0].u_mac ')
block = net[start:net.index('\nendmodule', start)]
tb.append('wire [811:0] mac_uop;')
for field in ('mac_uop_vs1_data', 'mac_uop_vs2_data', 'mac_uop_vs3_data', 'mac_uop_funct3', 'mac_uop_xrm'):
    binding = re.search(r'assign ' + field + r' = rs2mac_uop_data(\[\d+:\d+\]);', block)
    assert binding, field
    tb.append(f'assign mac_uop{binding[1]} = {field};')
for label, body in entries:
    expr = body.split('$past(', 1)[1]
    assert expr.endswith('))')
    expr = expr[:-2].replace('u_dut.mac_uop', 'mac_uop')
    assert 'u_dut' not in expr and 'cf_' not in expr
    tb.append(f'wire [127:0] {label} = {expr};')
tb += ['initial begin', 'for(sample=0; sample<512; sample=sample+1) begin',
       'for(word=0; word<4; word=word+1) begin',
       'random_word(); mac_uop_vs2_data[word*32 +:32]=prng;',
       'random_word(); mac_uop_vs1_data[word*32 +:32]=prng;',
       'random_word(); mac_uop_vs3_data[word*32 +:32]=prng; end',
       "case(sample) 0:begin mac_uop_vs2_data=0;mac_uop_vs1_data=0;end",
       "1:begin mac_uop_vs2_data='1;mac_uop_vs1_data='1;end",
       "2:begin mac_uop_vs2_data={16{8'h80}};mac_uop_vs1_data={16{8'h80}};end",
       "3:begin mac_uop_vs2_data={8{16'h8000}};mac_uop_vs1_data={8{16'h8000}};end",
       "4:begin mac_uop_vs2_data={4{32'h80000000}};mac_uop_vs1_data={4{32'h80000000}};end",
       "5:begin mac_uop_vs2_data={16{8'h7f}};mac_uop_vs1_data='1;end",
       "6:begin mac_uop_vs2_data={8{16'h7fff}};mac_uop_vs1_data='1;end",
       "7:begin mac_uop_vs2_data={4{32'h7fffffff}};mac_uop_vs1_data='1;end endcase",
       'for(form=0;form<2;form=form+1) for(rounding=0;rounding<4;rounding=rounding+1) begin',
       'mac_uop_xrm=rounding; mac_uop_funct3=form==0?2:6; #1;']
for label, _ in entries:
    op, width = re.fullmatch(r'rvv_rules_result_(\w+)_e(8|16|32)', label).groups()
    if op == 'vsmul': continue
    reference = f"cf_rvv_result{width}(6'd{codes[op]},mac_uop_funct3,mac_uop_vs2_data,mac_uop_vs1_data,mac_uop_vs3_data,mac_uop_xrm)"
    tb.append(f'if({label} !== {reference}) $fatal(1,"{label} sample=%0d form=%0d",sample,form); count=count+1;')
tb += ['mac_uop_funct3=form==0?0:4; #1;']
for width in (8, 16, 32):
    label = f'rvv_rules_result_vsmul_e{width}'
    tb.append(f'if({label} !== cf_rvv_result{width}(6\'d39,mac_uop_funct3,mac_uop_vs2_data,mac_uop_vs1_data,mac_uop_vs3_data,mac_uop_xrm)) $fatal(1,"{label} sample=%0d",sample); count=count+1;')
tb += ['end end $display("PASS: %0d original-reference comparisons; 27 rules, both forms, all rounding modes",count); $finish; end endmodule']
(OUT / 'reference.sv').write_text('\n'.join(tb) + '\n')
bins = Path.home() / '.local/oss-cad-suite/bin'
env = dict(os.environ, PATH=str(bins) + ':' + os.environ.get('PATH', ''))
with (OUT / 'compile.log').open('w') as log:
    subprocess.run([shutil.which('iverilog', path=env['PATH']), '-g2012', '-s', 'reference_check', '-o', str(OUT/'reference.vvp'), str(OUT/'reference.sv')], env=env, stdout=log, stderr=log, check=True)
r = subprocess.run([str(bins/'vvp'), str(OUT/'reference.vvp')], env=env, text=True, capture_output=True)
(OUT / 'result.txt').write_text(r.stdout + r.stderr)
print(r.stdout, end='')
r.check_returncode()
