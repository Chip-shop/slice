#!/usr/bin/env python3
"""Serial/parallel agreement on sourced fixtures; no solver is run."""
import json
import os
from pathlib import Path
import re
import sqlite3
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[2]
BINARY = Path(os.environ.get('VEVAL', ROOT / 'build/veval')).resolve()
JOBS = BINARY.parent / 'consflow_jobs'


def run(args):
    result = subprocess.run(list(map(str, args)), cwd=ROOT, capture_output=True, text=True, timeout=180)
    if result.returncode:
        raise AssertionError(result.stderr[-4000:])


def snapshot(lane):
    records = {p.name: json.loads(p.read_text().replace(str(lane), '<OUT>'))
               for p in (lane / 'log').glob('*.json')
               if p.name in ('transport.json', 'graph.json', 'discharge.json', 'reach.json')}
    with sqlite3.connect(f'file:{lane}/log/consflow.sqlite?mode=ro', uri=True) as db:
        records['source_bindings'] = db.execute(
            'SELECT * FROM source_bindings ORDER BY instance,ordinal').fetchall()
    products = {str(p.relative_to(lane / 'products')):
                re.sub(r'^// (?:command|binary):.*$', '// runtime header',
                       p.read_text().replace(str(lane), '<OUT>'), flags=re.M)
                for p in (lane / 'products').rglob('*.sv')}
    jobs = []
    for p in (lane / 'jobs').glob('*.json'):
        if p.name == 'index.json':
            continue
        j = json.loads(p.read_text())
        jobs.append({k: j[k] for k in ('target', 'premises', 'setup', 'engine', 'frontend', 'schema')})
    jobs.sort(key=lambda j: (j['target']['source_entry'], j['target']['instance'], j['target']['label']))
    return records, products, jobs


def main():
    (ROOT / 'experiment').mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='parallel-lowering-', dir=ROOT / 'experiment') as work:
        cases = [
            ('decoder_reach_unit', ['test/tools/decoder_reach_unit.sv']),
            ('discharge_unit', ['test/tools/discharge_unit.sv']),
            ('handshake_pair_unit', ['test/tools/handshake_pair_unit.sv']),
            ('coral_field_case', ['test/corpora/generation-field/coral_field_case.sv',
                                  'test/corpora/generation-field/coral_modules.v']),
            ('locals', ['test/corpora/sva-language/locals.sv']),
            ('parallel_writes', ['test/frontend/parallel_writes.sv']),
        ]
        for top, files in cases:
            for placement in ('single-path', 'split'):
                before = None
                for n in (1, 4, 16):
                    lane = Path(work) / top / placement / str(n)
                    lane.mkdir(parents=True)
                    run([BINARY, 'transport', *files, '--top', top, '--placement', placement,
                         '--out', lane/'products', '--log', lane/'log', '-j'+str(n)])
                    run([JOBS, '--out', lane/'products', '--design', ROOT/files[0],
                         '--jobs', lane/'jobs', '--generation-threads', str(n)])
                    current = snapshot(lane)
                    if before is None:
                        before = current
                    else:
                        for label, a, b in zip(('records', 'products', 'Jobs'), before, current):
                            if a != b:
                                raise AssertionError(f'{top}/{placement}/j{n}: different {label}')
                print(f'PASS {top}/{placement}: every record, product and Job agrees', flush=True)


if __name__ == '__main__':
    main()
