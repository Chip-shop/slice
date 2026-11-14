#!/usr/bin/env python3
"""Regenerate only missing netlists with the previously frozen generation kit."""
import datetime
import hashlib
import json
import os
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent
KIT = Path('/var/tmp/plena-recovery-20261112-leiqi/kit')


def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def save(path, value):
    tmp = path.with_suffix(path.suffix + '.tmp')
    tmp.write_text(json.dumps(value, indent=2) + '\n')
    tmp.replace(path)


def main():
    os.nice(max(0, 10 - os.getpriority(os.PRIO_PROCESS, 0)))
    frozen = json.loads((ROOT / 'generation-kit-inputs.json').read_text())
    for rel, expected in frozen['files'].items():
        assert sha(KIT / rel) == expected, rel
    state = {'status': 'running', 'started_utc': datetime.datetime.now(datetime.timezone.utc).isoformat(), 'sizes': {}}
    save(ROOT / 'input-status.json', state)
    for n in [128, 256, 512]:
        netlist = KIT / f'work/size{n}/netlist/design.v'
        existed = netlist.exists()
        if not existed:
            with (ROOT / f'generate-{n}.txt').open('w') as log:
                result = subprocess.run(['bash', str(KIT / 'scripts/gen_netlist.sh'), str(n)], stdout=log, stderr=subprocess.STDOUT)
            if result.returncode:
                state['sizes'][str(n)] = {'status': 'failed', 'returncode': result.returncode}
                save(ROOT / 'input-status.json', state)
                continue
        state['sizes'][str(n)] = {'status': 'ready', 'path': str(netlist), 'regenerated': not existed,
                                  'bytes': netlist.stat().st_size, 'sha256': sha(netlist)}
        save(ROOT / 'input-status.json', state)
        print('Ready:', n, state['sizes'][str(n)], flush=True)
    for rel, expected in frozen['files'].items():
        assert sha(KIT / rel) == expected, rel
    state['status'] = 'finished'
    state['finished_utc'] = datetime.datetime.now(datetime.timezone.utc).isoformat()
    save(ROOT / 'input-status.json', state)


if __name__ == '__main__':
    main()
