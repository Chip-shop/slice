#!/usr/bin/env python3
"""Write properties.csv: the 198 PLENA properties of the full run (called by freeze/import.sh).

  111 decode + 12 matrix read : ../plena-scaling/specs/*.sv (unchanged)
   24 System state            : inputs/specs/csr-reset/plena_csr_reset_spec.sv (unchanged)
   51 chip-level rewrites     : inputs/specs/chip-scalar/*.sv, the new_property column of freeze/replaces.csv

The chip-scalar files also hold assertions outside the 198 (for example s_st_ld_int__chip_readback); they are
not listed and therefore never lowered or checked. `category` is the evaluation's three-way class
(Execution / Memory accesses / System state): System state for the reset rules, the class written in
replaces.csv for the G-new group, and otherwise from the property kind of the label (for a rewrite, of the
label it replaces): read/address kinds are Memory accesses, everything else Execution.
"""
import csv
import re
import sys
from pathlib import Path

KIT = Path(__file__).resolve().parents[1]
ASSERT = re.compile(r'^\s*(\w+)\s*:\s*assert\s+property\b', re.M)


def labels(path):
    return ASSERT.findall(Path(path).read_text())


def module(path):
    return re.search(r'^module\s+(\w+)', Path(path).read_text(), re.M).group(1)


def kind(label):
    """The kind rule of the evaluation tables (label suffix)."""
    if re.search(r'(reset_no_|idle_)', label):
        return 'reset'
    if re.search(r'__decode_(destination|operands|modes?)$', label):
        return 'decode'
    if re.search(r'__(read_orientation|read_bases|address|fp_memory_request|store_source|fp_store_source|copy_first_address)$', label):
        return 'memory'
    if re.search(r'__(result(_\d+)?|fp12_result|reduction_result|writeback|fp_destination|load_writeback|fp_load_writeback|gp_zero|fp_zero|counter_zero)$', label):
        return 'result'
    return 'other'


def category(k):
    return {'memory': 'Memory accesses', 'reset': 'System state'}.get(k, 'Execution')


def main():
    rows = []
    for f in sorted((KIT.parent / 'plena-scaling/specs').glob('*.sv')):
        fam = 'matrix' if 'matrix' in f.name else 'decode-' + f.stem.rsplit('_', 1)[1]
        for lab in labels(f):
            k = kind(lab)
            rows.append(dict(source_entry=f'{module(f)}.{lab}', property=lab, spec_module=module(f),
                             spec_file=str(f.relative_to(KIT.parent.parent)), family=fam, origin='original',
                             replaces='', kind=k, category=category(k)))
    csr = KIT / 'inputs/specs/csr-reset/plena_csr_reset_spec.sv'
    for lab in labels(csr):
        rows.append(dict(source_entry=f'{module(csr)}.{lab}', property=lab, spec_module=module(csr),
                         spec_file=str(csr.relative_to(KIT.parent.parent)), family='system-state', origin='original',
                         replaces='', kind='reset', category='System state'))
    where = {}
    for f in sorted((KIT / 'inputs/specs/chip-scalar').glob('*.sv')):
        for lab in labels(f):
            if lab in where:
                sys.exit(f'{lab} is asserted in two files: {where[lab]} and {f}')
            where[lab] = f
    for r in csv.DictReader(open(KIT / 'freeze/replaces.csv')):
        lab = r['new_property']
        if lab not in where:
            sys.exit(f'{lab} (replaces.csv) is not asserted in inputs/specs/chip-scalar/; import the frozen files first')
        f = where[lab]
        old = r['old_property'].split('.')[-1]
        if r['group'] == 'G-new':
            k, cat = 'new-interface', r['category']
        else:
            k = kind(old)
            cat = category(k)
        rows.append(dict(source_entry=f'{module(f)}.{lab}', property=lab, spec_module=module(f),
                         spec_file=str(f.relative_to(KIT.parent.parent)), family='chip-scalar/' + r['group'], origin='new',
                         replaces=r['old_property'], kind=k, category=cat))
    keys = [r['source_entry'] for r in rows]
    assert len(set(keys)) == len(keys), 'duplicate source entries'
    counts = {}
    for r in rows:
        counts[r['origin']] = counts.get(r['origin'], 0) + 1
    with open(KIT / 'properties.csv', 'w', newline='') as out:
        w = csv.DictWriter(out, fieldnames=list(rows[0]), lineterminator='\n')
        w.writeheader()
        w.writerows(rows)
    by_cat = {}
    for r in rows:
        by_cat[r['category']] = by_cat.get(r['category'], 0) + 1
    print(f'properties.csv: {len(rows)} properties {counts}; categories {by_cat}')
    if len(rows) != 198:
        sys.exit(f'expected 198 properties, found {len(rows)}')


if __name__ == '__main__':
    main()
