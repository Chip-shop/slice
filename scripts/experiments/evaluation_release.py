#!/usr/bin/env python3
"""Fresh tagged E1/isolation measurement; default validates a frozen plan only.

Input inventories/cohort are external immutable data. No old Result, Job or
generator output is reused. Proof/fold execution uses the migrated executor
and an independently frozen plan made from these new actual artifacts.
"""
import argparse
import copy
import json
import math
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys

sys.dont_write_bytecode = True
import evaluation_measurement as m

ROOT = Path(__file__).resolve().parents[2]
DESIGNS = ('tiny-tpu', 'coral-npu', 'PLENA_full')
CAPS = {'tiny-tpu': (120, 8), 'coral-npu': (600, 32), 'PLENA_full': (2400, 128)}
SIDES = ('ports-only', 'full', 'isolation')
GENERATION_CAP = 9360


def cohort_identities(cohort):
    """Preserve registered members/ranks; never choose by readiness or verdict."""
    selected = cohort.get('first_batch_named_candidates', [])
    if len(selected) != 3 or {r['design'] for r in selected} != set(DESIGNS):
        raise ValueError('one externally registered first-batch member per design required')
    for row in selected:
        if row not in cohort['members'] or not row.get('source_entry') or not row.get('rank_sha256'):
            raise ValueError('registered cohort identity/rank missing')
    return [{k: row[k] for k in ('design', 'source_entry', 'rank_sha256')} for row in selected]


def ref(path):
    path = Path(path).resolve()
    return {'path': str(path), 'sha256': m.sha(path)}


def check_ref(row):
    if m.sha(row['path']) != row['sha256']:
        raise ValueError('frozen reference changed: ' + row['path'])


def clean_tag(tag):
    def git(*args):
        return subprocess.check_output(['git', '-C', str(ROOT), *args], text=True).strip()
    if git('status', '--porcelain', '--untracked-files=no'):
        raise ValueError('tracked checkout is dirty')
    head = git('rev-parse', 'HEAD')
    if git('rev-parse', tag + '^{commit}') != head or git('cat-file', '-t', tag) != 'tag':
        raise ValueError('HEAD must match the supplied annotated tag')
    return {'tag': tag, 'commit': head, 'tracked_clean': True}


def allowance(paid, cap):
    if (isinstance(paid, bool) or not isinstance(paid, (int, float)) or not math.isfinite(paid)
            or paid < 0 or isinstance(cap, bool) or not isinstance(cap, (int, float))
            or not math.isfinite(cap) or cap <= 0):
        raise ValueError('generation accounting requires finite nonnegative paid and positive cap')
    remaining = GENERATION_CAP - paid
    effective = min(cap, remaining - 8)
    if effective <= 0:
        raise ValueError('generation ledger exhausted before launch')
    return {'remaining_s': remaining, 'child_cap_s': effective,
            'cleanup_reserve_s': 8, 'shortened': effective < cap}


def verify(plan):
    if Path(plan['runtime_root']).resolve() != ROOT:
        raise ValueError('runtime root must match executing tracked scripts')
    if clean_tag(plan['checkout']['tag']) != plan['checkout']:
        raise ValueError('checkout/tag identity changed')
    for row in plan['refs']:
        check_ref(row)
    if cohort_identities(m.load(plan['cohort']['path'])) != plan['startup_member_identities']:
        raise ValueError('registered startup identity/rank changed')
    for row in plan['tools']:
        found = '/usr/bin/time' if row['name'] == 'time' else shutil.which(row['name'], path=plan['PATH'])
        if not found or Path(found).resolve() != Path(row['path']).resolve():
            raise ValueError('effective tool lookup changed: ' + row['name'])
    runtime = m.load(plan['runtime_manifest']['path'])
    for row in runtime['files']:
        if m.sha(ROOT / row['path']) != row['sha256']:
            raise ValueError('runtime changed: ' + row['path'])
    if len(plan['points']) != 9 or plan['generation_cap_s'] != GENERATION_CAP:
        raise ValueError('fresh nine-point budget/order required')
    expected = [(name, side) for name in DESIGNS for side in SIDES]
    if [(p['design']['design'], p['side']) for p in plan['points']] != expected:
        raise ValueError('registered design/profile order changed')
    for p in plan['points']:
        if (p['cap_s'], p['memory_gib']) != CAPS[p['design']['design']]:
            raise ValueError('point budget changed')
        if m.headers(p['design']) != p['include_files']:
            raise ValueError('include directory file set changed')
        if p.get('reuse_generation') or p.get('reuse_jobs'):
            raise ValueError('old generation/Jobs reuse forbidden')
    return {'runtime_files': len(runtime['files']), 'references': len(plan['refs']),
            'points': 9, 'original_P': 501, 'no_old_result_reuse': True}


def prepare(args):
    if Path(args.runtime_root).resolve() != ROOT:
        raise ValueError('runtime root differs from executing checkout')
    bundle = Path(args.evidence_bundle).resolve()
    input_root = Path(args.input_root).resolve()
    m.configure(ROOT, bundle)
    identity = m.load(bundle / 'S0/identity.json')
    refs = [ref(bundle / 'S0/identity.json'), ref(args.cohort), ref(args.runtime_manifest)]
    helpers = [Path(__file__), ROOT / 'scripts/experiments/evaluation_measurement.py',
               ROOT / 'scripts/experiments/evaluation_pair_audit.py',
               ROOT / 'scripts/experiments/evaluation_execute.py']
    refs += [ref(p) for p in helpers]
    refs += [ref(p) for p in args.tool_file]
    refs += [ref(p) for p in args.dependency_file]
    refs.append(ref(sys.executable))
    tools = []
    registered = {Path(p).resolve() for p in args.tool_file}
    for name in ('cvc5', 'sby', 'yosys', 'boolector', 'ltl2tgba', 'time'):
        actual = '/usr/bin/time' if name == 'time' else shutil.which(name, path=args.run_path)
        if not actual or Path(actual).resolve() not in registered:
            raise ValueError('actual executable must be explicitly frozen with --tool-file: ' + name)
        tools.append(dict(ref(actual), name=name))
    original_config = (ROOT / 'config/production.toml').read_text()
    if not re.search(r'(?m)^symeval\s*=\s*true\s*$', original_config):
        raise ValueError('full config must explicitly enable symeval')
    if len(re.findall(r'(?m)^environment_profile\s*=', original_config)) != 1:
        raise ValueError('exactly one explicit environment_profile required')
    configs = {'full': original_config,
               'ports-only': re.sub(r'(?m)^symeval\s*=\s*true\s*$', 'symeval = false', original_config, count=1),
               'isolation': re.sub(r'(?m)^(environment_profile\s*=\s*)"full"', r'\1"isolation"', original_config, count=1)}
    if configs['isolation'] == original_config:
        raise ValueError('full to isolation literal replacement failed')
    refs.append(ref(ROOT / 'config/production.toml'))
    out = Path(args.out).resolve()
    if out.exists():
        raise ValueError('new run output must not exist')
    if Path(args.plan).exists() or Path(args.plan).resolve().is_relative_to(out):
        raise ValueError('new plan must not exist and must be outside the future run directory')
    points = []
    counts = []
    for name in DESIGNS:
        design = copy.deepcopy(next(d for d in identity['designs'] if d['design'] == name))
        # S0 root metadata was corrected from actual source/graph, never edited.
        if name == 'coral-npu':
            design['root_instance'] = 'rvvcore_spec.u_dut'
        inventory = bundle / 'S0' / (name + '-source-entries.json')
        source = m.load(inventory)
        if source['counts'] != design['source_counts']:
            raise ValueError('original source inventory/counts differ')
        counts.append(source['counts']['P'])
        refs.append(ref(inventory))
        for item in design['input_hashes']:
            actual = input_root / item['path']
            if m.sha(actual) != item['sha256']:
                raise ValueError('original input bytes differ: ' + str(actual))
            refs.append(ref(actual))
        for key in ('spec', 'netlist'):
            design[key] = str(input_root / design[key])
        design['prelude'] = [str(input_root / p) for p in design['prelude']]
        design['includes'] = [str(input_root / p) for p in design['includes']]
        headers = m.headers(design)
        refs += [ref(p) for p in headers]
        for side in SIDES:
            dest = out / name / side
            cfg = out / 'configs' / (side + '.toml')
            products, log, jobs = dest / 'products', dest / 'log', dest / 'jobs'
            profile = dest / 'generation-profile.jsonl'
            argv = [str(ROOT / 'build/veval'), 'transport', *design['prelude'],
                    design['spec'], design['netlist'], '--top', design['top']]
            for folder in design['includes']:
                argv += ['-I', folder]
            argv += ['--config', str(cfg), '--out', str(products), '--result-layout',
                     '--log', str(log), '--generation-profile', str(profile)]
            jobv = [sys.executable, str(ROOT / 'scripts/consflow_jobs.py'), '--out', str(products),
                    '--log', str(log), '--jobs', str(jobs), '--design', design['netlist']]
            for prior in design['prelude']:
                jobv += ['--prelude', prior]
            for header in headers:
                jobv += ['--include-file', header]
            jobv += ['--engine', 'sby', '--method', 'smtbmc', '--solver', 'boolector',
                     '--memory', '32', '--ladder', '[["prove_d5","prove",5,null]]',
                     '--whole-design', design['root_instance'], '--whole-design-policy', 'keep']
            cap, gib = CAPS[name]
            points.append({'design': design, 'side': side, 'out': str(products), 'log': str(log),
                           'jobs': str(jobs), 'source_inventory': str(inventory), 'include_files': headers,
                           'transport_argv': argv, 'jobs_argv': jobv, 'profile': str(profile),
                           'cap_s': cap, 'memory_gib': gib, 'jobs_cap_s': 300, 'inventory_cap_s': 300,
                           'generation_status': 'fresh-not-started', 'reuse_generation': False, 'reuse_jobs': False})
    if counts != [21, 277, 203]:
        raise ValueError('original 501-P population differs')
    plan = {'schema': 'evaluation-release-plan/1', 'checkout': clean_tag(args.tag),
            'runtime_root': str(ROOT), 'evidence_bundle': str(bundle), 'input_root': str(input_root),
            'runtime_manifest': ref(args.runtime_manifest), 'cohort': ref(args.cohort),
            'PATH': args.run_path, 'points': points, 'configs': configs, 'refs': refs, 'tools': tools,
            'generation_cap_s': GENERATION_CAP, 'generation_paid_s': 0,
            'startup_member_identities': cohort_identities(m.load(args.cohort)),
            'scope': 'nine fresh generations, six E1 points plus three isolation points; no proof execution',
            'startup': 'requires newly bound authorized startup plan; old Results/Jobs are never borrowed'}
    verify(plan)
    m.write(args.plan, plan)
    return plan


def completed(prefix):
    command = m.load(prefix.with_suffix('.command.json'))
    cleanup = m.load(prefix.with_suffix('.cleanup.json'))
    if (command.get('exit') != 0 or command.get('outer_stop')
            or command.get('status') != 'completed'
            or cleanup['remaining_owned_processes'] or cleanup['terminated_owned_zombies']):
        raise ValueError('command/cleanup is incomplete: ' + str(prefix))
    return command


def bind_startup(plan, out):
    """Report new actual artifacts for original members; do not authorize proof."""
    rows = []
    cohort = m.load(plan['cohort']['path'])
    for member in cohort['first_batch_named_candidates']:
        source, name = member['source_entry'], member['design']
        full = out / name / 'full' / 'placements.json'
        empty = out / name / 'isolation' / 'placements.json'
        original_instance = member['target']['instance']
        actual = {}
        for side, placement in (('full', full), ('isolation', empty)):
            matches = [r for r in m.load(placement) if r['source']['entry'] == source]
            if len(matches) != 1 or matches[0]['source']['sha256'] != member['source_statement_sha256']:
                raise ValueError('new placement lost original member source identity')
            candidates = matches[0]['all_candidates']
            actual[side] = {'placement': ref(placement),
                            'root_candidates': [r for r in candidates if r['relative_depth'] == 0],
                            'frozen_instance_candidates': [r for r in candidates if r['instance'] == original_instance],
                            'actual_deepest': matches[0]['selected'],
                            'no_readiness_fallback': True}
        rows.append({'member': {k: member[k] for k in ('design', 'source_entry', 'rank_sha256')},
                     'original_instance': original_instance, 'actual': actual,
                     'status': 'new actual candidates only; fresh startup plan/budgets still require freeze'})
    m.write(out / 'startup-rebinding.json', {'original_cohort': plan['cohort'], 'members': rows,
                                           'no_old_Results_or_Jobs_reused': True})


def execute(plan, out):
    verify(plan)
    if out.resolve() != Path(plan['points'][0]['out']).parents[2]:
        raise ValueError('output root differs from frozen plan')
    out.mkdir(parents=True, exist_ok=False)
    m.write(out / 'frozen-plan.json', plan)
    for side, text in plan['configs'].items():
        config = out / 'configs' / (side + '.toml')
        config.parent.mkdir(exist_ok=True)
        config.write_text(text)
    ledger = {'cap_s': GENERATION_CAP, 'paid_s': 0, 'charges': [], 'scope': 'generation command finally wall including cleanup only'}
    rows = []
    stopped = None
    try:
        for point in plan['points']:
            verify(plan)
            dest = Path(point['profile']).parent
            dest.mkdir(parents=True, exist_ok=False)
            if Path(point['transport_argv'][point['transport_argv'].index('--config') + 1]).read_text() != plan['configs'][point['side']]:
                raise ValueError('literal generation config changed')
            allowed = allowance(ledger['paid_s'], point['cap_s'])
            prefix = dest / 'generation'
            try:
                m.run(point['transport_argv'], prefix, allowed['child_cap_s'], point['memory_gib'], dict(os.environ, PATH=plan['PATH']))
            finally:
                command = m.load(prefix.with_suffix('.command.json'))
                ledger['paid_s'] += command['total_driver_wall_s']
                ledger['charges'].append({'point': str(dest), 'wall_s': command['total_driver_wall_s'], 'allowance': allowed})
                m.write(out / 'generation-ledger.json', ledger)
                if Path(point['profile']).exists():
                    m.write(dest / 'profile-prefix.json', m.read_profile_prefix(point['profile']))
            completed(prefix)
            if not Path(point['profile']).is_file() or m.read_profile_prefix(point['profile'])['status'] != 'complete-jsonl':
                raise ValueError('successful generation lacks complete profile JSONL')
            if allowed['shortened'] or ledger['paid_s'] > GENERATION_CAP:
                raise ValueError('generation cumulative boundary reached; stop later points')
            job_command = m.run(point['jobs_argv'], dest / 'jobs-command', point['jobs_cap_s'], 32, dict(os.environ, PATH=plan['PATH']))
            completed(dest / 'jobs-command')
            argv = [sys.executable, str(Path(__file__)), 'inventory', '--runtime-root', str(ROOT),
                    '--evidence-bundle', plan['evidence_bundle'], '--point', str(dest / 'point.json'), '--out', str(dest)]
            m.write(dest / 'point.json', point)
            inv = m.run(argv, dest / 'inventory-command', point['inventory_cap_s'], 32, dict(os.environ, PATH=plan['PATH']))
            completed(dest / 'inventory-command')
            rows.append({'design': point['design']['design'], 'side': point['side'], 'generation_wall_s': command['total_driver_wall_s'],
                         'products': point['out'], 'native_sha256': m.sha(ROOT / 'build/veval'),
                         'generation_command': ref(prefix.with_suffix('.command.json')),
                         'inventory': ref(dest / 'inventory.json'), 'placements': ref(dest / 'placements.json'),
                         'jobs_wall_s': m.load((dest / 'jobs-command').with_suffix('.command.json'))['total_driver_wall_s'],
                         'inventory_wall_s': m.load((dest / 'inventory-command').with_suffix('.command.json'))['total_driver_wall_s']})
            m.write(out / 'checkpoint.json', {'completed': rows, 'generation': ledger})
            print(json.dumps(rows[-1]), flush=True)
        bind_startup(plan, out)
    except BaseException as exc:
        stopped = type(exc).__name__ + ': ' + str(exc)
        raise
    finally:
        m.write(out / 'terminal.json', {'completed': rows, 'generation': ledger, 'all_nine_complete': len(rows) == 9 and stopped is None,
                                     'stop_reason': stopped, 'runtime_manifest': plan['runtime_manifest'],
                                     'checkout': plan['checkout'], 'frozen_plan': ref(out / 'frozen-plan.json')})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='command', required=True)
    prep = sub.add_parser('prepare')
    for flag in ('runtime-root', 'evidence-bundle', 'input-root', 'runtime-manifest', 'cohort', 'tag', 'run-path', 'out', 'plan'):
        prep.add_argument('--' + flag, required=True)
    prep.add_argument('--tool-file', action='append', required=True)
    prep.add_argument('--dependency-file', action='append', required=True,
                      help='actual external compiler Python module/extension and dependency manifest')
    run = sub.add_parser('run')
    run.add_argument('--plan', required=True); run.add_argument('--plan-sha256', required=True)
    run.add_argument('--execute', action='store_true')
    inv = sub.add_parser('inventory')
    for flag in ('runtime-root', 'evidence-bundle', 'point', 'out'):
        inv.add_argument('--' + flag, required=True)
    args = parser.parse_args()
    if args.command == 'prepare':
        print(json.dumps({'validation': verify(prepare(args)), 'not_executed': True}))
    elif args.command == 'inventory':
        if Path(args.runtime_root).resolve() != ROOT:
            raise ValueError('runtime-root differs from executing checkout')
        m.configure(ROOT, args.evidence_bundle)
        summary = m.inventory(m.load(args.point), Path(args.out))
        print(json.dumps({k: summary[k] for k in ('source_counts', 'P_with_full_printed_assert', 'selected_assert_job_ready')}))
    else:
        if m.sha(args.plan) != args.plan_sha256:
            raise ValueError('frozen plan bytes changed')
        plan = m.load(args.plan)
        m.configure(plan['runtime_root'], plan['evidence_bundle'])
        print(json.dumps(verify(plan)), flush=True)
        if args.execute:
            execute(plan, Path(plan['points'][0]['out']).parents[2])


if __name__ == '__main__':
    main()
