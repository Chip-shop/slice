#!/usr/bin/env python3
"""Recount saved assumption-study evidence. No generation or solver calls."""
Historical child-authored corpus only; not acceptance of the corrected source.

import argparse
import collections
import csv
import json
import sqlite3
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
parser = argparse.ArgumentParser()
parser.add_argument('--evidence-root', type=Path, default=ROOT / 'experiment/coral-assumptions-20261103')
args = parser.parse_args()
BASE = args.evidence_root.resolve()
EXPECTED_A = {'coral_env_valid_vtype', 'coral_env_one_element', 'coral_env_start_zero', 'coral_env_unit_groups'}


def read_jobs(path):
    index = json.loads((path / 'index.json').read_text())
    result = {}
    for row in index['jobs']:
        job = json.loads((path / row['file']).read_text())
        key = job['target']['source_entry'], job['target']['instance']
        assert key not in result
        result[key] = job
    return result


def source_assumptions(job):
    return {p['label'] for p in job['premises'] if p['kind'] == 'transported-assume'}


full = read_jobs(BASE / 'decode-all/full/jobs')
isolated = read_jobs(BASE / 'decode-all/isolation/jobs')
ports = read_jobs(BASE / 'decode-all/ports-only/jobs')
assert len(full) == 1076 and set(full) == set(isolated) == set(ports)
assert len({source for source, _ in full}) == 538
assert all(source_assumptions(job) == EXPECTED_A for job in full.values())
assert all(not source_assumptions(job) for job in isolated.values())
for key, job in full.items():
    other = isolated[key]
    assert job['target'] == other['target'], 'ablation changed P or its location'
    assert job['engine'] == other['engine'] and job['setup'] == other['setup']
    assert job['target'] == ports[key]['target'], 'ports-only P differs'
leaves = collections.Counter(instance.rsplit('.', 1)[-1] for _, instance in full if instance.endswith(('_ari_decode', '_lsu_decode')))
assert leaves == {'u_ari_decode': 304, 'u_lsu_decode': 234}


def measured(run):
    connection = sqlite3.connect(f'file:{run / "matrix/results.sqlite"}?mode=ro', uri=True, timeout=30)
    connection.row_factory = sqlite3.Row
    jobs = {row['job_id']: dict(row) for row in connection.execute('SELECT * FROM jobs')}
    assert all(r['status'] == 'completed' and r['attempt'] == 1 for r in jobs.values())
    members = [dict(r) for r in connection.execute('SELECT * FROM members')]
    saved = {}
    for job_id, row in jobs.items():
        data = json.loads(Path(row['result_path']).read_text())
        assert data['outcome'] == row['outcome'] == 'completed'
        assert data['verdict'] == row['verdict']
        assert data['product']['verified'], 'product was not read back'
        saved[job_id] = data
    return jobs, members, saved


jobs, members, results = measured(BASE / 'decode-smoke')
assert len(jobs) == 18
assert collections.Counter(r['arm'] for r in members) == {'local': 6, 'ablation': 6, 'all-depth': 6, 'direct': 6}
paired = collections.defaultdict(dict)
counts = collections.Counter()
for member in members:
    data = results[member['job_id']]
    arm = member['arm']
    compiled = set(data['product']['compiled_assumes'])
    assert compiled == (set() if arm == 'ablation' else EXPECTED_A)
    last = data['timing']['stages'][-1]['engine_detail']
    verdict = data['verdict']
    if verdict == 'unknown':
        assert last['basecase_completed'] and last['induction'] == 'FAIL' and not last['induction_closed']
        verdict = 'induction-not-closed'
    counts[arm, verdict] += 1
    paired[member['source_entry']][arm] = {
        'status': verdict, 'sentence': data['target']['sentence'],
        'compiled_assumptions': len(compiled), 'result': jobs[member['job_id']]['result_path']}
assert counts['local', 'proved'] == 4 and counts['local', 'induction-not-closed'] == 2
assert counts['ablation', 'refuted'] == 6
out = []
for source, arms in sorted(paired.items()):
    assert arms['local']['sentence'] == arms['ablation']['sentence'], 'different local assertion'
    out.append(dict(source=source, with_assumptions=arms['local']['status'],
                    without_assumptions=arms['ablation']['status'], top=arms['direct']['status'],
                    full_compiled_A=arms['local']['compiled_assumptions'],
                    isolation_compiled_A=arms['ablation']['compiled_assumptions'],
                    local_result=arms['local']['result'], isolation_result=arms['ablation']['result'],
                    top_result=arms['direct']['result']))
with (BASE / 'paired-outcomes.csv').open('w', newline='') as f:
    writer = csv.DictWriter(f, fieldnames=list(out[0]))
    writer.writeheader()
    writer.writerows(out)
mac_jobs, mac_members, mac_results = measured(BASE / 'mac-local-reset')
assert len(mac_jobs) == 3 and all(r['arm'] == 'direct' for r in mac_members)
assert all(r['verdict'] == 'proved' for r in mac_results.values())
summary = [
    'Generation: 538/538 decoder P; each at the real parent and one child (1076 Jobs per configuration).',
    '304 arithmetic / 234 LSU child Jobs; every full child Job has all four A; isolation has zero.',
    'Full/isolation preserve P, placement, clock/reset/setup, solver and ladder; ports-only P also matches.',
    'Six paired sources / 18 measured Jobs; one attempt each. Full: 4 proved, 2 induction-not-closed; isolation: 6 refuted.',
    'Result readback: 4 compiled source A in every full/Top check, 0 in every isolation check.',
    'Canonical MAC interface source: 3 real parent checks proved. No local MAC Job is claimed.',
    'These checks do not establish all 538 decoder verdicts or global validity of isolated counterexamples.',
]
(BASE / 'results-check.txt').write_text('\n'.join(summary) + '\n')
print('\n'.join(summary))
