#!/usr/bin/env python3
"""Sourced PLENA enum/assume consumption through public Jobs and real SBY.

The copied package is byte-identical to PLENA_full/netlist/tl_pkg.sv. The
boundary preserves the actual data_m_ele_d_is_ul expression. The tiny predicate
observer and its false-driver variant are test-only consumer discriminators.
No package parser, enum evaluator, or benchmark transport is used here.
"""
import argparse
import copy
import hashlib
import json
import os
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT / 'scripts'))
sys.path.insert(0, str(ROOT / 'scripts/experiments'))
import consflow_contract as contract
import sby_engine as sby
import evaluation_measurement as m


def read(p):
    return json.loads(Path(p).read_text())


def write(p, v):
    Path(p).write_text(json.dumps(v, indent=2) + '\n')


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--out', required=True)
    parser.add_argument('--runtime-root', required=True)
    parser.add_argument('--input-root', required=True)
    parser.add_argument('--evidence-bundle', required=True)
    args = parser.parse_args()
    if Path(args.runtime_root).resolve() != ROOT:
        raise SystemExit('runtime root must match executing checkout')
    input_root = Path(args.input_root).resolve()
    bundle = Path(args.evidence_bundle).resolve()
    m.configure(ROOT, bundle)
    out = Path(args.out).resolve()
    out.mkdir(parents=True, exist_ok=False)
    corpus = ROOT / 'test/corpora/evaluation-readiness'
    package = corpus / 'package-consumption-tl_pkg.sv'
    source = corpus / 'package_constant_consumption_unit.sv'
    design = corpus / 'package-constant-design.v'
    helper = ROOT / 'scripts/experiments/evaluation_measurement.py'
    inventory = bundle / 'S0/identity.json'
    declared = next(x for x in read(inventory)['designs'] if x['design'] == 'PLENA_full')
    original_package = input_root / declared['prelude'][0]
    expected_package = next(x['sha256'] for x in declared['input_hashes']
                            if x['path'] == declared['prelude'][0])
    if sha(original_package) != expected_package:
        raise SystemExit('original package differs from frozen input inventory')
    env = os.environ.copy()
    env['OSS_CAD_BIN'] = env.get('OSS_CAD_BIN', str(Path.home() / '.local/oss-cad-suite/bin'))
    env['PATH'] = env['OSS_CAD_BIN'] + ':' + env['PATH']
    checks = []

    def check(ok, name, detail=None):
        checks.append({'name': name, 'passed': bool(ok), 'detail': detail})
        write(out / 'checks.json', checks)
        if not ok:
            raise RuntimeError(name)

    def command(name, argv):
        record = m.run([str(x) for x in argv], out / name, 30, 8, env)
        cleanup = read(out / (name + '.cleanup.json'))
        check(not cleanup['remaining_owned_processes'] and not cleanup['terminated_owned_zombies'], name + ' cleanup confirmed')
        check(record['exit'] == 0 and not record['outer_stop'], name + ' public command completed', record)

    write(out / 'expectations.json', {'source': str(source), 'source_sha256': sha(source),
          'package': str(package), 'package_sha256': sha(package),
          'original_package': str(original_package), 'original_package_sha256': sha(original_package),
          'input_inventory': {'path': str(inventory), 'sha256': sha(inventory)},
          'measurement_runtime': {'path': str(helper), 'sha256': sha(helper)},
          'known_values': {'tl_pkg::AccessAck': "3'h0", 'tl_pkg::AccessAckData': "3'h1"},
          'valid': 'proved', 'false-driver': 'refuted with original assume retained',
          'unknown-package': 'not proved; actual wrapper frontend error',
          'unknown-member': 'not proved; actual wrapper frontend error',
          'missing-package': 'not proved; actual wrapper frontend error',
          'plain-unknown': 'translator-refused; ordinary guard unchanged',
          'budget': '20s/8GiB Job within 30s/8GiB outer command; serial'})
    check(package.read_bytes() == original_package.read_bytes(), 'original package bytes copied exactly')
    command('transport', [ROOT / 'build/veval', 'transport', package, source, design,
            '--top', 'package_constant_consumption_unit', '--out', out / 'products', '--log', out / 'log'])
    command('jobs', [sys.executable, ROOT / 'scripts/consflow_jobs.py', '--out', out / 'products',
            '--log', out / 'log', '--jobs', out / 'jobs', '--design', package, '--design', design,
            '--engine', 'sby', '--method', 'smtbmc', '--solver', 'boolector', '--timeout', '20', '--memory', '8',
            '--ladder', '[["prove_d5","prove",5,20]]'])
    index = read(out / 'jobs/index.json')
    row = next(x for x in index['jobs'] if x['label'] == 'p_allowed' and x['instance'] == 'package_constant_consumption_unit.u_dut')
    original = read(out / 'jobs' / row['file'])
    product = Path(next(x['path'] for x in original['inputs'] if x['role'] == 'product'))
    check('tl_pkg::AccessAck' in product.read_text(), 'real producer preserves qualified package expression')
    original_block = next(x for x in sby.parse_product(product)['blocks'] if x['label'] == 'data_m_ele_d_is_ul')
    check('tl_pkg::AccessAck' in original_block['body'] and 'tl_pkg::AccessAckData' in original_block['body'], 'compiled assume retains both original constants')
    wrong = out / 'false-driver.v'
    wrong.write_text(design.read_text().replace('assign allowed = (m_out_element_d_i[146:144] == tl_pkg::AccessAck) ||\n                   (m_out_element_d_i[146:144] == tl_pkg::AccessAckData);', "assign allowed = 1'b0;"))
    check(wrong.read_bytes() != design.read_bytes(), 'false-driver changes actual RTL predicate')
    results = []
    for name in ['valid', 'false-driver', 'unknown-package', 'unknown-member', 'missing-package', 'plain-unknown']:
        job = copy.deepcopy(original)
        if name == 'false-driver':
            item = next(x for x in job['inputs'] if x['role'] == 'design' and x['path'] == str(design))
            item.update(path=str(wrong), sha256=sha(wrong))
        elif name == 'missing-package':
            job['inputs'] = [x for x in job['inputs'] if x['path'] != str(package)]
        elif name in ('unknown-package', 'unknown-member', 'plain-unknown'):
            before, after = {'unknown-package': ('tl_pkg::', 'missing_pkg::'),
                             'unknown-member': ('tl_pkg::AccessAckData', 'tl_pkg::MissingMember'),
                             'plain-unknown': ('m_out_element_d_valid_i', 'missing_signal')}[name]
            variant = out / (name + '-product.sv')
            variant_text = product.read_text()
            if name == 'plain-unknown':
                begin = variant_text.index('data_m_ele_d_is_ul: assume property')
                end = variant_text.index(';', begin) + 1
                body = variant_text[begin:end]
                variant_text = variant_text[:begin] + body.replace(before, after) + variant_text[end:]
            else:
                variant_text = variant_text.replace(before, after)
            variant.write_text(variant_text)
            item = next(x for x in job['inputs'] if x['role'] == 'product')
            item.update(path=str(variant), sha256=sha(variant))
            for premise in job['premises']:
                if premise.get('text'):
                    premise['text'] = premise['text'].replace(before, after)
        job['job_id'] = contract.job_id(job)
        check(not contract.validate_job(job), name + ' public Job valid')
        path = out / (name + '-job.json')
        write(path, job)
        command(name, [sys.executable, ROOT / 'scripts/engine_adapter.py', 'run', '--job', path, '--out', out / name / 'attempts'])
        paths = list((out / name / 'attempts').rglob('result.json'))
        check(len(paths) == 1, name + ' actual Result unique')
        result = read(paths[0])
        results.append({'case': name, 'Job': str(path), 'Job_sha256': sha(path), 'Result': str(paths[0]),
                        'Result_sha256': sha(paths[0]), 'outcome': result['outcome'], 'verdict': result['verdict'], 'evidence': result['evidence']})
        write(out / 'actual-results.json', results)
        if name in ('valid', 'false-driver'):
            check(result['outcome'] == 'completed' and result['verdict'] == ('proved' if name == 'valid' else 'refuted'), name + ' real backend answer', result['evidence'])
            cell = read(Path(result['raw']['record']))
            script = next(Path(result['raw']['record']).parent.glob('*.sby')).read_text()
            package_line = next(line for line in script.splitlines() if line.startswith('read_verilog -sv ') and line.endswith('/' + package.name))
            check(script.index(package_line) < script.index('read_verilog -sv -formal -noautowire top.v'), name + ' actual package read precedes strict wrapper')
        else:
            check(result['verdict'] != 'proved', name + ' cannot obtain free-wire proof', result['evidence'])
            if name == 'plain-unknown':
                check(result['outcome'] == 'unsupported', 'ordinary undeclared guard still refuses')
            else:
                logs = '\n'.join(Path(x).read_text(errors='replace') for x in result['raw']['logs'] if Path(x).is_file())
                # The detailed Yosys log lives below the helper's stage directory.
                logs += '\n'.join(x.read_text(errors='replace') for x in paths[0].parent.rglob('*.log'))
                check('default_nettype' in logs and 'ERROR:' in logs, name + ' frontend itself rejects unresolved symbol')
    write(out / 'summary.json', {'passed': sum(x['passed'] for x in checks), 'failed': sum(not x['passed'] for x in checks),
          'actual_results': results, 'runtime': {str(x.relative_to(ROOT)): sha(x) for x in [ROOT / 'build/veval', ROOT / 'scripts/sby_engine.py', Path(__file__)]},
          'scope': 'one sourced consumer fixture and labelled failure variants; no PLENA formal retry'})
    print(json.dumps({'passed': sum(x['passed'] for x in checks), 'failed': sum(not x['passed'] for x in checks)}))


if __name__ == '__main__':
    main()
