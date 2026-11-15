#!/usr/bin/env python3
"""Step 2a: from the lowering output, write $KIT_RUN/cases.csv ($WORKSPACE/$SUITE), one row per property of $PROPS:
its landing (the deepest instance below the chip that received the property; ties by instance path, as the
plena-scaling kit's `deepest` selection), the k-induction and PDR Jobs of the landing and of the whole chip,
and the craftm reference used for scheduling (known_timeout, peak memory).

A property with no Job below the chip is `not-lowered`; it still gets its whole-chip checks. A property
with several deepest branches keeps the first by instance path, and n_deepest records how many there were.
usage: [SUITE=plena|coral] scripts/prepare_cases.py
"""
import csv
import json
import os
import sys
from pathlib import Path

from kitpaths import EXPECTED, PROPS, RUN


def index(lowering, method):
    p = lowering / f'jobs-{method}' / 'index.json'
    return json.loads(p.read_text())['jobs'] if p.exists() else []


def refusal(lowering, entry):
    """Only an explicit translator refusal explains an unavailable baseline Job."""
    log = lowering / 'unit.log'
    prefix = f'not converted -- {entry}: '
    if log.exists():
        for line in log.read_text().splitlines():
            if line.startswith(prefix):
                return line[len(prefix):]
    return ''


def main():
    props = list(csv.DictReader(open(PROPS)))
    ref = {r['source_entry']: r for r in csv.DictReader(open(EXPECTED))}
    rows, problems = [], []
    cache = {}
    for p in props:
        mod, label = p['spec_module'], p['property']
        sid = p.get('spec_id') or mod
        low = RUN / 'lowering' / sid
        if not (low / 'DONE').exists():
            problems.append(f'{sid}: not lowered yet')
            continue
        if sid not in cache:
            cache[sid] = {m: index(low, m) for m in ('ki', 'pdr')}
        jobs = cache[sid]
        top = f'{mod}.u_dut'
        row = dict(source_entry=p['source_entry'], property=label, spec_id=sid, spec_module=mod, family=p['family'], origin=p['origin'])
        cand = [j for j in jobs['ki'] if j['label'] == label and j['instance'] != top]
        leaves = [j for j in cand if not any(q['instance'].startswith(j['instance'] + '.') for q in cand)]
        leaves.sort(key=lambda j: (-j['instance'].count('.'), j['instance']))
        row['landing'] = leaves[0]['instance'] if leaves else 'not-lowered'
        row['n_deepest'] = len(leaves)
        row['top_status'] = 'ready'
        row['top_reason'] = ''
        for side, inst in (('landing', row['landing']), ('top', top)):
            for m in ('ki', 'pdr'):
                hit = [j for j in jobs[m] if j['label'] == label and j['instance'] == inst]
                row[f'{side}_{m}_job'] = str(low / f'jobs-{m}' / hit[0]['file']) if hit else ''
            if inst != 'not-lowered' and not (row[f'{side}_ki_job'] and row[f'{side}_pdr_job']):
                why = refusal(low, p['source_entry']) if side == 'top' else ''
                if why and not (row[f'{side}_ki_job'] or row[f'{side}_pdr_job']):
                    row['top_status'], row['top_reason'] = 'unsupported', why
                else:
                    problems.append(f'{p["source_entry"]}: no {side} Job for {inst}')
        r = ref.get(p['source_entry'], {})
        row['known_timeout'] = r.get('known_timeout', 'no')
        row['ref_landing_peak_gib'] = r.get('landing_peak_gib', '')
        row['ref_top_peak_gib'] = r.get('top_peak_gib', '')
        rows.append(row)
    if rows:
        with open(RUN / 'cases.csv', 'w', newline='') as out:
            w = csv.DictWriter(out, fieldnames=list(rows[0]), lineterminator='\n')
            w.writeheader()
            w.writerows(rows)
    lowered = sum(r['landing'] != 'not-lowered' for r in rows)
    print(f'cases.csv: {len(rows)} properties, {lowered} with a landing, '
          f'{sum(r["known_timeout"] == "yes" for r in rows)} whole-chip checks known to reach the limit on craftm')
    print(f'  {sum(r["top_status"] == "unsupported" for r in rows)} baseline checks unavailable: explicit translator refusal')
    for msg in problems:
        print('  ' + msg, file=sys.stderr)
    sys.exit(1 if problems else 0)


if __name__ == '__main__':
    main()
