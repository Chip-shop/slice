#!/usr/bin/env python3
"""Serial, durable size measurements sharing the 1 TB slice with PLENA 512."""
import datetime
import argparse
import fcntl
import json
import subprocess
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def save(p, o):
    t = p.with_suffix(p.suffix + '.tmp')
    t.write_text(json.dumps(o, indent=2) + '\n')
    t.replace(p)


def properties(unit):
    text = subprocess.check_output(['systemctl', '--user', 'show', unit, '-p', 'ActiveState', '-p', 'SubState', '-p', 'MemoryCurrent', '-p', 'MemoryPeak', '-p', 'Result', '-p', 'ExecMainStatus'], text=True)
    return dict(line.split('=', 1) for line in text.splitlines() if '=' in line)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--queue', type=Path, default=ROOT / 'pending-runs.json')
    parser.add_argument('--wait-for-previous', action='store_true')
    args = parser.parse_args()
    with (ROOT / 'campaign.lock').open('w') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | (0 if args.wait_for_previous else fcntl.LOCK_NB))
        old = ROOT / 'campaign-status.json'
        if old.exists():
            previous = json.loads(old.read_text())
            save(ROOT / ('campaign-history-' + str(int(time.time())) + '.json'), previous)
        state = {'status': 'running', 'completed': [], 'failed': [], 'started_utc': datetime.datetime.now(datetime.timezone.utc).isoformat()}
        queue = json.loads(args.queue.read_text())
        for run in queue:
            out = ROOT / 'runs' / run
            manifest = json.loads((out / 'manifest.json').read_text())
            if (out / 'status.json').exists():
                raise RuntimeError('Attempt already started; inspect before retrying: ' + run)
            unit = 'ai-netlist-' + run + '-20261113.service'
            command = ['systemd-run', '--user', '--unit=' + unit, '--slice=app.slice',
                '--property=MemoryMax=68719476736', '--property=MemorySwapMax=0',
                '--property=Nice=10', '--property=LimitCORE=0', '--property=OOMScoreAdjust=1000',
                '--property=OOMPolicy=stop', '--property=TasksMax=128',
                '--property=StandardOutput=append:' + str(out / 'worker.log'),
                '--property=StandardError=append:' + str(out / 'worker.log'),
                '/usr/bin/python3', str(out / 'driver.py'), str(out)]
            save(out / 'systemd-command.json', command)
            # Preserve headroom and give the existing baseline priority.
            while int(properties('app.slice')['MemoryCurrent']) > 900000000000:
                state.update(status='waiting-for-memory', current_run=run, updated_utc=datetime.datetime.now(datetime.timezone.utc).isoformat())
                save(ROOT / 'campaign-status.json', state)
                time.sleep(10)
            subprocess.run(command, check=True)
            peak = 0
            guard_stop = False
            while True:
                props = properties(unit)
                value = props.get('MemoryPeak', '0')
                if value.isdigit():
                    peak = max(peak, int(value))
                total = int(properties('app.slice')['MemoryCurrent'])
                state.update(status='running', current_run=run, current_unit=unit, current_job=props,
                             job_peak_sample_bytes=peak, experiment_total_bytes=total,
                             updated_utc=datetime.datetime.now(datetime.timezone.utc).isoformat())
                save(ROOT / 'campaign-status.json', state)
                if props.get('ActiveState') not in ('active', 'activating', 'deactivating'):
                    break
                if total > 950000000000 and not guard_stop:
                    subprocess.run(['systemctl', '--user', 'stop', unit], check=True)
                    guard_stop = True
                time.sleep(10)
            save(out / 'systemd-final.json', {'properties': props, 'peak_sample_bytes': peak, 'shared_headroom_guard_stopped_job': guard_stop})
            status = json.loads((out / 'status.json').read_text()) if (out / 'status.json').exists() else {}
            if status.get('status') != 'finished':
                status.update(status='failed', systemd=props, shared_headroom_guard_stopped_job=guard_stop,
                              finished_utc=datetime.datetime.now(datetime.timezone.utc).isoformat())
                save(out / 'status.json', status)
                state['failed'].append(run)
            else:
                state['completed'].append(run)
            subprocess.run(['/usr/bin/python3', str(ROOT / 'collect.py')], check=True)
        state.update(status='finished', finished_utc=datetime.datetime.now(datetime.timezone.utc).isoformat())
        save(ROOT / 'campaign-status.json', state)


if __name__ == '__main__':
    main()
