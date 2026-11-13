#!/usr/bin/env python3
"""Native SBY migration parity on real sourced unit products, including solves."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'scripts'))
import sby_engine


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--jobs-work', required=True)
    parser.add_argument('--out', required=True)
    parser.add_argument('--build', default=str(ROOT / 'build'))
    args = parser.parse_args()
    work, out, build = Path(args.jobs_work), Path(args.out).resolve(), Path(args.build).resolve()
    if not out.is_relative_to(ROOT / 'experiment'):
        raise ValueError('output must stay under experiment/')
    out.mkdir(parents=True, exist_ok=True)
    count = 0
    env = dict(os.environ, CONSFLOW_BUILD_DIR=str(build))
    env['PATH'] = str(Path.home() / '.local/oss-cad-suite/bin') + ':' + env['PATH']
    for corpus in ('sby_unit', 'discharge_unit', 'handshake_valid_unit'):
        jobs = work / corpus / 'keep-sby-native'
        index = json.loads((jobs / 'index.json').read_text())
        for row in index['jobs']:
            job = json.loads((jobs / row['file']).read_text())
            product_path = Path(next(v['path'] for v in job['inputs'] if v['role'] == 'product'))
            product = sby_engine.parse_product(product_path)
            label = job['target']['label']
            try:
                expected = sby_engine.build_wrapper(product, [label])
            except sby_engine.Unsupported:
                continue
            if expected['asserts'] != [label]:
                continue
            cell = out / corpus / row['job_id_short']
            cell.mkdir(parents=True, exist_ok=True)
            request = dict(product=str(product_path), module=job['target']['module'],
                instance=job['target']['instance'], label=label, work_dir=str(cell),
                design_files=[v['path'] for v in job['inputs'] if v['role'] in ('design', 'harness')],
                include_paths=job['frontend']['include_order'], defines=[],
                systemverilog=job['frontend']['systemverilog'], prepare_only=True,
                wall_limit_s=30, address_space_bytes=0 if sys.platform == "darwin" else 1024**3,
                oss_cad_bin=str(Path.home() / '.local/oss-cad-suite/bin'),
                stages=[['prove_d5','prove',5,None]], engines='smtbmc boolector')
            req = cell / 'request.json'
            req.write_text(json.dumps(request))
            result = subprocess.run([str(build / 'consflow_sby'), 'cell', '--request', str(req)],
                                    capture_output=True, text=True, env=env, timeout=40)
            assert result.returncode == 0, (result.stdout, result.stderr)
            actual = json.loads((cell / 'cell.json').read_text())
            assert actual['sby_verdict'] == 'prepared', actual
            assert (cell / 'top.v').read_text() == expected['text'], (label, cell)
            for key in ('asserts','assumes','generated','derived_premises','premise_witnesses','liveness'):
                assert actual['wrapper'][key] == expected[key], (label,key)
            count += 1
    print('%d native wrappers are byte-identical, including premise witnesses' % count)
    # Both sourced leaf cases have independently documented outcomes: clear
    # resets the PE, while the unconstrained leaf enable breaks stalled hold.
    checks = [('sby_unit','p_clear_zeroes','u_dut','proved-by-induction'),
              ('handshake_valid_unit','p_holds_while_stalled','valid_reg','refuted')]
    solved = 0
    for corpus,label,suffix,expected in checks:
        for req in (out / corpus).glob('*/request.json'):
            request = json.loads(req.read_text())
            if request['label'] != label or not request['instance'].endswith(suffix):
                continue
            request['prepare_only'] = False
            request['work_dir'] += '-solve'
            Path(request['work_dir']).mkdir(exist_ok=True)
            target = Path(request['work_dir']) / 'request.json'
            target.write_text(json.dumps(request))
            done = subprocess.run([str(build / 'consflow_sby'), 'cell', '--request', str(target)],
                                  capture_output=True, text=True, env=env, timeout=40)
            assert done.returncode == 0, (done.stdout,done.stderr)
            result = json.loads((target.parent / 'cell.json').read_text())
            assert result['sby_verdict'] == expected, result
            solved += 1
    assert solved == 2, ('missing sourced solve cases',solved)
    print('2 sourced native SBY solves match known answers')


if __name__ == '__main__':
    main()
