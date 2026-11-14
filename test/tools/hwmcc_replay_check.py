#!/usr/bin/env python3
"""The HWMCC route of evaluate.sh end to end on the attributed discharge corpus.

Jobs are generated with --memory cgroup, measured one container per Job by the
matrix, and the Deepest counterexamples are replayed from those measured
ancestor Results: replay must start no solver. Generating the matrix must not
change the propagation table. Exit 77 when podman or a user systemd is absent.
"""
import argparse
import csv
import json
import os
from pathlib import Path
import shutil
import sqlite3
import subprocess

ROOT = Path(__file__).resolve().parents[2]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--out', default=str(ROOT / 'experiment' / ('hwmcc-route-test-%d' % os.getpid())))
    parser.add_argument('--build', default=str(ROOT / 'build'))
    parser.add_argument('--image', help='an already built evaluate.sh image directory to reuse')
    args = parser.parse_args()
    if not shutil.which('podman') or subprocess.run(['systemctl', '--user', 'is-system-running'],
                                                    capture_output=True).returncode not in (0, 1):
        print('SKIP: needs podman and a user systemd')
        raise SystemExit(77)
    out, build = Path(args.out).resolve(), Path(args.build).resolve()
    assert out.is_relative_to(ROOT / 'experiment') and not out.exists(), out
    out.mkdir(parents=True)
    run = out / 'campaign'
    env = dict(os.environ, CONSFLOW_BUILD_DIR=str(build))
    calls = 0

    def invoke(phase, *extra, ok=True):
        nonlocal calls
        calls += 1
        command = ['bash', str(ROOT / 'scripts/experiments/evaluate.sh'), phase,
                   '--run', str(run), *map(str, extra)]
        log = out / ('%02d-%s.log' % (calls, phase))
        with log.open('w') as stream:
            code = subprocess.run(command, cwd=ROOT, env=env, stdout=stream,
                                  stderr=subprocess.STDOUT, timeout=3600).returncode
        assert (code == 0) == ok, (phase, code, log.read_text()[-2000:])
        return log.read_text()

    # The corpus split exactly as native_batch_check.py does it, without its
    # refused negative: RTL modules and the source wrapper, bytes unchanged.
    corpus = (ROOT / 'test/tools/discharge_unit.sv').read_text()
    split = corpus.index('module discharge_unit(')
    design, spec = out / 'design.sv', out / 'spec.sv'
    design.write_text(corpus[:split])
    spec.write_text('// Source: test/tools/discharge_unit.sv; wrapper unchanged.\n' + corpus[split:])
    invoke('prepare', '--spec', spec, '--top', 'discharge_unit', '--design', design,
           '--timeout', '3600', '--memory', 'cgroup')
    index = json.loads((run / 'full/jobs/index.json').read_text())
    for job in index['jobs']:
        engine = json.loads((run / 'full/jobs' / job['file']).read_text())['engine']
        assert engine['timeout_s'] == 3600 and engine['memory_gb'] is None, engine

    table = lambda name: list(csv.DictReader((run / 'tables' / name).open()))
    invoke('tables')
    before = table('propagation.csv')

    # Without measured ancestors there is nothing replay may read.
    text = invoke('replay', ok=False)
    assert 'reads the ancestor Results the HWMCC matrix measured' in text, text

    if args.image:
        (run / 'image').symlink_to(Path(args.image).resolve())
    else:
        invoke('image')
    invoke('matrix')
    matrix = sqlite3.connect(run / 'matrix/results.sqlite')
    rows = lambda q: matrix.execute(q).fetchall()
    # The matrix leaves out Top Jobs of sources without a below-top landing.
    lowering = sqlite3.connect(run / 'full/log/consflow.sqlite')
    root = lowering.execute('SELECT instance FROM instances ORDER BY depth LIMIT 1').fetchone()[0]
    source = lambda e: e
    generated_top = {source(j['source_entry']) for j in index['jobs'] if j['instance'] == root}
    queued_top = {source(e) for (e,) in rows("SELECT source_entry FROM members WHERE arm='direct'")}
    assert queued_top < generated_top, (queued_top, generated_top)
    invoke('tables')
    assert table('propagation.csv') == before, (before, table('propagation.csv'))
    top_only = {r['source'] for r in before if r['below_top_landings'] == '0' and r['top_landing'] == '1'}
    assert top_only and top_only <= generated_top - queued_top, (top_only, before)

    # A separately rooted leaf still needs its Top checks. The explicit all
    # cohort admits those without changing the main propagation denominator.
    all_matrix = out / 'all-source-top'
    command = ['bash', str(ROOT / 'scripts/experiments/hwmcc_matrix.sh'), 'prepare', str(all_matrix),
               '--jobs', str(run / 'full/jobs'), '--lowering', str(run / 'full/log/consflow.sqlite'),
               '--image', str(run / 'image'), '--mount', str(run), '--cohort', 'all', '--arms', 'direct']
    selected = subprocess.run(command, cwd=ROOT, env=env, capture_output=True, text=True, timeout=120)
    assert selected.returncode == 0, selected.stderr
    with sqlite3.connect(all_matrix / 'results.sqlite') as direct_db:
        selected_top = {source(e) for (e,) in direct_db.execute("SELECT source_entry FROM members")}
        assert selected_top == generated_top and top_only <= selected_top, (selected_top, generated_top)
        assert direct_db.execute('SELECT DISTINCT arm FROM members').fetchall() == [('direct',)]
        assert direct_db.execute('SELECT DISTINCT instance FROM members').fetchall() == [(root,)]
        assert direct_db.execute('SELECT count(*) FROM jobs').fetchone()[0] == \
            direct_db.execute('SELECT count(DISTINCT job_id) FROM members').fetchone()[0]
        assert direct_db.execute("SELECT value FROM metadata WHERE key='cohort'").fetchone() == ('all',)
    assert rows("SELECT value FROM metadata WHERE key='cohort'") == [('below-top',)]
    assert {source(e) for (e,) in rows("SELECT source_entry FROM members WHERE arm='direct'")} == queued_top
    print('Matrix cohorts: default below-top unchanged; explicit all/direct includes every generated Top source.')

    # Keep the single-path Top-only cohort checks above. For the replay
    # lifecycle, expose the existing CE via split port bindings; do not
    # depend on the retired inference extension to create a local candidate.
    cohort_run = run
    matrix.close()
    lowering.close()
    run = out / 'replay-campaign'
    invoke('prepare', '--spec', spec, '--top', 'discharge_unit', '--design', design,
           '--placement', 'split', '--timeout', '3600', '--memory', 'cgroup')
    (run / 'image').symlink_to((cohort_run / 'image').resolve())
    invoke('tables')
    before = table('propagation.csv')
    invoke('matrix')
    matrix = sqlite3.connect(run / 'matrix/results.sqlite')
    invoke('tables')
    assert table('propagation.csv') == before
    invoke('measure')
    assert rows("SELECT count(*) FROM jobs WHERE status!='completed' OR result_path IS NULL") == [(0,)], \
        rows('SELECT job_id,status,reason FROM jobs')
    assert rows("SELECT DISTINCT job_memory_bytes FROM job_resources") == [(120000000000,)]
    invoke('tables')
    assert table('propagation.csv')[0].keys() == before[0].keys()
    after = {r['source']: r for r in table('propagation.csv')}
    for r in before:
        for key in ('below_top_landings', 'top_landing', 'not_lowered'):
            assert after[r['source']][key] == r[key], (r, after[r['source']])

    invoke('qualify', '--arm', 'local')
    invoke('replay')
    replay = json.loads((run / 'replay/work/replay.json').read_text())
    assert replay['complete'] and replay['candidates'] > 0, replay
    assert replay['executed_jobs'] == [] and replay['measured_jobs'], replay
    # All measured ancestors share one qualification process, so its typed
    # source/product readback cache survives across both ancestors and chains.
    qualification_dirs = sorted((run / 'replay/work').glob('qualification-*'))
    assert len(qualification_dirs) == 1, qualification_dirs
    expected_qualification = str(qualification_dirs[0] / 'lift.json')
    assert replay['measured_ancestors']['resource_policy'] == 'hwmcc-2025', replay['measured_ancestors']
    assert replay['measured_ancestors']['job_memory_bytes'] == 120000000000, replay['measured_ancestors']
    measured = {j for (j,) in rows('SELECT job_id FROM jobs')}
    for chain in replay['chains']:
        for rung in chain['ladder']:
            assert rung['source'] in ('measured', 'reused', 'no-job'), rung
            assert rung['source'] == 'no-job' or rung['job_id'] in measured, rung
            if rung.get('qualification_ref'):
                assert rung['qualification_ref'] == expected_qualification, rung
    # Known answer (test/tools/discharge_unit.sv): p_gnt_holds fails at the root.
    effects = {c['source_entry']: c['source_effect']['source_status'] for c in replay['chains']}
    assert effects.get('discharge_unit.p_gnt_holds') == 'refuted', effects
    chains = replay['chains']
    text = invoke('replay')
    assert 'Resuming after %d completed chains' % len(chains) in text, text
    resumed = json.loads((run / 'replay/work/replay.json').read_text())
    assert resumed['chains'] == chains and resumed['measured_jobs'] == replay['measured_jobs'], resumed
    assert sorted((run / 'replay/work').glob('qualification-*')) == qualification_dirs
    # The same chain over altered copies of the measured file: an ancestor the
    # runner ended without a Result answers nothing; a pending one stops replay.
    saved = json.loads((run / 'replay/measured.json').read_text())
    top_job = chains[0]['ladder'][-1]['job_id']

    def direct_replay(name, change):
        changed = json.loads(json.dumps(saved))
        for row in changed['jobs']:
            if row['job_id'] == top_job:
                row.update(change)
        (out / (name + '.json')).write_text(json.dumps(changed))
        command = [str(build / 'consflow_replay'), '--database', str(run / 'qualification/local/results.sqlite'),
                   '--jobs', str(run / 'full/jobs'), '--work', str(out / name),
                   '--initial-ledger', str(run / 'qualification/local/lift.json'), '--runtime', str(ROOT),
                   '--manifest', str(run / 'replay/runtime.json'), '--qualifier', str(build / 'consflow_qualify'),
                   '--arm', 'local', '--reuse-only', 'true', '--measured', str(out / (name + '.json')),
                   '--native-supervisor', str(build / 'veval')]
        return subprocess.run(command, cwd=ROOT, capture_output=True, text=True, timeout=600)
    failed = direct_replay('replay-no-result', {'status': 'infrastructure-failed', 'outcome': 'error', 'verdict': None,
                                                'result_path': None, 'reason': 'adapter exit 137; no unique matching Result'})
    assert failed.returncode == 0, failed.stderr
    chain = json.loads((out / 'replay-no-result/replay.json').read_text())['chains'][0]
    assert chain['stop_reason'] == 'not-decided-at' and chain['source_effect']['source_status'] == 'refuted-below', chain
    assert chain['ladder'][-1]['measured_status'] == 'infrastructure-failed', chain
    pending = direct_replay('replay-pending', {'status': 'pending', 'result_path': None})
    assert pending.returncode == 2 and "finish `measure' first" in pending.stderr, pending.stderr

    invoke('tables')
    deepest = {r['source']: r for r in table('sources.csv') if r['method'] == 'Deepest'}
    assert deepest['discharge_unit.p_gnt_holds']['source_status'] == 'refuted', deepest
    print('HWMCC route: cgroup Jobs, matrix-independent propagation, measured replay (%d chains, %d measured Jobs) passed'
          % (len(chains), len(replay['measured_jobs'])))


if __name__ == '__main__':
    main()
