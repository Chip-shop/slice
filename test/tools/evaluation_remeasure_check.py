#!/usr/bin/env python3
"""Fresh measurements from relocated generation, using sourced discharge RTL."""
import argparse
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'scripts'))
import run_evaluation as runner
from experiments.sqlite_pilot import _inputs


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--out', required=True)
    parser.add_argument('--build', required=True)
    args = parser.parse_args()
    out, build = Path(args.out).resolve(), Path(args.build).resolve()
    out.mkdir(parents=True, exist_ok=False)
    (out / 'tmp').mkdir()
    old = out / 'before'
    old.mkdir()
    config = _inputs(old)
    initial = old / 'run'
    fresh = out / 'fresh'
    env = dict(os.environ, CONSFLOW_BUILD_DIR=str(build), PYTHONDONTWRITEBYTECODE='1',
               TMPDIR=str(out / 'tmp'))

    def cli(*args):
        command = [sys.executable, '-B', str(ROOT / 'scripts/run_evaluation.py'), *map(str, args)]
        with (out / 'workflow.txt').open('a') as log:
            log.write('COMMAND ' + ' '.join(command) + '\n')
            log.flush()
            subprocess.run(command, cwd=ROOT, env=env, stdout=log, stderr=subprocess.STDOUT, check=True)

    cli('init', '--config', config, '--out', initial, '--allow-dirty',
        '--oss-cad-bin', Path('~/.local/oss-cad-suite/bin').expanduser(), '--tool-dir', '/usr/local/bin')
    manifest = json.loads((initial / 'manifest.json').read_text())
    # The checkout-side inputs disappear; the initial run must use its snapshot.
    (old / 'inputs').rename(old / 'retired-inputs')
    for item in manifest['input_snapshot']['files']:
        assert Path(item['path']).stat().st_ino != (old / 'retired-inputs' / Path(item['source']).name).stat().st_ino
    cli('prepare', '--run', initial)
    cli('run', '--run', initial, '--arm', 'local')
    prior_state = json.loads((initial / 'state.json').read_text())
    # A controlled version label tests separation, not hardware behavior.
    for rows in prior_state['operations'].values():
        for row in rows:
            row['execution_commit'] = 'controlled-old-runtime'
    (initial / 'state.json').write_text(json.dumps(prior_state))
    moved = out / 'moved'
    old.rename(moved)
    initial = moved / 'run'
    cli('adapt', '--run', initial, '--build', build, '--allow-dirty',
        '--map-path', str(old) + '=' + str(moved))
    saved_state = (initial / 'state.json').read_bytes()
    saved_results = {str(p): p.read_bytes() for p in initial.rglob('result.json')}
    cli('remeasure', '--run', initial, '--out', fresh, '--build', build, '--allow-dirty')
    current = json.loads((fresh / 'manifest.json').read_text())
    state = json.loads((fresh / 'state.json').read_text())
    assert not state['operations'], 'old measurements imported into new state'
    assert current['config']['budgets'] == manifest['config']['budgets']
    assert all(p.get('sha256') for p in current['refs'])
    assert all(p.get('sha256') for p in current['tools'].values())
    assert all(p['execution_commit'] == 'controlled-old-runtime'
               for p in current['generation_reuse']['operations'].values())
    new_inputs = {p['source']: p for p in current['input_snapshot']['files']}
    for source, entry in new_inputs.items():
        assert Path(source).stat().st_ino != Path(entry['path']).stat().st_ino
        assert runner.sha(source) == runner.sha(entry['path'])
    # Even the prior snapshot is no longer available. Native cached frontend
    # paths and product headers must resolve directly to the new shared inputs.
    (initial / 'inputs').rename(initial / 'retired-inputs')
    cli('check', '--run', fresh)
    cli('report', '--run', fresh)
    with sqlite3.connect(fresh / 'results.sqlite') as db:
        assert db.execute('SELECT count(*) FROM attempts').fetchone()[0] == 0
        assert db.execute('SELECT count(*) FROM operations').fetchone()[0] == 0
    untouched = (fresh / 'state.json').read_bytes()
    cli('prepare', '--run', fresh)
    assert (fresh / 'state.json').read_bytes() == untouched, 'generation executed again'
    for arm in ('local', 'ablation', 'all-depth', 'direct'):
        cli('run', '--run', fresh, '--arm', arm)
    for arm in ('local', 'all-depth', 'direct'):
        cli('qualify', '--run', fresh, '--arm', arm)
    for arm in ('local', 'all-depth'):
        cli('replay', '--run', fresh, '--arm', arm)
    cli('report', '--run', fresh)
    with sqlite3.connect(fresh / 'results.sqlite') as db:
        versions = db.execute('SELECT DISTINCT commit_id FROM execution_versions').fetchall()
        assert versions == [(current['commit'],)], versions
        assert db.execute('SELECT count(*) FROM attempts').fetchone()[0] == 26
        assert db.execute("SELECT count(*) FROM assessments WHERE kind='replay-chain' AND root_confirmed=1").fetchone()[0] >= 2
    e1 = json.loads((fresh / 'summary/generation.json').read_text())
    assert all('inventory' not in e and Path(e['artifact']['path']).is_file() for e in e1), 'duplicated E1 inventory'
    assert all(e['generation_measurement']['reused'] and
               e['generation_measurement']['execution_commit'] == 'controlled-old-runtime' for e in e1)
    ledgers = list((fresh / 'commands/discharge/all-depth/qualify').glob('*/try-*/lift.json'))
    statuses = [a['source']['status'] for p in json.loads(ledgers[0].read_text())['properties'] for a in p['arms']]
    assert statuses.count('verified') == 4 and statuses.count('refuted') == 1, statuses
    final = (fresh / 'state.json').read_bytes()
    cli('run', '--run', fresh, '--arm', 'local')
    assert (fresh / 'state.json').read_bytes() == final, 'completed tasks ran twice'
    assert (initial / 'state.json').read_bytes() == saved_state, 'old ledger changed'
    assert all(Path(path).read_bytes() == data for path, data in saved_results.items())
    assert not list(fresh.rglob('trace.json')), 'default materialized normalized waveforms'
    assert not list(fresh.rglob('*.vcd')), 'completed attempts retained VCD'
    for path in fresh.rglob('result.json'):
        result = json.loads(path.read_text())
        if result.get('schema') == 'consflow-result/2' and result.get('verdict') == 'refuted':
            assert result['trace']['status'] == 'audited-not-retained', path
            assert result['trace']['normalized'] is None, path
    saved_manifest = (fresh / 'manifest.json').read_bytes()
    cli('upgrade-runtime', '--run', fresh, '--allow-dirty')
    cli('compact', '--run', fresh)
    cli('check', '--run', fresh)
    cli('run', '--run', fresh, '--arm', 'local')
    assert (fresh / 'manifest.json').read_bytes() == saved_manifest, 'upgrade replaced run identity'
    assert (fresh / 'state.json').read_bytes() == final, 'upgrade repeated completed work'
    print('PASS: frozen inputs; 24 queue + 2 replay attempts; audited refutations without waveforms; upgrade preserves history')


if __name__ == '__main__':
    main()
