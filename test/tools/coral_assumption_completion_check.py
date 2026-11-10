#!/usr/bin/env python3
"""Recount completion evidence and check the actual generated/compiled A.
Historical child-authored corpus only; not acceptance of the corrected source.


Read-only with respect to source, native ledgers and solver results. Writes
only compact derived CSV/text summaries under the chosen experiment directory.
"""
import argparse
import collections
import csv
import json
from pathlib import Path
import sqlite3

ROOT = Path(__file__).resolve().parents[2]
parser = argparse.ArgumentParser()
parser.add_argument('--evidence-root', type=Path,
                    default=ROOT/'experiment/coral-assumptions-completion-20261103')
parser.add_argument('--generation-only', action='store_true')
args = parser.parse_args()
base = args.evidence_root.resolve()


def jobs(path):
    data = json.loads((path/'index.json').read_text())
    found = {}
    for item in data['jobs']:
        job = json.loads((path/item['file']).read_text())
        key = job['target']['source_entry'], job['target']['instance']
        assert key not in found
        found[key] = job
    return found


def premise_labels(job):
    return {p['label'] for p in job['premises'] if p['kind'] == 'transported-assume'}


summary = []
generation = []
for case, sources, total in (('decode-all-final', 538, 1076), ('mac-all-final', 30, 63)):
    full, isolated, ports = [jobs(base/case/side/'jobs') for side in ('full', 'isolation', 'ports-only')]
    assert len(full) == total and set(full) == set(isolated) == set(ports), case
    assert len({s for s, _ in full}) == sources
    for key, job in full.items():
        source, instance = key
        label = job['target']['label']
        assert job['target'] == isolated[key]['target'] == ports[key]['target'], key
        assert job['engine'] == isolated[key]['engine'] and job['setup'] == isolated[key]['setup']
        assert not premise_labels(isolated[key])
        labels = premise_labels(job)
        if case == 'decode-all-final':
            kinds = ('ari',) if instance.endswith('.u_ari_decode') else ('lsu',) if instance.endswith('.u_lsu_decode') else ('ari', 'lsu')
            expected = {'coral_env_'+k+'_'+n for k in kinds
                        for n in ('valid_vtype', 'one_element', 'start_zero', 'unit_groups')}
            assert labels == expected, key
            assert all('implies' in p['text'] for p in job['premises'] if p['kind'] == 'transported-assume')
        else:
            expected = {'coral_env_dispatch_advances_valid'}
            if not instance.endswith('.u_valid_delay'):
                expected.add('coral_env_data_enable_is_dispatch')
            assert labels == expected, key
            if instance.endswith('.u_mac'):
                relation = next(p['text'] for p in job['premises'] if p['label']=='coral_env_data_enable_is_dispatch')
                assert 'mac_pipe_data_en' in relation and 'rs2mac_uop_valid' in relation
        generation.append(dict(case=case, source=source, instance=instance, assumptions=len(labels), job_id=job['job_id']))
    summary.append(f'{case}: {sources} source P / {total} Jobs in each configuration; all full/isolation P and setups match.')
    if case == 'mac-all-final':
        assert sum(i.endswith('.u_mac') for _, i in full) == 30
        assert sum(i.endswith('.u_valid_delay') for _, i in full) == 3
        summary.append('All 27 numerical MAC rules and 3 interface rules have actual MAC Jobs; 3 interface rules also reach the real valid register.')
with (base/'generation-check.csv').open('w', newline='') as f:
    writer = csv.DictWriter(f, fieldnames=list(generation[0])); writer.writeheader(); writer.writerows(generation)

core = {side: jobs(base/'core-final'/side/'jobs') for side in ('full', 'isolation', 'ports-only')}
assert len(core['full']) == 5 and set(core['full']) == set(core['isolation']) == set(core['ports-only'])
assert len({source for source, _ in core['full']}) == 1
core_db = sqlite3.connect(f'file:{base/"core-final/full/log/consflow.sqlite"}?mode=ro', uri=True)
depths = dict(core_db.execute('SELECT instance,depth FROM instances'))
core_rows = []
for side, entries in core.items():
    for key, job in entries.items():
        assert job['target'] == core['full'][key]['target']
        assert job['engine'] == core['full'][key]['engine'] and job['setup'] == core['full'][key]['setup']
        labels = premise_labels(job)
        if side == 'isolation':
            assert not labels
        core_rows.append(dict(configuration=side, source=key[0], instance=key[1],
                              depth=depths[key[1]], assumptions=len(labels), job_id=job['job_id']))
core_rows.sort(key=lambda r: (r['configuration'], r['depth'], r['instance']))
with (base/'core-environment.csv').open('w', newline='') as f:
    writer=csv.DictWriter(f, fieldnames=list(core_rows[0])); writer.writeheader(); writer.writerows(core_rows)
summary.append('Current core single-property probe: five actual module landings in each configuration; no verification Job measured. Full ordinary A by depth: '+
               ', '.join(str(r['assumptions']) for r in core_rows if r['configuration']=='full')+'.')

measured_rows = []
qualified_rows = []
if not args.generation_only:
    numeric_jobs = [j for j in jobs(base/'mac-all-final/full/jobs').values()
                    if j['target']['instance'].endswith('.u_mac')
                    and j['target']['label'].startswith('rvv_rules_result_')]
    assert len(numeric_jobs) == 27
    for job in numeric_jobs:
        compiled = base/'mac-encoding-final'/job['target']['label']
        data = json.loads((compiled/'cell.json').read_text())
        assert data['request']['job'] == job
        assert data['sby_verdict'] == 'prepared' and (compiled/'yosys.passed').is_file()
        assert data['wrapper']['asserts'] == [job['target']['label']]
        assert set(data['wrapper']['assumes']) == premise_labels(job)
    summary.append('27/27 numerical MAC Jobs passed native monitor and real Yosys compilation, with both A; no solver verdict inferred.')
    for case, count in (('decode-final', 9), ('mac-final', 15)):
        run = base/case
        db = sqlite3.connect(f'file:{run/"matrix/results.sqlite"}?mode=ro', uri=True)
        db.row_factory = sqlite3.Row
        results = {r['job_id']: dict(r) for r in db.execute('SELECT * FROM jobs')}
        assert len(results) == count and all(r['status']=='completed' and r['attempt']==1 for r in results.values()), case
        all_jobs = {}
        for side in ('full', 'isolation'):
            all_jobs.update({j['job_id']: j for j in jobs(run/side/'jobs').values()})
        outcomes = collections.Counter()
        verdicts = collections.defaultdict(list)
        for member in db.execute('SELECT * FROM members ORDER BY arm,source_entry,instance'):
            row = results[member['job_id']]
            result = json.loads(Path(row['result_path']).read_text())
            job = all_jobs[member['job_id']]
            assert result['outcome'] == row['outcome'] == 'completed'
            assert result['verdict'] == row['verdict'] and result['product']['verified']
            assert set(result['product']['compiled_assumes']) == premise_labels(job), (case, member['job_id'])
            status = result['verdict']
            if status == 'unknown':
                detail = result['timing']['stages'][-1]['engine_detail']
                assert detail['basecase_completed'] and detail['induction']=='FAIL'
                status = 'induction-not-closed'
            outcomes[member['arm'], status] += 1
            verdicts[member['arm'], member['source_entry']].append(result['verdict'])
            measured_rows.append(dict(case=case, arm=member['arm'], source=member['source_entry'],
                                      instance=member['instance'], outcome=status,
                                      compiled_A=len(premise_labels(job)), result=row['result_path']))
        for arm in ('local', 'all-depth', 'direct'):
            ledger_path = run/'qualification'/arm/'lift.json'
            ledger = json.loads(ledger_path.read_text())
            qualified = {p['entry']: a['source']['status']
                         for p in ledger['properties'] for a in p['arms'] if a['arm_id']==arm}
            expected_sources = {source for which, source in verdicts if which==arm}
            assert set(qualified) == expected_sources, (case, arm)
            for source, status in qualified.items():
                raw = verdicts[arm, source]
                assert set(raw) <= {'proved', 'unknown'}, (case, arm, source, raw)
                expected = 'verified' if 'proved' in raw else 'unknown'
                assert status == expected, (case, arm, source, status, expected)
                qualified_rows.append(dict(case=case, arm=arm, source=source,
                                           source_status=status, ledger=str(ledger_path)))
        metadata = dict(db.execute('SELECT key,value FROM metadata'))
        assert metadata['job_memory_bytes']=='120000000000'
        assert metadata['timeout_s']=='3600' and metadata['job_physical_cores']=='16'
        summary.append(f'{case}: {count} measured Jobs, one attempt each; {dict(outcomes)}')
        summary.append(f'{case}: all proved full-context results qualified as source verified; unknown stayed unknown; isolation CEs not promoted.')
    with (base/'measured-outcomes.csv').open('w', newline='') as f:
        writer=csv.DictWriter(f, fieldnames=list(measured_rows[0])); writer.writeheader(); writer.writerows(measured_rows)
    with (base/'qualified-sources.csv').open('w', newline='') as f:
        writer=csv.DictWriter(f, fieldnames=list(qualified_rows[0])); writer.writeheader(); writer.writerows(qualified_rows)
(base/'completion-check.txt').write_text('\n'.join(summary)+'\n')
print('\n'.join(summary))
