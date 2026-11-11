#!/usr/bin/env python3
"""The SQLite catalog retains the exact existing Jobs without per-Job files."""
from pathlib import Path
import json
import os
import sqlite3
import subprocess
import sys
import tempfile

veval, jobs, root, work = map(Path, sys.argv[1:])
work.mkdir(parents=True, exist_ok=True)
out = Path(tempfile.mkdtemp(prefix='jobs-store-', dir=work))
env = dict(os.environ, PATH=str(Path.home()/'.local/bin') + ':' + os.environ['PATH'])


def run(*args, success=True):
    result = subprocess.run([str(a) for a in args], cwd=root, env=env,
                            text=True, capture_output=True, timeout=120)
    if (result.returncode == 0) != success:
        raise AssertionError(result.stdout + result.stderr)
    return result


design = root/'test/tools/sby_unit_design.v'
run(veval, 'transport', root/'test/tools/sby_unit.sv', design, '--top', 'sby_unit',
    '--out', out/'products', '--log', out/'log')
base = [jobs, '--out', out/'products', '--design', design, '--no-memory-limit',
        '--whole-design', 'sby_unit', '--whole-design-policy', 'keep']
run(*base, '--jobs', out/'files')
store = out/'compact/catalog.sqlite'
run(*base, '--store', store)
with sqlite3.connect(store) as db:
    actual = {key: json.loads(body) for key, body in db.execute('SELECT job_id,body FROM check_templates')}
    index = json.loads(db.execute("SELECT value FROM metadata WHERE key='check.templates.index'").fetchone()[0])
expected_index = json.loads((out/'files/index.json').read_text())
expected = {r['job_id']: json.loads((out/'files'/r['file']).read_text()) for r in expected_index['jobs']}
assert actual and actual == expected, 'template content or identity changed'
assert index['schema'] == 'consflow-template-index/1'
assert index['skipped'] == expected_index['skipped']
assert index['products'] == expected_index['products']
assert index['jobs'] == [{k: v for k, v in r.items() if k != 'file'} for r in expected_index['jobs']]
assert not list((out/'compact').rglob('*.json')), 'SQLite export created per-Job JSON'
run(*base, '--store', store, success=False)
with sqlite3.connect(store) as db:
    assert {key: json.loads(body) for key, body in db.execute('SELECT job_id,body FROM check_templates')} == actual
print(f'PASS: {len(actual)} identical Jobs in SQLite; no per-Job files; replacement refused')
