#!/usr/bin/env python3
"""Sourced PE12 internal-object consumption; explicit instrumentation negatives.

Run in a serial solver window with --out NEW_DIRECTORY. All RTL variants below
are labelled test-only; the original extracted specialised PE12 is unchanged.
Metadata edits test translator refusal, never fabricated hardware Results.
"""
import argparse
import os
import copy
import hashlib
import json
import pathlib
import subprocess
import sys
import time

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / 'scripts')]
import sby_engine as sby
import consflow_lift as lift
import consflow_local_contracts as local
import source_sigma
from observation_test_support import development_readback


def read(path):
    return json.loads(pathlib.Path(path).read_text())


def write(path, value):
    pathlib.Path(path).write_text(json.dumps(value, indent=2) + '\n')


def sha(path):
    return hashlib.sha256(pathlib.Path(path).read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--out', required=True)
    args = parser.parse_args()
    work = pathlib.Path(args.out).resolve()
    work.mkdir(parents=True, exist_ok=False)
    implementation = {str(p.relative_to(ROOT)): sha(p) for p in
                      [pathlib.Path(os.environ.get('CONSFLOW_BUILD_DIR',str(ROOT / 'build'))) / 'veval', pathlib.Path(__file__), *sorted((ROOT / 'scripts').rglob('*.py'))]}
    write(work / 'implementation.json', implementation)
    checks = []

    def check(ok, name, detail=None):
        checks.append({'name': name, 'passed': bool(ok), 'detail': detail})
        write(work / 'checks.json', checks)
        assert ok, name

    def command(name, argv):
        begin = time.monotonic()
        done = subprocess.run([str(v) for v in argv], cwd=ROOT, capture_output=True, text=True, timeout=120)
        (work / (name + '.stdout')).write_text(done.stdout)
        (work / (name + '.stderr')).write_text(done.stderr)
        write(work / (name + '.command.json'), {'argv': [str(v) for v in argv],
              'exit_code': done.returncode, 'wall_s': time.monotonic() - begin,
              'implementation_sha256': sha(work / 'implementation.json')})
        assert done.returncode == 0, done.stderr
        return done.stdout

    source = ROOT / 'test/corpora/evaluation-readiness/pe12_observation_consumption_unit.sv'
    original = ROOT / 'test/corpora/evaluation-readiness/pe12-observation-design.v'
    variant = work / 'wrong-driver.v'
    text = original.read_text()
    old = 'assign _04_ = ! pe_enabled;'
    check(text.count(old) == 1, 'negative mutation names the exact original PE12 driver')
    variant.write_text('// TEST-ONLY wrong-driver variant of the original PE12 closure.\n' +
                       text.replace(old, 'assign _04_ = pe_enabled;'))
    write(work / 'expectations.json', {'source': str(source), 'original_design_sha256': sha(original),
          'before_backend': True, 'identity': 'proved', 'wrong_identity': 'refuted',
          'wrong_driver_identity': 'refuted; pe_enabled=0 remains legal under the original premise',
          'hold': 'consumer only: no preregistered verdict; exact internal 16-bit past'})

    def generate(name, design, src=source, top='pe12_observation_consumption_unit'):
        lane = work / name
        command(name + '-transport', [pathlib.Path(os.environ.get('CONSFLOW_BUILD_DIR',str(ROOT / 'build'))) / 'veval', 'transport', src, design,
                '--top', top, '--out', lane / 'products', '--log', lane / 'log'])
        command(name + '-jobs', [sys.executable, ROOT / 'scripts/consflow_jobs.py',
                '--out', lane / 'products', '--log', lane / 'log', '--design', design,
                '--jobs', lane / 'jobs', '--engine', 'sby', '--method', 'smtbmc', '--solver', 'boolector',
                '--timeout', '30', '--memory', '8', '--ladder', '[["prove_d5","prove",5,null]]'])
        return lane, read(lane / 'jobs/index.json')

    def attempt(lane, index, label):
        row = next(v for v in index['jobs'] if v['label'] == label)
        stdout = command(lane.name + '-' + label, [sys.executable, ROOT / 'scripts/engine_adapter.py',
                         'run', '--job', lane / 'jobs' / row['file'], '--out', lane / 'attempts'])
        path = stdout.strip().split('\t')[-1]
        result = read(path)
        node = lift.ProofNode('observation', result, path)
        cell_path = next(pathlib.Path(result['attempt_dir']).rglob('cell.json'))
        cell = read(cell_path)
        audit = cell.get('observations', {})
        pre = audit.get('preprocess', {})
        check(pre.get('status') == 'completed' and pre.get('address_space_bytes') == 8 * 1024**3,
              label + ': actual preprocessing inherits per-process memory cap', pre)
        check(0 < pre.get('remaining_at_start_s', 0) <= 30 and pre.get('wall_s', 40) < 30,
              label + ': observation compilation spends the same attempt deadline')
        check(bool(development_readback(result['attempt_dir'])['json_bit_bijections_by_module']),
              label + ': actual compiled drivers/state/wire positions preserved')
        check(result['resources']['peak_memory'].get('value_kb', 0) > 0,
              label + ': Result records actual peak including preprocessing')
        return node, cell

    lane, index = generate('original', original)
    good, cell = attempt(lane, index, 'p_internal_identity')
    bad, _ = attempt(lane, index, 'p_internal_wrong')
    hold, hold_cell = attempt(lane, index, 'p_internal_hold')
    check(good.verdict == 'proved' and bad.verdict == 'refuted', 'actual correct and wrong internal relations are distinguished')
    check(hold.outcome == 'completed', 'real original internal register $past is consumed', hold.verdict)
    top = pathlib.Path(next(pathlib.Path(hold.result['attempt_dir']).rglob('top.v'))).read_text()
    check('reg [15:0]' in top and 'veval_observe_' in top,
          'actual generated wrapper sizes internal past to sixteen bits')
    state = local.static(lane / 'log')
    environment = lift.environment_context(good, state)
    write(work / 'fixed-context.json', environment)
    check(environment['confirmed'], 'fixed sigma premise qualifies only after actual original input re-read', environment)
    fixed = next(p for p in good.premises if p['label'] == 'sigma_tie_0')
    check(fixed['kind'] == 'design-binding', 'actual Job fixed tie is not a source-less transported assumption')
    sigma, audit = source_sigma.from_job(good.job, True)
    check(sigma is not None and audit['recorded_input_identity'], 'source re-read uses recorded input bytes')
    changed = copy.deepcopy(good.job)
    changed['frontend']['defines']['FAKE_CONTEXT'] = '1'
    rejected, refusal = source_sigma.from_job(changed, True)
    check(rejected is None, 'changed Job frontend cannot borrow original sigma', refusal)
    wrong, wrong_index = generate('wrong-driver', variant)
    wrong_node, _ = attempt(wrong, wrong_index, 'p_internal_identity')
    check(wrong_node.verdict == 'refuted', 'actual RTL-driver mutation defeats the original identity')

    for suffix, increasing in [('desc', False), ('asc', True)]:
        typed, typed_index = generate('range-' + suffix,
                 ROOT / 'test/corpora/evaluation-readiness/range-observation-design.v',
                 ROOT / 'test/corpora/evaluation-readiness/range_observation_unit.sv',
                 'range_observation_' + suffix)
        typed_node, typed_cell = attempt(typed, typed_index, 'p_hold')
        check(typed_node.verdict == 'proved', suffix + ': actual typed range hold proves')
        mapped = typed_cell['observations']['mapping']
        check(len(mapped) == 1 and mapped[0]['actual'] == {'width': 4, 'signed': True,
                         'offset': 8, 'increasing': increasing}, suffix + ': exact actual type/range bound')
        actual_top = next(pathlib.Path(typed_node.result['attempt_dir']).rglob('top.v')).read_text()
        check(('wire signed [%s]' % ('8:11' if increasing else '11:8')) in actual_top and
              'reg signed [3:0]' in actual_top, suffix + ': wrapper and past preserve declaration/value types')

    product_path = pathlib.Path(next(p['path'] for p in good.job['inputs'] if p['role'] == 'product'))
    parsed = sby.parse_product(product_path)
    request = read(next(p for p in pathlib.Path(good.result['attempt_dir']).rglob('request.json')
                        if read(p).get('supervised')))
    request = dict(request, supervised=False, control=None, wall_limit_s=30)
    subset = copy.deepcopy(parsed)
    subset['blocks'].append({'label': 'p_unused_nested', 'kind': 'assert', 'body': 'always u_dut.nested.q'})
    subset['observations'].append(dict(subset['observations'][0], relative='nested.q', reference='u_dut.nested.q',
                                      symbol='Verilog::$root.' + subset['instance'] + '.nested.q'))
    selected = work / 'selection-only'; selected.mkdir()
    audit = sby.expose_observations(subset, request, selected, ['p_internal_identity'])
    check([r['relative'] for r in audit['mapping']] == ['_04_'],
          'selected target retains all assumption objects but omits unused nested assertions')
    nested = work / 'selection-nested'; nested.mkdir()
    try:
        selected_nested = copy.deepcopy(parsed)
        selected_nested['blocks'].append({'label': 'p_nested', 'kind': 'assert', 'body': 'always u_dut.nested.q'})
        selected_nested['observations'].append(dict(selected_nested['observations'][0], relative='nested.q',
                     reference='u_dut.nested.q', symbol='Verilog::$root.' + selected_nested['instance'] + '.nested.q'))
        sby.expose_observations(selected_nested, request, nested, ['p_nested'])
    except sby.Unsupported as exc:
        check('nested' in str(exc), 'selecting the nested property remains explicitly unsupported', str(exc))
    else:
        check(False, 'selected nested property must refuse')
    # Translator-only probes: no SBY formal stage is launched in these lanes.
    mutations = {
        'wrong-instance': lambda p: p['observations'][0].update(instance='another.u_dut'),
        'wrong-width': lambda p: p['observations'][0].update(width=2),
        'wrong-sign': lambda p: p['observations'][0].update(signed=True),
        'wrong-range': lambda p: p['observations'][0].update(offset=1),
        'wrong-direction': lambda p: p['observations'][0].update(increasing=True),
        'unverified-parameter': lambda p: p['observations'][0].update(parameters={'NOT_ACTUAL_PARAMETER': '2'}),
        'missing-map': lambda p: p.update(observations=[]),
        'unknown-object': lambda p: p['observations'][0].update(relative='absent', reference='u_dut.absent',
                                symbol='Verilog::$root.' + p['instance'] + '.absent'),
        'nested-object': lambda p: p['observations'][0].update(relative='nested._04_', reference='u_dut.nested._04_',
                                symbol='Verilog::$root.' + p['instance'] + '.nested._04_'),
    }
    for name, mutate in mutations.items():
        p = copy.deepcopy(parsed); mutate(p)
        directory = work / ('negative-' + name); directory.mkdir()
        try:
            sby.expose_observations(p, request, directory)
            wrapper = sby.build_wrapper(p, ['p_internal_identity'])
            refused = bool(wrapper.get('dropped_asserts') or wrapper.get('dropped_assumes'))
            reason = str(wrapper.get('dropped_asserts'))
        except sby.Unsupported as exc:
            refused, reason = True, str(exc)
        write(directory / 'refusal.json', {'controlled_metadata_edit': name, 'reason': reason})
        check(refused and not list(directory.glob('*.sby')), name + ': refuses before formal stage', reason)
    write(work / 'summary.json', {'passed': len(checks), 'checks': checks,
          'results': {n.label: {'path': n.path, 'verdict': n.verdict} for n in [good, bad, hold, wrong_node]},
          'scope': 'test-only interface mechanism over real PE12 RTL; not new architecture requirements'})
    print('PASS %d/%d' % (len(checks), len(checks)))


if __name__ == '__main__':
    main()
