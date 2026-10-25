#!/usr/bin/env python3
"""Exercise sourced unit qualification/replay with generation mounted read-only."""
import argparse
from collections import Counter
import errno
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
    parser = argparse.ArgumentParser()
    parser.add_argument('phase', choices=('prepare', 'consume'))
    parser.add_argument('--out', required=True)
    parser.add_argument('--build', required=True)
    parser.add_argument('--parallel', action='store_true', help='exercise the direct process pool under a hard cgroup cap')
    args = parser.parse_args()
    out = Path(args.out).resolve()
    fresh = out / 'fresh'
    generation = out / 'generation'
    env = dict(os.environ, CONSFLOW_BUILD_DIR=str(Path(args.build).resolve()),
               PYTHONDONTWRITEBYTECODE='1', TMPDIR=str((out if args.phase == 'prepare' else fresh) / 'tmp'))
    Path(env['TMPDIR']).mkdir(parents=True, exist_ok=True)
    transcript = (out if args.phase == 'prepare' else fresh) / 'copy-check.txt'

    def cli(*command):
        argv = [sys.executable, '-B', str(ROOT / 'scripts/run_evaluation.py'), *map(str, command)]
        with transcript.open('a') as log:
            log.write('COMMAND ' + ' '.join(argv) + '\n')
            log.flush()
            subprocess.run(argv, cwd=ROOT, env=env, stdout=log, stderr=subprocess.STDOUT, check=True)

    if args.phase == 'prepare':
        config = _inputs(out)
        if args.parallel:
            settings = json.loads(config.read_text())
            settings['reserve_gb'] = 0
            config.write_text(json.dumps(settings, indent=2) + '\n')
        cli('init', '--config', config, '--out', generation,
            '--oss-cad-bin', Path('~/.local/oss-cad-suite/bin').expanduser(), '--tool-dir', '/usr/local/bin')
        cli('prepare', '--run', generation)
        cli('remeasure', '--run', generation, '--out', fresh, '--build', args.build)
        print('Prepared sourced discharge generation and an empty measurement run.', flush=True)
        return

    original_files = [p for p in generation.rglob('*') if p.name.startswith('consflow.sqlite')]
    assert original_files, 'no original generation databases'
    originals = {p: p.read_bytes() for p in original_files}
    for path in original_files:
        try:
            with path.open('ab'):
                pass
        except OSError as error:
            assert error.errno == errno.EROFS, error
        else:
            raise AssertionError('generation must actually be mounted read-only: ' + str(path))
    for arm in ('local', 'ablation', 'all-depth', 'direct'):
        flags = ('--workers', '4', '--pool-memory-gb', '16', '--admission-gb', '.25') if args.parallel and arm == 'direct' else ()
        cli('run', '--run', fresh, '--arm', arm, *flags)
    for arm in ('local', 'ablation', 'all-depth', 'direct'):
        cli('qualify', '--run', fresh, '--arm', arm)
    for arm in ('local', 'all-depth'):
        cli('replay', '--run', fresh, '--arm', arm)
    cli('report', '--run', fresh)
    state = json.loads((fresh / 'state.json').read_text())
    assert set(state['database_copies']) == {'discharge/full', 'discharge/isolation'}
    for item in state['database_copies'].values():
        assert Path(item['path']).is_relative_to(fresh / 'context-databases')
        assert item['prepared_wall_s'] >= 0
    for key, history in state['operations'].items():
        if '/qualify/' not in key and '/replay/' not in key:
            continue
        receipt = json.loads((Path(history[-1]['directory']) / 'command.json').read_text())
        argv = receipt['argv']
        database = Path(argv[argv.index('--database') + 1])
        assert database.is_relative_to(fresh / 'context-databases'), (key, database)
        assert receipt['status'] == 'success' and receipt['cleanup_confirmed']
        if '/qualify/' in key:
            assert Path(argv[argv.index('--log') + 1]).is_relative_to(generation)
    ledger_path = next((fresh / 'commands/discharge/all-depth/qualify').glob('*/try-*/lift.json'))
    ledger = json.loads(ledger_path.read_text())
    states = Counter(arm['source']['status'] for prop in ledger['properties'] for arm in prop['arms'])
    assert states['verified'] == 4 and states['refuted'] == 1, states
    with sqlite3.connect(fresh / 'results.sqlite') as database:
        assert database.execute('SELECT count(*) FROM attempts').fetchone()[0] == 26
    if args.parallel:
        session = state['scheduling_runs'][-1]
        assert session['status'] == 'completed' and session['started'] == session['completed'] == 5, session
        assert 2 <= session['max_observed_concurrency'] <= 4, session
        assert session['pool_memory_bytes'] <= 16 * 1024 ** 3
        assert all(history[-1]['scheduling']['mode'] == 'parallel'
                   for key, history in state['operations'].items() if '/direct/' in key and key.endswith('/first'))
        pool_state = (fresh / 'state.json').read_bytes()
        cli('run', '--run', fresh, '--arm', 'direct', '--workers', '4', '--pool-memory-gb', '16', '--admission-gb', '.25')
        assert (fresh / 'state.json').read_bytes() == pool_state, 'resume repeated pool work'
    before = (fresh / 'state.json').read_bytes()
    cli('qualify', '--run', fresh, '--arm', 'all-depth')
    cli('replay', '--run', fresh, '--arm', 'local')
    assert (fresh / 'state.json').read_bytes() == before, 'resume repeated completed work'
    assert all(p.read_bytes() == data for p, data in originals.items()), 'generation changed'
    assert set(original_files) == {p for p in generation.rglob('*') if p.name.startswith('consflow.sqlite')}
    print('PASS: real read-only generation; 24 checks + 2 replays; all four qualifications; '
          'known source results; writable snapshots reused; original databases unchanged.', flush=True)


if __name__ == '__main__':
    main()
