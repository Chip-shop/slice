#!/usr/bin/env python3
"""craftm only (called by freeze/import.sh). For every one of the 198 properties, compare the text the kit
will run with the text of the input that produced its craftm reference result.

Compared per property: the assertion statement and, when it names a property, that `property ... endproperty`
block; per file: the set of assumption statements (with their named properties). Comments and whitespace are
ignored. Any difference exits 1, because a gala result could then not be compared with the craftm result.
Writes freeze/reference-inputs.csv.
"""
import csv
import hashlib
import json
import os
import re
import sys
from pathlib import Path

KIT = Path(__file__).resolve().parents[1]
MAIN = Path(os.environ.get('MAIN', '/home/magna/Projects/research/veval'))
E = MAIN / 'experiment'
CSR_AUTHORING = Path(os.environ.get('CSR_AUTHORING', MAIN.parent / 'plena-scaling/work/csr-reset-1112/authoring-freeze.json'))

# Reference input of each group of the 51 rewrites (group names as in replaces.csv).
NEW_GROUP_INPUT = {'G1': E / 'plena-chip-scalar-bugs-1115/inputs/source.sv'}
for g in ('G1-extra', 'G2', 'G2-extra', 'G3-extra', 'G4', 'G4-drained', 'G4-extra-drained', 'G5-slices', 'G-new'):
    NEW_GROUP_INPUT[g] = E / 'plena-chip-level-1115' / g / 'inputs/source.sv'


def strip(text):
    text = re.sub(r'/\*.*?\*/', ' ', text, flags=re.S)
    text = re.sub(r'//[^\n]*', ' ', text)
    return text


def statement(text, start):
    """Text from start up to the first ';' outside parentheses."""
    depth = 0
    for i in range(start, len(text)):
        c = text[i]
        if c == '(':
            depth += 1
        elif c == ')':
            depth -= 1
        elif c == ';' and depth == 0:
            return text[start:i + 1]
    raise ValueError('unterminated statement')


def norm(s):
    return ' '.join(s.split())


def parse(path):
    text = strip(Path(path).read_text())
    named = {m.group(1): m.group(0) for m in re.finditer(r'\bproperty\s+(\w+)\b.*?\bendproperty\b', text, re.S)}
    stmts = {}
    for m in re.finditer(r'^\s*(\w+)\s*:\s*(assert|assume)\s+property\b', text, re.M):
        body = statement(text, m.start(1))
        ref = re.match(r'\w+\s*:\s*\w+\s+property\s*\(\s*(\w+)\s*\)\s*;', norm(body))
        full = norm(body) + (' ' + norm(named[ref.group(1)]) if ref and ref.group(1) in named else '')
        stmts[m.group(1)] = (m.group(2), full)
    asserts = {k: v for k, (kind, v) in stmts.items() if kind == 'assert'}
    assumes = {k: v for k, (kind, v) in stmts.items() if kind == 'assume'}
    return asserts, assumes


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    props = list(csv.DictReader(open(KIT / 'freeze/replaces.csv')))
    group_of = {r['new_property']: r['group'] for r in props}
    rows, bad = [], 0
    files = sorted(KIT.glob('inputs/specs/*/*.sv')) + sorted((KIT.parent / 'plena-scaling/specs').glob('*.sv'))
    for f in files:
        kit_asserts, kit_assumes = parse(f)
        rel = os.path.relpath(f, KIT)
        if f.parent.name == 'csr-reset':
            frozen = json.loads(CSR_AUTHORING.read_text())['files']
            want = frozen[str(MAIN / 'benchmark/PLENA_full/spec/csr-reset/plena_csr_reset_spec.sv')]
            same = sha(f) == want
            bad += not same
            for label in kit_asserts:
                rows.append(dict(property=label, kit_file=rel, reference_input=os.path.relpath(CSR_AUTHORING, MAIN.parent),
                                 assertion='same' if same else 'file hash differs', assumptions='same' if same else 'file hash differs'))
            continue
        if f.parent.name == 'specs' and f.parent.parent.name == 'plena-scaling':
            ref = (E / 'manual-rules-1108-v7/nondecoder/inputs/specs' / f.name) if 'matrix' in f.name \
                else (E / 'plena-decode-1109-v8/inputs/specs' / f.name)
            refs = {label: ref for label in kit_asserts}
        else:
            refs = {label: NEW_GROUP_INPUT[group_of[label]] for label in kit_asserts if label in group_of}
        parsed = {}
        for label, ref in refs.items():
            if ref not in parsed:
                parsed[ref] = parse(ref)
            ref_asserts, ref_assumes = parsed[ref]
            a = 'same' if ref_asserts.get(label) == kit_asserts[label] else ('missing in reference' if label not in ref_asserts else 'differs')
            s = 'same' if ref_assumes == kit_assumes else 'differs: ' + ','.join(sorted(set(ref_assumes) ^ set(kit_assumes)) or
                                                                              [k for k in kit_assumes if ref_assumes.get(k) != kit_assumes[k]])
            bad += a != 'same' or s != 'same'
            rows.append(dict(property=label, kit_file=rel, reference_input=os.path.relpath(ref, MAIN), assertion=a, assumptions=s))
    with open(KIT / 'freeze/reference-inputs.csv', 'w', newline='') as out:
        w = csv.DictWriter(out, fieldnames=list(rows[0]), lineterminator='\n')
        w.writeheader()
        w.writerows(rows)
    print(f'reference inputs: {len(rows)} properties compared, {bad} with a difference (freeze/reference-inputs.csv)')
    sys.exit(1 if bad else 0)


if __name__ == '__main__':
    main()
