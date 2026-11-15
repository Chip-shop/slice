#!/usr/bin/env python3
"""Steps 2 and 3: run the landing checks and the whole-design (baseline) checks listed in $KIT_RUN/cases.csv
($WORKSPACE/$SUITE; SUITE=plena or coral, default plena). "Whole chip" below means the whole design.

A check is k-induction (depths 5, 10, 20 sharing one 3600 s budget) and, when k-induction gives neither a
proof nor a counterexample, PDR with its own 3600 s. Every engine run is its own transient systemd user unit:
MemoryMax = 120,000,000,000 bytes for the whole process tree, swap disabled, RuntimeMaxSec as a safety net
above the engine's own deadline. The cgroup's memory.peak is the recorded memory.

Two queues (Leiqi, 2026-11-15):
  results   every landing check, and every whole-chip check that may conclude. At most --jobs units at a
            time, pinned to --cpus-results, admitted by memory.
  timeouts  the whole-chip checks with known_timeout=yes in cases.csv (on craftm both k-induction and PDR
            reached the one-hour limit). No count limit, pinned to --cpus-timeouts, admitted by memory only,
            so they start as soon as memory allows; each takes KI 1 h then PDR 1 h. Their parallelism does
            not change their conclusion.
Memory admission: (sum of the estimates of the running units) + (the new estimate) <= --pool-gib, and
MemAvailable - (the new estimate) >= --reserve-gib. Estimate = 1.25 x the craftm peak of that check (at least
--min-est-gib), or --default-landing-gib / --default-top-gib without a craftm record. Each run directory
keeps launch.json with the concurrency at its start.

Resumable: a run with run.exit is never repeated. A run directory without run.exit whose unit is no longer
active is moved aside (<dir>.interrupted-<utc>) and started again. Touch $KIT_RUN/PAUSE to stop admitting;
running units finish; remove it and rerun to resume.
usage: [SUITE=plena|coral] scripts/run_checks.py [--only results|timeouts] [--side landing|top] [--jobs N] [--cpus-results LIST] [--cpus-timeouts LIST]
                             [--pool-gib G] [--reserve-gib G] [--dry-run]
"""
import argparse
import csv
import glob
import json
import os
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

from kitpaths import BUILD, KIT, LIMIT, MEMORY, SUITE
from kitpaths import RUN as WS
GIB = 1024 ** 3


def utc():
    return datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')


def log(msg):
    line = f'{utc()} {msg}'
    print(line, flush=True)
    with open(WS / 'run_checks.log', 'a') as f:
        f.write(line + '\n')


def meminfo(key):
    for line in open('/proc/meminfo'):
        if line.startswith(key + ':'):
            return int(line.split()[1]) * 1024 / GIB
    return 0.0


def result(run_dir):
    files = sorted(glob.glob(f'{run_dir}/engine/attempts/*/result.json'))
    return json.load(open(files[-1])) if files else None


def unit_active(unit):
    r = subprocess.run(['systemctl', '--user', 'is-active', '--quiet', unit + '.service'])
    return r.returncode == 0


def cpu_halves():
    n = os.cpu_count() or 2
    h = max(1, n // 2)
    return f'0-{h - 1}', f'{h}-{n - 1}' if n > 1 else '0'


def main():
    lo, hi = cpu_halves()
    ap = argparse.ArgumentParser()
    ap.add_argument('--only', choices=('results', 'timeouts'))
    ap.add_argument('--side', choices=('landing', 'top'), help='run only landing checks or only whole-chip checks')
    ap.add_argument('--cpus-results', default=lo)
    ap.add_argument('--cpus-timeouts', default=hi)
    ap.add_argument('--jobs', type=int, default=0, help='max concurrent units of the results queue (default: its CPU count)')
    ap.add_argument('--pool-gib', type=float, default=round(0.9 * meminfo('MemTotal')))
    ap.add_argument('--reserve-gib', type=float, default=32.0)
    ap.add_argument('--min-est-gib', type=float, default=6.0)
    ap.add_argument('--default-landing-gib', type=float, default=16.0)
    ap.add_argument('--default-top-gib', type=float, default=40.0)
    ap.add_argument('--keep-work', action='store_true', help='keep .sby files and engine logs of every run')
    ap.add_argument('--dry-run', action='store_true')
    a = ap.parse_args()
    if not a.jobs:
        a.jobs = sum(int(y) - int(x) + 1 if '-' in part else 1 for part in a.cpus_results.split(',')
                     for x, y in [part.split('-') if '-' in part else (part, part)])
    cases = list(csv.DictReader(open(WS / 'cases.csv')))
    (WS / 'checks').mkdir(parents=True, exist_ok=True)

    def est(row, side):
        ref = row[f'ref_{side}_peak_gib']
        if ref:
            return max(a.min_est_gib, 1.25 * float(ref))
        return a.default_landing_gib if side == 'landing' else a.default_top_gib

    slots = []
    for i, row in enumerate(cases, 1):
        for side in ('landing', 'top'):
            if side == 'landing' and row['landing'] == 'not-lowered':
                continue
            if side == 'top' and row.get('top_status') == 'unsupported':
                log(f'skip unsupported baseline {row["source_entry"]}: {row["top_reason"]}')
                continue
            if a.side and side != a.side:
                continue
            group = 'timeouts' if side == 'top' and row['known_timeout'] == 'yes' else 'results'
            if a.only and group != a.only:
                continue
            slots.append(dict(sid=f'{i:03d}', row=row, side=side, group=group, est=est(row, side)))
    log(f'start: {len(slots)} checks ({sum(s["group"] == "results" for s in slots)} results, '
        f'{sum(s["group"] == "timeouts" for s in slots)} timeouts); results on CPUs {a.cpus_results} max {a.jobs}, '
        f'timeouts on CPUs {a.cpus_timeouts}; pool {a.pool_gib} GiB, reserve {a.reserve_gib} GiB')

    running = {}   # unit -> dict(slot, dir, method)

    def run_dir(slot, method):
        return WS / 'checks' / f'{slot["sid"]}-{slot["side"]}-{method}'

    def next_method(slot):
        """The engine run this slot needs next, 'busy' while one runs, or None when the check is complete."""
        for method in ('ki', 'pdr'):
            d = run_dir(slot, method)
            unit = f'pfr-{SUITE}-{slot["sid"]}-{slot["side"]}-{method}'
            if unit in running:
                return 'busy'
            if not (d / 'run.exit').exists():
                if d.exists():
                    if unit_active(unit):            # left running by an earlier scheduler: adopt it
                        running[unit] = dict(slot=slot, dir=d, method=method)
                        return 'busy'
                    d.rename(d.with_name(d.name + '.interrupted-' + utc()))
                return method
            j = result(d)
            if method == 'ki' and j and j.get('verdict') in ('proved', 'refuted'):
                return None
        return None

    def launch(slot, method):
        d = run_dir(slot, method)
        unit = f'pfr-{SUITE}-{slot["sid"]}-{slot["side"]}-{method}'
        job = slot['row'][f'{slot["side"]}_{method}_job']
        cpus = a.cpus_results if slot['group'] == 'results' else a.cpus_timeouts
        info = dict(utc=utc(), unit=unit, property=slot['row']['source_entry'], side=slot['side'], method=method,
                    group=slot['group'], cpus=cpus, est_gib=round(slot['est'], 1),
                    running_total=len(running), running_in_group=sum(r['slot']['group'] == slot['group'] for r in running.values()),
                    pool_used_gib=round(sum(r['slot']['est'] for r in running.values()), 1),
                    mem_available_gib=round(meminfo('MemAvailable'), 1), job=job)
        if a.dry_run:
            log(f'dry-run: would start {unit} {json.dumps(info)}')
            return False
        d.mkdir(parents=True)
        (d / 'launch.json').write_text(json.dumps(info, indent=1) + '\n')
        env = {k: os.environ[k] for k in ('PATH', 'OSS_CAD_BIN', 'CONSFLOW_BUILD_DIR', 'HOME') if k in os.environ}
        cmd = ['systemd-run', '--user', '--collect', '--quiet', f'--unit={unit}',
               '-p', 'MemoryAccounting=yes', '-p', f'MemoryMax={MEMORY}', '-p', 'MemorySwapMax=0',
               '-p', 'CPUAccounting=yes', '-p', f'CPUAffinity={cpus.replace(",", " ")}', '-p', 'LimitCORE=0',
               '-p', f'RuntimeMaxSec={int(LIMIT) + 900}',
               '-p', f'StandardOutput=append:{d}/unit.log', '-p', f'StandardError=append:{d}/unit.log']
        cmd += [f'--setenv={k}={v}' for k, v in env.items()]
        cmd += [str(KIT / 'scripts/in_unit.sh'), str(d), str(BUILD / 'consflow_engine'), 'run', '--job', job,
                '--out', str(d / 'engine')] + (['--keep-work'] if a.keep_work else [])
        subprocess.run(cmd, check=True)
        running[unit] = dict(slot=slot, dir=d, method=method)
        log(f'started {unit} ({slot["row"]["property"]}, {slot["group"]}, est {slot["est"]:.0f} GiB, '
            f'{len(running)} running)')
        return True

    gone = {}
    while True:
        for unit, r in list(running.items()):
            if (r['dir'] / 'run.exit').exists():
                j = result(r['dir'])
                log(f'finished {unit}: {(j or {}).get("verdict", "no result")}')
                del running[unit]
            elif not unit_active(unit):
                gone[unit] = gone.get(unit, 0) + 1
                if gone[unit] > 3:                  # unit ended without writing run.exit
                    (r['dir'] / 'run.exit').write_text('unit-ended-without-exit-record\n')
                    log(f'finished {unit}: unit ended without an exit record')
                    del running[unit]
        paused = (WS / 'PAUSE').exists()
        pending = []
        for slot in slots:
            m = next_method(slot)
            if m not in (None, 'busy'):
                pending.append((slot, m))
        if not pending and not running:
            break
        if paused and not running:
            log('paused: no unit running; remove PAUSE and rerun to resume')
            break
        if not paused:
            for group in ('results', 'timeouts'):
                for slot, m in pending:
                    if slot['group'] != group:
                        continue
                    used = sum(r['slot']['est'] for r in running.values())
                    if used + slot['est'] > a.pool_gib or meminfo('MemAvailable') - slot['est'] < a.reserve_gib:
                        break
                    if group == 'results' and sum(r['slot']['group'] == 'results' for r in running.values()) >= a.jobs:
                        break
                    if not launch(slot, m) and a.dry_run:
                        continue
        if a.dry_run:
            break
        time.sleep(5)
    log('run_checks: no check left to start' if not (WS / 'PAUSE').exists() else 'run_checks: paused')


if __name__ == '__main__':
    sys.exit(main())
