#!/usr/bin/env python3
"""Collect the runs into $KIT_RUN/results.csv (one row per property) and $KIT_RUN/lowering.csv (one row
per specification file). Reads only; can run while checks are still going (unfinished checks are `pending`).

Engine codes: P proved, C refuted, T time limit (elapsed >= budget - 60 s), I no proof or counterexample before
the limit (base case passed, induction not closed), E run ended without a result, - not run.
Conclusion of a check (same rule as expected-results.csv): proved / refuted if either engine concluded so,
no-result if k-induction and PDR both ran without one, pending otherwise; not-lowered for a landing without
a Job. Memory is the cgroup memory.peak of the run (whole process tree), in GiB.
usage: [SUITE=plena|coral] scripts/collect.py
"""
import csv
import glob
import json
import os
from pathlib import Path

from kitpaths import LIMIT
from kitpaths import RUN as WS
GIB = 1024 ** 3


def engine(d):
    d = Path(d)
    if not (d / 'run.exit').exists():
        return dict(code='-' if not d.exists() else 'running')
    files = sorted(glob.glob(f'{d}/engine/attempts/*/result.json'))
    peak = (d / 'memory.peak').read_text().strip() if (d / 'memory.peak').exists() else ''
    launch = json.loads((d / 'launch.json').read_text()) if (d / 'launch.json').exists() else {}
    out = dict(peak_gib=f'{int(peak) / GIB:.2f}' if peak else '', running_at_start=launch.get('running_total', ''),
               cpus=launch.get('cpus', ''))
    if not files:
        return dict(out, code='E', s='', reason=(d / 'run.exit').read_text().strip())
    j = json.load(open(files[-1]))
    v, s = j.get('verdict'), float(j['timing']['elapsed_s'])
    code = {'proved': 'P', 'refuted': 'C'}.get(v)
    if code is None:
        code = 'T' if s >= LIMIT - 60 else ('I' if v == 'unknown' else 'E')
    return dict(out, code=code, s=f'{s:.1f}', reason=(j.get('reason') or {}).get('text') or j.get('verdict_reason') or '')


def conclusion(ki, pdr):
    if 'P' in (ki, pdr):
        return 'proved'
    if 'C' in (ki, pdr):
        return 'refuted'
    if ki in ('T', 'I', 'E') and pdr in ('T', 'I', 'E'):
        return 'error' if 'E' in (ki, pdr) and not ({'T', 'I'} & {ki, pdr}) else 'no-result'
    return 'pending'


def main():
    cases = list(csv.DictReader(open(WS / 'cases.csv')))
    rows = []
    for i, c in enumerate(cases, 1):
        r = dict(source_entry=c['source_entry'], property=c['property'], family=c['family'], origin=c['origin'],
                 landing=c['landing'], n_deepest=c['n_deepest'])
        for side in ('landing', 'top'):
            if side == 'landing' and c['landing'] == 'not-lowered':
                r.update(landing_conclusion='not-lowered')
                continue
            if side == 'top' and c.get('top_status') == 'unsupported':
                for m in ('ki', 'pdr'):
                    r[f'{side}_{m}_code'] = '-'
                    for k in ('s', 'peak_gib', 'running_at_start'):
                        r[f'{side}_{m}_{k}'] = ''
                r.update(top_conclusion='unsupported', top_reason=c['top_reason'])
                continue
            e = {m: engine(WS / 'checks' / f'{i:03d}-{side}-{m}') for m in ('ki', 'pdr')}
            for m in ('ki', 'pdr'):
                for k in ('code', 's', 'peak_gib', 'running_at_start'):
                    r[f'{side}_{m}_{k}'] = e[m].get(k, '')
            r[f'{side}_conclusion'] = conclusion(e['ki']['code'], e['pdr']['code'])
            r[f'{side}_reason'] = e['pdr'].get('reason') or e['ki'].get('reason', '')
        rows.append(r)
    fields = list(dict.fromkeys(k for r in rows for k in r))
    with open(WS / 'results.csv', 'w', newline='') as out:
        w = csv.DictWriter(out, fieldnames=fields, lineterminator='\n')
        w.writeheader()
        w.writerows(rows)
    low = []
    for d in sorted((WS / 'lowering').glob('*/')):
        t = {}
        if (d / 'run/time.txt').exists():
            for line in open(d / 'run/time.txt'):
                k, _, v = line.strip().partition(': ')
                t[k] = v
        peak = (d / 'run/memory.peak').read_text().strip() if (d / 'run/memory.peak').exists() else ''
        jobs = json.loads((d / 'jobs-ki/index.json').read_text())['jobs'] if (d / 'jobs-ki/index.json').exists() else []
        low.append(dict(spec_id=d.name, done=(d / 'DONE').exists(), wall=t.get('Elapsed (wall clock) time (h:mm:ss or m:ss)', ''),
                        peak_gib=f'{int(peak) / GIB:.2f}' if peak else '', assertions=len((d / 'assertions.txt').read_text().split()) if (d / 'assertions.txt').exists() else '',
                        ki_jobs=len(jobs)))
    if low:
        with open(WS / 'lowering.csv', 'w', newline='') as out:
            w = csv.DictWriter(out, fieldnames=list(low[0]), lineterminator='\n')
            w.writeheader()
            w.writerows(low)
    from collections import Counter
    print(f'results.csv: {len(rows)} properties')
    print('  landing:', dict(Counter(r.get('landing_conclusion', '') for r in rows)))
    print('  top:    ', dict(Counter(r.get('top_conclusion', '') for r in rows)))
    if low:
        print(f'lowering.csv: {len(low)} specification files, {sum(x["done"] for x in low)} done')


if __name__ == '__main__':
    main()
