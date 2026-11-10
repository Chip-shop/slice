#!/usr/bin/env python3
"""Real two-root test of queue merging, budgets, result routing and replay.

The two source roots use the existing attributed discharge corpus unchanged
apart from the second wrapper's name. This is a development test, not data for
the paper. Each assertion keeps its own Job and each root keeps its own ledger.
"""
import argparse
import csv
import os
from pathlib import Path
import re
import sqlite3
import subprocess

ROOT = Path(__file__).resolve().parents[2]
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--out', type=Path, required=True)
parser.add_argument('--image', type=Path, required=True)
parser.add_argument('--verify-only', action='store_true', help='recheck saved evidence without launching Jobs')
parser.add_argument('--primary-only', action='store_true', help='leave ablation unmeasured and finish primary comparisons')
args = parser.parse_args()
out = args.out.resolve()
assert out.is_relative_to(ROOT / 'experiment')
assert out.exists() == args.verify_only
out.mkdir(parents=True, exist_ok=True)
corpus = (ROOT / 'test/tools/discharge_unit.sv').read_text()
split = corpus.index('module discharge_unit(')
if not args.verify_only:
    (out / 'design.sv').write_text(corpus[:split])
rows = []
for name in ('discharge_unit', 'discharge_unit_copy'):
    text = corpus[split:].replace('module discharge_unit(', f'module {name}(')
    path = out / f'{name}.sv'
    if not args.verify_only:
        path.write_text(text)
    rows.append([name.replace('_', '-'), name, str(path.relative_to(ROOT)),
                 str((out / 'design.sv').relative_to(ROOT)), '-', '-', 'subsystem',
                 len(re.findall(r'\bassert\s+property', text)),
                 len(re.findall(r'\bassume\s+property', text))])
manifest = out / 'cases.tsv'
if not args.verify_only:
    with manifest.open('w') as stream:
        writer = csv.writer(stream, delimiter='\t', lineterminator='\n')
        writer.writerow(['case_id','top','spec','design','prelude','includes','scope','asserts','assumes'])
        writer.writerows(rows)
run = out / 'campaign'
env = dict(os.environ, WORKERS='2', GENERATION_WORKERS='2')
def call(action, *extra):
    with (out / f'{action}.log').open('w') as log:
        subprocess.run(['bash', str(ROOT / 'scripts/experiments/systematic_campaign.sh'),
                        action, str(run), *map(str, extra)], cwd=ROOT, env=env,
                       stdout=log, stderr=subprocess.STDOUT, check=True, timeout=600)
def refuse_incomplete(name):
    result = subprocess.run(['bash', str(ROOT / 'scripts/experiments/systematic_campaign.sh'),
                             'matrix', str(run)], cwd=ROOT, env=env,
                            capture_output=True, text=True, timeout=30)
    (out / (name + '.log')).write_text(result.stdout + result.stderr)
    assert result.returncode != 0 and 'Generation incomplete' in result.stderr
    assert not (run / 'matrix').exists()
    assert not list((run / 'cases').glob('*/matrix'))
if not args.verify_only:
    call('init', manifest)
    refuse_incomplete('pending-refused')
    (run / 'PAUSE').touch()
    call('generate')
    with sqlite3.connect(run / 'cases.sqlite') as db:
        assert db.execute('SELECT phase,count(*) FROM cases GROUP BY phase').fetchall() == [('pending',2)]
        assert db.execute("SELECT count(*) FROM events WHERE phase='generation-started'").fetchone() == (0,)
    (run / 'PAUSE').unlink()
    call('generate')
    with sqlite3.connect(run / 'cases.sqlite') as db:
        started = db.execute("SELECT case_id,at FROM events WHERE phase='generation-started'").fetchall()
        finished = dict(db.execute("SELECT case_id,at FROM events WHERE phase='generated'"))
        assert len(started) == len(finished) == 2
        assert max(at for _,at in started) < min(finished.values()), 'case preparation did not overlap'
        # Controlled bookkeeping failure: completed source data remain intact.
        db.execute("UPDATE cases SET phase='generation-failed' WHERE id=?", (rows[0][0],))
    refuse_incomplete('failed-generation-refused')
    with sqlite3.connect(run / 'cases.sqlite') as db:
        db.execute("UPDATE cases SET phase='generated' WHERE id=?", (rows[0][0],))
    (run / 'image').symlink_to(args.image.resolve())
    call('matrix')
global_db = sqlite3.connect(run / 'matrix/results.sqlite')
case_dbs = [sqlite3.connect(Path(path)) for (path,) in global_db.execute('SELECT matrix FROM campaign_cases')]
assert len(case_dbs) == 2
count = lambda db, table: db.execute(f'SELECT count(*) FROM {table}').fetchone()[0]
completed_phase = 'main-finished' if args.primary_only else 'finished'
for table in ('jobs', 'members'):
    assert count(global_db, table) == sum(count(db, table) for db in case_dbs)
assert len({v for (v,) in global_db.execute('SELECT DISTINCT source_entry FROM members')}) == sum(
    len({v for (v,) in db.execute('SELECT DISTINCT source_entry FROM members')}) for db in case_dbs)
if not args.verify_only:
    call('entry-index')
    if args.primary_only:
        call('schedule-main')
    assert global_db.execute('SELECT count(*) FROM entry_jobs').fetchone()[0] == count(global_db, 'jobs')
    assert global_db.execute('SELECT entry_id FROM entry_queue ORDER BY ordinal').fetchall() == [(r[0],) for r in rows]
    originals = {p: Path(p).read_bytes() for (p,) in global_db.execute('SELECT job_path FROM jobs')}
    first, second = rows[0][0], rows[1][0]
    refused = subprocess.run(['bash', str(ROOT / 'scripts/experiments/systematic_campaign.sh'),
                              'finish-entry', str(run), first], cwd=ROOT, env=env,
                             capture_output=True, text=True, timeout=30)
    assert refused.returncode != 0 and 'unmeasured Jobs' in refused.stderr
    assert count(global_db, 'attempts') == 0
    call('measure-entry', first)
    first_jobs = lambda: global_db.execute('SELECT j.* FROM jobs j JOIN entry_jobs e USING(job_id) '
                                           'WHERE e.entry_id=? ORDER BY j.case_id', (first,)).fetchall()
    saved = first_jobs()
    assert all(row[6] == ('pending' if args.primary_only and row[4] == 2 else 'completed') for row in saved)
    assert global_db.execute('SELECT DISTINCT j.status,j.attempt FROM jobs j JOIN entry_jobs e USING(job_id) '
                             'WHERE e.entry_id=?', (second,)).fetchall() == [('pending',0)]
    assert (run / 'cases' / first / 'tables/summary.csv').exists()
    with sqlite3.connect(run / 'cases.sqlite') as db:
        assert db.execute('SELECT phase FROM cases WHERE id=?', (first,)).fetchone() == (completed_phase,)
        assert db.execute('SELECT phase FROM cases WHERE id=?', (second,)).fetchone() == ('generated',)
    attempts = count(global_db, 'attempts')
    if args.primary_only:
        order = global_db.execute('SELECT * FROM entry_queue ORDER BY ordinal').fetchall()
        call('schedule-main')
        assert global_db.execute('SELECT * FROM entry_queue ORDER BY ordinal').fetchall() == order
        assert first_jobs() == saved
    call('measure-entry', first)
    assert count(global_db, 'attempts') == attempts and first_jobs() == saved
    # Earlier partial qualification exports must not prevent entry finalization.
    call('finish-entry', first)
    assert count(global_db, 'attempts') == attempts and first_jobs() == saved
    (run / 'PAUSE').touch()
    call('measure')
    assert count(global_db, 'attempts') == attempts
    (run / 'PAUSE').unlink()
    call('measure')
    assert first_jobs() == saved, 'completed measurements changed while finishing another entry'
    for path, contents in originals.items():
        assert Path(path).read_bytes() == contents, 'entry scheduling changed a Job'
    first_end = global_db.execute('SELECT max(a.finished) FROM attempts a JOIN jobs j USING(case_id) '
                                  'JOIN entry_jobs e USING(job_id) WHERE e.entry_id=?', (first,)).fetchone()[0]
    second_start = global_db.execute('SELECT min(a.started) FROM attempts a JOIN jobs j USING(case_id) '
                                     'JOIN entry_jobs e USING(job_id) WHERE e.entry_id=?', (second,)).fetchone()[0]
    assert first_end <= second_start
    for entry in (first, second):
        stages = global_db.execute('SELECT j.priority,min(a.started),max(a.finished) FROM attempts a '
                                    'JOIN jobs j USING(case_id) JOIN entry_jobs e USING(job_id) '
                                    'WHERE e.entry_id=? GROUP BY j.priority ORDER BY j.priority', (entry,)).fetchall()
        assert all(left[2] <= right[1] for left, right in zip(stages, stages[1:]))
    call('sync')
selected = "AND job_id IN (SELECT job_id FROM members WHERE arm IN ('local','all-depth','direct'))" if args.primary_only else ''
assert global_db.execute(f"SELECT count(*) FROM jobs WHERE status!='completed' {selected}").fetchone() == (0,)
if args.primary_only:
    assert global_db.execute("SELECT DISTINCT status,attempt,result_path FROM jobs WHERE priority=2").fetchall() == [('pending',0,None)]
assert global_db.execute('SELECT DISTINCT job_memory_bytes,wall_limit_s FROM job_resources').fetchall() == [(120000000000,3600)]
for db in case_dbs:
    for job, status, verdict, result in db.execute('SELECT job_id,status,verdict,result_path FROM jobs'):
        assert global_db.execute('SELECT status,verdict,result_path FROM jobs WHERE job_id=?', (job,)).fetchone() == (status,verdict,result)
    expected = db.execute(f'SELECT count(*) FROM jobs WHERE 1 {selected}').fetchone()[0]
    assert count(db, 'attempts') == expected == count(db, 'job_resources')
    assert db.execute('SELECT min(peak_tree_bytes) FROM job_resources').fetchone()[0] > 0
if not args.verify_only:
    call('finish')
with sqlite3.connect(run / 'cases.sqlite') as db:
    assert db.execute('SELECT phase,count(*) FROM cases GROUP BY phase').fetchall() == [(completed_phase,2)]
for row in rows:
    case = run / 'cases' / row[0]
    assert (case / 'tables/summary.csv').exists()
print('PASS: two real entries completed in order; stage barriers, pause/resume, unchanged Jobs and reused results; source ledgers exported per entry.')
print('Jobs:', count(global_db, 'jobs'))
print('Measured:', count(global_db, 'attempts'), '; ablation deferred:', args.primary_only)
