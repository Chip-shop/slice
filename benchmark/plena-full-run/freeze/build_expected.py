#!/usr/bin/env python3
"""Write expected-results.csv: craftm's reference result of each of the 198 properties (called by
freeze/import.sh; reads craftm's result files read-only).

Per property and side (landing = the deepest check below the chip, top = the same property on the whole chip):
k-induction verdict, PDR verdict and the conclusion of the check, where a check is k-induction followed by
PDR when k-induction gives neither a proof nor a counterexample (one hour each):

  proved / refuted   either engine proved / refuted
  no-result          neither engine concluded (time limit, or induction not closed)
  not-lowered        no landing below the chip (landing side only)
  pending            the craftm run has not finished
  no-reference       craftm has no run of this check

Engine codes: P proved, C refuted, T time limit, I no proof at the end of the ladder before the limit
(base case passed, induction not closed), - not run. `pdr_on_craftm=no` marks a no-result from k-induction
only (craftm did not run PDR): a gala proof or counterexample there is a missing reference, not a disagreement.
`known_timeout=yes` (top only): both engines reached the one-hour limit on craftm; run_checks.py may start
these all at once (Leiqi, 2026-11-15).

Sources (same reading as the evaluation scripts):
  decode 111     experiment/plena-decode-1109-v8/raw-results.csv (arms local, direct) and the PDR runs
                 docs/tasks/RESULTS-plena-pdr-deepest-20261111.csv, RESULTS-baseline-pdr-20261111.csv
  matrix 12      experiment/manual-rules-1108-v7/nondecoder/results.csv (landing), plena-top-1108/results.csv
                 (top); the six *__read_bases rules are not lowered (RESULTS-not-lowered-reasons-20261110.csv)
  System state   docs/tasks/RESULTS-plena-csr-reset-20261112.csv (landing = the deepest check itself)
  new 51         experiment/plena-chip-level-1115/all-results.csv (local_verdict local-refuted-top-proved:
                 a verified spurious landing counterexample whose whole-chip check proved; kept as that pair)
"""
import csv
import os
import sys
from pathlib import Path

KIT = Path(__file__).resolve().parents[1]
MAIN = Path(os.environ.get('MAIN', '/home/magna/Projects/research/veval'))
E, T = MAIN / 'experiment', MAIN / 'docs/tasks'
LIMIT = 3600.0
GIB = 1024 ** 3


def rows(p):
    return list(csv.DictReader(open(p)))


def ki_code(verdict, reason='', secs=0.0):
    v = (verdict or '').strip().lower()
    if v == 'proved':
        return 'P'
    if v == 'refuted':
        return 'C'
    if v == 'unknown':
        if 'budget exhausted' in reason or 'timeout' in reason.lower() or float(secs or 0) >= LIMIT - 100:
            return 'T'
        return 'I'
    return '-'


PDR_CODE = {'proved': 'P', 'refuted': 'C', 'counterexample': 'C', 'timeout': 'T', 'time limit': 'T', 'unknown': 'T'}


def conclusion(ki, pdr):
    if 'P' in (ki, pdr):
        return 'proved'
    if 'C' in (ki, pdr):
        return 'refuted'
    if ki in ('T', 'I') and pdr in ('T', 'I'):
        return 'no-result'
    if ki in ('T', 'I'):
        return 'no-result'          # k-induction only; pdr_on_craftm=no
    return 'pending'


def f(x):
    try:
        return f'{float(x):.1f}'
    except (TypeError, ValueError):
        return ''


def main():
    props = rows(KIT / 'properties.csv')
    out = {}

    def put(entry, side, ki, pdr, secs='', peak='', instance=None, note=''):
        r = out.setdefault(entry, {})
        if instance is not None:
            r['instance'] = instance
        concl = conclusion(ki, pdr)
        r[side + '_ki'], r[side + '_pdr'], r[side + '_c'] = ki, pdr or '-', concl
        r[side + '_pdr_on_craftm'] = 'yes' if pdr not in ('', '-') else ('no' if concl == 'no-result' else '')
        r[side + '_s'], r[side + '_peak_gib'] = f(secs), f(peak)
        if note:
            r['note'] = (r.get('note', '') + '; ' + note).strip('; ')

    # PDR runs of 2026-11-11 (landing and top).
    pdr_d = {f"{r['spec_top']}.{r['label']}": r for r in rows(T / 'RESULTS-plena-pdr-deepest-20261111.csv')
             if r['group'] in ('decode-bmc', 'other-bmc')}
    pdr_t = {r['property']: r for r in rows(T / 'RESULTS-baseline-pdr-20261111.csv')
             if r['design'] == 'plena' and r['side'] == 'baseline' and r['pdr_result'] in PDR_CODE}

    def with_pdr(entry, side, ki, secs, peak):
        src = pdr_d if side == 'landing' else pdr_t
        if ki in ('T', 'I') and entry in src:
            p = src[entry]
            code = PDR_CODE[(p['classified'] if side == 'landing' else p['pdr_result']).strip().lower()]
            psecs = float(p['engine_s'] or 0)
            ppeak = p.get('engine_peak_gb') or p.get('peak_gb') or ''
            peak = max([x for x in (float(peak or 0), float(ppeak or 0)) if x] or [0]) or ''
            return code, (psecs if code in 'PC' else LIMIT), peak
        return '', secs, peak

    # Decode (v8).
    v8 = {}
    for r in rows(E / 'plena-decode-1109-v8/raw-results.csv'):
        v8.setdefault(r['source_entry'], {})[r['arm']] = r
    for entry, arms in v8.items():
        for side, arm in (('landing', 'local'), ('top', 'direct')):
            a = arms[arm]
            if a['status'] != 'completed':
                put(entry, side, '-', '', note=f'{side}: v8 {arm} not completed')
                continue
            ki = ki_code(a['verdict'], a['reason'], a['elapsed_s'])
            peak = float(a['peak_tree_bytes']) / GIB if a.get('peak_tree_bytes') else ''
            pdr, secs, peak = with_pdr(entry, side, ki, float(a['elapsed_s'] or 0), peak)
            if not pdr and ki in 'PC':
                secs = float(a['elapsed_s'] or 0)
            put(entry, side, ki, pdr, secs, peak, instance=a['instance'] if side == 'landing' else None)

    # Matrix read (v7 landing, plena-top-1108 top).
    top1108 = {r['source_entry']: r for r in rows(E / 'plena-top-1108/results.csv') if r['group'] == 'nondecoder'}
    for r in rows(E / 'manual-rules-1108-v7/nondecoder/results.csv'):
        entry = r['source_entry']
        if r['arm'] != 'local' or not entry.startswith('plena_isa_chip_matrix.'):
            continue
        ki = ki_code(r['verdict'], r['reason'], r['elapsed_s'])
        pdr, secs, peak = with_pdr(entry, 'landing', ki, float(r['elapsed_s'] or 0), '')
        put(entry, 'landing', ki, pdr, secs if pdr else r['elapsed_s'], peak, instance=r['instance'])
        t = top1108.get(entry)
        if t and t.get('top_verdict'):
            ki = ki_code(t['top_verdict'], t.get('top_reason', ''), t['top_elapsed_s'])
            pdr, secs, peak = with_pdr(entry, 'top', ki, float(t['top_elapsed_s'] or 0), '')
            put(entry, 'top', ki, pdr, secs if pdr else t['top_elapsed_s'], peak)
    for r in rows(T / 'RESULTS-not-lowered-reasons-20261110.csv'):
        if r['source_entry'].startswith('plena_isa_chip_matrix.'):
            out.setdefault(r['source_entry'], {}).update(instance='not-lowered')
            out[r['source_entry']]['landing_note'] = r['reason_class']

    # System state (csr-reset-1112). The check order there was a portfolio (both engines at once); the engine
    # columns record which engine concluded.
    for r in rows(T / 'RESULTS-plena-csr-reset-20261112.csv'):
        if r['is_executable_rule'] != 'yes':
            continue
        entry = 'plena_csr_reset_spec.' + r['rule']
        code = {'proved': 'P', 'refuted': 'C'}
        bl = code.get(r['baseline_result'], '-')
        put(entry, 'top', bl if r['baseline_engine'] == 'ki' else 'T', bl if r['baseline_engine'] == 'pdr' else '',
            r['baseline_s'], r['baseline_peak_gb'])
        if r['lowered'] == 'yes':
            inst = 'plena_csr_reset_spec.u_dut.' + r['landing_module'].split('$plena.', 1)[1]
            sl = code.get(r['specladder_result'], '-')
            put(entry, 'landing', sl if r['specladder_engine'] == 'ki' else 'T', sl if r['specladder_engine'] == 'pdr' else '',
                r['specladder_s'], r['specladder_peak_gb'], instance=inst,
                note=f"after ancestor checks: {r['specladder_final_result']}" if r['specladder_final_result'] != r['specladder_result'] else '')
        else:
            out.setdefault(entry, {}).update(instance='not-lowered')

    # The 51 chip-level rewrites (Astra, plena-chip-level-1115).
    module_of = {p['property']: p['spec_module'] for p in props if p['origin'] == 'new'}
    for r in rows(E / 'plena-chip-level-1115/all-results.csv'):
        lab = r['property']
        if lab not in module_of:
            continue
        entry = f'{module_of[lab]}.{lab}'
        lv = r['local_verdict']
        if lv == 'local-refuted-top-proved':
            # Verified spurious counterexample at the landing; the whole chip is proved (Fable, 2026-11-15). The
            # reference is exactly that pair: a gala landing refutation with a whole-chip proof agrees with it.
            put(entry, 'landing', 'C', '', r['local_s'], r['local_peak_gib'], instance=r['landing'],
                note='landing refuted, whole chip proved on craftm: verified spurious counterexample, not a disagreement')
        elif lv in ('proved', 'refuted'):
            put(entry, 'landing', 'P' if lv == 'proved' else 'C', '', r['local_s'], r['local_peak_gib'], instance=r['landing'])
        elif lv == 'unknown' and r['local_status'] == 'completed':
            put(entry, 'landing', 'T', 'T', r['local_s'], r['local_peak_gib'], instance=r['landing'])
        elif r.get('landing') == '' and r['local_status'] == 'not-lowered':
            out.setdefault(entry, {}).update(instance='not-lowered')
        else:
            put(entry, 'landing', '-', '', instance=r['landing'] or '', note=f"landing: {r['local_status'] or lv}")
        tk = {'proved': 'P', 'refuted': 'C', 'unknown': 'T'}
        ki = tk.get(r['top_ki_verdict'], '-')
        pdr = tk.get(r['top_pdr_verdict'], '')
        secs = r['top_pdr_s'] if pdr in ('P', 'C') else (r['top_ki_s'] if ki in ('P', 'C') else max(
            [float(x) for x in (r['top_ki_s'], r['top_pdr_s']) if x] or [0]) or '')
        peak = max([float(x) for x in (r['top_ki_peak_gib'], r['top_pdr_peak_gib']) if x] or [0]) or ''
        put(entry, 'top', ki, pdr, secs, peak)
        if ki == 'T' and not pdr:
            out[entry]['top_c'] = 'pending'   # PDR still to come on craftm

    fields = ['source_entry', 'property', 'family', 'origin', 'landing', 'landing_ki', 'landing_pdr', 'landing_conclusion',
              'landing_pdr_on_craftm', 'landing_s', 'landing_peak_gib', 'top_ki', 'top_pdr', 'top_conclusion',
              'top_pdr_on_craftm', 'top_s', 'top_peak_gib', 'known_timeout', 'note']
    table, missing = [], []
    for p in props:
        r = out.get(p['source_entry'])
        if r is None:
            missing.append(p['source_entry'])
            r = {}
        landing = r.get('instance', '')
        if landing == 'not-lowered':
            lc = 'not-lowered'
        elif 'landing_ki' in r:
            lc = conclusion(r['landing_ki'], r['landing_pdr'].replace('-', ''))
        else:
            lc = 'no-reference'
        table.append(dict(
            source_entry=p['source_entry'], property=p['property'], family=p['family'], origin=p['origin'],
            landing=landing, landing_ki=r.get('landing_ki', '-'), landing_pdr=r.get('landing_pdr', '-'),
            landing_conclusion=lc, landing_pdr_on_craftm=r.get('landing_pdr_on_craftm', ''),
            landing_s=r.get('landing_s', ''), landing_peak_gib=r.get('landing_peak_gib', ''),
            top_ki=r.get('top_ki', '-'), top_pdr=r.get('top_pdr', '-'), top_conclusion=r.get('top_c', 'no-reference'),
            top_pdr_on_craftm=r.get('top_pdr_on_craftm', ''), top_s=r.get('top_s', ''), top_peak_gib=r.get('top_peak_gib', ''),
            known_timeout='yes' if r.get('top_ki') == 'T' and r.get('top_pdr') == 'T' else 'no',
            note='; '.join(x for x in (r.get('note', ''), r.get('landing_note', '')) if x)))
    with open(KIT / 'expected-results.csv', 'w', newline='') as fh:
        w = csv.DictWriter(fh, fieldnames=fields, lineterminator='\n')
        w.writeheader()
        w.writerows(table)
    from collections import Counter
    print('expected-results.csv:', len(table), 'properties')
    print('  landing:', dict(Counter(r['landing_conclusion'] for r in table)))
    print('  top:    ', dict(Counter(r['top_conclusion'] for r in table)), '; known_timeout:',
          sum(r['known_timeout'] == 'yes' for r in table))
    if missing:
        print('  no craftm record at all:', len(missing), missing[:5], file=sys.stderr)


if __name__ == '__main__':
    main()
