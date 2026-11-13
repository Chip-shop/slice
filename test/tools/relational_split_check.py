#!/usr/bin/env python3
"""Check PLENA address slices against independent same-frame SAT answers."""
import argparse
import json
import os
import shutil
import sys
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[2]
p = argparse.ArgumentParser()
p.add_argument('--build', required=True)
p.add_argument('--out', required=True)
a = p.parse_args()
out = Path(a.out).resolve()
out.mkdir(parents=True, exist_ok=True)
yosys = Path(os.environ.get('YOSYS') or (shutil.which('yosys') if sys.platform == 'darwin' else None) or Path.home() / '.local/oss-cad-suite/bin/yosys')
plugin = Path(a.build).resolve() / 'consflow_relations.so'
fixture = ROOT / 'test/corpora/relational-mux/plena-address-feedback.v'
# Independent answers: WRITE selects _040_; READ with _032_ selects _035_.
# With idle selectors the bus remains unconstrained, not implicitly zero.
checks = [
    ('write', "assume(state == 2); assert(q[0] == d[0]); assert(q[1] == d[1]); assert(q[127:2] == d[127:2]);", True),
    ('read', "assume(state == 1 && take); assert(q[0] == d[0]); assert(q[1] == d[1]); assert(q[127:2] == d[127:2]);", True),
    ('wrong-bit', "assume(state == 2); assert(q[0] != d[0]); assert(q[1] == d[1]); assert(q[127:2] == d[127:2]);", False),
    ('idle-free', "assume(state == 0); assert(q[0] == 0); assert(q[1] == 0); assert(q[127:2] == 0);", False),
]
for name, body, expected in checks:
    case = out / name
    case.mkdir(exist_ok=True)
    top = case / 'top.v'
    top.write_text('module check(input [1:0] state, input ready,take, input [127:0] d,e);\n'
        'wire [127:0] q; plena_address_feedback u(state,ready,take,d,e,d,q);\n'
        'always @* begin ' + body + ' end\nendmodule\n')
    for native in (False, True):
        stem = 'native' if native else 'original'
        receipt = case / 'relations.json'
        script = (f'read_verilog -formal {fixture} {top}; consflow_proc; prep -top check -flatten; '
                  + (f'consflow_relations {receipt}; scc -expect 0; ' if native else '')
                  + 'chformal -lower; sat -verify -prove-asserts -set-assumes')
        r = subprocess.run([str(yosys), '-Q', '-T', '-m', str(plugin), '-p', script],
                           capture_output=True, text=True, timeout=30)
        (case / (stem + '.log')).write_text(r.stdout + r.stderr)
        if expected:
            assert r.returncode == 0 and 'SUCCESS!' in r.stdout, (name, stem, r.stderr)
        else:
            assert r.returncode != 0 and 'proof did fail' in r.stderr, (name, stem, r.stderr)
        if native:
            assert 'into 3 cell slices' in r.stdout, (name, 'fixture no longer triggers slicing')
            audit = json.loads(receipt.read_text())
            assert audit['scc_zero'] and audit['no_added_temporal_state_or_init']
            assert audit['internal_design_relation_count'] > 0
print('PASS: four original/native SAT pairs, sliced pmux conversion, correct read/write, false bit, unconstrained idle.')
