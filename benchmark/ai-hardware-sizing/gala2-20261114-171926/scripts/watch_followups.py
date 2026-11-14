#!/usr/bin/env python3
"""Retain systemd outcomes for independently launched compatibility retries."""
import datetime
import json
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
JOBS = {
    'nvdla-v1-8e06b1b-r6': 'ai-netlist-nvdla-v1-8e06b1b-r6-20261114.service',
}
STATE = ROOT / 'followup-status.json'
if len(sys.argv) > 1:
    mapping = Path(sys.argv[1])
    JOBS = json.loads(mapping.read_text())
    STATE = ROOT / ('followup-status-' + mapping.stem + '.json')


def save(path, value):
    temporary = path.with_suffix(path.suffix + '.tmp')
    temporary.write_text(json.dumps(value, indent=2) + '\n')
    temporary.replace(path)


remaining = dict(JOBS)
peaks = dict.fromkeys(JOBS, 0)
while remaining:
    for name, unit in list(remaining.items()):
        text = subprocess.check_output(['systemctl', '--user', 'show', unit, '-p', 'ActiveState', '-p', 'SubState',
                                        '-p', 'Result', '-p', 'ExecMainStatus', '-p', 'MemoryCurrent', '-p', 'MemoryPeak'], text=True)
        props = dict(line.split('=', 1) for line in text.splitlines() if '=' in line)
        peak = props.get('MemoryPeak', '')
        if peak.isdigit():
            peaks[name] = max(peaks[name], int(peak))
        out = ROOT / 'runs' / name
        if props['ActiveState'] in ('active', 'activating', 'deactivating'):
            save(STATE, {'utc': datetime.datetime.now(datetime.timezone.utc).isoformat(),
                                                'current': name, 'properties': props, 'remaining': list(remaining)})
            continue
        if out.exists():
            save(out / 'systemd-final.json', {'properties': props, 'peak_sample_bytes': peaks[name],
                                             'shared_headroom_guard_stopped_job': False})
            status = json.loads((out / 'status.json').read_text()) if (out / 'status.json').exists() else {}
            if status.get('status') != 'finished':
                status.update(status='failed', systemd=props)
                status.setdefault('finished_utc', datetime.datetime.now(datetime.timezone.utc).isoformat())
                save(out / 'status.json', status)
        del remaining[name]
        subprocess.run(['/usr/bin/python3', str(ROOT / 'collect.py')], check=True)
    if remaining:
        time.sleep(10)
save(STATE, {'status': 'finished', 'finished_utc': datetime.datetime.now(datetime.timezone.utc).isoformat()})
