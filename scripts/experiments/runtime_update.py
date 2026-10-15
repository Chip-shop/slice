"""Explicit execution-version updates without replacing measurement history."""
import json
from pathlib import Path


def upgrade(runner, args):
    run = runner.Run(args.run, verify=False)
    for key, rows in run.state['operations'].items():
        if rows and (rows[-1]['status'] == 'running' or not rows[-1].get('cleanup_confirmed')):
            raise ValueError('finish current operation first: ' + key)
    dirty = runner.git('status', '--porcelain', '--untracked-files=no')
    if dirty and not args.allow_dirty:
        raise ValueError('commit runtime changes first')
    for tool in run.manifest['tools'].values():
        if tool.get('sha256') != runner.sha(tool['path']):
            raise ValueError('solver/tool changed; use a separate experiment: ' + tool['path'])
    # Generation must still use the original binary and frozen input files.
    veval = runner.BUILD / 'veval'
    original = next(p for p in run.manifest['refs'] if p['path'] == str(veval))
    if runner.sha(veval) != original['sha256']:
        raise ValueError('generation binary changed')
    for item in run.manifest['input_snapshot']['files']:
        if runner.sha(item['path']) != item['sha256']:
            raise ValueError('input snapshot changed: ' + item['path'])
    override = dict(commit=runner.git('rev-parse', 'HEAD'),
                    tags=runner.git('tag', '--points-at', 'HEAD').splitlines(),
                    refs=runner.runtime_refs(record_hashes=True),
                    retention='compact', previous_commit=run.execution_commit,
                    timing_note='Keep attempt timings separated by execution_commit.',
                    development=bool(dirty or args.allow_dirty))
    runner.save(run.path / 'operator/runtime.json', override)
    print('Runtime updated to %s; existing attempts and budgets retained.' % override['commit'])


def retry_unsupported(runner, run, reason):
    """Schedule only refusals matching a known fixed cause; preserve old answers."""
    changed = []
    for key, rows in run.state['operations'].items():
        if not rows or rows[-1]['status'] != 'success':
            continue
        row = rows[-1]
        files = list((Path(row['directory']) / 'adapter/attempts').glob('*/result.json'))
        if len(files) != 1:
            continue
        result = json.loads(files[0].read_text())
        detail = (result.get('reason') or {}).get('text') or ''
        if result['outcome'] == 'unsupported' and reason in detail:
            row['retry_requested'] = reason
            changed.append(key)
    run.flush()
    print('Scheduled %d unsupported attempts for retry; no engines started.' % len(changed))


def compact(runner, run):
    from engines.retention import compact as compact_attempt
    for key, rows in run.state['operations'].items():
        if rows and (rows[-1]['status'] == 'running' or not rows[-1].get('cleanup_confirmed')):
            raise ValueError('finish current operation first: ' + key)
    total = dict(attempts=0, bytes_released=0, errors=[])
    for folder in (run.path / 'commands', run.path / 'replay-work'):
        for path in folder.rglob('result.json'):
            result = json.loads(path.read_text())
            if result.get('schema') != 'consflow-result/2':
                continue
            receipt = compact_attempt(result, path)
            runner.save(path, result)
            total['attempts'] += 1
            total['bytes_released'] += receipt['bytes_released']
            total['errors'] += receipt['errors']
    runner.save(run.path / 'operator/retention-summary.json', total)
    print(json.dumps(total))
