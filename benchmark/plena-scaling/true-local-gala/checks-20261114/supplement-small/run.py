#!/usr/bin/env python3
"""Supplement the same subtree experiment with reconstructed size8-64 inputs."""
import csv
import datetime
import fcntl
import hashlib
import importlib.util
import json
import os
import statistics
from pathlib import Path

ROOT = Path(__file__).resolve().parent
ORIGINAL = Path('/home/leiqi/plena-experiment/true-local-checks-20261114')
REPO = Path('/home/leiqi/Veval-results')
spec = importlib.util.spec_from_file_location('original_measurement', ROOT / 'measurement.py')
measurement = importlib.util.module_from_spec(spec)
spec.loader.exec_module(measurement)
manifest = json.loads((ROOT / 'manifest.json').read_text())
measurement.ROOT = ROOT
measurement.MANIFEST = manifest
measurement.NETLISTS = Path(manifest['netlist_root'])
measurement.BUILD = Path(manifest['consflow_build'])
measurement.OUT = ROOT / 'runs-r2'
measurement.SIZES = manifest['sizes']


def aggregate():
    rows, medians = [], []
    for n in manifest['sizes']:
        trials = []
        for path in sorted(ROOT.glob(f'runs-r2/trial-*/size{n}/trial-result.json')):
            trials.append(json.loads(path.read_text()))
        rows.extend(trials)
        planned = json.loads((ROOT / 'manifest.json').read_text())['trials']
        if len(trials) != len(planned):
            continue
        median = dict(trials[0], trial='median', source_dir='')
        for key, value in trials[0].items():
            if key not in ('size', 'trial') and isinstance(value, (int, float)) and not isinstance(value, bool):
                median[key] = statistics.median(r[key] for r in trials)
        medians.append(median)
    with (ROOT / 'results.csv').open('w', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=measurement.FIELDS)
        writer.writeheader()
        writer.writerows(rows + medians)
    return medians


def main():
    os.nice(max(0, 10 - os.getpriority(os.PRIO_PROCESS, 0)))
    with (ROOT / 'run.lock').open('w') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        for name, expected in manifest['runtime_hashes'].items():
            assert hashlib.sha256((measurement.BUILD / name).read_bytes()).hexdigest() == expected
        assert measurement.props('app.slice')['MemoryMax'] == '1000000000000'
        records = list(csv.DictReader((REPO / 'benchmark/plena-scaling/results.csv').open()))
        state = {'status': 'running', 'started_utc': measurement.utc(), 'completed_sizes': [],
                 'input_origin': 'Reconstructed solve inputs explicitly authorized by the user; historical inputs untouched.'}
        measurement.save(ROOT / 'status.json', state)
        for n in manifest['sizes']:
            matches = [r for r in records if r['size'] == str(n) and r['label'] == 'm_mm__read_orientation'
                       and r['strategy'] == 'top' and r['engine'] == 'kind']
            assert len(matches) == 1
            baseline = {'backend_wall_s': matches[0]['engine_s'], 'backend_peak_gib': matches[0]['engine_peak_gb']}
            measurement.save(ROOT / f'baseline-size{n}.json', {'original_row': matches[0],
                             'time_field': 'engine_s', 'memory_field': 'engine_peak_gb',
                             'memory_unit': 'GiB: original collect.py divides memory_peak_bytes by 2**30',
                             'qualification_bug': n in (16, 32, 64)})
            for trial in [1, 2, 3]:
                if trial not in json.loads((ROOT / 'manifest.json').read_text())['trials']:
                    continue
                state.update(current_size=n, current_trial=trial, updated_utc=measurement.utc())
                measurement.save(ROOT / 'status.json', state)
                measurement.run_trial(n, trial, baseline)
                medians = aggregate()
            state['completed_sizes'].append(n)
            measurement.save(ROOT / f'size{n}-complete.json', {'utc': measurement.utc(), 'median': next(r for r in medians if r['size'] == n)})
            measurement.save(ROOT / 'status.json', state)
            print('SIZE COMPLETE:', n, flush=True)
        state.update(status='finished', finished_utc=measurement.utc())
        measurement.save(ROOT / 'status.json', state)


if __name__ == '__main__':
    try:
        main()
    except Exception as exc:
        measurement.save(ROOT / 'failure.json', {'utc': measurement.utc(), 'error': repr(exc)})
        raise
