#!/usr/bin/env python3
"""Copy the kit's small receipts and disagreement evidence; commit locally, never push."""
import csv
import json
import shutil
import subprocess
import sys
import hashlib
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

CONTROL = Path(__file__).resolve().parent
REPO = Path('/home/leiqi/Veval-gala-full-1115')
KIT = REPO / 'benchmark/plena-full-run'
WORK = Path('/var/tmp/veval-full-1115-leiqi')
DEST = KIT / 'results-gala'
suite = sys.argv[1]
assert suite in ('plena', 'coral')
out = DEST / suite
out.mkdir(parents=True, exist_ok=True)
for name in ('results.csv', 'lowering.csv', 'comparison.csv', 'cases.csv', 'run_checks.log'):
    shutil.copy2(WORK / suite / name, out / name)
receipts = 0
for exit_file in sorted((WORK / suite / 'checks').glob('*/run.exit')):
    directory = exit_file.parent
    results = sorted(directory.glob('engine/attempts/*/result.json'))
    target = out / 'completed-checks' / directory.name
    target.mkdir(parents=True, exist_ok=True)
    for name in ('run.exit', 'started', 'finished', 'time.txt', 'memory.peak', 'memory.max',
                 'memory.events', 'memory.swap.max', 'cpu.stat', 'cgroup.txt', 'launch.json', 'unit.log'):
        source = directory / name
        if source.is_file():
            shutil.copy2(source, target / name)
    if results:
        shutil.copy2(results[-1], target / 'result.json')
    receipts += 1
tool = DEST / 'tool'
tool.mkdir(exist_ok=True)
for name in ('source.txt', 'binaries.sha256'):
    shutil.copy2(WORK / 'tool' / name, tool / name)
for name in ('build-receipt.json',):
    shutil.copy2(CONTROL / 'plugin-compat' / name, tool / name)
shutil.copy2(CONTROL / 'metadata.json', DEST / 'metadata.json')
transition = CONTROL / 'pool800-transition.json'
if transition.exists():
    shutil.copy2(transition, DEST / transition.name)
interruption = Path('/home/leiqi/plena-experiment/lowering-series-355d529-20261115/full-run-preemption.json')
if interruption.exists():
    shutil.copy2(interruption, DEST / 'lowering-priority-preemption.json')
for name in ('plena-design', 'coral-design'):
    p = CONTROL / 'stages' / (name + '.log')
    if p.exists():
        shutil.copy2(p, DEST / (name + '.log'))
cases = list(csv.DictReader(open(out / 'cases.csv')))
ids = {r['source_entry']: i for i, r in enumerate(cases, 1)}
for row in csv.DictReader(open(out / 'comparison.csv')):
    for side in ('landing', 'top'):
        if row[side] != 'DIFFERENT':
            continue
        for method in ('ki', 'pdr'):
            name = f'{ids[row["source_entry"]]:03d}-{side}-{method}'
            src = WORK / suite / 'checks' / name
            if src.is_dir():
                shutil.copytree(src, out / 'differences' / name,
                                ignore=shutil.ignore_patterns('work', '*.work'), symlinks=True, dirs_exist_ok=True)
rows = list(csv.DictReader(open(out / 'results.csv')))
snapshot = dict(as_of_utc=datetime.now(timezone.utc).isoformat(), suite=suite,
                property_count=len(rows), completed_engine_receipts=receipts,
                conclusions={side: dict(Counter(r.get(side + '_conclusion', '') for r in rows))
                             for side in ('landing', 'top')},
                pipeline_stage=(CONTROL / 'current-stage').read_text().strip(),
                coral_started=(WORK / 'coral/cases.csv').exists(),
                tables_sha256={name: hashlib.sha256((out / name).read_bytes()).hexdigest()
                               for name in ('results.csv', 'lowering.csv', 'comparison.csv', 'cases.csv')})
snapshot['partial'] = any(r.get(side + '_conclusion') == 'pending' for r in rows for side in ('landing', 'top'))
(out / 'SNAPSHOT.json').write_text(json.dumps(snapshot, indent=2) + '\n')
stages = []
for p in sorted((CONTROL / 'stages').glob('*.started')):
    name = p.stem
    f = p.with_suffix('.finished')
    e = p.with_suffix('.exit')
    stages.append(f'- {name}: {p.read_text().strip()} → '
                  f'{f.read_text().strip() if f.exists() else "running"}; '
                  f'exit={e.read_text().strip() if e.exists() else "pending"}')
notes = '''# gala2 full reproduction, 2026-11-15

Kit: e6e8ca8ae75d1ca479c262e84a95a770a84b2ff9 (gala-full-1115).
Tool: 355d529 plus exactly the three frozen kit patches, Release, GCC 12.4.
Machine: two AMD EPYC 9355 CPUs, 64 physical cores / 128 logical CPUs;
RAM 1,584,831,000 KiB (1511.4 GiB). All experiments, including the pre-existing
PLENA-512 lowering, share app.slice MemoryMax=1,000,000,000,000 bytes; swap=0.
The 512 lowering was already running and using about 380 GiB at launch. Early
PLENA checks overlapped its CPU/RAM usage; times are diagnostic, not craftm replacements.
The full run was later paused for the six serial lowering measurements and resumed
at 2026-11-16T00:16:35Z. Interrupted attempts were archived and are excluded from
completed checks; see lowering-priority-preemption.json and metadata.json.

Lowering: LOWER_JOBS=8, LOWER_THREADS=16. Checks: --jobs 32
--cpus-results 0-31,64-95 --cpus-timeouts 32-63,96-127
--pool-gib 400 initially; after the 512 lowering finished, --pool-gib 800
--reserve-gib 32 (see metadata.json pool_history). Existing engine units were retained. The two queues have distinct physical cores
(including their SMT siblings); the older 512 task retains its existing affinity.
Every lowering/engine retains the kit's 120,000,000,000 byte process-tree cap,
swap=0 and original runtime budgets. The global 1 TB hard cap is unchanged.

Environment compatibility: the unchanged plugin sources were compiled with GCC 12
against the previously archived Ubuntu glibc 2.35 headers so that they load in the
OSS CAD Suite 2025-06-04 runtime. The actual final binaries are in binaries.sha256;
compile/link commands and plugin hashes are in build-receipt.json. Specifications,
RTL, frozen patches, limits and expected-result tables were not edited.
Python scripts without executable mode are invoked with python3. CPU affinity is
set with the kit's CPUAffinity property (no cpuset controller is delegated here).
No --keep-work: the engine's default cleanup applies to these new runs; all earlier
SMT2 archives and all disagreement receipts are retained.

The frozen kit's preparation initially rejected the six known matrix read_bases
translator refusals. The harness now records their baseline as unsupported, with
blank solver times/memory, and runs every available Job. See HARNESS-NOTES.md;
the measured binary manifest and all frozen input hashes were unchanged.

No Bark notification was attempted. Snapshots are committed on gala-full-1115;
pushes occur only at the user's explicit request. See each suite's SNAPSHOT.json
for the capture time, pending rows, completed counts and table hashes.
completed-checks/ retains the small original receipts of every completed engine run;
differences/ retains additional evidence for every DIFFERENT row. Large engine work
directories and the archived interrupted attempts stay on the server.

Stage times (UTC):

'''
(DEST / 'NOTES.md').write_text(notes + '\n'.join(stages) + '\n')
rel = str(DEST.relative_to(REPO))
subprocess.run(['git', 'add', '-f', '--', rel], cwd=REPO, check=True)
logs = [p for p in (out / 'run_checks.log', DEST / 'plena-design.log', DEST / 'coral-design.log') if p.is_file()]
if logs:
    # The repository-wide *.log ignore also covers these required small receipts.
    subprocess.run(['git', 'add', '-f', '--'] + [str(p.relative_to(REPO)) for p in logs], cwd=REPO, check=True)
diff = subprocess.run(['git', 'diff', '--cached', '--quiet'], cwd=REPO)
if diff.returncode == 1:
    subprocess.run(['git', '-c', 'user.name=Codex', '-c', 'user.email=codex@openai.com',
                    'commit', '--quiet', '-m', f'plena-full-run: record gala2 {suite} reproduction'], cwd=REPO, check=True)
elif diff.returncode:
    raise SystemExit(diff.returncode)
print(f'Local {suite} snapshot: {out}', flush=True)
