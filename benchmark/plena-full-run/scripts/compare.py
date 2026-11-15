#!/usr/bin/env python3
"""Compare the conclusions of this run ($KIT_RUN/results.csv, from collect.py) with craftm's ($EXPECTED: for
SUITE=plena expected-results.csv, for SUITE=coral coral/expected-results.csv), property by property. Writes
$KIT_RUN/comparison.csv and prints every disagreement.

The comparison is on conclusions. Per side (landing check, whole-design check) the status is one of
  same                    the same conclusion (proved / refuted / no-result / not-lowered)
  DIFFERENT               both have a conclusion and they differ
  reference-incomplete    craftm has a k-induction no-result without a PDR run, this run concluded
  no-reference            craftm has no finished run of this check (pending / no-reference)
  pending                 this run has not finished the check
A different landing instance is not a disagreement: columns craftm_instance / gala_instance and
landing_moved (yes / no) record it. A property lowered here and not on craftm (or the reverse) shows up
as a landing conclusion that differs from not-lowered; it is listed apart as `lowering-changed`.
Times are not compared; the evaluation uses craftm's times only.
usage: [SUITE=plena|coral] scripts/compare.py       exit 1 if any DIFFERENT
"""
import csv
import sys
from collections import Counter

from kitpaths import EXPECTED
from kitpaths import RUN as WS

FINAL = {'proved', 'refuted', 'no-result', 'not-lowered'}


def status(ref, got, ref_pdr):
    if got in ('', 'pending', None):
        return 'pending'
    if ref not in FINAL:
        return 'no-reference'
    if got == 'unsupported':
        return 'unsupported'
    if ref == got:
        return 'same'
    if 'not-lowered' in (ref, got):
        return 'lowering-changed'
    if ref == 'no-result' and ref_pdr == 'no' and got in ('proved', 'refuted'):
        return 'reference-incomplete'
    return 'DIFFERENT'


def main():
    ref = {r['source_entry']: r for r in csv.DictReader(open(EXPECTED))}
    got = {r['source_entry']: r for r in csv.DictReader(open(WS / 'results.csv'))}
    rows = []
    for entry, e in ref.items():
        g = got.get(entry, {})
        row = dict(source_entry=entry, family=e['family'], origin=e['origin'],
                   craftm_instance=e['landing'], gala_instance=g.get('landing', ''))
        moved = g and e['landing'] not in ('', 'pending') and e['landing'] != g.get('landing')
        row['landing_moved'] = 'yes' if moved else ('no' if g else '')
        for side in ('landing', 'top'):
            row[f'craftm_{side}'] = e[f'{side}_conclusion']
            row[f'gala_{side}'] = g.get(f'{side}_conclusion', '')
            row[side] = status(e[f'{side}_conclusion'], g.get(f'{side}_conclusion'), e[f'{side}_pdr_on_craftm'])
        rows.append(row)
    with open(WS / 'comparison.csv', 'w', newline='') as out:
        w = csv.DictWriter(out, fieldnames=list(rows[0]), lineterminator='\n')
        w.writeheader()
        w.writerows(rows)
    print('landing moved   ', dict(Counter(r['landing_moved'] or 'pending' for r in rows)))
    for key in ('landing', 'top'):
        print(f'{key:16s}', dict(Counter(r[key] for r in rows)))
    for r in rows:
        if r['landing_moved'] == 'yes':
            print(f"landing moved {r['source_entry']}: {r['craftm_instance']} -> {r['gala_instance']}")
    for r in rows:
        if 'lowering-changed' in (r['landing'], r['top']):
            print(f"lowering-changed {r['source_entry']}: landing {r['craftm_landing']} -> {r['gala_landing']}")
    diff = [r for r in rows if 'DIFFERENT' in (r['landing'], r['top'])]
    for r in diff:
        print(f"DIFFERENT {r['source_entry']}: landing {r['craftm_landing']} -> {r['gala_landing']}; "
              f"top {r['craftm_top']} -> {r['gala_top']}")
    print(f'comparison.csv: {len(rows)} properties, {len(diff)} with a different conclusion')
    return 1 if diff else 0


if __name__ == '__main__':
    sys.exit(main())
