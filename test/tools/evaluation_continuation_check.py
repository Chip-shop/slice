#!/usr/bin/env python3
"""Move and continue the sourced discharge case through the public runner.

The old-version label is controlled orchestration data, not a hardware result.
No chip-scale generation or solving is performed.
"""
import argparse
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'scripts'))
from experiments.sqlite_pilot import _inputs


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--out', required=True)
    p.add_argument('--build', required=True)
    args = p.parse_args()
    out = Path(args.out).resolve()
    out.mkdir(parents=True, exist_ok=False)
    old, moved = out / 'before', out / 'moved'
    old.mkdir()
    env = os.environ.copy()
    env.update(CONSFLOW_BUILD_DIR=str(Path(args.build).resolve()), PYTHONDONTWRITEBYTECODE='1',
               TMPDIR=str(out / 'tmp'))
    (out / 'tmp').mkdir()
    config = _inputs(old)
    run = old / 'scratch'

    def cli(*args):
        command = [sys.executable, '-B', str(ROOT / 'scripts/run_evaluation.py'), *map(str, args)]
        with (out / 'workflow.txt').open('a') as log:
            log.write('COMMAND ' + ' '.join(command) + '\n')
            log.flush()
            subprocess.run(command, env=env, cwd=ROOT, stdout=log, stderr=subprocess.STDOUT, check=True)

    cli('init', '--config', config, '--out', run, '--allow-dirty',
        '--oss-cad-bin', Path('~/.local/oss-cad-suite/bin').expanduser(), '--tool-dir', '/usr/local/bin')
    cli('prepare', '--run', run)
    cli('run', '--run', run, '--arm', 'local')
    cli('qualify', '--run', run, '--arm', 'local')
    cli('replay', '--run', run, '--arm', 'local')
    cli('run', '--run', run, '--arm', 'all-depth', '--max-jobs', 1)
    state = json.loads((run / 'state.json').read_text())
    before = {str(p.relative_to(old)): p.read_bytes() for name in ('result.json', 'request.json')
              for p in old.rglob(name)}
    # A controlled old software label checks that measured cohorts remain
    # separate. The hardware Results and all measured times stay untouched.
    for rows in state['operations'].values():
        for row in rows:
            row['execution_commit'] = 'controlled-before-move'
    (run / 'state.json').write_text(json.dumps(state))
    old.rename(moved)
    run = moved / 'scratch'
    cli('adapt', '--run', run, '--build', args.build, '--allow-dirty', '--map-path', str(old) + '=' + str(moved))
    cli('check', '--run', run)
    adapted = json.loads((run / 'state.json').read_text())
    for command in (('run', '--arm', 'local'), ('qualify', '--arm', 'local'), ('replay', '--arm', 'local')):
        cli(*command, '--run', run)
    assert json.loads((run / 'state.json').read_text()) == adapted, 'completed phase was executed again'
    cli('run', '--run', run, '--arm', 'all-depth')
    for arm in ('ablation', 'direct'):
        cli('run', '--run', run, '--arm', arm)
    for arm in ('all-depth', 'direct'):
        cli('qualify', '--run', run, '--arm', arm)
    cli('replay', '--run', run, '--arm', 'all-depth')
    cli('report', '--run', run)
    for name, contents in before.items():
        assert (moved / name).read_bytes() == contents, 'historical evidence changed: ' + name
    with sqlite3.connect(run / 'results.sqlite') as db:
        rows = db.execute('SELECT v.commit_id,count(*) FROM attempts a JOIN execution_versions v ON v.owner="attempt" AND v.id=a.id JOIN jobs j ON j.id=a.job_fk WHERE j.which_attempt != "ancestor" GROUP BY v.commit_id').fetchall()
        assert len(rows) == 2 and sum(n for _, n in rows) == 24, rows
        assert dict(rows)['controlled-before-move'] == 6, rows
        assert db.execute("SELECT count(*) FROM assessments WHERE kind='replay-chain' AND root_confirmed=1").fetchone()[0] >= 2
    ledgers = list((run / 'commands/discharge/all-depth/qualify').glob('*/try-*/lift.json'))
    assert len(ledgers) == 1
    ledger = json.loads(ledgers[0].read_text())
    statuses = [a['source']['status'] for p in ledger['properties'] for a in p['arms']]
    # All-depth includes the root, unlike the local-only population.
    assert statuses.count('verified') == 4 and statuses.count('refuted') == 1, statuses
    final_state = (run / 'state.json').read_bytes()
    cli('run', '--run', run, '--arm', 'all-depth')
    assert (run / 'state.json').read_bytes() == final_state, 'completed continuation solved again'
    print('PASS: relocated full flow; original Results unchanged; 24 queue attempts; separate versions; no duplicate solve')


if __name__ == '__main__':
    main()
