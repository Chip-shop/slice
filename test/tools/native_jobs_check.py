#!/usr/bin/env python3
"""Compare native generation with the existing sourced product/Job contract."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'scripts'))
import consflow_contract as contract


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--work', required=True)
    parser.add_argument('--build', default=str(ROOT / 'build'))
    args = parser.parse_args()
    work, build = Path(args.work).resolve(), Path(args.build).resolve()
    if not work.is_relative_to(ROOT / 'experiment'):
        raise ValueError('test output must be under experiment/')
    work.mkdir(parents=True, exist_ok=True)
    count = 0

    def run(command, log):
        with log.open('w') as out:
            subprocess.run([str(x) for x in command], cwd=ROOT, stdout=out,
                           stderr=subprocess.STDOUT, timeout=120, check=True)

    corpora = [
        ('sby_unit', ['sby_unit.sv', 'sby_unit_design.v'], ['sby_unit_design.v']),
        ('discharge_unit', ['discharge_unit.sv'], ['discharge_unit.sv']),
        ('handshake_valid_unit', ['handshake_valid_unit.sv'], ['handshake_valid_unit_design.v']),
    ]
    for top, sources, designs in corpora:
        case = work / top
        case.mkdir(exist_ok=True)
        run([build / 'veval', 'transport', *[ROOT / 'test/tools' / s for s in sources],
             '--top', top, '--out', case / 'products', '--log', case / 'log'], case / 'transport.txt')
        for policy in ('keep', 'drop-when-below'):
            for engine in ('sby', 'ebmc'):
                name = policy + '-' + engine
                common = ['--out', case / 'products', '--log', case / 'log', '--engine', engine,
                          '--whole-design', top + '.u_dut', '--whole-design-policy', policy,
                          '--timeout', '12.5', '--memory', '1.5']
                for d in designs:
                    common += ['--design', ROOT / 'test/tools' / d]
                old, new = case / (name + '-python'), case / (name + '-native')
                run([sys.executable, ROOT / 'scripts/consflow_jobs.py', *common, '--jobs', old], case / (name + '-python.txt'))
                run([build / 'consflow_jobs', *common, '--jobs', new], case / (name + '-native.txt'))
                oi = json.loads((old / 'index.json').read_text())
                ni = json.loads((new / 'index.json').read_text())
                assert ni['schema'] == oi['schema']
                assert ni['products'] == oi['products']
                # Reasons and omitted targets must survive the migration too.
                order = lambda row: (row['instance'], row['label'], row.get('kind', ''))
                assert sorted(ni['skipped'], key=order) == sorted(oi['skipped'], key=order)
                def load(directory, index):
                    return {(r['source_entry'], r['instance'], r['label']):
                            json.loads((directory / r['file']).read_text()) for r in index['jobs']}
                left, right = load(old, oi), load(new, ni)
                assert left.keys() == right.keys()
                for key, actual in right.items():
                    expected = left[key]
                    assert not contract.validate_job(actual), (key, contract.validate_job(actual))
                    assert contract.job_id(actual) == actual['job_id'], key
                    # The native implementation is named honestly in provenance;
                    # all semantic fields and other provenance are unchanged.
                    expected['provenance']['generator'] = 'consflow_jobs'
                    expected['job_id'] = contract.job_id(expected)
                    assert actual == expected, (key, actual, expected)
                    count += 1
    print('%d native Jobs match the original contract on three sourced corpora' % count)


if __name__ == '__main__':
    main()
