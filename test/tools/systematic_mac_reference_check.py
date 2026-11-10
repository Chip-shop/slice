#!/usr/bin/env python3
"""Compare every expanded vector result formula with the old independent oracle.

All real input-packet positions are populated differently. Exercise full
128-bit results, both instruction forms, rounding modes and boundary/random
operands. This checks authoring, not a correctness proof of the MAC hardware.
"""
import os
import re
import subprocess
from pathlib import Path
from spec_authoring import ROOT, properties

OUT = ROOT / 'experiment/systematic-1103/audit/mac-reference'
OUT.mkdir(parents=True, exist_ok=True)
old = (ROOT / 'benchmark/coral-npu/spec/rvvcore_spec.sv').read_text()
functions = old[old.index('  function automatic [63:0] cf_round'):old.index('  // rule: RVV.result.vadd.e8')]
codes = dict(vmulhu=36, vmul=37, vmulhsu=38, vmulh=39, vmadd=41, vnmsub=43, vmacc=45, vnmsac=47, vsmul=39)
tb = ['module systematic_reference_check;', functions,
      'reg [811:0] packet; integer sample, form, rounding, lane, word; integer count=0;',
      "reg [31:0] prng=32'h38fe1785;",
      'task random_word; begin prng=prng^(prng<<13); prng=prng^(prng>>17); prng=prng^(prng<<5); end endtask']
rules = []
for view in ('shared', 'ports', 'backend'):
    path = ROOT / f'benchmark/coral-npu/spec/systematic/coral_sys_mac_{view}_spec.sv'
    for label, role, body in properties(path):
        if role != 'assert' or not label.startswith('rvv_rules_result_'):
            continue
        op, width, lane, position = re.fullmatch(r'rvv_rules_result_(\w+)_e(8|16|32)_l([01])_p([01])', label).groups()
        width, lane, position = int(width), int(lane), int(position)
        output = re.search(r'(?:res_ex2rob|u_dut.res_mul)\[(\d+):(\d+)\]==\$past\(', body)
        assert output and (int(output[1]), int(output[2])) == (144 + 148 * lane, 17 + 148 * lane)
        expression = body.split('$past(', 1)[1]
        assert expression.endswith(')')
        expression = expression[:-1]
        for name in ('u_dut.mac_uop', 'mac_uop_rs2ex', 'u_dut.uop_rs2mul'):
            expression = expression.replace(name, 'packet')
        assert 'u_dut' not in expression
        name = view + '_' + label
        tb.append(f'wire [127:0] {name} = {expression};')
        p = 406 * position
        oracle = (f"cf_rvv_result{width}(6'd{codes[op]},packet[{p+396}:{p+394}],"
                  f"packet[{p+261}:{p+134}],packet[{p+391}:{p+264}],packet[{p+129}:{p+2}],packet[{p+393}:{p+392}])")
        rules.append((name, op, oracle))
assert len(rules) == 216
tb += ['initial begin', 'for(sample=0;sample<64;sample=sample+1) begin',
       "packet='0;",
       'for(lane=0;lane<2;lane=lane+1) for(word=0;word<4;word=word+1) begin',
       'random_word(); packet[lane*406+134+word*32 +:32]=prng;',
       'random_word(); packet[lane*406+264+word*32 +:32]=prng;',
       'random_word(); packet[lane*406+2+word*32 +:32]=prng; end',
       # Keep the two packets distinguishable even in the corner samples.
       "if(sample==0) begin packet[261:134]=0;packet[667:540]='1;end",
       "if(sample==1) begin packet[261:134]={16{8'h80}};packet[391:264]={16{8'h80}};end",
       "if(sample==2) begin packet[667:540]={8{16'h8000}};packet[797:670]={8{16'h8000}};end",
       "if(sample==3) begin packet[261:134]={4{32'h80000000}};packet[391:264]={4{32'h80000000}};end",
       'for(form=0;form<2;form=form+1) for(rounding=0;rounding<4;rounding=rounding+1) begin',
       'packet[393:392]=rounding;packet[799:798]=rounding;',
       "packet[396:394]=form==0?3'd2:3'd6;packet[802:800]=form==0?3'd2:3'd6; #1;"]
for name, op, oracle in rules:
    if op != 'vsmul':
        tb.append(f'if({name} !== {oracle}) $fatal(1,"{name} sample=%0d form=%0d",sample,form); count=count+1;')
tb += ["packet[396:394]=form==0?3'd0:3'd4;packet[802:800]=form==0?3'd0:3'd4; #1;"]
for name, op, oracle in rules:
    if op == 'vsmul':
        tb.append(f'if({name} !== {oracle}) $fatal(1,"{name} sample=%0d form=%0d",sample,form); count=count+1;')
tb += ['end end $display("PASS %0d full-vector comparisons across 216 formulas", count); $finish; end endmodule']
(OUT / 'reference.sv').write_text('\n'.join(tb) + '\n')
bins = Path.home() / '.local/oss-cad-suite/bin'
env = dict(os.environ, PATH=str(bins) + ':' + os.environ.get('PATH', ''))
with (OUT / 'compile.log').open('w') as log:
    subprocess.run([str(bins / 'iverilog'), '-g2012', '-s', 'systematic_reference_check',
                    '-o', str(OUT / 'reference.vvp'), str(OUT / 'reference.sv')],
                   stdout=log, stderr=log, env=env, check=True)
r = subprocess.run([str(bins / 'vvp'), str(OUT / 'reference.vvp')], capture_output=True, text=True, env=env)
(OUT / 'result.txt').write_text(r.stdout + r.stderr)
print(r.stdout, end='')
r.check_returncode()
