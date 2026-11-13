#!/usr/bin/env python3
"""Compare transport outputs, or a stored lowering bundle and a transport run.

Only output-directory prefixes are normalized. JSON reports are compared byte
for byte. SQLite rows are streamed in rowid order to avoid loading large logs.
"""
import argparse
import hashlib
import json
import sqlite3
from pathlib import Path


def sha256(path):
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        while block := stream.read(8 * 1024 * 1024):
            digest.update(block)
    return digest.hexdigest()


def identifier(name):
    return '"' + name.replace('"', '""') + '"'


def normalized(value, prefix):
    return value.replace(str(prefix), 'OUTPUT')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('old', type=Path)
    parser.add_argument('new', type=Path)
    parser.add_argument('--old-bundle', action='store_true',
                        help='OLD contains lowering.sqlite with stored products')
    parser.add_argument('--new-sqlite-only', action='store_true',
                        help='NEW deliberately omits the four legacy JSON reports; compare all products and tables')
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    old, new = args.old.resolve(), args.new.resolve()
    prefixes = [old / '.generate' if args.old_bundle else old, new]
    files = [old / ('lowering.sqlite' if args.old_bundle else 'log/consflow.sqlite'),
             new / 'log/consflow.sqlite']
    dbs = [sqlite3.connect(p.as_uri() + '?mode=ro', uri=True) for p in files]
    checks = {'old': str(old), 'new': str(new), 'tables': {}, 'products': {},
              'reports': {}, 'excluded': {}, 'post_transport_tables': {}}
    report_names = ['transport.json', 'graph.json', 'reach.json', 'discharge.json']
    if args.new_sqlite_only:
        checks['omitted_new_reports'] = {name: not (new / 'log' / name).exists()
                                         for name in report_names}
    tables = [{row[0] for row in db.execute(
        "SELECT name FROM sqlite_master WHERE type='table'")} for db in dbs]
    permitted_old_only = {'bundle_files', 'check_templates'} if args.old_bundle else set()
    checks['table_inventory_equal'] = tables[0] - permitted_old_only == tables[1]
    compare_tables = tables[0] & tables[1]
    if args.old_bundle:
        compare_tables -= {'metadata'}
        checks['excluded'] = {
            'metadata': 'Bundle packaging and raw transport have different metadata contracts.',
            'old_only_tables': sorted(permitted_old_only),
            'reports': 'Original JSON files were removed by successful bundle packaging.'}
    elif not args.new_sqlite_only:
        for name in report_names:
            hashes = [sha256(p / 'log' / name) for p in [old, new]]
            checks['reports'][name] = {'equal': hashes[0] == hashes[1], 'sha256': hashes}
    if args.new_sqlite_only:
        checks['excluded']['new_reports'] = (
            'Explicit --new-sqlite-only comparison: all four JSON reports must be absent in NEW. '
            'This compares products and database records, not raw JSON equality.')
    for table in sorted(compare_tables):
        quoted = identifier(table)
        schemas = [db.execute('PRAGMA table_info(' + quoted + ')').fetchall() for db in dbs]
        hashes, counts = [], []
        for db, prefix in zip(dbs, prefixes):
            digest, count = hashlib.sha256(), 0
            for row in db.execute('SELECT * FROM ' + quoted + ' ORDER BY rowid'):
                value = normalized(json.dumps(row, ensure_ascii=False, separators=(',', ':')), prefix)
                digest.update(value.encode()); digest.update(b'\n')
                count += 1
            hashes.append(digest.hexdigest()); counts.append(count)
        checks['tables'][table] = {
            'equal': schemas[0] == schemas[1] and hashes[0] == hashes[1],
            'rows': counts, 'sha256': hashes}
        print(table, counts, checks['tables'][table]['equal'], flush=True)
        if args.old_bundle and table == 'environment_dependencies':
            # Jobs.cpp calls annotateEnvironment after transport has finished.
            # Keep the mismatching hashes as evidence, and require the raw
            # transport side to be empty, rather than pretending equality.
            record = checks['tables'].pop(table)
            record.update({
                'schema_equal': schemas[0] == schemas[1],
                'raw_transport_empty': counts[1] == 0,
                'reason': 'Populated by consflow_jobs via runtime/Environment.cpp, after transport.'})
            checks['post_transport_tables'][table] = record
    old_names = set()
    if args.old_bundle:
        stored = dbs[0].execute(
            "SELECT path,body,sha256 FROM bundle_files WHERE path LIKE 'products/%' ORDER BY path")
    else:
        stored = ((str(p.relative_to(old)), p.read_text(), None)
                  for p in sorted((old / 'products').rglob('*')) if p.is_file())
    for name, body, expected_hash in stored:
        old_names.add(name)
        path = new / name
        checks['products'][name] = {
            'stored_hash_valid': expected_hash is None or hashlib.sha256(body.encode()).hexdigest() == expected_hash,
            'equal': path.exists() and normalized(body, prefixes[0]) == normalized(path.read_text(), prefixes[1])}
    new_names = {str(p.relative_to(new)) for p in (new / 'products').rglob('*') if p.is_file()}
    checks['product_inventory_equal'] = old_names == new_names
    checks['all_passed'] = (
        checks['table_inventory_equal'] and checks['product_inventory_equal']
        and all(v['equal'] for group in ['reports', 'tables', 'products'] for v in checks[group].values())
        and all(v['stored_hash_valid'] for v in checks['products'].values())
        and all(checks.get('omitted_new_reports', {}).values())
        and all(v['schema_equal'] and v['raw_transport_empty']
                for v in checks['post_transport_tables'].values()))
    args.output.write_text(json.dumps(checks, indent=2) + '\n')
    for db in dbs:
        db.close()
    print('all_passed', checks['all_passed'])
    return 0 if checks['all_passed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
