#!/usr/bin/env python3
"""Keep the service cgroup alive until its exact end-of-stage peak is saved."""
from datetime import datetime, timezone
from pathlib import Path
import json
import signal
import subprocess
import sys
import time

OUT = Path(__file__).resolve().parent
STAGE = sys.argv[1]
group = Path('/sys/fs/cgroup') / next(line.split('::', 1)[1] for line in Path('/proc/self/cgroup').read_text().splitlines() if line.startswith('0::')).lstrip('/')
started = time.monotonic()
began = datetime.now(timezone.utc).isoformat()
process = None
cancelled = False


def stop(_signal, _frame):
    global cancelled
    cancelled = True
    if process and process.poll() is None:
        process.terminate()


for sig in (signal.SIGTERM, signal.SIGINT):
    signal.signal(sig, stop)


def sample():
    value = {'utc': datetime.now(timezone.utc).isoformat(), 'stage': STAGE, 'cgroup': str(group)}
    for name in ('memory.current', 'memory.peak', 'memory.max', 'memory.swap.max', 'memory.events', 'cpu.stat'):
        try:
            value[name] = (group / name).read_text().strip()
        except FileNotFoundError:
            pass
    return value


process = subprocess.Popen(['/bin/bash', str(OUT / (STAGE + '.sh'))])
while process.poll() is None:
    current = sample()
    temporary = OUT / (STAGE + '-resources-latest.json.tmp')
    temporary.write_text(json.dumps(current, indent=2) + '\n')
    temporary.replace(OUT / (STAGE + '-resources-latest.json'))
    time.sleep(1)
result = sample()
result.update(started_utc=began, finished_utc=datetime.now(timezone.utc).isoformat(),
              wall_s=time.monotonic() - started, returncode=process.returncode,
              cancelled_by_user=cancelled, peak_scope='Entire service cgroup, including the small resource wrapper.')
(OUT / (STAGE + '-resources-final.json')).write_text(json.dumps(result, indent=2) + '\n')
raise SystemExit(process.returncode if process.returncode >= 0 else 128 - process.returncode)
