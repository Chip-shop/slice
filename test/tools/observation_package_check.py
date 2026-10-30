#!/usr/bin/env python3
"""PLENA package assumptions survive a routed observation and RTLIL handoff.

Reuse the existing PLENA package/assume consumer fixture. Make its predicate
wire internal and observe it hierarchically, which forces the
same observation path as the PLENA root checks. Expected answers are stated
before running: the real predicate proves, a false driver refutes, and an
unknown package member is a frontend error. No benchmark run is performed.
"""
import argparse
import copy
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT / 'scripts'))
import consflow_contract as contract


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--out', required=True)
    parser.add_argument('--build', default=os.environ.get('CONSFLOW_BUILD_DIR', str(ROOT / 'build')))
    parser.add_argument('--native', action='store_true')
    parser.add_argument('--generator', help='frozen generator used for the saved product semantics')
    args = parser.parse_args()
    out = Path(args.out).resolve()
    out.mkdir(parents=True, exist_ok=False)
    build = Path(args.build).resolve()
    corpus = ROOT / 'test/corpora/evaluation-readiness'
    package = corpus / 'package-consumption-tl_pkg.sv'
    design = out / 'observer-internal.v'
    rtl = (corpus / 'package-constant-design.v').read_text()
    assert '  output allowed);' in rtl
    design.write_text(rtl.replace(',\n  output allowed);', ');\n  wire allowed;'))
    boundary = out / 'observation-spec.sv'
    source = (corpus / 'package_constant_consumption_unit.sv').read_text()
    assert '.allowed(allowed)' in source and '|-> allowed' in source
    boundary.write_text(source.replace('  wire allowed;\n', '').replace(
        ', .allowed(allowed)', '').replace('|-> allowed', '|-> u_dut.allowed'))
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE='1')
    env['OSS_CAD_BIN'] = env.get('OSS_CAD_BIN', str(Path.home() / '.local/oss-cad-suite/bin'))
    env['PATH'] = env['OSS_CAD_BIN'] + ':' + env['PATH']
    env['CONSFLOW_BUILD_DIR'] = str(build)
    env.pop('CONSFLOW_RETAIN_DEBUG', None)
    env.pop('CONSFLOW_RESULT_DB', None)

    def command(name, argv):
        result = subprocess.run(list(map(str, argv)), cwd=ROOT, env=env,
                                text=True, capture_output=True, timeout=90)
        (out / (name + '.log')).write_text(result.stdout + result.stderr)
        assert result.returncode == 0, (name, result.stdout[-1000:], result.stderr[-1000:])

    generator = Path(args.generator).resolve() if args.generator else build / 'veval'
    command('transport', [generator, 'transport', package, boundary, design,
            '--top', 'package_constant_consumption_unit', '--out', out / 'products', '--log', out / 'log'])
    command('jobs', [sys.executable, ROOT / 'scripts/consflow_jobs.py', '--out', out / 'products',
            '--log', out / 'log', '--jobs', out / 'jobs', '--design', package, '--design', design,
            '--engine', 'sby', '--method', 'smtbmc', '--solver', 'boolector', '--timeout', '30',
            '--memory', '2', '--ladder', '[["prove_d5","prove",5,null]]'])
    index = json.loads((out / 'jobs/index.json').read_text())
    row = next(r for r in index['jobs'] if r['label'] == 'p_allowed' and
               r['instance'] == 'package_constant_consumption_unit.u_dut')
    original = json.loads((out / 'jobs' / row['file']).read_text())
    assert original['premises'], 'Package premise must actually be generated'
    product = Path(next(x['path'] for x in original['inputs'] if x['role'] == 'product'))
    expected = {'valid': 'proved', 'false-driver': 'refuted', 'unknown-member': None}
    results = []
    for name, verdict in expected.items():
        job = copy.deepcopy(original)
        if name == 'false-driver':
            wrong = out / 'false-driver.v'
            text = design.read_text()
            begin, end = text.index('  assign allowed'), text.index(';', text.index('  assign allowed'))
            wrong.write_text(text[:begin] + "  assign allowed = 1'b0" + text[end:])
            item = next(x for x in job['inputs'] if x['path'] == str(design))
            item.update(path=str(wrong), sha256=sha(wrong))
        elif name == 'unknown-member':
            wrong = out / 'unknown-product.sv'
            wrong.write_text(product.read_text().replace('tl_pkg::AccessAckData', 'tl_pkg::MissingMember'))
            item = next(x for x in job['inputs'] if x['role'] == 'product')
            item.update(path=str(wrong), sha256=sha(wrong))
            for premise in job['premises']:
                if premise.get('text'):
                    premise['text'] = premise['text'].replace('tl_pkg::AccessAckData', 'tl_pkg::MissingMember')
        job['job_id'] = contract.job_id(job)
        assert not contract.validate_job(job)
        saved = out / (name + '-job.json')
        saved.write_text(json.dumps(job) + '\n')
        adapter = [build / 'consflow_engine'] if args.native else [sys.executable, ROOT / 'scripts/engine_adapter.py']
        command(name, [*adapter, 'run', '--job', saved,
                       '--out', out / name])
        paths = list((out / name).rglob('result.json'))
        assert len(paths) == 1
        result = json.loads(paths[0].read_text())
        cell = json.loads(Path(result['raw']['record']).read_text())
        assert cell['observations']['mapping'], 'Test must exercise observation routing'
        assert 'read_rtlil ' in cell['read_design'] and '-defer ' in cell['read_design']
        assert '\ndelete\n' in cell['read_design']
        assert result['verdict'] == verdict, result['reason']
        assert result['outcome'] == ('error' if name == 'unknown-member' else 'completed'), result['reason']
        if name == 'unknown-member':
            logs = '\n'.join(p.read_text() for p in paths[0].parent.rglob('*.stdout'))
            logs += '\n'.join(p.read_text() for p in paths[0].parent.rglob('logfile.txt'))
            assert 'MissingMember' in logs and 'default_nettype' in logs
        assert not (paths[0].parent / 'engine/observation-design.il').exists()
        assert not list((paths[0].parent / 'engine').glob('*.work/model'))
        results.append({'case': name, 'outcome': result['outcome'], 'verdict': result['verdict'],
                        'elapsed_s': result['timing']['elapsed_s'], 'result': str(paths[0])})
        print(name, result['outcome'], result['verdict'], flush=True)
    (out / 'summary.json').write_text(json.dumps(results, indent=2) + '\n')
    print('PASS: package-backed proof, genuine counterexample, unresolved-member error, scratch cleanup')


if __name__ == '__main__':
    main()
