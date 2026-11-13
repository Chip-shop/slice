#!/usr/bin/env python3
"""Real PLENA mux-function regression; assertions checked independently by SAT."""
import argparse
import json
import os
import shutil
import sys
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
p = argparse.ArgumentParser()
p.add_argument('--build', required=True)
p.add_argument('--out', required=True)
a = p.parse_args()
build, out = Path(a.build).resolve(), Path(a.out).resolve()
assert out.is_relative_to(ROOT / 'experiment')
out.mkdir(parents=True, exist_ok=True)
yosys = Path(os.environ.get('YOSYS') or (shutil.which('yosys') if sys.platform == 'darwin' else None) or Path.home() / '.local/oss-cad-suite/bin/yosys')
plugin = build / 'consflow_relations.so'
fixture = ROOT / 'test/corpora/proc-feedback/plena-tl-master.v'
help_output = subprocess.run([str(yosys), '-Q', '-T', '-p', 'help write_rtlil'], capture_output=True, text=True, check=True).stdout
rtlil_options = '-readable' if '-readable' in help_output else ''

def run(name, commands, expected=0):
    r = subprocess.run([str(yosys), '-Q', '-T', '-m', str(plugin), '-p', commands],
                       cwd=ROOT, capture_output=True, text=True, timeout=30)
    (out / (name + '.log')).write_text(r.stdout + r.stderr)
    assert r.returncode == expected, (name, r.returncode, r.stdout[-1800:], r.stderr)
    return r.stdout

top = 'tl_master$plena.hbm_interface_init.matrix_hbm_controller_init.scale_master'
run('original', f'read_verilog -sv {fixture}; consflow_proc; write_rtlil {rtlil_options} {out}/original.il; '
    f'prep -top {top}; consflow_relations {out}/relations.json; scc -expect 0')
ir = (out / 'original.il').read_text()
assert len(re.findall(r'^  cell \$adff ', ir, re.M)) == 7
assert len(re.findall(r'^  cell \$dff ', ir, re.M)) == 1
assert not re.search(r'^  cell \$.*latch', ir, re.M)
receipt = json.loads((out / 'relations.json').read_text())
assert receipt['scc_zero'] and receipt['no_added_temporal_state_or_init']

# Extract the emitted three-bit mux function verbatim. For one-hot-or-zero
# selectors its independent truth table is: 00 -> a, 01 -> b[2:0],
# 10 -> b[5:3]. The conflicting 11 selector is deliberately not specified.
function = re.search(r'  function \[2:0\] _263_;.*?  endfunction',
                     fixture.read_text(), re.S).group()
for name, code, expected in [('valid', function, 0),
    ('wrong-branch', function.replace('_263_ = b[5:3];', '_263_ = b[2:0];'), 1)]:
    source = out / (name + '.v')
    source.write_text('module check(input [2:0] a, input [5:0] b, input [1:0] s);\n' +
        code + '\nwire [2:0] y = _263_(a,b,s);\n' +
        'always @* begin assume(s != 3); assert(y == (s == 1 ? b[2:0] : s == 2 ? b[5:3] : a)); end\nendmodule\n')
    log = run(name, f'read_verilog -formal {source}; consflow_proc; prep -top check; '
        'chformal -lower; sat -verify -prove-asserts -set-assumes', expected)
    assert re.search(r'preserved [1-9][0-9]* total mux-function bits', log)

# Removing the default makes the function non-total: the specialized pass
# must decline it, leaving the upstream process rules in charge.
source = out / 'partial.v'
source.write_text('module check(input [2:0] a, input [5:0] b, input [1:0] s, output [2:0] y);\n' +
    function.replace('      default:\n        _263_ = a;\n', '') +
    '\nassign y = _263_(a,b,s);\nendmodule\n')
log = run('partial', f'read_verilog {source}; consflow_proc; stat')
assert 'preserved 0 total mux-function bits' in log
print('PASS: original 8 registers, no added latch, cycle equations, mux truth table, false variant, incomplete-function fallback')
