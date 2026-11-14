#!/usr/bin/env python3
"""Save the check unit's kernel resource counters from systemd ExecStopPost."""
import datetime
import json
import os
import sys
from pathlib import Path

group = next(s.split('::', 1)[1] for s in Path('/proc/self/cgroup').read_text().splitlines() if s.startswith('0::'))
base = Path('/sys/fs/cgroup') / group.lstrip('/')
result = {'utc': datetime.datetime.now(datetime.timezone.utc).isoformat(), 'cgroup': group,
          'scope': 'One unchanged run_checks.py and all check descendants; extraction ran separately.',
          'service_result': os.environ.get('SERVICE_RESULT'), 'exit_code': os.environ.get('EXIT_CODE'),
          'exit_status': os.environ.get('EXIT_STATUS')}
for name in ['memory.peak', 'memory.current', 'memory.max', 'memory.swap.max', 'memory.events', 'cpu.stat']:
    if (base / name).exists():
        result[name] = (base / name).read_text().strip()
target = Path(sys.argv[1])
target.parent.mkdir(parents=True, exist_ok=True)
target.write_text(json.dumps(result, indent=2) + '\n')
