"""One-time metadata adaptation for an idle, relocated experiment.

Saved Results, requests, products and large engine files stay untouched. Paths
are resolved at read time; only unexecuted Jobs receive new executable paths.
"""
from collections import Counter
import copy
import json
from pathlib import Path
import shutil
import sys


def adapt(runner, args):
    root = Path(args.run).resolve()
    build = Path(args.build).resolve()
    saved = root / 'operator/before-continuation'
    active = root / 'operator/continuation'
    if saved.exists() or active.exists():
        raise ValueError('continuation already prepared; use check, not adapt again')
    manifest = json.loads((root / 'manifest.json').read_text())
    state = json.loads((root / 'state.json').read_text())
    for key, rows in state['operations'].items():
        if not rows or rows[-1]['status'] != 'success' or not rows[-1].get('cleanup_confirmed'):
            raise ValueError('resolve unfinished operation before adaptation: ' + key)
    dirty = runner.git('status', '--porcelain', '--untracked-files=no')
    if dirty and not args.allow_dirty:
        raise ValueError('commit the continuation code before adapting the main run')
    for name in ('veval', 'consflow_qualify', 'consflow_replay', 'consflow_root_readback',
                 'consflow_experiment_store', 'consflow_observation.so'):
        if not (build / name).is_file():
            raise ValueError('missing build artifact: ' + str(build / name))
    mappings = [(manifest['root'] + '/build', str(build)),
                (manifest['root'], str(runner.ROOT)), (manifest['output'], str(root))]
    for item in args.map_path:
        old, new = item.split('=', 1)
        mappings.append((old.rstrip('/'), str(Path(new).resolve())))
    mappings = [(a, b) for a, b in mappings if a != b]
    for old, new in mappings:
        if not Path(old).is_absolute() or any(c in old + new for c in '\t\r\n'):
            raise ValueError('path mappings require absolute, single-line paths')
    if len({a for a, _ in mappings}) != len(mappings):
        raise ValueError('duplicate source path mapping')
    runner.PATH_MAPPINGS = sorted(mappings, key=lambda p: len(p[0]), reverse=True)
    runner.BUILD = build
    current = runner.relocated(copy.deepcopy(manifest))
    current['config'] = runner.normalize_config(current['config'], [])
    state = runner.relocated(state)
    old_commit = manifest['commit']
    for rows in state['operations'].values():
        for row in rows:
            row.setdefault('execution_commit', old_commit)
    active.mkdir(parents=True)
    # Small control backups, not copies of experiment outputs.
    saved.mkdir()
    for name in ('manifest.json', 'state.json'):
        shutil.copyfile(root / name, saved / name)
    if (root / 'results.sqlite').exists():
        (root / 'results.sqlite').rename(saved / 'results.sqlite')
    path_map = active / 'paths.tsv'
    path_map.write_text(''.join(a + '\t' + b + '\n' for a, b in runner.PATH_MAPPINGS))
    current.update(root=str(runner.ROOT), output=str(root), commit=runner.git('rev-parse', 'HEAD'),
                   tags=runner.git('tag', '--points-at', 'HEAD').splitlines(),
                   generation_commit=manifest.get('generation_commit', old_commit),
                   path_mappings=runner.PATH_MAPPINGS,
                   continuation=dict(previous_commit=old_commit, previous_manifest=str(saved / 'manifest.json')),
                   python=sys.version, tracked_changes=dirty, development=bool(dirty or args.allow_dirty))
    env = current['environment']
    env.update(PYTHON=sys.executable, CONSFLOW_BUILD_DIR=str(build),
               CONSFLOW_PATH_MAP=str(path_map), TMPDIR=str(root / 'tmp'),
               CONSFLOW_EXPERIMENT_STORE=str(build / 'consflow_experiment_store'),
               CONSFLOW_RESULT_DB=str(root / 'results.sqlite'))
    for var, name in (('SVA_MONITOR', 'consflow_sva_monitor'),
                      ('YOSYS_IDENTIFIER', 'consflow_yosys_identifier'),
                      ('ARRAY_OBSERVATION', 'consflow_array_observation'),
                      ('OBSERVATION', 'consflow_observation.so'),
                      ('LIVE2SAFETY', 'consflow_live2safety.so'),
                      ('LIVE_TRACE', 'consflow_live_trace')):
        env['CONSFLOW_' + var] = str(build / name)
    (root / 'tmp').mkdir(exist_ok=True)
    current['refs'] = runner.runtime_refs()
    current['host'] = dict(platform=runner.platform.platform(), hostname=runner.platform.node(),
                           cpu_count=runner.os.cpu_count(), affinity=sorted(runner.os.sched_getaffinity(0)),
                           memory=runner.measurement.memory())
    changed_jobs = 0
    for design, registered in state['queues'].items():
        queue = runner.load(registered['path'])
        folder = active / 'queues' / design
        folder.mkdir(parents=True)
        for row in queue['rows']:
            for which, field in (('first', 'job'), ('retry', 'retry_job')):
                if not row.get(field):
                    continue
                key = '/'.join((design, row['arm'], row['id'], which))
                if state['operations'].get(key):
                    continue
                job = runner.load(row[field]['path'])
                job['job_id'] = runner.contract.job_id(job)
                issues = runner.contract.validate_job(job)
                if issues:
                    raise ValueError('invalid relocated Job: ' + str(issues))
                path = folder / (row['id'] + '-' + which + '.json')
                runner.save(path, job)
                row[field] = runner.ref(path)
                changed_jobs += 1
        queue['refs'] = [runner.ref(p['path']) for p in queue['refs']]
        queue['refs'] += [row[field] for row in queue['rows']
                          for field in ('job', 'retry_job') if row.get(field)]
        runner.save(folder / 'index.json', queue)
        state['queues'][design] = runner.ref(folder / 'index.json')
    # Phase keys used to hash absolute paths plus redundant file hashes. Retain
    # finished phases under the key the current runner derives from the same
    # population, so a move does not trigger qualification/replay again.
    aliases = {}
    for key, rows in state['operations'].items():
        parts = key.split('/')
        if len(parts) != 4 or parts[2] != 'qualify':
            continue
        inputs = runner.load(Path(rows[-1]['directory']) / 'inputs.json')
        version = runner.digest([runner.ref(p['path']) for p in inputs])[:24]
        for phase in ('qualify', 'replay', 'replay-jobs'):
            old = '/'.join((parts[0], parts[1], phase, parts[3]))
            if old in state['operations']:
                aliases[old] = '/'.join((parts[0], parts[1], phase, version))
    for old, new in aliases.items():
        if old == new:
            continue
        if new in state['operations']:
            raise ValueError('phase-key collision: ' + new)
        state['operations'][new] = state['operations'].pop(old)
    runner.save(root / 'manifest.json', current)
    state['manifest_sha256'] = runner.sha(root / 'manifest.json')
    runner.save(root / 'state.json', state)
    print('Adapted %d unexecuted Jobs; retained %d completed operations. No solver started.' %
          (changed_jobs, len(state['operations'])))


def check(runner, run):
    """Check the resume boundary without creating an attempt or invoking engines."""
    counts = Counter()
    pending = Counter()
    first_pending = None
    seen_inputs = set()
    for design in run.config['designs']:
        seen_inputs.update(design['sources'] + design['design'] + design['include_files'] + [design['spec']])
    for key in run.manifest.get('generation_reuse', {}).get('operations', {}):
        run.operation_path(key)
    for arm in runner.ARMS:
        for design, row in runner.queues(run, arm):
            if row['status'] != 'ready':
                continue
            for which, field in (('first', 'job'), ('retry', 'retry_job')):
                if not row.get(field):
                    continue
                key = '/'.join((design['name'], arm, row['id'], which))
                prior = run.previous(key)
                if prior:
                    runner.result_in(Path(prior['directory']), row[field], run.manifest['tools'])
                    counts[(design['name'], arm, which)] += 1
                    continue
                if which == 'retry':
                    history = run.state['operations'].get(key.rsplit('/', 1)[0] + '/first')
                    if not history:
                        continue  # Conditional on a future first attempt.
                    _, result = runner.result_in(Path(history[-1]['directory']), row['job'], run.manifest['tools'])
                    if not runner.hit_budget(result):
                        continue
                job = runner.load(row[field]['path'])
                if job['job_id'] != runner.contract.job_id(job) or runner.contract.validate_job(job):
                    raise ValueError('pending Job has stale identity: ' + row[field]['path'])
                for item in job['inputs']:
                    seen_inputs.add(item['path'])
                pending[(design['name'], arm, which)] += 1
                if first_pending is None:
                    first_pending = key
    runner.check_refs([runner.ref(p) for p in seen_inputs])
    for key, rows in run.state['operations'].items():
        run.previous(key)
    for group in sorted(set(counts) | set(pending)):
        print('%s/%s/%s: completed=%d pending=%d' % (*group, counts[group], pending[group]))
    print('Next pending task: ' + str(first_pending))
    if run.runtime:
        print('Execution runtime: ' + run.execution_commit + '; prior measurements retain their original version labels.')
    if run.manifest.get('generation_reuse'):
        print('All verification measurements belong to this fresh run; generation is reused from ' +
              run.manifest['generation_reuse']['run'])
    print('Future retries remain conditional; no solver was started.')
