#!/usr/bin/env python3
"""craftm only. Write the Coral tables of the kit from the frozen Coral specifications and craftm's results:
  coral/properties.csv          the 297 properties
  coral/reference-inputs.csv    each property's text against the input of its craftm run (any difference -> exit 1)
  coral/expected-results.csv    craftm's reference results, same columns as ../expected-results.csv
Run again when Astra's results for the 12 RvvCore properties arrive (experiment/coral-new-tool-1115/).

The 297 properties (the frozen Coral benchmark; specification files copied byte for byte into coral/specs/):
  decode 227  coral_sys_dec_backend_shared_spec.sv, the labels of experiment/coral-compression-1108-v7/decoder/
              selection.csv (slot 0; the file also states slot 1 and is lowered with --assertion)
  mac 17      coral_sys_mac_backend_spec.sv (input of experiment/coral-compression-1108-v7/mac)
  rvvcore 53  rvvcore_system_spec.sv (input of experiment/manual-rules-1108-v7/coral)
Reference results (the frozen Coral results, as the evaluation reads them):
  decode      experiment/coral-compression-1108-v7/decoder/results.csv (deepest and top)
  mac         experiment/coral-compression-1108-v7/mac/results.csv (arms local, direct)
  rvvcore     experiment/manual-rules-1108-v7/coral/results.csv (arms local, direct); the 18 not lowered there are
              in docs/tasks/RESULTS-not-lowered-reasons-20261110.csv and have no whole-design run
  PDR         docs/tasks/RESULTS-baseline-pdr-20261111.csv (design coral)
  the 12 RvvCore properties that 355d529 lowers differently: landing reference from
              experiment/coral-new-tool-1115/results.csv when present, otherwise pending
"""
import csv
import hashlib
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
KIT = HERE.parent
sys.path.insert(0, str(KIT / 'freeze'))
from check_reference_inputs import parse            # noqa: E402
from build_properties import kind as label_kind     # noqa: E402
from build_expected import ki_code, conclusion, PDR_CODE, LIMIT, f as fmt   # noqa: E402

MAIN = Path(os.environ.get('MAIN', '/home/magna/Projects/research/veval'))
E, T = MAIN / 'experiment', MAIN / 'docs/tasks'
GIB = 1024 ** 3
SPECS = {
    'coral_sys_dec_backend_shared_spec': ('decode', E / 'systematic-1103/campaign/sources/home/magna/Projects/research/veval/'
                                          'benchmark/coral-npu/spec/systematic/coral_sys_dec_backend_shared_spec.sv'),
    'coral_sys_mac_backend_spec': ('mac', E / 'coral-compression-1108-v7/mac/inputs/coral_sys_mac_backend_spec.sv'),
    'rvvcore_system_spec': ('rvvcore', E / 'manual-rules-1108-v7/coral/inputs/specs/rvvcore_system_spec.sv'),
}
CURRENT = {   # the files of the same name in the main worktree today (informational column)
    'coral_sys_dec_backend_shared_spec': MAIN / 'benchmark/coral-npu/spec/systematic/coral_sys_dec_backend_shared_spec.sv',
    'coral_sys_mac_backend_spec': MAIN / 'benchmark/coral-npu/spec/systematic/coral_sys_mac_backend_spec.sv',
    'rvvcore_system_spec': MAIN / 'benchmark/coral-npu/spec/propagation/rvvcore_system_spec.sv',
}
CHANGED_12 = ['rvvcore_async_rd_needs_retire', 'rvvcore_idle_excludes_async_writeback', 'rvvcore_idle_excludes_lsu_request',
              'rvvcore_idle_excludes_retire', 'rvvcore_idle_excludes_vcsr_update', 'rvvcore_idle_excludes_vxsat_write',
              'rvvcore_lsu_payload_stable_0', 'rvvcore_lsu_payload_stable_1', 'rvvcore_lsu_request_or_idle_0',
              'rvvcore_lsu_request_or_idle_1', 'rvvcore_reset_no_async_writeback', 'rvvcore_reset_no_retire']
NEW12 = Path(os.environ.get('CORAL_NEW12', E / 'coral-new-tool-1115/results.csv'))


def rows(p):
    return list(csv.DictReader(open(p)))


def write(path, table):
    with open(path, 'w', newline='') as out:
        w = csv.DictWriter(out, fieldnames=list(table[0]), lineterminator='\n')
        w.writeheader()
        w.writerows(table)


def first(r, *keys):
    for k in keys:
        if r.get(k) not in (None, ''):
            return r[k]
    return ''


def main():
    # 1. properties
    selected = [r['source_label'] for r in rows(E / 'coral-compression-1108-v7/decoder/selection.csv')]
    props, kit_text = [], {}
    for mod, (fam, frozen) in SPECS.items():
        kit_file = HERE / 'specs' / frozen.name
        if hashlib.sha256(kit_file.read_bytes()).digest() != hashlib.sha256(frozen.read_bytes()).digest():
            sys.exit(f'{kit_file} is not byte-identical to the frozen input {frozen}')
        asserts, _ = parse(kit_file)
        labels = selected if fam == 'decode' else list(asserts)
        for lab in labels:
            if lab not in asserts:
                sys.exit(f'{lab} is not asserted in {kit_file.name}')
            props.append(dict(source_entry=f'{mod}.{lab}', property=lab, spec_module=mod,
                              spec_file=str(kit_file.relative_to(KIT.parent.parent)), family=fam, origin='original',
                              replaces='', kind=label_kind(lab) if fam != 'decode' else 'decode',
                              lowering_changed='yes' if lab in CHANGED_12 else 'no'))
    if len(props) != 297:
        sys.exit(f'expected 297 Coral properties, found {len(props)}')
    write(HERE / 'properties.csv', props)

    # 2. reference inputs: the kit copy against the frozen input of the craftm run, per property and assumptions
    ref_rows, bad = [], 0
    for mod, (fam, frozen) in SPECS.items():
        ka, ks = parse(HERE / 'specs' / frozen.name)
        fa, fs = parse(frozen)
        ca, cs = parse(CURRENT[mod]) if CURRENT[mod].exists() else ({}, {})
        for p in (x for x in props if x['spec_module'] == mod):
            lab = p['property']
            a = 'same' if fa.get(lab) == ka[lab] else 'differs'
            s = 'same' if fs == ks else 'differs'
            cur = 'same' if ca.get(lab) == ka[lab] and cs == ks else ('absent' if lab not in ca else 'differs')
            bad += a != 'same' or s != 'same'
            ref_rows.append(dict(property=p['source_entry'], reference_input=os.path.relpath(frozen, MAIN),
                                 assertion=a, assumptions=s, main_worktree_file_today=cur))
    write(HERE / 'reference-inputs.csv', ref_rows)
    print(f'reference inputs: {len(ref_rows)} properties compared, {bad} with a difference (coral/reference-inputs.csv)')

    # 3. expected results
    out = {}

    def put(entry, side, ki, pdr, secs='', peak='', instance=None, note=''):
        r = out.setdefault(entry, {})
        if instance is not None:
            r['instance'] = instance
        concl = conclusion(ki, pdr)
        r[side + '_ki'], r[side + '_pdr'], r[side + '_c'] = ki, pdr or '-', concl
        r[side + '_pdr_on_craftm'] = 'yes' if pdr not in ('', '-') else ('no' if concl == 'no-result' else '')
        r[side + '_s'], r[side + '_peak_gib'] = fmt(secs), fmt(peak)
        if note:
            r['note'] = (r.get('note', '') + '; ' + note).strip('; ')

    pdr = {}
    for r in rows(T / 'RESULTS-baseline-pdr-20261111.csv'):
        if r['design'] == 'coral' and r['pdr_result'] in PDR_CODE:
            pdr[(r['property'], 'top' if r['side'] == 'baseline' else 'landing')] = r

    def side_result(entry, side, verdict, reason, secs, peak, instance=None):
        ki = ki_code(verdict, reason, secs)
        p = pdr.get((entry, side))
        if ki in ('T', 'I') and p:
            code = PDR_CODE[p['pdr_result'].strip().lower()]
            put(entry, side, ki, code, float(p['engine_s']) if code in 'PC' else LIMIT,
                max([x for x in (float(peak or 0), float(p.get('peak_gb') or 0)) if x] or [0]) or '', instance)
        else:
            put(entry, side, ki, '', secs, peak, instance)

    for r in rows(E / 'coral-compression-1108-v7/decoder/results.csv'):
        side_result(r['source_entry'], 'landing', r['deepest_verdict'], r['deepest_reason'], r['deepest_elapsed_s'], '',
                    r['deepest_instance'])
        side_result(r['source_entry'], 'top', r['top_verdict'], r['top_reason'], r['top_elapsed_s'], '')
    for path in (E / 'coral-compression-1108-v7/mac/results.csv', E / 'manual-rules-1108-v7/coral/results.csv'):
        for r in rows(path):
            side = {'local': 'landing', 'direct': 'top'}.get(r['arm'])
            if not side:
                continue
            peak = float(r['peak_tree_bytes']) / GIB if r.get('peak_tree_bytes') else ''
            side_result(r['source_entry'], side, r['verdict'], r['reason'], r['elapsed_s'], peak,
                        r['instance'] if side == 'landing' else None)
    for r in rows(T / 'RESULTS-not-lowered-reasons-20261110.csv'):
        if r['design'] == 'Coral':
            out.setdefault(r['source_entry'], {})['instance'] = 'not-lowered'
            out[r['source_entry']]['note'] = 'not lowered by the frozen tool; no whole-design run on craftm'

    # The 12 RvvCore properties (Fable, 2026-11-15): the reference landing check is Astra's craftm run with the
    # current tool (pending until it exists); the frozen landing is kept as frozen_landing. Whole design: the 11 that
    # the frozen tool did not lower had no whole-design run, and Astra adds one; rvvcore_reset_no_retire keeps its
    # frozen whole-design result (519 s). Astra's table may give the two sides as rows (an `arm` column, local /
    # direct, as the frozen Coral tables) or as columns (landing_* / top_*); both are read. Check the reading once
    # the file exists: its column names were not known when this was written.
    LOCAL_ARMS, TOP_ARMS = {'local', 'landing', 'deepest'}, {'direct', 'top', 'baseline', 'whole-design'}
    new12 = {}
    if NEW12.exists():
        for r in rows(NEW12):
            entry = first(r, 'source_entry') or 'rvvcore_system_spec.' + first(r, 'property', 'label', 'source_label')
            arm = first(r, 'arm', 'side').lower()
            sides = new12.setdefault(entry, {})
            if arm in LOCAL_ARMS or arm in TOP_ARMS:
                sides['landing' if arm in LOCAL_ARMS else 'top'] = dict(
                    verdict=first(r, 'conclusion', 'final_verdict', 'verdict', 'result'),
                    s=first(r, 'seconds', 'elapsed_s', 's', 'time_s'), peak=first(r, 'peak_gib', 'gib', 'peak_tree_gib', 'memory_gib'),
                    instance=first(r, 'landing', 'new_landing', 'instance', 'deepest_instance'))
            else:
                sides['landing'] = dict(
                    verdict=first(r, 'landing_conclusion', 'landing_verdict', 'local_verdict', 'deepest_verdict', 'conclusion', 'verdict'),
                    s=first(r, 'landing_s', 'local_s', 'deepest_elapsed_s', 'seconds', 'elapsed_s'),
                    peak=first(r, 'landing_peak_gib', 'local_peak_gib', 'peak_gib', 'gib'),
                    instance=first(r, 'landing', 'new_landing', 'instance', 'deepest_instance'))
                top = first(r, 'top_conclusion', 'top_verdict', 'baseline_verdict', 'direct_verdict')
                if top:
                    sides['top'] = dict(verdict=top, s=first(r, 'top_s', 'top_elapsed_s', 'baseline_s'),
                                        peak=first(r, 'top_peak_gib', 'baseline_peak_gib'), instance='')
    codes = {'proved': 'P', 'refuted': 'C', 'unknown': 'T', 'no-result': 'T', 'timeout': 'T'}
    for lab in CHANGED_12:
        entry = 'rvvcore_system_spec.' + lab
        r = out.setdefault(entry, {})
        r['frozen_landing'] = r.get('instance', '')
        for k in [k for k in r if k.startswith('landing_')]:
            del r[k]
        n = new12.get(entry, {})
        land = n.get('landing', {})
        if land.get('verdict', '').lower() in codes:
            put(entry, 'landing', codes[land['verdict'].lower()], '', land['s'], land['peak'], instance=land['instance'],
                note='landing reference: Astra, current tool (coral-new-tool-1115)')
        else:
            r['instance'] = 'pending'
            r['note'] = 'landing reference pending: Astra, current tool (coral-new-tool-1115)'
        top = n.get('top', {})
        if 'top_c' not in r and top.get('verdict', '').lower() in codes:
            put(entry, 'top', codes[top['verdict'].lower()], '', top['s'], top['peak'],
                note='whole-design reference: Astra, added on craftm (no frozen run)')
        elif 'top_c' not in r:
            r['note'] = r.get('note', '') + '; whole-design reference pending: Astra adds one on craftm'

    fields = ['source_entry', 'property', 'family', 'origin', 'landing', 'landing_ki', 'landing_pdr', 'landing_conclusion',
              'landing_pdr_on_craftm', 'landing_s', 'landing_peak_gib', 'top_ki', 'top_pdr', 'top_conclusion',
              'top_pdr_on_craftm', 'top_s', 'top_peak_gib', 'known_timeout', 'frozen_landing', 'note']
    table = []
    for p in props:
        r = out.get(p['source_entry'], {})
        landing = r.get('instance', '')
        if landing == 'not-lowered':
            lc = 'not-lowered'
        elif landing == 'pending':
            lc = 'pending'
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
            frozen_landing=r.get('frozen_landing', landing), note=r.get('note', '')))
    write(HERE / 'expected-results.csv', table)
    from collections import Counter
    print('coral/properties.csv:', len(props), dict(Counter(p['family'] for p in props)))
    print('coral/expected-results.csv: landing', dict(Counter(t['landing_conclusion'] for t in table)),
          '; top', dict(Counter(t['top_conclusion'] for t in table)), '; known_timeout', sum(t['known_timeout'] == 'yes' for t in table))
    print('  Astra results for the 12:', 'found' if NEW12.exists() else 'not yet')
    sys.exit(1 if bad else 0)


if __name__ == '__main__':
    main()
