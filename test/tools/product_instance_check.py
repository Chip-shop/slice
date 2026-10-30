#!/usr/bin/env python3
"""Selecting one product preserves it exactly, on the sourced Coral handshake."""
import argparse
from pathlib import Path
import subprocess


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--study', required=True, type=Path)
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[2]
    study = args.study.resolve()
    assert study.is_relative_to(root / 'experiment')
    work = study / 'probes/product-instance'
    work.mkdir(parents=True, exist_ok=True)
    source = root / 'test/tools/handshake_valid_unit.sv'
    for name, selection in [('all', []), ('selected', ['--product-instance', 'handshake_valid_unit.u_dut']),
                            ('missing', ['--product-instance', 'handshake_valid_unit.missing'])]:
        case = work / name
        done = subprocess.run([str(study / 'build/veval'), 'transport', str(source),
                               '--top', 'handshake_valid_unit', '--out', str(case / 'products'),
                               '--log', str(case / 'log'), *selection],
                              capture_output=True, text=True, timeout=45)
        (work / (name + '.stderr')).write_text(done.stderr)
        assert (done.returncode == 0) == (name != 'missing'), done.stderr
        if name == 'missing':
            assert '--product-instance has no transport instance' in done.stderr
    all_products = list((work / 'all/products').glob('*.sv'))
    selected = list((work / 'selected/products').glob('*.sv'))
    assert len(all_products) > 1 and len(selected) == 1
    assert selected[0].read_bytes() == (work / 'all/products' / selected[0].name).read_bytes()
    print('selected parent product is byte-identical; other products omitted; missing instance rejected')


if __name__ == '__main__':
    main()
