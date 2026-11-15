#!/usr/bin/env python3
"""Resume the interrupted full run only after every serial measurement is terminal."""
from pathlib import Path
from datetime import datetime, timezone
import json
import subprocess

BASE=Path(__file__).resolve().parent
STATE=json.load(open(BASE/'status.json'))
assert STATE['status']=='finished' and STATE['phase']=='complete'
assert len(STATE['runs'])==6 and all(r['status'] in ('finished','failed') for r in STATE['runs'].values())
FULL=Path('/home/leiqi/plena-experiment/full-1115-e6e8ca8')
for suite in ('plena','coral'):
    p=Path('/var/tmp/veval-full-1115-leiqi')/suite/'PAUSE'
    if p.exists():p.unlink()
m=json.load(open(FULL/'metadata.json'))
m['priority_pause'].update(state='resumed',resumed_utc=datetime.now(timezone.utc).isoformat())
(FULL/'metadata.json').write_text(json.dumps(m,indent=2)+'\n')
if (FULL/'PAUSED-FOR-LOWERING.json').exists():
    (FULL/'PAUSED-FOR-LOWERING.json').rename(FULL/'RESUMED-AFTER-LOWERING.json')
subprocess.run(['tmux','new-session','-d','-s','veval-full-after-serial-lowering','/bin/bash',str(FULL/'tmux-start.sh')],check=True)
(BASE/'full-run-resumed.json').write_text(json.dumps(dict(utc=datetime.now(timezone.utc).isoformat(),resumed=True),indent=2)+'\n')
