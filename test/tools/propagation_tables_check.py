#!/usr/bin/env python3
"""Check exports against the real leaf and discharge-route smoke runs."""
import argparse
import csv
from pathlib import Path
import sqlite3
import subprocess

ROOT = Path(__file__).resolve().parents[2]
parser = argparse.ArgumentParser()
parser.add_argument('--leaf-run', required=True)
parser.add_argument('--propagation-run', required=True)
args = parser.parse_args()
paths = [Path(args.leaf_run).resolve(), Path(args.propagation_run).resolve()]


def table(run, name):
    with (run / 'tables' / name).open() as stream:
        return list(csv.DictReader(stream))


for run in paths:
    assert run.is_relative_to(ROOT / 'experiment')
    subprocess.run(['bash', str(ROOT / 'scripts/experiments/evaluate.sh'),
                    'tables', '--run', str(run)], cwd=ROOT, check=True,
                   stdout=subprocess.PIPE, text=True, timeout=60)
    with sqlite3.connect(f'file:{run}/matrix/results.sqlite?mode=ro', uri=True) as db:
        cohort = db.execute("SELECT value FROM metadata WHERE key='cohort'").fetchone()[0]
        arms = {row[0] for row in db.execute('SELECT DISTINCT arm FROM members')}
        measured = {row[0] for row in db.execute('SELECT DISTINCT source_entry FROM members')}
    sources = table(run, 'sources.csv')
    summary = table(run, 'summary.csv')
    assert summary and sources, 'measured results disappeared from exports'
    outcomes = ('proved', 'refuted_feedback', 'timeout', 'induction_not_closed', 'memory_limit',
                'bounded_clean', 'other_unknown', 'unsupported_or_error', 'incomplete', 'not_run')
    for row in summary:
        assert sum(int(row[key]) for key in outcomes) == int(row['sources']), row
        assert int(row['source_refuted_confirmed']) >= 0, row
    if run == paths[0]:
        assert cohort == 'all' and arms == {'direct'}
        assert {row['method'] for row in sources} == {'Top'}
        assert {row['source'] for row in sources} == measured
        expected = 'coral_lsu_spec.coral_lsu_command_requires_instruction'
        assert any(row['source'] == expected and row['outcome'] == 'proved'
                   and row['source_status'] == 'verified' for row in sources)
    else:
        assert cohort == 'below-top'
        assert {row['method'] for row in summary} == {'Deepest', 'All depth', 'Top'}
        for row in summary:
            assert (int(row['sources']), int(row['proved']), int(row['refuted_feedback'])) == (4, 3, 1), row
        assert any(row['source'] == 'discharge_unit.p_gnt_holds' and row['method'] == 'Deepest'
                   and row['source_status'] == 'refuted' for row in sources)
print('Table exports: leaf Top proof retained, default 4-source propagation cohort unchanged, all outcome totals agree.')
