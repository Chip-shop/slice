#!/usr/bin/env python3
"""T25 public full/isolation adoption over the existing PLENA signed unit.

Hardware and source sentences are copied verbatim from the T16/T17 unit.
Changed certificates/Jobs below are refusal controls, not hardware outcomes.
"""
import argparse
import copy
import hashlib
import json
import pathlib
import re
import resource
import sys
import time
from types import SimpleNamespace

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'scripts'))
import consflow_contract as contract
import consflow_lift as lift
import consflow_product as product
import symeval_fields as fields
from engines.attempt import Supervisor


def sha(path):
    return hashlib.sha256(pathlib.Path(path).read_bytes()).hexdigest()


def save(path, data):
    pathlib.Path(path).write_text(json.dumps(data, indent=2) + '\n')


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--out', required=True)
    args = parser.parse_args()
    out = pathlib.Path(args.out).resolve()
    out.mkdir(parents=True, exist_ok=False)
    checks = []

    def check(ok, name, detail=None):
        checks.append({'passed': bool(ok), 'name': name, 'detail': detail})
        save(out / 'checks.json', checks)
        print(('ok ' if ok else 'FAIL ') + name, flush=True)
        assert ok, name

    def run(argv, directory, name):
        directory.mkdir(parents=True, exist_ok=True)
        argv = list(map(str, argv))
        supervisor = Supervisor(None)
        def limit():
            resource.setrlimit(resource.RLIMIT_AS, (8 * 1024**3,) * 2)
        started = time.monotonic()
        with (directory / (name + '.stdout')).open('w') as stdout, (directory / (name + '.stderr')).open('w') as stderr:
            child = supervisor.spawn(argv, cwd=ROOT, stdout=stdout, stderr=stderr, preexec_fn=limit)
            code, timeout = supervisor.wait(child, 30)
            if timeout:
                supervisor.cancel(child, time.monotonic() + 2)
            supervisor.reap_all(time.monotonic() + 2)
        cleanup = supervisor.summary()
        save(directory / (name + '.command.json'), {'argv': argv, 'exit_code': code,
             'wall_s': time.monotonic() - started, 'cap_s': 30, 'memory_gb': 8,
             'timeout': timeout, 'cleanup': cleanup})
        assert not timeout and code == 0 and not cleanup['status'].startswith('incomplete'), name

    original = ROOT / 'test/corpora/generation-field/signed_delayed_consumption_case.sv'
    module_source = ROOT / 'test/tools/signed_layout_unit.sv'
    source = out / original.name
    source.write_bytes(original.read_bytes())
    match = re.search(r'^module exp_add\b.*?^endmodule', module_source.read_text(), re.M | re.S)
    assert match
    design = out / 'exp_add.v'
    design.write_text(match.group(0) + '\n')
    save(out / 'source-provenance.json', {'spec': str(original), 'spec_sha256': sha(original),
         'design_source': str(module_source), 'design_source_sha256': sha(module_source),
         'extracted_module_sha256': sha(design), 'extraction': 'exact exp_add module span plus newline'})
    top = 'signed_delayed_consumption_case'
    runs = {}
    for profile in ('full', 'isolation'):
        work = out / profile
        run([ROOT / 'build/veval', 'transport', source, design, '--top', top,
             '--out', work / 'products', '--log', work / 'log', '--symeval',
             '--environment-profile', profile], work, 'transport')
        records = lift.symeval_records(work / 'log')
        run([sys.executable, ROOT / 'scripts/consflow_jobs.py', '--out', work / 'products',
             '--log', work / 'log', '--jobs', work / 'jobs', '--design', design,
             '--instance', top + '.u_exp', '--engine', 'sby', '--timeout', '30',
             '--memory', '8', '--ladder', '[["prove_d5","prove",5,30]]'], work, 'jobs')
        index = json.loads((work / 'jobs/index.json').read_text())
        jobs = [json.loads((work / 'jobs' / r['file']).read_text()) for r in index['jobs']]
        check(bool(jobs) and all(not contract.validate_job(j) for j in jobs), profile + ': retained assert has public valid Job')
        check(all(not product.verify(j, product.manifest(next(i['path'] for i in j['inputs'] if i['role'] == 'product'))) for j in jobs), profile + ': retained actual assert and compiled premises verified')
        full = [r for r in records if r['schema'] == 'consflow-symeval/3' and r['status'] == 'full']
        check(bool(full), profile + ': actual producer has full field relations')
        runs[profile] = (work, records, full, jobs)
    work, records, full, jobs = runs['isolation']
    omitted = [r for r in full if r['_field_validation'].get('emitted') is False]
    check(bool(omitted), 'isolation: actual writer omissions survive public reader')
    emitted = {(r['source_property'], r['instance']): r for r in runs['full'][2]}
    static = lift.static_map(work / 'log')
    for record in omitted:
        validation = record['_field_validation']
        check(not validation['checked'] and validation['relation_checked'] and 'product' not in validation,
              record['source_property'] + ': relation checked but no compiled target authority')
        check(emitted[(record['source_property'], record['instance'])]['_field_validation']['checked'], 'same relation actually emitted and checked under full')
        node = SimpleNamespace(instance=record['instance'], arm_id='isolated-control')
        premise = {'kind': 'transported-assume', 'source_entry': record['field']['derived_entry'], 'label': validation['omission']['label']}
        tier, support = lift.premise_tier(node, premise, static, lift.Index([], records))
        check(tier == 'conditional-undecided' and not support, 'public premise qualification refuses omitted record')
        forged = copy.deepcopy(jobs[0]); forged['target']['label'] = validation['omission']['label']
        errors = product.verify(forged, product.manifest(next(i['path'] for i in forged['inputs'] if i['role'] == 'product')))
        check(any(e['path'] == 'target.label' for e in errors), 'public Product verifier refuses omitted target', errors)
        _, reasons = lift.symeval_relation([record], record['instance'], record['target_text'], requested_schema='consflow-symeval/3')
        check(bool(reasons), 'public reverse consumer refuses omitted correspondence', reasons)

    manifest = json.loads((work / 'log/symeval-products.json').read_text())
    record = omitted[0]
    def refuses(name, mutate):
        changed = copy.deepcopy(manifest); mutate(changed)
        try:
            fields.validate(record, work / 'log/symeval.json', changed)
        except (ValueError, KeyError, TypeError) as exc:
            check(True, name + ': refuses', str(exc))
        else:
            check(False, name + ': unexpectedly accepted')
    refuses('missing adoption receipt', lambda m: m.pop('omitted_targets'))
    refuses('duplicate adoption receipt', lambda m: m['omitted_targets'].append(copy.deepcopy(m['omitted_targets'][0])))
    refuses('wrong profile', lambda m: m['omitted_targets'][0].update(profile='full'))
    refuses('wrong original source', lambda m: m['omitted_targets'][0].update(source_entry='other.p'))
    refuses('wrong omission role', lambda m: m['omitted_targets'][0].update(role='assert'))
    # Actual product edits are refusal controls; original generated bytes
    # remain untouched. Rehash the edited file so exact sentence/role/clock
    # readback, rather than only a stale SHA, must detect the change.
    full_work, _, full_records, _ = runs['full']
    full_manifest = json.loads((full_work / 'log/symeval-products.json').read_text())
    kept = full_records[0]
    adopted = next(r for r in full_manifest['targets'] if r['record_id'] == kept['id'])
    actual = pathlib.Path(adopted['product_file']).read_text()
    for name, changed_text in [
        ('retained-role', actual.replace(adopted['label'] + ': assume property', adopted['label'] + ': assert property')),
        ('retained-clock', actual.replace('@(posedge ' + adopted['clock'] + ')', '@(negedge ' + adopted['clock'] + ')')),
        ('retained-body', actual.replace(adopted['body'], '1\'b1')),
    ]:
        changed_product = out / (name + '.sv'); changed_product.write_text(changed_text)
        altered = copy.deepcopy(full_manifest)
        row = next(r for r in altered['targets'] if r['record_id'] == kept['id'])
        row.update(product_file=str(changed_product), product_sha256=sha(changed_product))
        try:
            fields.validate(kept, full_work / 'log/symeval.json', altered)
        except ValueError as exc:
            check(True, name + ': actual readback refuses despite fresh product hash', str(exc))
        else:
            check(False, name + ': unexpectedly accepted')
    false_omission = copy.deepcopy(manifest)
    row = next(r for r in false_omission['omitted_targets'] if r['record_id'] == record['id'])
    original_product = pathlib.Path(row['product_file']).read_text()
    active = out / 'contradicted-omission.sv'
    sentence = adopted['label'] + ': assume property (@(posedge ' + adopted['clock'] + ') ' + adopted['body'] + ');'
    # Use the exact omitted label; a full counterpart's derived label is
    # stable here, but its source/config identity is checked separately.
    sentence = sentence.replace(adopted['label'], row['label'], 1)
    active.write_text(original_product.replace('endmodule', '  ' + sentence + '\nendmodule', 1))
    row.update(product_file=str(active), product_sha256=sha(active))
    try:
        fields.validate(record, work / 'log/symeval.json', false_omission)
    except ValueError as exc:
        check(True, 'actually compiled assume contradicts omission despite fresh product hash', str(exc))
    else:
        check(False, 'contradicted omission unexpectedly accepted')
    save(out / 'summary.json', {'passed': len(checks), 'checks': checks,
         'native_sha256': sha(ROOT / 'build/veval'), 'reader_sha256': sha(ROOT / 'scripts/symeval_fields.py'),
         'scope': 'actual public generation/Jobs/qualification; no solver assertion-truth claim'})
    print('PASS %d/%d' % (len(checks), len(checks)))


if __name__ == '__main__':
    main()
