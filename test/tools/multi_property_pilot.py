#!/usr/bin/env python3
"""Compare separate and joint assertions on the attributed ROM regression.

This is an orchestration feasibility check, not a paper measurement or an
estimate of benchmark speedup. The wrong-constant assertion is a named control.
"""
import csv
import os
from pathlib import Path
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[2]
OUT = Path(sys.argv[1]).resolve()
OUT.mkdir(parents=True, exist_ok=True)
OSS = Path.home() / '.local/oss-cad-suite/bin'
env = dict(os.environ, PATH=str(OSS) + ':' + os.environ.get('PATH', ''))
predicates = {
    'p0': "addr != 0 || decoded == 16'h0001",
    'p1': "addr != 1 || decoded == 16'h0023",
    'wrong_constant': "addr != 0 || decoded == 16'h0000",
}
cases = [('p0', ['p0'], 'PASS'), ('p1', ['p1'], 'PASS'),
         ('wrong', ['wrong_constant'], 'FAIL'),
         ('joint_good', ['p0', 'p1'], 'PASS'),
         ('joint_mixed', ['p0', 'p1', 'wrong_constant'], 'FAIL')]
rows = []
for name, labels, expected in cases:
    directory = OUT / name
    directory.mkdir(exist_ok=True)
    wrapper = ('module check(input clk, input [2:0] addr);\n'
               'wire [15:0] decoded;\n'
               "rom_model dut(.clk(clk),.addr(addr),.other_addr(3'b0),"
               ".write_en(1'b0),.data(8'b0),.decoded(decoded));\n")
    for label in labels:
        wrapper += f'always @* {label}: assert ({predicates[label]});\n'
    wrapper += 'endmodule\n'
    (directory / 'top.sv').write_text(wrapper)
    (directory / 'test.sby').write_text(
        '[options]\nmode prove\ndepth 5\ntimeout 120\n\n'
        '[engines]\nsmtbmc boolector\n\n[script]\n'
        'read_verilog -sv -formal rom_model.sv top.sv\n'
        'prep -top check -flatten\nmemory_map -rom-only -keepdc\nopt_clean\n\n'
        f'[files]\n{ROOT / "test/corpora/rom-model/rom_model.sv"}\ntop.sv\n')
    start = time.monotonic()
    with (directory / 'run.log').open('w') as log:
        subprocess.run(['sby', '-f', 'test.sby'], cwd=directory, env=env,
                       stdout=log, stderr=subprocess.STDOUT, timeout=150)
    elapsed = time.monotonic() - start
    status = (directory / 'test/status').read_text().split()[0]
    assert status == expected, (name, status, expected)
    rows.append(dict(case=name, assertions=','.join(labels), status=status,
                     wall_s=f'{elapsed:.6f}'))
with (OUT / 'results.csv').open('w') as stream:
    writer = csv.DictWriter(stream, fieldnames=rows[0].keys())
    writer.writeheader()
    writer.writerows(rows)
print('PASS: separate p0/p1 prove; one joint failure does not answer both unaffected assertions.')
print('Keep independent measured Jobs; group source preparation by module.')
