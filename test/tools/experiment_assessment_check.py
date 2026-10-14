#!/usr/bin/env python3
"""Independent raw lift/replay scalar parity after temporary Results are pruned."""
import argparse
import json
from pathlib import Path
import sqlite3
import sys


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--db', required=True)
    parser.add_argument('--run', required=True)
    parser.add_argument('--out', required=True)
    args = parser.parse_args()
    root = Path(args.run).resolve()
    original = Path(json.loads((root / 'manifest.json').read_text())['output'])

    def mapped(value):
        path = Path(value)
        if not path.is_absolute():
            return root / path
        for parent in (original, root):
            try:
                return root / path.relative_to(parent)
            except ValueError:
                pass
        raise ValueError('native assessment outside registered run: ' + value)

    connection = sqlite3.connect('file:' + str(Path(args.db).resolve()) + '?mode=ro', uri=True)
    groups = []
    operations = connection.execute("SELECT id,run_id,design,arm,operation_key,sequence,phase,command_relative FROM operations WHERE status='success' AND phase IN ('qualify','replay')").fetchall()
    for _, run_id, design, arm, key, sequence, phase, command in operations:
        command_path = root / command
        if not command_path.is_file():
            # A single DB can contain a separate historical cohort: only the
            # requested run root participates in this independent parity check.
            continue
        argv = json.loads(command_path.read_text())['argv']
        option = '--out' if phase == 'qualify' else '--work'
        path = mapped(argv[argv.index(option) + 1])
        if phase == 'replay':
            path /= 'replay.json'
        ledger = json.loads(path.read_text())
        prefix = key + '#' + str(sequence) + ':'
        expected = []
        if phase == 'qualify':
            for proof in ledger['proof_nodes']:
                d2 = proof['d2']
                expected.append(('qualification-proof', prefix + proof['proof_id'], proof.get('source'), proof.get('instance'), proof.get('attempt_ref'), None, d2.get('tier'), d2.get('eligible'), None, None, None, None))
            for prop in ledger['properties']:
                for item in prop['arms']:
                    if item['arm_id'] != arm:
                        continue
                    source = item['source']
                    used = source.get('used_landing') or {}
                    expected.append(('qualification-source', prefix + prop['entry'], prop['entry'], used.get('instance'), used.get('attempt'), source.get('status'), source.get('tier'), None, None, None, None, None))
        else:
            for ordinal, chain in enumerate(ledger['chains']):
                expected.append(('replay-chain', prefix + str(ordinal), chain.get('entry'), chain.get('instance'), (chain.get('candidate') or {}).get('attempt_id'), (chain.get('source_effect') or {}).get('source_status'), None, None, chain.get('highest_refuted'), (chain.get('root_context') or {}).get('confirmed'), chain.get('cost_s'), ledger.get('complete')))
            for entry, value in ledger['source_states'].items():
                expected.append(('replay-source', prefix + entry, entry, None, None, value if isinstance(value, str) else value.get('status'), None, None, None, None, None, None))
        actual = connection.execute('SELECT kind,record_key,source_entry,instance,attempt_id,status,tier,eligible,highest_refuted,root_confirmed,cost_s,completed FROM assessments WHERE run_id=? AND design=? AND arm=? AND substr(record_key,1,?)=? ORDER BY kind,record_key', (run_id, design, arm, len(prefix), prefix)).fetchall()
        if sorted(expected, key=lambda row: (row[0], row[1])) != actual:
            raise RuntimeError('assessment scalar parity differs: ' + key)
        groups.append(dict(operation=key, sequence=sequence, raw_path=str(path), matched_rows=len(expected)))
    if not groups:
        raise RuntimeError('no retained native assessments checked')
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(dict(status='PASS', database=args.db, source_run=str(root), groups=groups,
                                  rows=sum(g['matched_rows'] for g in groups)), indent=2) + '\n')
    print('Native assessment scalar parity PASS:', sum(g['matched_rows'] for g in groups), 'rows')


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, RuntimeError, sqlite3.Error, KeyError) as error:
        print(str(error), file=sys.stderr)
        sys.exit(1)
