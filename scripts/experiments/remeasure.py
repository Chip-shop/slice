"""Reuse generation, but start every verification measurement from zero.

This module only prepares files and commands. Native tools still interpret
proofs and populate the measurement database.
"""
import copy
import json
import os
from pathlib import Path
import shutil
import sys
import time


def snapshot_inputs(runner, config, out):
    files = sorted({p for d in config['designs']
                    for p in d['sources'] + d['design'] + d['include_files'] + [d['spec']]})
    folders = {p for d in config['designs'] for p in d['includes']}
    common = Path(os.path.commonpath([str(Path(p).parent) for p in files] + list(folders)))
    target = out / 'inputs'
    target.mkdir()
    recorded = []
    for source in files:
        dest = target / Path(source).relative_to(common)
        dest.parent.mkdir(parents=True, exist_ok=True)
        # Never hardlink: an in-place edit in the checkout must not change a run.
        shutil.copyfile(source, dest)
        dest.chmod(0o444)
        recorded.append(dict(source=source, path=str(dest), sha256=runner.sha(dest),
                             bytes=dest.stat().st_size))
    for folder in folders:
        (target / Path(folder).relative_to(common)).mkdir(parents=True, exist_ok=True)
    return (str(common), str(target)), dict(root=str(target), files=recorded,
                                          bytes=sum(p['bytes'] for p in recorded))


def extend_mappings(previous, additions):
    """Compose aliases into direct mappings; native readers apply one prefix."""
    result = dict(previous)
    for old, new in additions:
        for alias, target in list(result.items()):
            if target == old or target.startswith(old + '/'):
                result[alias] = new + target[len(old):]
            elif old.startswith(target + '/'):
                result[alias + old[len(target):]] = new
        result[old] = new
    return sorted(((a, b) for a, b in result.items() if a != b),
                  key=lambda p: len(p[0]), reverse=True)


def remeasure(runner, args):
    old = runner.Run(args.run, verify=False)
    out, build = Path(args.out).resolve(), Path(args.build).resolve()
    runner.tool_path(out)
    runner.tool_path(build)
    if out.exists():
        raise ValueError('choose a new measurement directory')
    dirty = runner.git('status', '--porcelain', '--untracked-files=no')
    untracked = runner.git('ls-files', '--others', '--exclude-standard', 'scripts', 'src', 'config')
    if untracked:
        dirty += '\nUntracked runtime files:\n' + untracked
    if dirty and not args.allow_dirty:
        raise ValueError('commit the runtime before preparing paper measurements')
    for key, rows in old.state['operations'].items():
        if not rows or rows[-1]['status'] == 'running' or not rows[-1].get('cleanup_confirmed'):
            raise ValueError('resolve unfinished operation before remeasurement: ' + key)
    for name in ('veval', 'consflow_qualify', 'consflow_replay', 'consflow_root_readback',
                 'consflow_experiment_store', 'consflow_observation.so'):
        if not (build / name).is_file():
            raise ValueError('missing runtime artifact: ' + str(build / name))

    # Reuse preselected placements/eligibility, without consulting old verdicts.
    queues = {d['name']: runner.load(old.state['queues'][d['name']]['path'])
              for d in old.config['designs']}
    generation = {}
    inherited = old.manifest.get('generation_reuse', {}).get('operations', {})
    for d in old.config['designs']:
        for side in runner.SIDES:
            for phase in ('transport', 'jobs', 'inventory'):
                key = '/'.join((d['name'], side, phase))
                directory = old.operation_path(key)
                row = inherited.get(key) or old.state['operations'][key][-1]
                generation[key] = dict(directory=str(directory), wall_s=row.get('wall_s'),
                                       execution_commit=row.get('execution_commit', old.manifest['commit']))

    # Once-per-file comparison to generation provenance, never per attempt.
    expected = {}
    def expect(path, digest):
        if digest:
            if path in expected and expected[path] != digest:
                raise ValueError('inconsistent generated input identity: ' + path)
            expected[path] = digest
    for entry in old.manifest.get('input_snapshot', {}).get('files', []):
        expect(entry['path'], entry['sha256'])
    for d in old.config['designs']:
        source = d['source_inventory']['source']
        expect(source['path'], source.get('sha256'))
    jobs = {}
    for queue in queues.values():
        for row in queue['rows']:
            for field in ('job', 'retry_job'):
                if not row.get(field):
                    continue
                path = row[field]['path']
                job = runner.load(path)
                jobs[path] = job
                for item in job['inputs']:
                    if item['role'] != 'product':
                        expect(item['path'], item['sha256'])

    out.mkdir(parents=True)
    (out / 'tmp').mkdir()
    mapping, snapshot = snapshot_inputs(runner, old.config, out)
    for item in snapshot['files']:
        if item['source'] not in expected:
            raise ValueError('missing generation input digest: ' + item['source'])
        if expected[item['source']] != item['sha256']:
            raise ValueError('input differs from reused generation: ' + item['source'])
    runner.PATH_MAPPINGS = extend_mappings(old.manifest.get('path_mappings', []),
                                          [(str(runner.BUILD), str(build)), mapping])
    runner.BUILD = build
    current = runner.relocated(copy.deepcopy(old.manifest))
    current.pop('continuation', None)
    current.update(root=str(runner.ROOT), output=str(out), commit=runner.git('rev-parse', 'HEAD'),
                   tags=runner.git('tag', '--points-at', 'HEAD').splitlines(),
                   generation_commit=old.manifest.get('generation_commit', old.manifest['commit']),
                   generation_reuse=dict(run=str(old.path), operations=generation,
                                         policy='Reuse E1 and preselected tasks; remeasure every verification arm.'),
                   input_snapshot=snapshot, path_mappings=runner.PATH_MAPPINGS,
                   python=sys.version, tracked_changes=dirty, development=bool(dirty or args.allow_dirty),
                   created_utc=time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()))
    current['config'] = runner.normalize_config(current['config'], [])
    env = current['environment']
    path_map = out / 'paths.tsv'
    path_map.write_text(''.join(a + '\t' + b + '\n' for a, b in runner.PATH_MAPPINGS))
    env.update(PYTHON=sys.executable, CONSFLOW_BUILD_DIR=str(build),
               CONSFLOW_PATH_MAP=str(path_map), TMPDIR=str(out / 'tmp'),
               CONSFLOW_EXPERIMENT_STORE=str(build / 'consflow_experiment_store'),
               CONSFLOW_RESULT_DB=str(out / 'results.sqlite'))
    for var, name in (('SVA_MONITOR', 'consflow_sva_monitor'),
                      ('YOSYS_IDENTIFIER', 'consflow_yosys_identifier'),
                      ('ARRAY_OBSERVATION', 'consflow_array_observation'),
                      ('OBSERVATION', 'consflow_observation.so'),
                      ('LIVE2SAFETY', 'consflow_live2safety.so'),
                      ('LIVE_TRACE', 'consflow_live_trace')):
        env['CONSFLOW_' + var] = str(build / name)
    runner.record_tools(current['tools'], env)
    current['refs'] = runner.runtime_refs(record_hashes=True)
    current['host'] = dict(platform=runner.platform.platform(), hostname=runner.platform.node(),
                           cpu_count=os.cpu_count(), affinity=sorted(os.sched_getaffinity(0)),
                           memory=runner.measurement.memory())
    state = dict(schema='consflow-experiment-state/1', operations={}, queues={})
    job_count = 0
    for design, original in queues.items():
        queue = runner.relocated(original)
        folder = out / 'queues' / design
        folder.mkdir(parents=True)
        queue['refs'] = []
        for before, row in zip(original['rows'], queue['rows']):
            row['attempts'] = []
            for field in ('job', 'retry_job'):
                if not before.get(field):
                    continue
                job = runner.relocated(jobs[before[field]['path']])
                job['job_id'] = runner.contract.job_id(job)
                issues = runner.contract.validate_job(job)
                if issues:
                    raise ValueError('invalid remeasurement Job: ' + str(issues))
                for item in job['inputs']:
                    if item['role'] != 'product' and not Path(item['path']).is_relative_to(out / 'inputs'):
                        raise ValueError('Job input outside shared snapshot: ' + item['path'])
                path = folder / (row['id'] + ('-retry' if field == 'retry_job' else '') + '.json')
                runner.save(path, job)
                row[field] = runner.ref(path)
                queue['refs'].append(row[field])
                job_count += 1
            if row.get('pair_audit'):
                queue['refs'].append(row['pair_audit'])
        runner.save(folder / 'index.json', queue)
        state['queues'][design] = runner.ref(folder / 'index.json')
    runner.save(out / 'manifest.json', current)
    state['manifest_sha256'] = runner.sha(out / 'manifest.json')
    runner.save(out / 'state.json', state)
    shutil.copyfile(old.path / 'config.input.json', out / 'config.input.json')
    print('Prepared %d Jobs for new measurements; inherited zero solver attempts.' % job_count)
    print('Shared input snapshot: %d files, %d bytes. No solver started.' %
          (len(snapshot['files']), snapshot['bytes']))
    print('Reused generation: ' + str(old.path))
    print('Check: bash scripts/experiments/continue_evaluation.sh ' + str(out) + ' --check')
