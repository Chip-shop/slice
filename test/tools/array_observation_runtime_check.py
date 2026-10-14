#!/usr/bin/env python3
"""Sourced memory sentinels: original behavior versus native selected outputs."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'scripts'))
from sby_engine import parse_product


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--out', required=True)
    parser.add_argument('--products', required=True)
    parser.add_argument('--plugin', required=True)
    args = parser.parse_args()
    out = Path(args.out).resolve()
    out.mkdir(parents=True, exist_ok=False)
    yosys = Path(os.environ.get('OSS_CAD_BIN', str(Path.home()/'.local/oss-cad-suite/bin'))) / 'yosys'
    design = ROOT / 'test/corpora/array-observation/array-design.sv'
    checks = 0

    def run(path, source, expected=True):
        nonlocal checks
        path.write_text(source)
        with path.with_suffix('.log').open('w') as log:
            done = subprocess.run([yosys, '-Q', '-T', '-s', path], stdout=log,
                                  stderr=subprocess.STDOUT, timeout=30)
        assert (done.returncode == 0) == expected, path
        if not expected:
            assert 'proof did fail' in path.with_suffix('.log').read_text()
        checks += 1

    for module in ('array_desc', 'array_asc', 'array_desc_offset', 'array_asc_offset'):
        lane = out / module
        lane.mkdir()
        product = parse_product(Path(args.products) / (module + '_spec.sv'))
        request = lane / 'request.json'
        request.write_text(json.dumps(dict(module=module, instance=product['instance'],
            observations=product['observations'], bodies=[b for b in product['blocks'] if b['label'] != 'p_dynamic'])))
        run(lane / 'route.ys', 'read_verilog -sv %s\nhierarchy -check -top %s\nproc\n'
            'write_rtlil %s\nplugin -i %s\nconsflow_observe %s %s\nwrite_rtlil %s\n' %
            (design, module, lane/'original.il', Path(args.plugin).resolve(), request,
             lane/'bindings.json', lane/'observed.il'))
        binding = json.loads((lane/'bindings.json').read_text())
        low, high = (8,11) if module.endswith('_offset') else (0,7)
        for phase in ('original', 'observed'):
            for index, expected in ((low, '11'), (high, '22')):
                target = 'out' if phase == 'original' else next(
                    m['output'] for m in binding['mapping'] if m['array']['declared_index'] == index)
                source = ('read_rtlil %s\nmemory_map\nprep -top %s\n'
                    'sat -seq 4 -set rst 0 -set we 0 -set-at 1 rst 1 '
                    '-set-at 2 we 1 -set-at 2 write_operand %d '
                    "-set-at 2 data 128'h00000000000000110000000000000011 "
                    '-set-at 3 we 1 -set-at 3 write_operand %d '
                    "-set-at 3 data 128'h00000000000000220000000000000022 "
                    "-set-at 4 read_operand %d -prove %s 128'h00000000000000%s00000000000000%s -prove-skip 3 -verify\n" %
                    (lane/(phase+'.il'), module, low, high, index, target, expected, expected))
                run(lane/('%s-%d.ys' % (phase,index)), source)
                if phase == 'observed' and index == low:
                    run(lane/'wrong-element.ys', source.replace(
                        "128'h00000000000000110000000000000011 -prove-skip",
                        "128'h00000000000000220000000000000022 -prove-skip"), expected=False)
    print('PASS: %d array routing/behavior checks; four layouts, original/native low/high, wrong-element controls' % checks)


if __name__ == '__main__':
    main()
