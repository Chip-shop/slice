#!/usr/bin/env python3
"""Independent SQLite pilot controls using a bounded saved real Result fixture.

Python only stages/perturbs test inputs and checks SQL/CSV. The native CLI owns
all production interpretation and writes. No solver or historical edit occurs.
"""
import argparse
import copy
import csv
import json
from pathlib import Path
import shutil
import sqlite3
import subprocess
import sys


def need(condition, message):
    if not condition:
        raise RuntimeError(message)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--store', required=True)
    p.add_argument('--run', required=True)
    p.add_argument('--out', required=True)
    args = p.parse_args()
    store, source, out = map(lambda v: Path(v).resolve(), (args.store, args.run, args.out))
    out.mkdir(parents=True, exist_ok=False)
    manifest = json.loads((source / 'manifest.json').read_text())
    state = json.loads((source / 'state.json').read_text())
    old = Path(manifest['output'])

    def relative(path):
        value = Path(path)
        if not value.is_absolute():
            return value
        for parent in (old, source):
            try:
                return value.relative_to(parent)
            except ValueError:
                pass
        raise ValueError('fixture path outside selected source run: ' + str(path))

    design = 'tiny-tpu' if 'tiny-tpu' in state['queues'] else sorted(state['queues'])[0]
    queue_ref = state['queues'][design]
    queue = json.loads((source / relative(queue_ref['path'])).read_text())
    chosen = next(row for row in queue['rows'] if row['arm'] == 'local'
                  and row.get('job') and design + '/local/' + row['id'] + '/first' in state['operations'])
    key = design + '/local/' + chosen['id'] + '/first'
    history = state['operations'][key]
    selected = next(row for row in reversed(history) if any(
        Path(ref['path']).name == 'result.json' for ref in row.get('outputs', [])))
    result_ref = next(ref for ref in selected['outputs'] if Path(ref['path']).name == 'result.json')
    result = json.loads((source / relative(result_ref['path'])).read_text())
    fixture = out / 'fixture'
    fixture.mkdir()

    def copy_file(path):
        rel = relative(path)
        destination = fixture / rel
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source / rel, destination)
        return destination

    for path in ('manifest.json', chosen['job']['path'], result_ref['path'], result['request']['path']):
        copy_file(path)
    command = Path(selected['directory']) / 'command.json'
    if (source / relative(command)).is_file():
        copy_file(command)
    row = copy.deepcopy(chosen)
    row['retry_job'] = None
    fixture_queue = copy.deepcopy(queue)
    fixture_queue['rows'] = [row]
    queue_path = fixture / relative(queue_ref['path'])
    queue_path.parent.mkdir(parents=True, exist_ok=True)
    queue_path.write_text(json.dumps(fixture_queue))
    fixture_state = copy.deepcopy(state)
    fixture_state['queues'] = {design: queue_ref}
    fixture_state['operations'] = {key: [copy.deepcopy(selected)]}
    state_path = fixture / 'state.json'
    state_path.write_text(json.dumps(fixture_state))
    db = out / 'controls.sqlite'
    commands = []

    def cli(*flags, success=True):
        command = [str(store), *map(str, flags)]
        actual = subprocess.run(command, capture_output=True, text=True, timeout=30)
        commands.append(dict(argv=command, code=actual.returncode, stdout=actual.stdout, stderr=actual.stderr))
        need((actual.returncode == 0) == success, actual.stderr or actual.stdout)
        return actual

    def query(sql):
        with sqlite3.connect(db) as connection:
            return connection.execute(sql).fetchall()

    def snapshot():
        with sqlite3.connect(db) as connection:
            return list(connection.iterdump())

    cli('init', '--db', db, '--name', 'store-controls', '--origin', 'historical', '--commit', manifest['commit'])
    import_args = ('import-run', '--db', db, '--run', fixture, '--origin', 'historical', '--design', design, '--arm', 'local')
    cli(*import_args)
    before = snapshot()
    cli(*import_args)
    need(snapshot() == before, 'exact duplicate changed normalized database')
    path = fixture / relative(result_ref['path'])
    original = path.read_bytes()
    changed = copy.deepcopy(result)
    changed['verdict'] = 'unknown' if result['verdict'] != 'unknown' else 'refuted'
    path.write_text(json.dumps(changed))
    rejected = cli(*import_args, success=False)
    need('conflicting existing attempt' in rejected.stderr, 'semantic conflict was not diagnosed')
    need(snapshot() == before, 'conflicting import was not rolled back')
    path.write_bytes(original)
    mutated = copy.deepcopy(fixture_state)
    mutated['operations'][key][0]['wall_s'] = selected.get('wall_s', 0) + 1
    state_path.write_text(json.dumps(mutated))
    cli(*import_args, success=False)
    need(snapshot() == before, 'completed command conflict was not rolled back')
    # New DB: one failed wrapper followed by adopted success reusing that Result.
    # Both row shapes derive from the saved command; only failure/recovery bookkeeping is controlled.
    failed = copy.deepcopy(selected)
    failed.update(status='failed', outputs=[], evidence=[result_ref], cleanup_confirmed=True)
    recovered = copy.deepcopy(selected)
    recovered.update(status='success', wall_s=0, execution_role='reconciled-existing-result')
    fixture_state['operations'][key] = [failed, recovered]
    state_path.write_text(json.dumps(fixture_state))
    db = out / 'reconcile.sqlite'
    cli('init', '--db', db, '--name', 'reconcile-controls', '--origin', 'historical', '--commit', manifest['commit'])
    import_args = ('import-run', '--db', db, '--run', fixture, '--origin', 'historical', '--design', design, '--arm', 'local')
    cli(*import_args)
    need(query('SELECT count(*) FROM attempts')[0][0] == 1, 'reconciliation duplicated solver attempt')
    costs = query('SELECT sequence,status,wall_s FROM operations ORDER BY sequence')
    need(costs == [(0, 'failed', selected.get('wall_s')), (1, 'success', 0.0)], 'original cost was not preserved separately')
    need(query('SELECT outcome,verdict FROM attempts') == [(result['outcome'], result['verdict'])], 'outcome/verdict changed')
    cli('stage-status', '--db', db, '--stage', 'COMPLETE')
    cli('mark-stage', '--db', db, '--stage', 'COMPLETE', '--status', 'completed')
    need(cli('stage-status', '--db', db, '--stage', 'COMPLETE').stdout.strip() == 'completed', 'stage mark failed')
    cli('mark-pruned', '--db', db, '--path', 'missing/attempts/nope/result.json', success=False)
    cli('mark-pruned', '--db', db, '--path', relative(result_ref['path']))
    cli('report', '--db', db, '--out', out / 'before')
    path.unlink()
    state_path.unlink()
    moved = out / 'moved'
    moved.mkdir()
    moved_db = moved / 'results.sqlite'
    db.rename(moved_db)
    db = moved_db
    cli('report', '--db', db, '--out', out / 'after')
    for file in (out / 'before').iterdir():
        need(file.read_bytes() == (out / 'after' / file.name).read_bytes(), 'DB-only moved report differs: ' + file.name)
    need(cli('stage-status', '--db', db, '--stage', 'COMPLETE').stdout.strip() == 'completed', 'moved stage status failed')
    # Import a separate bounded design/local view and compare SQL directly to
    # raw native fields. This oracle does not reuse the C++ normalization.
    db = out / 'assessment-parity.sqlite'
    cli('init', '--db', db, '--name', 'assessment-parity', '--origin', 'historical', '--commit', manifest['commit'])
    cli('import-run', '--db', db, '--run', source, '--origin', 'historical', '--design', design, '--arm', 'local')
    expected = []
    for key, history in state['operations'].items():
        if not key.startswith(design + '/local/'):
            continue
        for sequence, operation in enumerate(history):
            if operation['status'] != 'success':
                continue
            phase = 'qualification' if '/local/qualify/' in key else 'replay' if '/local/replay/' in key else None
            if not phase:
                continue
            for ref in operation['outputs']:
                if Path(ref['path']).name != ('lift.json' if phase == 'qualification' else 'replay.json'):
                    continue
                raw = json.loads((source / relative(ref['path'])).read_text())
                prefix = key + '#' + str(sequence) + ':'
                if phase == 'qualification':
                    for proof in raw['proof_nodes']:
                        expected.append(('qualification-proof', prefix + proof['proof_id'], proof.get('source'), proof.get('instance'), proof.get('attempt_ref'), None, proof['d2'].get('tier'), proof['d2'].get('eligible'), None, None, None, None))
                    for prop in raw['properties']:
                        for arm in prop['arms']:
                            if arm['arm_id'] != 'local':
                                continue
                            source_row = arm['source']
                            used = source_row.get('used_landing') or {}
                            expected.append(('qualification-source', prefix + prop['entry'], prop['entry'], used.get('instance'), used.get('attempt'), source_row.get('status'), source_row.get('tier'), None, None, None, None, None))
                else:
                    for ordinal, chain in enumerate(raw['chains']):
                        expected.append(('replay-chain', prefix + str(ordinal), chain.get('entry'), chain.get('instance'), (chain.get('candidate') or {}).get('attempt_id'), (chain.get('source_effect') or {}).get('source_status'), None, None, chain.get('highest_refuted'), (chain.get('root_context') or {}).get('confirmed'), chain.get('cost_s'), raw.get('complete')))
                    for entry, value in raw['source_states'].items():
                        expected.append(('replay-source', prefix + entry, entry, None, None, value if isinstance(value, str) else value.get('status'), None, None, None, None, None, None))
    actual = query("SELECT kind,record_key,source_entry,instance,attempt_id,status,tier,eligible,highest_refuted,root_confirmed,cost_s,completed FROM assessments WHERE design='" + design.replace("'", "''") + "' AND arm='local' ORDER BY kind,record_key")
    need(sorted(expected, key=lambda r: (r[0], r[1])) == actual, 'native qualification/replay scalar assessment parity differs')
    assessment_count = len(expected)
    (out / 'controls.json').write_text(json.dumps(dict(status='PASS', commands=commands,
        source_run=str(source), source_design=design, source_result=result_ref['path'], exact_duplicate=True,
        semantic_conflict_rollback=True, command_conflict_rollback=True,
        reconcile_cost_rows=costs, moved_db_report_without_raw_result_state=True,
        independent_raw_assessment_records_matched=assessment_count), indent=2) + '\n')
    print('Native store duplicate/conflict/rollback/reconcile/prune/moved-report controls PASS')


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as error:
        print(str(error), file=sys.stderr)
        sys.exit(1)
