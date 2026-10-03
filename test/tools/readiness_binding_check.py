#!/usr/bin/env python3
"""No-solver source-binding probes over a real readiness unit Result.

Controlled evidence changes are refusal tests, not new hardware outcomes.
"""
import argparse
import copy
import hashlib
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / 'scripts')]
import source_sigma
import consflow_lift as lift
import consflow_product as product


def read(path): return json.loads(pathlib.Path(path).read_text())
def sha(path): return hashlib.sha256(pathlib.Path(path).read_bytes()).hexdigest()
def write(path, obj): pathlib.Path(path).write_text(json.dumps(obj, indent=2) + '\n')


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--unit', required=True, help='readiness_observation_check output')
    parser.add_argument('--out', required=True)
    args = parser.parse_args()
    unit = pathlib.Path(args.unit).resolve(); out = pathlib.Path(args.out).resolve()
    out.mkdir(parents=True, exist_ok=False)
    node = next(n for n in lift.read_proof_nodes('observation', [str(unit / 'original/attempts')])
                if n.label == 'p_internal_identity')
    checks = []
    def check(ok, name, detail=None):
        checks.append({'name': name, 'passed': bool(ok), 'detail': detail})
        write(out / 'checks.json', checks)
        assert ok, name
    cfg = read(node.job['provenance']['effective_config']['path'])
    def reconfigured(name, mutate):
        changed = copy.deepcopy(node.job); config = copy.deepcopy(cfg); mutate(config, changed)
        path = out / (name + '.config.json'); write(path, config)
        changed['provenance']['effective_config'] = {'path': str(path), 'sha256': sha(path)}
        result, audit = source_sigma.from_job(changed, True)
        check(result is None, name + ': refuses changed actual input/config link', audit)
    sigma, audit = source_sigma.from_job(node.job, True)
    check(sigma is not None and audit.get('recorded_input_identity') and audit.get('job_input_binding'),
          'real original Job/frontend/product bytes match', audit)
    sigma2, hit = source_sigma.from_job(node.job, True)
    check(sigma2 == sigma and hit.get('cache_hit'), 'content-bound repeat read is a checked cache hit', hit)
    # Corrupt the cache object itself: a subsequent call must rebuild it.
    key = next(iter(source_sigma._CACHE)); source_sigma._CACHE[key][0]['edges'] = []
    rebuilt, rebuilt_audit = source_sigma.from_job(node.job, True)
    check(bool(rebuilt.get('edges')) and not rebuilt_audit['cache_hit'], 'cache content corruption cannot authorize a stale fact')
    reconfigured('wrong-top', lambda c, j: c['frontend'].update(top='unrelated'))
    reconfigured('wrong-order', lambda c, j: c['frontend']['file_order'].reverse())
    reconfigured('missing-source', lambda c, j: c['frontend']['file_order'].pop(0))
    reconfigured('wrong-binary', lambda c, j: c['binary'].update(sha256='0' * 64))
    reconfigured('wrong-input-hash', lambda c, j: c['frontend']['input_identities'][0].update(sha256='0' * 64))
    reconfigured('wrong-define', lambda c, j: c['frontend']['defines'].append('WRONG=1'))
    reconfigured('wrong-include-order', lambda c, j: c['frontend']['include_paths'].append(str(out)))
    reconfigured('wrong-language', lambda c, j: c['frontend'].update(system_verilog=False))
    def wrong_design(c, job):
        row = next(r for r in job['inputs'] if r['role'] == 'design')
        row['sha256'] = '0' * 64
    reconfigured('wrong-job-design-hash', wrong_design)
    def another_design(c, job):
        row = next(r for r in job['inputs'] if r['role'] == 'design')
        p = out / 'another-design.v'; p.write_text(pathlib.Path(row['path']).read_text() + '\n// different bytes\n')
        row.update(path=str(p), sha256=sha(p))
    reconfigured('other-job-design', another_design)
    log = unit / 'original/log'
    state = lift.StaticMap(read(log / 'graph.json'), read(log / 'discharge.json'), read(log / 'transport.json'))
    context = lift.environment_context(node, state)
    check(context['confirmed'], 'actual fixed premise is eligible via normal environment_context', context)
    manifest, _ = lift.verified_product(node)
    fact = copy.deepcopy(manifest['assumes']['sigma_tie_0'])
    landing = state.nodes[node.instance]
    for name, modify in [
        ('wrong-value', lambda f: f.update(text='pe_psum_in == 1')),
        ('wrong-instance', lambda f: f['design_binding'].update(instance='unrelated.u_dut')),
        ('wrong-port', lambda f: f['design_binding'].update(port='other_port')),
        ('wrong-module', lambda f: f['design_binding'].update(module='other_module')),
        ('name-only', lambda f: f.pop('design_binding')),
    ]:
        edited = copy.deepcopy(fact); modify(edited)
        ok, reason = product.check_design_binding(edited, landing)
        check(not ok, name + ': actual fixed-fact checker refuses', reason)
    write(out / 'summary.json', {'passed': len(checks), 'checks': checks,
          'implementation': {name: sha(ROOT / name) for name in ['scripts/source_sigma.py',
            'scripts/consflow_lift.py', 'scripts/local_contracts.py', 'scripts/consflow_product.py', 'build/veval']}})
    print('PASS %d/%d' % (len(checks), len(checks)))


if __name__ == '__main__': main()
