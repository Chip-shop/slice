#!/usr/bin/env python3
"""Existing reset corpus: EBMC t0/absent/permanent discrimination and refusal.

Explicit diagnostic reset environments below are test-only controls; they are
not an adapter implementation or a change to any existing source contract.
"""
import argparse
import hashlib
import json
import pathlib
import resource
import subprocess
import sys
import time

ROOT = pathlib.Path(__file__).resolve().parents[2]


def read(path): return json.loads(pathlib.Path(path).read_text())
def write(path, obj): pathlib.Path(path).write_text(json.dumps(obj, indent=2) + '\n')


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--out', required=True)
    parser.add_argument('--observations', required=True, help='readiness_observation_check output')
    args = parser.parse_args()
    work = pathlib.Path(args.out).resolve(); work.mkdir(parents=True, exist_ok=False)
    checks = []
    def check(ok, name, detail=None):
        checks.append({'name': name, 'passed': bool(ok), 'detail': detail})
        write(work / 'checks.json', checks); assert ok, name
    def command(name, argv, hardware=False):
        def limit(): resource.setrlimit(resource.RLIMIT_AS, (8 * 1024**3,) * 2)
        start = time.monotonic()
        done = subprocess.run([str(v) for v in argv], cwd=ROOT, capture_output=True, text=True,
                              timeout=30, preexec_fn=limit)
        (work / (name + '.stdout')).write_text(done.stdout); (work / (name + '.stderr')).write_text(done.stderr)
        write(work / (name + '.command.json'), {'argv': [str(v) for v in argv], 'exit': done.returncode,
                    'wall_s': time.monotonic() - start, 'cap_s': 30, 'address_space_bytes': 8 * 1024**3})
        assert done.returncode in ((0, 10) if hardware else (0,)), done.stderr
        return done.stdout
    source = ROOT / 'test/tools/reset_contract_unit.sv'
    command('transport', [ROOT / 'build/veval', 'transport', source, '--top', 'reset_contract_unit',
                          '--out', work / 'products', '--log', work / 'log'])
    def jobs(name, products, log, design):
        command(name, [sys.executable, ROOT / 'scripts/consflow_jobs.py', '--out', products, '--log', log,
                     '--design', design, '--jobs', work / name, '--engine', 'ebmc', '--method', 'bmc',
                     '--solver', 'builtin', '--timeout', '30', '--memory', '8',
                     '--ladder', '[["bmc_d5","bmc",5,null]]'])
        return read(work / name / 'index.json')
    index = jobs('reset-jobs', work / 'products', work / 'log', source)
    row = next(r for r in index['jobs'] if r['label'] == 'p_published_cfg_defined' and r['instance'].endswith('.u_leaf'))
    def refuse(name, job):
        text = command(name, [sys.executable, ROOT / 'scripts/engine_adapter.py', 'run', '--job', job,
                              '--out', work / name])
        result = read(text.strip().split('\t')[-1])
        check(result['outcome'] == 'unsupported' and result['verdict'] is None,
              name + ': unsupported context cannot yield a verdict', result['reason'])
        check(not list(pathlib.Path(result['attempt_dir']).rglob('ebmc-*.json')),
              name + ': refuses before a backend rung')
    refuse('reset-refusal', work / 'reset-jobs' / row['file'])
    observation = pathlib.Path(args.observations).resolve() / 'original'
    observed_index = jobs('observation-jobs', observation / 'products', observation / 'log',
                         ROOT / 'test/corpora/evaluation-readiness/pe12-observation-design.v')
    row = next(r for r in observed_index['jobs'] if r['label'] == 'p_internal_identity')
    refuse('observation-refusal', work / 'observation-jobs' / row['file'])
    base = (work / 'products/cfg_route_spec.sv').read_text()
    expected = {'absent': ('REFUTED', 'REFUTED'),
                'initial-only': ('PROVED up to bound 5', 'REFUTED'),
                'permanent': ('PROVED up to bound 5', 'PROVED up to bound 5')}
    write(work / 'control-expectations.json', {'before_control_runs': True, 'expected': expected,
          'source': str(source), 'diagnostic_only': True,
          'new_observation': 'p_no_release: !cfg_valid_o; false after legal reset release'})
    for name, environment in [
        ('absent', ''),
        ('initial-only', 'reg readiness_started = 0;\n always @(posedge clk) readiness_started <= 1;\n'
                         'readiness_initial: assume property (@(posedge clk) readiness_started || !rstn);\n'),
        ('permanent', 'readiness_permanent: assume property (@(posedge clk) !rstn);\n')]:
        path = work / (name + '.sv')
        path.write_text('// TEST-ONLY explicit environment and reset-release discriminator.\n' +
                        base.replace('endmodule', environment +
                        'p_no_release: assert property (@(posedge clk) !cfg_valid_o);\nendmodule'))
        result_path = work / (name + '.json')
        command(name, [ROOT / 'third_party/hw-cbmc/src/ebmc/ebmc', source, path, '--top', 'cfg_route_spec',
                      '--bound', '5', '--json-result', result_path, '--trace'], True)
        statuses = {p['identifier'].rsplit('.', 1)[-1]: p['status'] for p in read(result_path)['properties']}
        actual = (statuses['p_published_cfg_defined'], statuses['p_no_release'])
        check(actual == expected[name], name + ': real EBMC differentiates initial state and later release', statuses)
    write(work / 'summary.json', {'passed': len(checks), 'checks': checks,
              'adapter_sha256': hashlib.sha256((ROOT / 'scripts/engines/ebmc.py').read_bytes()).hexdigest(),
              'scope': 'EBMC t0-only setup and internal observation are explicitly unsupported; SBY main path unchanged'})
    print('PASS %d/%d' % (len(checks), len(checks)))


if __name__ == '__main__': main()
