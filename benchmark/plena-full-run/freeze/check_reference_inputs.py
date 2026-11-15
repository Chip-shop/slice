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



def group_input(group):
    """The input of the craftm run of a group of the 51 rewrites (group names as in all-results.csv)."""
    if group == 'G1':
        return E / 'plena-chip-scalar-bugs-1115/inputs/source.sv'
    return E / 'plena-chip-level-1115' / group / 'inputs/source.sv'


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
    props = list(csv.DictReader(open(KIT / 'properties.csv')))
    rows, bad, cache = [], 0, {}

    def parsed(path):
        if path not in cache:
            cache[path] = parse(path)
        return cache[path]

    csr_frozen = json.loads(CSR_AUTHORING.read_text())['files'][str(MAIN / 'benchmark/PLENA_full/spec/csr-reset/plena_csr_reset_spec.sv')]
    for p in props:
        kit_file = KIT.parent.parent / p['spec_file']
        label = p['property']
        if p['family'] == 'system-state':
            same = sha(kit_file) == csr_frozen
            bad += not same
            rows.append(dict(property=p['source_entry'], kit_file=os.path.relpath(kit_file, KIT),
                             reference_input=os.path.relpath(CSR_AUTHORING, MAIN.parent),
                             assertion='same' if same else 'file hash differs', assumptions='same' if same else 'file hash differs'))
            continue
        if p['origin'] == 'new':
            ref = group_input(p['spec_id'])
        elif p['family'] == 'matrix':
            ref = E / 'manual-rules-1108-v7/nondecoder/inputs/specs' / kit_file.name
        else:
            ref = E / 'plena-decode-1109-v8/inputs/specs' / kit_file.name
        ka, ks = parsed(kit_file)
        ra, rs = parsed(ref)
        a = 'same' if ra.get(label) == ka.get(label) and label in ka else ('missing in reference' if label not in ra else 'differs')
        diff = sorted(set(rs) ^ set(ks)) or [k for k in ks if rs.get(k) != ks[k]]
        s_ = 'same' if not diff else 'differs: ' + ','.join(diff)
        bad += a != 'same' or s_ != 'same'
        rows.append(dict(property=p['source_entry'], kit_file=os.path.relpath(kit_file, KIT),
                         reference_input=os.path.relpath(ref, MAIN), assertion=a, assumptions=s_))
    with open(KIT / 'freeze/reference-inputs.csv', 'w', newline='') as out:
        w = csv.DictWriter(out, fieldnames=list(rows[0]), lineterminator='\n')
        w.writeheader()
        w.writerows(rows)
    print(f'reference inputs: {len(rows)} properties compared, {bad} with a difference (freeze/reference-inputs.csv)')
    sys.exit(1 if bad else 0)


if __name__ == '__main__':
    main()
