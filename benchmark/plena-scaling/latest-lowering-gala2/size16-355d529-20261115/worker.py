#!/usr/bin/env python3
"""The 512 resource wrapper, with additional read-only host-load sampling."""
from datetime import datetime, timezone
from pathlib import Path
import json
import os
import signal
import subprocess
import sys
import time

OUT = Path(sys.argv[1])
STAGE = sys.argv[2]
cg = next(line.split('::', 1)[1] for line in Path('/proc/self/cgroup').read_text().splitlines()
          if line.startswith('0::'))
GROUP = Path('/sys/fs/cgroup') / cg.lstrip('/')
APP = Path('/sys/fs/cgroup/user.slice/user-1038.slice/user@1038.service/app.slice')
started = time.monotonic()
began = datetime.now(timezone.utc).isoformat()
cancelled = False
process = None


def utc():
    return datetime.now(timezone.utc).isoformat()


def stop(_sig, _frame):
    global cancelled
    cancelled = True
    if process and process.poll() is None:
        process.terminate()


def sample():
    value = dict(utc=utc(), stage=STAGE, cgroup=str(GROUP))
    for name in ('memory.current', 'memory.peak', 'memory.max', 'memory.swap.max', 'memory.events', 'cpu.stat'):
        if (GROUP / name).exists():
            value[name] = (GROUP / name).read_text().strip()
    return value


def host():
    fields = list(map(int, Path('/proc/stat').read_text().splitlines()[0].split()[1:9]))
    usage = dict(x.split() for x in (APP / 'cpu.stat').read_text().splitlines())
    mem = {}
    for line in Path('/proc/meminfo').read_text().splitlines():
        if line.startswith(('MemTotal:', 'MemAvailable:')):
            key, value = line.split(':', 1)
            mem[key] = int(value.split()[0]) * 1024
    return dict(utc=utc(), monotonic=time.monotonic(), host_total_jiffies=sum(fields),
                host_idle_jiffies=fields[3] + fields[4], app_cpu_usec=int(usage['usage_usec']),
                app_memory_bytes=int((APP / 'memory.current').read_text()), loadavg=os.getloadavg(), **mem)


for sig in (signal.SIGTERM, signal.SIGINT):
    signal.signal(sig, stop)
process = subprocess.Popen(['/bin/bash', str(OUT / (STAGE + '.sh'))])
last_host = 0.0
while process.poll() is None:
    current = sample()
    temp = OUT / (STAGE + '-resources-latest.json.tmp')
    temp.write_text(json.dumps(current, indent=2) + '\n')
    temp.replace(OUT / (STAGE + '-resources-latest.json'))
    if time.monotonic() - last_host >= 5:
        with (OUT / (STAGE + '-host-load.jsonl')).open('a') as f:
            f.write(json.dumps(host()) + '\n')
        last_host = time.monotonic()
    time.sleep(1)
with (OUT / (STAGE + '-host-load.jsonl')).open('a') as f:
    f.write(json.dumps(host()) + '\n')
result = sample()
result.update(started_utc=began, finished_utc=utc(), wall_s=time.monotonic() - started,
              returncode=process.returncode, cancelled_by_user=cancelled,
              peak_scope='Entire service cgroup, including the small resource wrapper.')
(OUT / (STAGE + '-resources-final.json')).write_text(json.dumps(result, indent=2) + '\n')
raise SystemExit(process.returncode if process.returncode >= 0 else 128 - process.returncode)
