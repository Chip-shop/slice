#!/usr/bin/env python3
import argparse
import datetime
import hashlib
import json
import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def sha(p):
    h = hashlib.sha256()
    with p.open('rb') as f:
        for block in iter(lambda: f.read(4 * 1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()


def prepare(name, top, flist, run_name, config, note, frontend='slang', parameters=None, frontend_options=None):
    inv = json.loads((ROOT / 'inventory-first14.json').read_text())
    candidate = next(c for c in inv['candidates'] if c['name'] == name)
    checkouts = json.loads((ROOT / 'checkout-status.json').read_text())['checkouts']
    checkout = next(c for c in checkouts if c['name'] == name)
    repo = Path(checkout['path'])
    assert subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=repo, text=True).strip() == candidate['source_snapshot_commit']
    out = ROOT / 'runs' / run_name
    out.mkdir(parents=True, exist_ok=False)
    shutil.copy2(flist, out / 'sources.f')
    shutil.copy2(ROOT / 'measure.py', out / 'driver.py')
    fingerprints = {}
    for line in (out / 'sources.f').read_text().splitlines():
        line = line.strip()
        if line.startswith('+incdir+'):
            for part in line[len('+incdir+'):].split('+'):
                inc = Path(part)
                if inc.is_dir():
                    for pat in ('*.vh', '*.svh'):
                        for p in inc.rglob(pat):
                            fingerprints[str(p)] = sha(p)
        elif line.startswith('-y '):
            library=Path(line[3:].strip())
            assert library.is_dir(), library
            for p in library.rglob('*'):
                if p.is_file() and p.suffix in ('.v', '.sv', '.vh', '.svh', '.vg', '.svp'):
                    fingerprints[str(p)] = sha(p)
        elif line.startswith('-Y'):
            continue
        elif line and not line.startswith(('+', '//', '#')):
            p = Path(line)
            assert p.is_file(), ('source missing', line)
            fingerprints[str(p)] = sha(p)
    for n in ('Bender.yml', 'Bender.lock', 'Bender.local'):
        p = repo / n
        if p.exists():
            shutil.copy2(p, out / n)
            fingerprints[str(p)] = sha(p)
    plugin = Path('/home/leiqi/Veval/experiment/slang-build/build-gcc12/slang.so')
    fingerprints[str(plugin)] = sha(plugin)
    fingerprints[str(out / 'sources.f')] = sha(out / 'sources.f')
    yosys = '/home/leiqi/.local/oss-cad-suite/bin/yosys'
    manifest = {
        'design': name, 'purpose': 'netlist-size-measurement', 'repository': candidate['repo_url'],
        'commit': candidate['source_snapshot_commit'], 'commit_date': candidate['source_snapshot_commit_date'],
        'measurement_snapshot_year': int(candidate['source_snapshot_commit_date'][:4]),
        'paper_year_from_inventory': candidate['paper_year'], 'reported_code_year_from_inventory': candidate['reported_code_year'],
        'top': top, 'boundary': note, 'config': config, 'source_rtl_modified': False,
        'frontend': frontend,
        'frontend_options': frontend_options or [],
        'parameters': parameters or {},
        'yosys': yosys, 'yosys_version': subprocess.check_output([yosys, '-V'], text=True).strip(),
        'slang_plugin': str(plugin), 'driver_sha256': sha(out / 'driver.py'),
        'memory_policy': 'Preserve inferred memories as $mem_v2 and report their capacity separately. Register/latch storage is counted separately. Unknown blackbox capacity is not assumed zero.',
        'mapping_policy': 'Generic coarse synthesis without FSM recoding, SAT sharing, or ABC; bit-level techmap, opt -fast, aigmap, opt_clean. Strict hierarchy validation; enumerate every residual cell.',
        'file_hashes': fingerprints, 'created_utc': datetime.datetime.now(datetime.timezone.utc).isoformat(),
        'concurrent_work': 'PLENA 512 baseline service state: ' + subprocess.check_output(['systemctl','--user','show','plena-baseline512-1tb-recovery-20261112.service','-p','ActiveState','--value'],text=True).strip() + '. Other experiments may run concurrently; wall time is diagnostic only.',
        'total_experiment_memory_cap_bytes': 1000000000000, 'job_memory_cap_bytes': 1000000000000,
    }
    (out / 'manifest.json').write_text(json.dumps(manifest, indent=2) + '\n')
    print(out)
    return out


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('--name', required=True)
    p.add_argument('--top', required=True)
    p.add_argument('--flist', required=True, type=Path)
    p.add_argument('--run-name', required=True)
    p.add_argument('--config', required=True)
    p.add_argument('--boundary', required=True)
    p.add_argument('--frontend', choices=['slang', 'verilog'], default='slang')
    p.add_argument('--param', action='append', default=[])
    p.add_argument('--slang-option', action='append', default=[])
    a = p.parse_args()
    prepare(a.name, a.top, a.flist, a.run_name, a.config, a.boundary, a.frontend, dict(x.split('=', 1) for x in a.param), a.slang_option)
