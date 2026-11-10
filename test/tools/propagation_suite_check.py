#!/usr/bin/env python3
"""Check public suite routing and resource choices without starting experiments."""
import csv
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / 'scripts/experiments/propagation_suite.sh'
CASES = []
for design in ('coral-npu', 'PLENA_full'):
    with (ROOT / 'benchmark' / design / 'spec/propagation/cases.tsv').open() as stream:
        CASES.extend(csv.DictReader(stream, delimiter='\t'))
assert len({row['case_id'] for row in CASES}) == len(CASES)
checks = 0


def call(*args, ok=True):
    global checks
    process = subprocess.run(['bash', str(SCRIPT), *args], cwd=ROOT,
                             text=True, capture_output=True, timeout=15)
    checks += 1
    assert (process.returncode == 0) == ok, (args, process.stdout, process.stderr)
    return process.stdout + process.stderr


listed = list(csv.DictReader(call('list').splitlines(), delimiter='\t'))
assert {row['case_id'] for row in listed} == {row['case_id'] for row in CASES}
assumption_cases = list(csv.DictReader(call('list', '--suite', 'assumption').splitlines(), delimiter='\t'))
assert {r['case_id'] for r in assumption_cases} == {
    'coral-decode-env', 'coral-mulmac-env'}
assert not ({r['case_id'] for r in assumption_cases} & {r['case_id'] for r in CASES})
with tempfile.TemporaryDirectory(prefix='propagation-controls-', dir=ROOT / 'experiment') as temp:
    base = Path(temp)
    for case in assumption_cases:
        run = base / case['case_id']
        command = call('prepare', '--suite', 'assumption', '--case', case['case_id'], '--run', str(run), '--dry-run')
        assert 'spec/assumption-propagation/' in command and '--memory cgroup' in command
        assert not run.exists()
        call('prepare', '--case', case['case_id'], '--run', str(run), '--dry-run', ok=False)
    call('list', '--suite', 'made-up', ok=False)
    call('prepare', '--suite', 'assumption', '--case', 'coral-assume-core',
         '--run', str(base/'withdrawn-core'), '--dry-run', ok=False)
    for case in CASES:
        case_id = case['case_id']
        run = base / case_id
        command = call('prepare', '--case', case_id, '--run', str(run),
                       '--assertion', 'selected_property', '--dry-run')
        assert '--timeout 3600' in command and '--memory cgroup' in command
        assert '--solver boolector' in command and '--ladder 5\\ 10\\ 20' in command
        assert '--assertion selected_property' in command and case['top'] in command
        assert not run.exists(), 'dry-run created output'
        command = call('matrix', '--case', case_id, '--run', str(run), '--dry-run')
        if case['scope'] == 'component':
            assert '--cohort all --arms direct' in command
            assert 'hwmcc_matrix.sh' in command
            call('qualify', '--case', case_id, '--run', str(run), '--arm', 'local', '--dry-run', ok=False)
            call('replay', '--case', case_id, '--run', str(run), '--dry-run', ok=False)
        else:
            assert 'evaluate.sh matrix' in command and '--cohort all' not in command
        assert not run.exists(), 'matrix preview created output'
    representative = CASES[0]['case_id']
    call('prepare', '--case', 'coral-missing-case', '--run', str(base / 'missing'), '--dry-run', ok=False)
    call('prepare', '--case', representative, '--run', '/tmp/outside-veval', '--dry-run', ok=False)
    command = call('measure', '--case', representative, '--run', str(base / 'not-prepared'),
                   '--workers', '2', '--pool-memory-gb', '160', '--dry-run')
    assert '--workers 2' in command and '--pool-memory-gb 160' in command
    assert '--timeout' not in command and '--memory cgroup' not in command
    call('measure', '--case', representative, '--run', str(base / 'not-prepared'), ok=False)
    occupied = base / 'occupied'
    occupied.mkdir()
    (occupied / 'source-case.tsv').write_text('another case\n')
    call('prepare', '--case', representative, '--run', str(occupied), '--dry-run', ok=False)

print(f'Propagation suite: {len(CASES)} cases, {checks} public-command checks passed; no generation or solver started.')
