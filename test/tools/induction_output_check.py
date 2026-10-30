#!/usr/bin/env python3
"""Output policy on NVIDIA's real clock gate: no inductive witness dumping.

Prerequisite: benchmark/NVDLA/rtl/check_clocks.sh has generated the sourced
gate tests. A tied-off gate is bounded-clean but not k-inductive in this
clock-stuttering model. A sampled enable permits a real falling-edge CE.
"""
import argparse
import json
import os
from pathlib import Path
import subprocess


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--study', required=True, type=Path)
    args = parser.parse_args()
    study = args.study.resolve()
    root = Path(__file__).resolve().parents[2]
    assert study.is_relative_to(root / 'experiment')
    out = study / 'probes/induction-output'
    env = dict(os.environ, CONSFLOW_BUILD_DIR=str(study / 'build'))
    for name, expected in [('tied_low', 'unknown-after-escalation'),
                           ('sampled_enable', 'refuted')]:
        request = json.loads((study / 'probes/clocks-nvdla_core_clk' / name / 'request.json').read_text())
        cell = out / name
        cell.mkdir(parents=True, exist_ok=True)
        request['work_dir'] = str(cell)
        request['stages'] = [[f'prove_d{k}', 'prove', k, None] for k in (5, 10, 20)]
        path = cell / 'request.json'
        path.write_text(json.dumps(request))
        (cell / 'expected.txt').write_text(expected + '\n')
        done = subprocess.run([str(study / 'build/consflow_sby'), 'cell', '--request', str(path)],
                              env=env, text=True, capture_output=True, timeout=70)
        result = json.loads((cell / 'cell.json').read_text())
        assert done.returncode == 0 and result['sby_verdict'] == expected, (done.stderr, result)
        assert not list(cell.rglob('trace_induct*')), cell
        if name == 'tied_low':
            assert len(result['stages']) == 3
            for stage in result['stages']:
                assert stage['engine_detail']['basecase_completed'] is True, stage
                assert stage['engine_detail']['induction'] == 'FAIL', stage
                assert stage['traces'] == [], stage
        else:
            assert list(cell.rglob('trace.vcd')), cell
            assert result['premise_audit']['outcome'] == 'all-premises-hold', result
            assert result['premise_audit']['checked'] > 0, result
        print(f'{name}: {expected}; no induction dumps')


if __name__ == '__main__':
    main()
