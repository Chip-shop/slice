#!/usr/bin/env python3
"""The existing PLENA-derived unit corpus with relocated compilation inputs."""
import argparse
import copy
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'scripts'))
import consflow_contract as contract
from relocated_paths import relocate


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--out', required=True)
    parser.add_argument('--build', required=True)
    parser.add_argument('--include', action='append', required=True)
    args = parser.parse_args()
    out = Path(args.out).resolve()
    out.mkdir(parents=True, exist_ok=False)
    origin = out / 'original'
    origin.mkdir()
    includes = []
    for i, folder in enumerate(args.include):
        dest = origin / ('include-%d' % i)
        shutil.copytree(folder, dest)
        includes.append(str(dest))
    corpus = ROOT / 'test/corpora/evaluation-readiness'
    source = origin / 'boundary.sv'
    source.write_bytes((corpus / 'unit_constant_consumption_unit.sv').read_bytes())
    env = dict(os.environ, CONSFLOW_BUILD_DIR=str(Path(args.build).resolve()), PYTHONDONTWRITEBYTECODE='1')
    env.pop('CONSFLOW_RETAIN_DEBUG', None)

    def command(argv, actual_env=env):
        with (out / 'workflow.txt').open('a') as stream:
            stream.write('COMMAND ' + ' '.join(map(str, argv)) + '\n')
            stream.flush()
            subprocess.run(list(map(str, argv)), env=actual_env, cwd=ROOT,
                           stdout=stream, stderr=subprocess.STDOUT, check=True, timeout=90)

    jobs = {}
    for name in ('valid', 'false-driver'):
        folder = origin / name
        folder.mkdir()
        rtl = folder / 'design.v'
        text = (corpus / 'unit-constant-design.v').read_text()
        if name == 'false-driver':
            text = text.replace("instr_mem_tl_d_i[5:0] <= 6'h34 && instr_mem_tl_d_i[5:0] != 6'h00", "1'b0")
        rtl.write_text(text)
        command([Path(args.build) / 'veval', 'transport', source, rtl,
                 '--top', 'unit_constant_consumption_unit', '--out', folder / 'products',
                 '--log', folder / 'log', *[x for p in includes for x in ('-I', p)]])
        command([sys.executable, ROOT / 'scripts/consflow_jobs.py', '--out', folder / 'products',
                 '--log', folder / 'log', '--jobs', folder / 'jobs', '--design', rtl,
                 *[x for p in includes for x in ('--include', p)], '--engine', 'sby',
                 '--solver', 'boolector', '--timeout', '30', '--memory', '2',
                 '--ladder', '[["prove_d5","prove",5,30]]'])
        index = json.loads((folder / 'jobs/index.json').read_text())
        row = next(r for r in index['jobs'] if r['label'] == 'p_allowed' and r['instance'].endswith('.u_dut'))
        jobs[name] = json.loads((folder / 'jobs' / row['file']).read_text())
    moved = out / 'moved'
    origin.rename(moved)
    mapping = out / 'paths.tsv'
    mapping.write_text(str(origin) + '\t' + str(moved) + '\n')
    os.environ['CONSFLOW_PATH_MAP'] = str(mapping)
    env['CONSFLOW_PATH_MAP'] = str(mapping)
    for name, job in jobs.items():
        job = relocate(job)
        job['job_id'] = contract.job_id(job)
        contract.atomic_write_json(str(out / (name + '.json')), job)
        command([sys.executable, ROOT / 'scripts/engine_adapter.py', 'run', '--job',
                 out / (name + '.json'), '--out', out / name])
        path = next((out / name).rglob('result.json'))
        result = json.loads(path.read_text())
        expected = 'proved' if name == 'valid' else 'refuted'
        assert result['verdict'] == expected, result['reason']
        audit = json.loads(Path(result['raw']['record']).read_text())['source_constants']
        assert {r['name']: (r['width'], r['signed']) for r in audit['bindings']} == {
            '$unit::C_BREAK': (6, False), '$unit::INVALID_OPCODE': (6, False)}
        assert not list((out / name).rglob('*.vcd'))
        # Relocation must not authorize a different compilation environment.
        if name == 'valid':
            import source_constants
            for field, value in (('defines', {'DIFFERENT': '1'}),
                                 ('include_order', list(reversed(job['frontend']['include_order'])))):
                if value == job['frontend'][field]:
                    value = []
                edited = copy.deepcopy(job)
                edited['frontend'][field] = value
                try:
                    source_constants.resolve({'job': edited, 'names': ['$unit::C_BREAK']})
                except ValueError as exc:
                    assert 'frontend differs' in str(exc), str(exc)
                else:
                    raise AssertionError('changed frontend accepted: ' + field)
    print('PASS: relocated enum unit proved/refuted; widths preserved; altered defines/include order refused')


if __name__ == '__main__':
    main()
