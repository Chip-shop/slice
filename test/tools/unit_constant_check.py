#!/usr/bin/env python3
"""Public source/Job/adapter checks of the typed $unit bridge, no PLENA run."""
import argparse
import copy
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'scripts'))
import consflow_contract as contract


def read(path):
    return json.loads(Path(path).read_text())


def write(path, value):
    Path(path).write_text(json.dumps(value, indent=2) + '\n')


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--out', required=True)
    args = ap.parse_args()
    out = Path(args.out).resolve()
    out.mkdir(parents=True, exist_ok=False)
    corpus = ROOT / 'test/corpora/evaluation-readiness'
    source = corpus / 'unit_constant_consumption_unit.sv'
    design = corpus / 'unit-constant-design.v'
    original_job = read(ROOT / 'docs/report/evidence/field-isolation-export/20261002-sol/plena-preparation-draft/direct/selected-job.json')
    includes = original_job['frontend']['include_order']
    measurement = ROOT / 'docs/report/evidence/evaluation-isca/E1-preparation/e1_driver_v5.py'
    sp = importlib.util.spec_from_file_location('measurement', measurement)
    m = importlib.util.module_from_spec(sp)
    sp.loader.exec_module(m)
    env = os.environ.copy()
    env['OSS_CAD_BIN'] = str(Path.home() / '.local/oss-cad-suite/bin')
    env['PATH'] = env['OSS_CAD_BIN'] + ':' + env['PATH']
    checks, results = [], []
    def check(ok, name, detail=None):
        checks.append({'name': name, 'passed': bool(ok), 'detail': detail})
        write(out / 'checks.json', checks)
        assert ok, name
    def command(name, argv, actual_env=None):
        rec = m.run([str(x) for x in argv], out / name, 30, 8, actual_env or env)
        cleanup = read(out / (name + '.cleanup.json'))
        check(not cleanup['remaining_owned_processes'] and not cleanup['terminated_owned_zombies'], name + ' confirmed cleanup')
        check(rec['exit'] == 0 and rec['outer_stop'] is None, name + ' completed', rec)
    include_flags = [item for directory in includes for item in ['--include', directory]]
    native_flags = [item for directory in includes for item in ['-I', directory]]
    write(out / 'expectations.json', {'source': str(source), 'source_sha256': sha(source),
          'original_source': str(ROOT / 'benchmark/PLENA_full/spec/plena_spec.sv'),
          'original_source_sha256': sha(ROOT / 'benchmark/PLENA_full/spec/plena_spec.sv'),
          'actual_include_order': includes, 'budget': 'public Job20s8GiB / outer30s8GiB',
          'valid': 'proved, exact source target and two assumptions retained',
          'false-driver': 'refuted', 'unknown-member': 'unsupported, no backend',
          'missing-optional-compiler': 'unsupported, no backend',
          'type-oracle': 'unsigned6, original C_BREAK=6h34 / INVALID_OPCODE=6h00 declarations'})
    jobs = {}
    for name in ['valid', 'false-driver']:
        folder = out / name
        folder.mkdir()
        rtl = folder / 'design.v'
        rtl.write_text(design.read_text() if name == 'valid' else design.read_text().replace(
            "instr_mem_tl_d_i[5:0] <= 6'h34 && instr_mem_tl_d_i[5:0] != 6'h00", "1'b0"))
        command(name + '-transport', [ROOT/'build/veval', 'transport', source, rtl, '--top',
            'unit_constant_consumption_unit', '--out', folder/'products', '--log', folder/'log', *native_flags])
        command(name + '-jobs', [sys.executable, ROOT/'scripts/consflow_jobs.py', '--out', folder/'products',
            '--log', folder/'log', '--jobs', folder/'jobs', '--design', rtl, *include_flags,
            '--engine', 'sby', '--method', 'smtbmc', '--solver', 'boolector', '--timeout', '20',
            '--memory', '8', '--ladder', '[["prove_d5","prove",5,20]]'])
        row = next(x for x in read(folder/'jobs/index.json')['jobs'] if x['label'] == 'p_allowed' and x['instance'].endswith('.u_dut'))
        jobs[name] = read(folder/'jobs'/row['file'])
    for name in ['valid', 'false-driver', 'unknown-member', 'missing-optional-compiler']:
        job = copy.deepcopy(jobs.get(name, jobs['valid']))
        actual_env = env.copy()
        if name == 'unknown-member':
            item = next(x for x in job['inputs'] if x['role'] == 'product')
            variant = out / 'unknown-member-product.sv'
            variant.write_text(Path(item['path']).read_text().replace('$unit::C_BREAK', '$unit::MissingOpcode'))
            item.update(path=str(variant), sha256=sha(variant))
            job['target']['sentence'] = job['target']['sentence'].replace('$unit::C_BREAK', '$unit::MissingOpcode')
            job['target']['sentence_sha256'] = hashlib.sha256(job['target']['sentence'].encode()).hexdigest()
            for premise in job['premises']:
                premise['text'] = premise['text'].replace('$unit::C_BREAK', '$unit::MissingOpcode')
        if name == 'missing-optional-compiler':
            actual_env['PYTHONNOUSERSITE'] = '1'
        job['job_id'] = contract.job_id(job)
        check(not contract.validate_job(job), name + ' valid public Job')
        path = out / (name + '-job.json')
        write(path, job)
        command(name, [sys.executable, ROOT/'scripts/engine_adapter.py', 'run', '--job', path,
            '--out', out/name/'attempts'], actual_env)
        paths = list((out/name/'attempts').rglob('result.json'))
        check(len(paths) == 1, name + ' unique Result')
        result = read(paths[0])
        results.append({'case': name, 'Job': str(path), 'Job_sha256': sha(path),
                        'Result': str(paths[0]), 'Result_sha256': sha(paths[0]),
                        'outcome': result['outcome'], 'verdict': result['verdict'], 'evidence': result['evidence']})
        write(out/'actual-results.json', results)
        if name in ('valid', 'false-driver'):
            check(result['outcome'] == 'completed' and result['verdict'] == ('proved' if name == 'valid' else 'refuted'), name + ' expected real answer', result['evidence'])
            cell_path = Path(result['raw']['record'])
            cell = read(cell_path)
            audit = cell['source_constants']
            check({b['name']: (b['width'], b['signed']) for b in audit['bindings']} ==
                  {'$unit::C_BREAK': (6, False), '$unit::INVALID_OPCODE': (6, False)}, name + ' actual typed constants')
            check(any(b['kind'] == 'assert' and '$unit::' in b['original_body'] for b in audit['bodies']) and
                  sum(b['kind'] == 'assume' and '$unit::' in b['original_body'] for b in audit['bodies']) == 2,
                  name + ' selected assert and both compiled assumptions bridged')
            check(all('$unit::' not in b['translated_body'] for b in audit['bodies']), name + ' translation receipt complete')
            check('6\'h34' in (cell_path.parent/'top.v').read_text() and
                  'isa_opcode_defined' in result['product']['compiled_assumes'] and
                  'isa_opcode_not_invalid' in result['product']['compiled_assumes'], name + ' real backend compiled both assumptions')
        else:
            check(result['outcome'] == 'unsupported' and result['verdict'] is None, name + ' fail closed', result['evidence'])
            cell = read(result['raw']['record'])
            check(not cell.get('stages'), name + ' no formal backend launched')
    write(out/'summary.json', {'passed': len(checks), 'failed': 0, 'actual_results': results,
          'runtime': {str(p): sha(p) for p in [ROOT/'scripts/sby_engine.py', ROOT/'scripts/source_constants.py', ROOT/'scripts/engines/sby.py', Path(__file__)]}})
    print(json.dumps({'passed': len(checks), 'failed': 0}))


if __name__ == '__main__':
    main()
