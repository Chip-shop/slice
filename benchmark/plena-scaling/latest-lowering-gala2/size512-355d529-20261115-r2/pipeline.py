#!/usr/bin/env python3
"""Finish preparation, verify the build, then run exactly one 512 lowering."""
from datetime import datetime, timezone
from pathlib import Path
import csv
import hashlib
import json
import os
import signal
import sqlite3
import subprocess
import time

OUT = Path(__file__).resolve().parent
CONFIG = json.loads((OUT / 'experiment.json').read_text())
UNITS = json.loads((OUT / 'units.json').read_text())
CODE = Path(CONFIG['source_worktree'])
SIZE = Path(CONFIG['workspace']) / 'work/size512'
state = {'status': 'running', 'phase': 'preparation', 'source_commit': CONFIG['veval_source_commit'],
         'size': 512, 'generation_threads': 32, 'stages': {}, 'started_utc': datetime.now(timezone.utc).isoformat()}
if (OUT / 'status.json').exists():
    previous = json.loads((OUT / 'status.json').read_text())
    assert previous['source_commit'] == CONFIG['veval_source_commit']
    state['stages'] = previous['stages']
    state['started_utc'] = previous['started_utc']
    state['scheduler_review'] = 'Reattached after preflight environment repair and explicit review of the unrelated batch-cancellation failure; worker stages were not interrupted.'
cancelled = False


def utc():
    return datetime.now(timezone.utc).isoformat()


def save(path, value):
    temporary = path.with_suffix(path.suffix + '.tmp')
    temporary.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n')
    temporary.replace(path)


def publish():
    state['updated_utc'] = utc()
    save(OUT / 'status.json', state)


def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def stop(_signal, _frame):
    global cancelled
    cancelled = True


for sig in (signal.SIGTERM, signal.SIGINT):
    signal.signal(sig, stop)


def inspect(stage):
    unit = UNITS[stage]
    properties = ['LoadState', 'ActiveState', 'SubState', 'Result', 'ExecMainStatus', 'ControlGroup',
                  'MainPID', 'MemoryCurrent', 'MemoryPeak', 'CPUUsageNSec',
                  'ExecMainStartTimestamp', 'ExecMainStartTimestampMonotonic', 'ExecMainExitTimestampMonotonic']
    arguments = ['systemctl', '--user', 'show', unit]
    for name in properties:
        arguments += ['-p', name]
    values = dict(line.split('=', 1) for line in subprocess.check_output(arguments, text=True).splitlines() if '=' in line)
    value = dict(state['stages'].get(stage, {}), unit=unit, properties=values)
    group_name = values.get('ControlGroup')
    resources = {}
    if group_name:
        group = Path('/sys/fs/cgroup') / group_name.lstrip('/')
        for name in ('memory.current', 'memory.peak', 'memory.events', 'memory.max', 'memory.swap.max', 'cpu.stat'):
            try:
                resources[name] = (group / name).read_text().strip()
            except FileNotFoundError:
                pass
    for raw in (values.get('MemoryPeak'), resources.get('memory.peak')):
        if raw and raw.isdigit():
            value['peak_cgroup_bytes'] = max(value.get('peak_cgroup_bytes', 0), int(raw))
    if resources:
        value['resources'] = resources
    for path in (OUT / (stage + '-resources-final.json'), OUT / 'netlist-keeper-resources.json' if stage == 'netlist' else OUT / 'nonexistent'):
        if path.exists():
            final = json.loads(path.read_text())
            if stage == 'netlist' and not final.get('main_process_exited'):
                continue
            value['exact_resources'] = final
            if final.get('memory.peak', '').isdigit():
                value['peak_cgroup_bytes'] = int(final['memory.peak'])
            if 'wall_s' in final:
                value['wall_s'] = final['wall_s']
    begin = int(values.get('ExecMainStartTimestampMonotonic') or 0) / 1e6
    end = int(values.get('ExecMainExitTimestampMonotonic') or 0) / 1e6
    if begin and 'wall_s' not in value.get('exact_resources', {}):
        value['wall_s'] = max(0, (end or time.monotonic()) - begin)
    running = values.get('SubState') in ('running', 'start', 'start-pre', 'start-post', 'stop', 'stop-sigterm', 'stop-sigkill') or values.get('ActiveState') in ('activating', 'deactivating')
    value['status'] = 'running' if running else 'finished' if values.get('Result') == 'success' and values.get('ExecMainStatus') == '0' and values.get('LoadState') == 'loaded' else 'failed'
    if not running:
        value.setdefault('finished_observed_utc', utc())
        save(OUT / (stage + '-systemd-final.json'), value)
    state['stages'][stage] = value
    return value


def start(stage):
    unit = UNITS[stage]
    command = ['systemd-run', '--user', '--unit=' + unit, '--slice=app.slice',
               '-p', 'Type=exec', '-p', 'RemainAfterExit=yes', '-p', 'MemoryAccounting=yes',
               '-p', 'MemoryMax=1000000000000', '-p', 'MemorySwapMax=0', '-p', 'OOMPolicy=stop',
               '-p', 'OOMScoreAdjust=1000', '-p', 'LimitCORE=0', '-p', 'Nice=10',
               '-p', 'TasksMax=4096', '-p', 'RuntimeMaxSec=infinity', '-p', 'TimeoutStopSec=30s',
               '-p', 'StandardOutput=append:' + str(OUT / (stage + '.log')),
               '-p', 'StandardError=append:' + str(OUT / (stage + '.log')),
               '/usr/bin/python3', str(OUT / 'stage_runner.py'), stage]
    save(OUT / (stage + '-systemd-command.json'), command)
    subprocess.run(command, check=True)
    state['stages'][stage] = {'unit': unit, 'status': 'running', 'admitted_utc': utc()}
    publish()


def capture_commands():
    receipts = OUT / 'command-receipts'
    files = list(SIZE.glob('.lower-prepare-*/commands/*/command.json'))
    files += list((SIZE / CONFIG['lowered_dir_name']).glob('.generate/commands/*/command.json'))
    for path in files:
        if path.stat().st_size > 2 * 1024 * 1024:
            continue
        try:
            data = json.loads(path.read_text())
        except (OSError, ValueError):
            continue
        receipts.mkdir(exist_ok=True)
        save(receipts / (path.parent.name + '.json'), data)


def validate_netlist():
    path = SIZE / 'netlist/design.v'
    assert path.is_file() and path.stat().st_size > 0
    with (SIZE / 'netlist/stats.csv').open() as stream:
        stats = next(csv.DictReader(stream))
    assert int(stats['size']) == 512
    import re
    configuration = (SIZE / 'rtl/src/definitions/configuration.svh').read_text()
    for name in ('MLEN', 'VLEN'):
        assert re.search(r'localparam\s+' + name + r'\s*=\s*512\s*;', configuration)
    save(OUT / 'netlist-identity.json', {'path': str(path), 'bytes': path.stat().st_size,
          'sha256': sha(path), 'stats': stats, 'rtl_template_and_spec_hashes': 'experiment.json'})


def validate_bundle():
    bundle = SIZE / CONFIG['lowered_dir_name']
    manifest = json.loads((bundle / 'manifest.json').read_text())
    assert manifest['generation_threads'] == 32
    for item in manifest['inputs']:
        assert sha(bundle / item['path']) == item['sha256']
    dbpath = bundle / 'lowering.sqlite'
    with sqlite3.connect('file:' + str(dbpath) + '?mode=ro', uri=True) as db:
        assert db.execute('PRAGMA quick_check').fetchone()[0] == 'ok'
        assert db.execute("SELECT value FROM metadata WHERE key='bundle.complete'").fetchone()[0] == '1'
        kinds = dict(db.execute('SELECT kind,count(*) FROM source_properties GROUP BY kind'))
        assert kinds.get('assert') == 123, kinds
        template_count = db.execute('SELECT count(*) FROM check_templates').fetchone()[0]
        instance_count = db.execute('SELECT count(*) FROM instances').fetchone()[0]
        properties = db.execute('SELECT entry,kind,status,reason FROM source_properties ORDER BY entry').fetchall()
    with (OUT / 'source-properties.csv').open('w', newline='') as stream:
        writer = csv.writer(stream); writer.writerow(['entry', 'kind', 'status', 'reason']); writer.writerows(properties)
    save(OUT / 'bundle-validation.json', {'bundle': str(bundle), 'source_kinds': kinds,
          'check_templates': template_count, 'instances': instance_count,
          'sqlite_quick_check': 'ok', 'input_hashes_verified': True,
          'database_bytes': dbpath.stat().st_size, 'database_sha256': sha(dbpath),
          'bundle_manifest': manifest})


def known_non_lowering_test_failure():
    path = OUT / 'known-test-failure.json'
    if not path.exists():
        return False
    known = json.loads(path.read_text())
    assert known['source_commit'] == CONFIG['veval_source_commit']
    failed = (CODE / 'build-gcc12/Testing/Temporary/LastTestsFailed.log').read_text().splitlines()
    if failed != ['8:native_runtime']:
        return False
    text = (OUT / 'tests.log').read_text()
    if '1 tests failed out of 70' not in text or 'native_batch_cancel_check.py' not in text:
        return False
    state['known_unrelated_test_failure'] = known
    return True


try:
    publish()
    while True:
        if cancelled:
            state.update(status='cancelled_by_user', phase='stopping')
            publish()
            break
        for stage in ('build', 'plugin-compat', 'netlist'):
            inspect(stage)
        if all(state['stages'][s]['status'] == 'finished' for s in ('build', 'plugin-compat')) and 'tests' not in state['stages']:
            start('tests')
        if 'tests' in state['stages']:
            inspect('tests')
        preparation = [state['stages'].get(stage) for stage in ('build', 'plugin-compat', 'tests', 'netlist')]
        reviewed_test_failure = state['stages'].get('tests', {}).get('status') == 'failed' and known_non_lowering_test_failure()
        failed = [stage for stage in ('build', 'plugin-compat', 'tests', 'netlist') if state['stages'].get(stage, {}).get('status') == 'failed' and not (stage == 'tests' and reviewed_test_failure)]
        if failed:
            state['preparation_errors'] = failed
            if all(item and item['status'] != 'running' for item in preparation if item):
                raise RuntimeError('Preparation failed; 512 lowering was not started: ' + ', '.join(failed))
        else:
            state.pop('preparation_errors', None)
        ready = all(state['stages'].get(stage, {}).get('status') == 'finished' or (stage == 'tests' and reviewed_test_failure)
                    for stage in ('build', 'plugin-compat', 'tests', 'netlist'))
        if ready and 'lowering' not in state['stages']:
            state['phase'] = 'validating-netlist'; publish(); validate_netlist()
            start('lowering'); state['phase'] = 'lowering'
        if 'lowering' in state['stages']:
            value = inspect('lowering')
            capture_commands()
            if value['status'] != 'running':
                if value['status'] != 'finished':
                    raise RuntimeError('512 lowering failed; retain raw command and resource receipts.')
                state['phase'] = 'validating-bundle'; publish(); validate_bundle()
                state.update(status='finished', phase='complete')
                break
        with (OUT / 'resource-history.jsonl').open('a') as stream:
            stream.write(json.dumps({'utc': utc(), 'phase': state['phase'], 'stages': {
                name: {key: value[key] for key in ('status', 'wall_s', 'peak_cgroup_bytes') if key in value}
                for name, value in state['stages'].items()}}) + '\n')
        publish()
        time.sleep(5)
except Exception as error:
    state.update(status='failed', error=repr(error))
    raise
finally:
    state['finished_utc'] = utc()
    publish()
    if cancelled:
        for unit in UNITS.values():
            subprocess.run(['systemctl', '--user', 'stop', '--no-block', unit], check=False)
    subprocess.run(['/usr/bin/python3', str(OUT / 'export_results.py')], check=False)
