#!/usr/bin/env python3
"""Omitting legacy JSON must preserve products and all native database rows."""
from pathlib import Path
import json
import os
import sqlite3
import subprocess
import sys
import tempfile

veval, root, work = (Path(p).resolve() for p in sys.argv[1:])
work.mkdir(parents=True, exist_ok=True)
out = Path(tempfile.mkdtemp(prefix='log-format-', dir=work))
env = dict(os.environ, PATH=str(Path.home()/'.local/bin') + ':' + os.environ['PATH'])
reports = ('transport.json', 'reach.json', 'graph.json', 'discharge.json')


def run(*args, good=True):
    result = subprocess.run([str(veval), *map(str, args)], cwd=root, env=env,
                            capture_output=True, text=True, timeout=90)
    assert (result.returncode == 0) == good, result.stdout + result.stderr
    return result


def normalize(value, prefix):
    if isinstance(value, str):
        return value.replace(str(prefix), 'OUTPUT')
    return value


def database(prefix):
    with sqlite3.connect((prefix/'log/consflow.sqlite').as_uri() + '?mode=ro&immutable=1', uri=True) as db:
        tables = [r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")]
        result = {}
        for table in tables:
            name = '"' + table.replace('"', '""') + '"'
            result[table] = (db.execute(f'PRAGMA table_info({name})').fetchall(),
                             [tuple(normalize(v, prefix) for v in row)
                              for row in db.execute(f'SELECT * FROM {name} ORDER BY rowid')])
        return result


def products(prefix):
    return {p.relative_to(prefix/'products'): normalize(p.read_text(), prefix)
            for p in (prefix/'products').rglob('*') if p.is_file()}


default, compact, threaded = out/'default', out/'sqlite', out/'threaded'
for lane, flags in ((default, []), (compact, ['--log-format', 'sqlite']),
                    (threaded, ['--log-format', 'sqlite', '-j16'])):
    run('transport', root/'test/tools/sby_unit.sv', root/'test/tools/sby_unit_design.v',
        '--top', 'sby_unit', '--out', lane/'products', '--log', lane/'log',
        '--generation-profile', lane/'profile.jsonl', *flags)
    assert (lane/'log/effective_config.json').is_file()
assert all((default/'log'/name).is_file() for name in reports)
assert not any((compact/'log'/name).exists() for name in reports)
assert products(default) and products(default) == products(compact)
assert database(default) == database(compact), 'native records changed when JSON was omitted'
assert products(compact) == products(threaded), 'worker count changed products'
assert database(compact) == database(threaded), 'worker count changed database rows'
phases = {r['phase'] for r in map(json.loads, (compact/'profile.jsonl').read_text().splitlines())}
assert {'logs.graph-build', 'logs.database', 'generation'} <= phases
assert not any('logs.' + name.removesuffix('.json') + '-json' in phases for name in reports)

# Reject stale diagnostics before attempting to elaborate even a missing input.
# Never silently leave a JSON reader observing a different run from SQLite.
for name in reports:
    stale = out/'stale'/name
    stale.parent.mkdir(exist_ok=True)
    stale.write_text('previous run\n')
    result = run('transport', out/'nonexistent.sv', '--log', stale.parent,
                 '--log-format', 'sqlite', good=False)
    assert 'choose a fresh log directory' in result.stderr
    assert stale.read_text() == 'previous run\n'
    assert not (stale.parent/'consflow.sqlite').exists()
    stale.unlink()
print(f'PASS: identical products and all {len(database(default))} tables; no duplicate JSON; stale reports refused')
