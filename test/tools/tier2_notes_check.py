#!/usr/bin/env python3
"""Tier-2 export is optional, classification is not. No solvers are run."""
import argparse
import json
from pathlib import Path
import re
import sqlite3
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[2]


def run(argv):
    result = subprocess.run(list(map(str, argv)), capture_output=True, text=True, timeout=90)
    assert result.returncode == 0, (argv, result.returncode, result.stderr[-2000:])
    return result.stderr


def without_note_references(text):
    text = re.sub(r'(?m)^(// ledger:.*; the rest: ).*$', r'\1<details>', text)
    return re.sub(r'(?m)^// assumed about them[^\n]*\n(?:// carry here[^\n]*\n)?',
                  '// assumed about them <details>\n', text)


def counts(stderr):
    row = re.search(r'-- (\d+) Tier-1, (\d+) design constant\(s\), (\d+) Tier-2 not whole, '
                    r'(\d+) Tier-2 not carried \((\d+) (?:written out|individually classified), '
                    r'(\d+) counted by class\)', stderr)
    assert row, stderr
    classes = re.search(r'(?:the class lines in those notes files count|the Tier-2 class counts cover) '
                        r'(\d+) in all', stderr)
    return tuple(map(int, row.groups())) + (int(classes[1]) if classes else None,)


def database(path):
    with sqlite3.connect(path.resolve().as_uri() + '?mode=ro&immutable=1', uri=True) as db:
        tables = dict(db.execute("SELECT name,sql FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"))
        rows = {}
        for table in tables:
            rows[table] = list(db.execute('SELECT * FROM "' + table + '"'))
            if table == 'metadata':
                rows[table] = [(k, '<log>' if k == 'log' else v) for k, v in rows[table]]
        return tables, rows


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--build', type=Path, required=True)
    args = parser.parse_args()
    build = args.build.resolve()
    # These existing corpora exercise partial/blocked/aggregate classifications,
    # carried properties and products with constants but no carried property.
    with tempfile.TemporaryDirectory(prefix='tier2-notes-') as temp:
        work = Path(temp)
        for top in ('partial_reach_unit', 'reason_unit'):
            for unified in (False, True):
                directory = work / (top + ('-unified' if unified else ''))
                directory.mkdir()
                source = ROOT / 'test/tools' / (top + '.sv')
                stderr, files, logs, locations = {}, {}, {}, {}
                for mode in ('on', 'off'):
                    out, log = directory / mode, directory / (mode + '-log')
                    command = [build / 'veval', 'transport', source, '--top', top,
                               '--placement', 'split', '--out', out, '--log', log]
                    if unified:
                        command.append('--result-layout')
                    if mode == 'on':
                        command.append('--tier2-notes')
                    stderr[mode] = run(command)
                    products = out / 'products' if unified else out
                    notes = out / 'tier2' if unified else out / 'Tier2'
                    locations[mode] = (out, products, notes)
                    files[mode] = {p.name: p.read_text() for p in products.glob('*_spec.sv')}
                    logs[mode] = log
                    assert files[mode], 'fixture must produce actual SV'
                    assert bool(list(notes.glob('*_notes.md'))) == (mode == 'on')
                    if mode == 'off':
                        assert not notes.exists(), 'default creates no Tier2 directory'
                        assert 'notes.md' not in ''.join(files[mode].values())
                        assert '0 notes file(s)' in stderr[mode]
                        if unified:
                            assert '`tier2/` contains' not in (out / 'README.md').read_text()
                assert counts(stderr['on']) == counts(stderr['off'])
                assert files['on'].keys() == files['off'].keys()
                assert any(files['on'][n] != files['off'][n] for n in files['on'])
                for name in files['on']:
                    assert without_note_references(files['on'][name]) == without_note_references(files['off'][name]), name
                for name in ('transport.json', 'reach.json', 'graph.json', 'discharge.json'):
                    assert (logs['on'] / name).read_bytes() == (logs['off'] / name).read_bytes(), name
                assert database(logs['on'] / 'consflow.sqlite') == database(logs['off'] / 'consflow.sqlite')

                # In-place regeneration changes only product hash/Job identity,
                # not the actual target, premises, clock/reset or engine fields.
                out, products, notes = locations['on']
                def jobs(where):
                    run([build / 'consflow_jobs', '--out', products, '--jobs', where,
                         '--design', source, '--no-memory-limit', '--engine', 'sby',
                         '--method', 'smtbmc', '--solver', 'boolector'])
                    index = json.loads((where / 'index.json').read_text())
                    return [json.loads((where / j['file']).read_text()) for j in index['jobs']]
                before = jobs(directory / 'jobs-on')
                if top == 'partial_reach_unit':
                    assert before, 'partial fixture must create a real Job'
                original_jobs = json.loads(json.dumps(before))
                foreign = notes / 'keep.txt'
                foreign.write_text('not owned by the product writer\n')
                owned = next(notes.glob('*_notes.md'))
                (products / 'stale_notes.md').write_bytes(owned.read_bytes())
                command = [build / 'veval', 'transport', source, '--top', top, '--placement', 'split',
                           '--out', out, '--log', logs['on']]
                if unified:
                    command.append('--result-layout')
                else:
                    # The legacy root owns its whole subtree and refuses a
                    # foreign file before writing, even with notes disabled.
                    refused = subprocess.run(list(map(str, command)), capture_output=True, text=True, timeout=90)
                    assert refused.returncode != 0 and 'was not generated by veval' in refused.stderr
                    assert foreign.exists() and owned.exists()
                    foreign.unlink()  # remove only our deliberate test intruder
                assert counts(run(command)) == counts(stderr['on'])
                assert not list(out.rglob('*_notes.md')), 'stale generated notes survived'
                if unified:
                    assert foreign.read_text() == 'not owned by the product writer\n'
                after = jobs(directory / 'jobs-off')
                assert len(before) == len(after)
                changed = 0
                for a, b in zip(before, after):
                    a_id, b_id = a.pop('job_id'), b.pop('job_id')
                    for x, y in zip(a['inputs'], b['inputs']):
                        if x['role'] == 'product':
                            changed += x['sha256'] != y['sha256']
                            if x['sha256'] != y['sha256']:
                                assert a_id != b_id, 'changed bytes must invalidate Job identity'
                            x['sha256'] = y['sha256'] = '<product-hash>'
                    assert a == b, 'note flag changed semantic Job fields'
                assert changed or not before, 'an actual Job must exercise a changed header'
                # Re-enable in the same paths: historical output is exactly restored.
                run(command + ['--tier2-notes'])
                assert {p.name: p.read_text() for p in products.glob('*_spec.sv')} == files['on']
                assert jobs(directory / 'jobs-restored') == original_jobs
                print(top, 'unified' if unified else 'legacy', 'counts/products/DB/cleanup/Job identities OK')
    print('Tier-2 optional export checks passed; no solvers run')


if __name__ == '__main__':
    main()
