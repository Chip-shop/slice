#!/usr/bin/env python3
"""Exercise native experiment phases on the attributed discharge corpus."""
import argparse
import json
import os
from pathlib import Path
import sqlite3
import subprocess

ROOT = Path(__file__).resolve().parents[2]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--out', required=True)
    parser.add_argument('--build', default=str(ROOT / 'build'))
    args = parser.parse_args()
    out, build = Path(args.out).resolve(), Path(args.build).resolve()
    assert out.is_relative_to(ROOT / 'experiment') and not out.exists(), out
    out.mkdir(parents=True)
    run = out / 'campaign'
    env = dict(os.environ, CONSFLOW_BUILD_DIR=str(build))
    calls = 0

    def invoke(phase, *extra):
        nonlocal calls
        calls += 1
        command = ['bash', str(ROOT / 'scripts/experiments/evaluate.sh'), phase,
                   '--run', str(run), *map(str, extra)]
        with (out / ('%02d-%s.log' % (calls, phase))).open('w') as log:
            subprocess.run(command, cwd=ROOT, env=env, stdout=log,
                           stderr=subprocess.STDOUT, check=True, timeout=120)

    # Separate the already attributed corpus's RTL and source-spec modules.
    # The source statements and hardware bodies are copied byte for byte;
    # the solver's design input must not contain unencoded source SVA.
    corpus = (ROOT/'test/tools/discharge_unit.sv').read_text()
    split = corpus.index('module discharge_unit(')
    design, spec = out/'design.sv', out/'spec.sv'
    design.write_text(corpus[:split])
    spec.write_text('// Source: test/tools/discharge_unit.sv; unchanged source wrapper.\n'+corpus[split:])
    invoke('prepare', '--spec', spec,
           '--top', 'discharge_unit', '--design', design,
           '--timeout', '20', '--memory', '4')
    db = sqlite3.connect(run/'verification/results.sqlite')
    def rows(query):
        return db.execute(query).fetchall()
    inventory = rows('SELECT arm,entry,instance,job_id FROM runtime_queue ORDER BY arm,entry,instance')
    assert inventory and {r[0] for r in inventory} == {'local','ablation','all-depth','direct'}
    invoke('prepare')
    assert inventory == rows('SELECT arm,entry,instance,job_id FROM runtime_queue ORDER BY arm,entry,instance')
    invoke('pause')
    invoke('run', '--arm', 'local')
    assert rows("SELECT count(*) FROM runtime_queue WHERE status='complete'")[0][0] == 0
    invoke('resume', '--arm', 'local')
    answers = dict(rows("SELECT entry,verdict FROM runtime_queue WHERE arm='local'"))
    assert answers['discharge_unit.p_gnt_needs_req'] == 'proved', answers
    assert answers['discharge_unit.p_gnt_holds'] == 'refuted', answers
    attempts = rows('SELECT attempt_id FROM attempts ORDER BY attempt_id')
    invoke('run', '--arm', 'local')
    assert attempts == rows('SELECT attempt_id FROM attempts ORDER BY attempt_id')
    # Simulate a coordinator dying between durable Result and SQL registration.
    db.execute("UPDATE runtime_queue SET status='running' WHERE arm='local' AND entry='discharge_unit.p_gnt_holds'")
    db.commit()
    invoke('run', '--arm', 'local')
    assert attempts == rows('SELECT attempt_id FROM attempts ORDER BY attempt_id')
    invoke('qualify', '--arm', 'local')
    invoke('replay')
    replay = json.loads((run/'replay/work/replay.json').read_text())
    assert replay['complete'], replay
    assert any(c['source_effect']['source_status'] == 'refuted' for c in replay['chains']), replay
    # These are the other three native scheduling arms, using the same corpus.
    for arm in ['ablation', 'all-depth', 'direct']:
        invoke('run', '--arm', arm)
        if arm != 'ablation':
            invoke('qualify', '--arm', arm)
    assert rows("SELECT count(*) FROM runtime_queue WHERE arm='ablation' AND status='complete'")[0][0] > 0
    assert not rows("SELECT arm,entry,status FROM runtime_queue WHERE status NOT IN ('complete','ineligible')")
    assert not rows("SELECT entry FROM runtime_queue WHERE status='complete' AND outcome!='completed'")
    assert 'runtime.files' in dict(rows('SELECT key,value FROM metadata'))
    assert all(not path.name.endswith('.work') for path in (run/'verification/attempts').rglob('*'))
    assert not list((run/'verification/attempts').rglob('*.vcd'))
    invoke('report')
    print('Native batch: prepare/resume, four arms, nonempty-Am pairing, pause, crash adoption, qualification and replay passed')
    print('Actual attempts:', rows('SELECT arm,count(*) FROM attempts GROUP BY arm'))


if __name__ == '__main__':
    main()
