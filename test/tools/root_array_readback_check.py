#!/usr/bin/env python3
"""Typed root correspondence on the existing PLENA-derived array corpus.

No solver runs. Four original array layouts are wrapped in one DUT to make
the source and generated product root-level views of exactly the same RTL.
"""
import argparse
import json
from pathlib import Path
import re
import sqlite3
import subprocess


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--helper', required=True, type=Path)
    parser.add_argument('--generator', required=True, type=Path)
    parser.add_argument('--out', required=True, type=Path)
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[2]
    corpus = root / 'test/corpora/array-observation'
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=False)
    source = (corpus / 'array-spec.sv').read_text()
    assertions = [line for line in source.splitlines() if 'assert property' in line]
    design = '\n'.join(line for line in source.splitlines() if 'assert property' not in line)
    design = design.replace('module array_spec(', 'module array_root(') + '\n'
    (out / 'array-root.sv').write_text(design)
    ports = 'input clk,rst,we,input [2:0] index,input [127:0] data'
    wrapper = ('// Test wrapper around the unchanged PLENA-derived array corpus.\n'
               'module array_root_spec(' + ports + ');\n'
               ' array_root u_dut(.clk(clk),.rst(rst),.we(we),.index(index),.data(data));\n')
    wrapper += '\n'.join(re.sub(r'\b(d|a|dn|an)\.', r'u_dut.\1.', line) for line in assertions)
    wrapper += '\nendmodule\n'
    spec = out / 'array-root-spec.sv'
    spec.write_text(wrapper)
    command = [str(args.generator.resolve()), 'transport', str(spec), str(out / 'array-root.sv'),
               str(corpus / 'array-design.sv'), '--top', 'array_root_spec',
               '--config', str(corpus / 'unit.toml'), '--out', str(out / 'products'), '--log', str(out / 'log')]
    with (out / 'transport.log').open('w') as log:
        subprocess.run(command, cwd=root, stdout=log, stderr=subprocess.STDOUT, check=True, timeout=60)
    product = out / 'products/array_root_spec.sv'
    job = out / 'job.json'
    # The standalone readback helper consumes only this frontend/root descriptor.
    job.write_text(json.dumps({'target': {'top': 'array_root_spec', 'instance': 'array_root_spec.u_dut'},
                               'provenance': {'effective_config': {'path': str(out / 'log/effective_config.json')}}}))
    original = product.read_text()
    expected = {re.search(r'(p_\w+):', line).group(1) for line in assertions if 'p_dynamic:' not in line}
    checks = []

    def read(name, content, refused=False, rejected=()):
        lane = out / name
        lane.mkdir()
        target = lane / 'product.sv'
        target.write_text(content)
        database = lane / 'readback.sqlite'
        with (lane / 'stdout.txt').open('w') as stdout, (lane / 'stderr.txt').open('w') as stderr:
            done = subprocess.run([str(args.helper.resolve()), '--job', str(job), '--product', str(target),
                                   '--out', str(database)], stdout=stdout, stderr=stderr, timeout=60)
        if refused:
            assert done.returncode != 0 and (lane / 'stderr.txt').read_text().strip(), name
        else:
            assert done.returncode == 0, (name, (lane / 'stderr.txt').read_text())
            with sqlite3.connect(database) as db:
                rows = {label: (checked, reason) for label, checked, reason in
                        db.execute('SELECT label,checked,reason FROM root_readback')}
            for label in expected:
                assert rows[label][0] == (label not in rejected), (name, label, rows[label])
                if label in rejected:
                    assert rows[label][1], (name, label)
        checks.append(name)

    read('four-layouts', original)

    def metadata_change(change):
        lines = original.splitlines()
        for i, line in enumerate(lines):
            if line.startswith('// observation: '):
                row = json.loads(line[len('// observation: '):])
                if row['schema'] == 'consflow-observation/2' and row['relative'] == 'd.hbm_addr[0]':
                    change(row)
                    lines[i] = '// observation: ' + json.dumps(row, separators=(',', ':'))
                    return '\n'.join(lines) + '\n'
        raise AssertionError('sourced descending-array observation missing')

    for key, value in [('internal_index', 0), ('internal_index', -1), ('declared_index', 7),
                       ('size', 9), ('offset', 1), ('increasing', True)]:
        read('metadata-' + key + '-' + str(value),
             metadata_change(lambda row, k=key, v=value: row['array'].__setitem__(k, v)), refused=True)
    for key, value in [('width', 127), ('signed', True), ('relative', 'd.hbm_addr[7]')]:
        read('metadata-' + key, metadata_change(lambda row, k=key, v=value: row.__setitem__(k, v)), refused=True)
    # A wrong element in the actual property must be rejected, even when that
    # element also has a valid independent observation record in the product.
    pattern = r'(p_d0:\s*assert property\s*\([^;]+?)(u_dut\.d\.hbm_addr\[0\])'
    changed, count = re.subn(pattern, lambda match: match[1] + 'u_dut.d.hbm_addr[7]', original)
    assert count == 1
    read('wrong-property-element', changed, rejected={'p_d0'})
    (out / 'checks.txt').write_text('\n'.join(checks) + '\n')
    print(f'PASS: {len(checks)} root array cases; nine static properties across four layouts; no solver')


if __name__ == '__main__':
    main()
