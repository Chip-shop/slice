#!/usr/bin/env python3
"""Reject malformed Jobs before launching an engine.

The seed is the saved Tiny TPU Job in test/result_validation. Mutations are
controlled input errors. An expired budget prevents all solver launches,
including the valid control; the referenced RTL files need not be present.
"""
from pathlib import Path
import copy
import json
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'scripts'))
import consflow_contract as contract

engine, work = map(Path, sys.argv[1:])
engine = engine.resolve()
work.mkdir(parents=True, exist_ok=True)
out = Path(tempfile.mkdtemp(prefix='job-schema-', dir=work.resolve()))
seed = json.loads((ROOT / 'test/result_validation/saved-job.json').read_text())
# This older fixture predates removal of generator fingerprints from Jobs.
seed['provenance'].pop('veval_binary_sha256', None)
seed['engine']['timeout_s'] = 0.000001


def replace(value, path, replacement):
    node = value
    for key in path[:-1]:
        node = node[key]
    node[path[-1]] = replacement


cases = [
    ('unknown-field', ('unexpected',), True, 'field outside schema'),
    ('unknown-schema', ('schema',), 'consflow-job/99', 'value outside enum'),
    ('null-target', ('target',), None, 'must not be null'),
    ('missing-input-digest', ('inputs', 0, 'sha256'), None, 'must not be null'),
    ('wrong-input-digest', ('inputs', 0, 'sha256'), 'z' * 64, 'invalid hex digest'),
    ('wrong-role', ('inputs', 0, 'role'), 'other', 'value outside enum'),
    ('relative-input', ('inputs', 0, 'path'), 'design.v', 'unnormalized absolute path'),
    ('outside-include', ('inputs', 0, 'include_dir_index'), 0, 'include file outside its search directory'),
    ('duplicate-include', ('frontend', 'include_order'), ['/tmp', '/tmp'], 'duplicate include directory'),
    ('wrong-define-type', ('frontend', 'defines'), {'WIDTH': 8}, 'expected string'),
    ('wrong-sv-type', ('frontend', 'systemverilog'), 'yes', 'expected bool'),
    ('clock-edge-mismatch', ('setup', 'clock'), None, 'clock/edge mismatch'),
    ('no-ladder', ('engine', 'ladder'), [], 'array too short'),
    ('short-rung', ('engine', 'ladder'), [['prove', 'prove', 5]], 'invalid tuple shape'),
    ('null-depth', ('engine', 'ladder'), [['prove', 'prove', None, None]], 'must not be null'),
    ('fractional-depth', ('engine', 'ladder'), [['prove', 'prove', 1.5, None]], 'expected integer'),
    ('zero-depth', ('engine', 'ladder'), [['prove', 'prove', 0, None]], 'expected positive number'),
    ('wrong-mode', ('engine', 'ladder'), [['prove', 'other', 5, None]], 'value outside enum'),
    ('duplicate-rung', ('engine', 'ladder'), [['prove', 'prove', 5, None]] * 2, 'duplicate rung'),
    ('wrong-cap', ('engine', 'ladder'), [['prove', 'prove', 5, 'forever']], 'expected number'),
]


def check(name, job, expected, process_error=False):
    job['job_id'] = contract.job_id(job)
    case = out / name
    case.mkdir()
    request = case / 'job.json'
    request.write_text(json.dumps(job))
    result = subprocess.run([str(engine), 'run', '--job', str(request), '--out', str(case)],
                            capture_output=True, text=True, timeout=10)
    (case / 'output.txt').write_text(result.stdout + result.stderr)
    if process_error:
        assert result.returncode == 2 and expected in result.stderr, (name, result.stdout, result.stderr)
        assert not list(case.glob('attempts/*/result.json')), 'invalid Result was published'
        return {'exit_code': result.returncode, 'stderr': result.stderr}
    assert result.returncode == 0, (name, result.stdout, result.stderr)
    path = Path(result.stdout.strip().splitlines()[-1].removeprefix('RESULT '))
    record = json.loads(path.read_text())
    diagnostic = (name, record['outcome'], record['reason'])
    assert not contract.validate_result(record), (name, contract.validate_result(record))
    assert record['verdict'] is None and not record['timing']['stages'], (name, record)
    assert not record['toolchain']['commands'], (name, 'unexpected engine launch')
    if expected is None:
        assert record['outcome'] == 'not-run', diagnostic
        assert record['reason']['code'] == 'budget-exhausted', diagnostic
    else:
        assert record['outcome'] == 'error', diagnostic
        assert record['reason']['code'] == 'contract-violation', diagnostic
        assert expected in record['reason']['text'], (name, record['reason'])
    return record['reason']


observed = {'valid': check('valid', copy.deepcopy(seed), None)}
for name, path, replacement, expected in cases:
    job = copy.deepcopy(seed)
    replace(job, path, replacement)
    observed[name] = check(name, job, expected)

job = copy.deepcopy(seed)
del job['target']['sentence']
observed['absent-field'] = check('absent-field', job, 'required field missing')
job = copy.deepcopy(seed)
job['inputs'] = [row for row in job['inputs'] if row['role'] != 'product']
observed['no-product'] = check('no-product', job, 'expected exactly one product')
job = copy.deepcopy(seed)
job['inputs'].append(next(copy.deepcopy(row) for row in job['inputs'] if row['role'] == 'product'))
observed['extra-product'] = check('extra-product', job, 'expected exactly one product')
job = copy.deepcopy(seed)
job['engine']['timeout_s'] = 0
# A zero budget cannot itself appear in a valid Result's timing record.
observed['zero-timeout'] = check('zero-timeout', job, '.timing.budget_s: expected positive number', process_error=True)

(work / 'latest.json').write_text(json.dumps(observed, indent=2, sort_keys=True) + '\n')
print(f'{len(observed)} Job validation cases passed; no engine was launched')
