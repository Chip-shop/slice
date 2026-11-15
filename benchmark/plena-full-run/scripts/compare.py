#!/usr/bin/env python3
"""Compare gala's conclusions ($WORKSPACE/results.csv, from collect.py) with craftm's (expected-results.csv),
property by property. Writes $WORKSPACE/comparison.csv and prints every disagreement.

Per side (landing, top) the status is one of
  same                    the same conclusion (proved / refuted / no-result / not-lowered)
  DIFFERENT               both have a conclusion and they differ
  reference-incomplete    craftm has a k-induction no-result without a PDR run, gala concluded
  no-reference            craftm has no finished run of this check (pending / no-reference)
  gala-pending            gala has not finished this check
The landing instance is compared separately (landing_instance: same / DIFFERENT): a different landing
changes what the landing check is about, so read its row before comparing the conclusion.
Times are not compared here; the evaluation uses craftm's times only.
usage: scripts/compare.py            exit 1 if any DIFFERENT
"""
import csv
import os
import sys
from collections import Counter
from pathlib import Path

KIT = Path(__file__).resolve().parents[1]
WS = Path(os.environ.get('WORKSPACE', KIT / 'work'))
FINAL = {'proved', 'refuted', 'no-result', 'not-lowered'}


def status(ref, gala, ref_pdr):
    if gala in ('', 'pending', None):
        return 'gala-pending'
    if ref not in FINAL:
        return 'no-reference'
    if ref == gala:
        return 'same'
    if ref == 'no-result' and ref_pdr == 'no' and gala in ('proved', 'refuted'):
        return 'reference-incomplete'
    return 'DIFFERENT'


def main():
    ref = {r['source_entry']: r for r in csv.DictReader(open(KIT / 'expected-results.csv'))}
    got = {r['source_entry']: r for r in csv.DictReader(open(WS / 'results.csv'))}
    rows = []
    for entry, e in ref.items():
        g = got.get(entry, {})
        row = dict(source_entry=entry, family=e['family'], origin=e['origin'],
                   craftm_instance=e['landing'], gala_instance=g.get('landing', ''))
        if not g:
            row['landing_instance'] = 'gala-pending'
        elif e['landing'] in ('', 'pending'):
            row['landing_instance'] = 'no-reference'
        else:
            row['landing_instance'] = 'same' if e['landing'] == g['landing'] else 'DIFFERENT'
        for side in ('landing', 'top'):
            row[f'craftm_{side}'] = e[f'{side}_conclusion']
            row[f'gala_{side}'] = g.get(f'{side}_conclusion', '')
            row[side] = status(e[f'{side}_conclusion'], g.get(f'{side}_conclusion'), e[f'{side}_pdr_on_craftm'])
        rows.append(row)
    with open(WS / 'comparison.csv', 'w', newline='') as out:
        w = csv.DictWriter(out, fieldnames=list(rows[0]), lineterminator='\n')
        w.writeheader()
        w.writerows(rows)
    for key in ('landing_instance', 'landing', 'top'):
        print(f'{key:17s}', dict(Counter(r[key] for r in rows)))
    diff = [r for r in rows if 'DIFFERENT' in (r['landing_instance'], r['landing'], r['top'])]
    for r in diff:
        print(f"DIFFERENT {r['source_entry']}: instance {r['landing_instance']} ({r['craftm_instance']} -> {r['gala_instance']}); "
              f"landing {r['craftm_landing']} -> {r['gala_landing']}; top {r['craftm_top']} -> {r['gala_top']}")
    print(f'comparison.csv: {len(rows)} properties, {len(diff)} with a difference')
    return 1 if diff else 0


if __name__ == '__main__':
    sys.exit(main())
