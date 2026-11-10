#!/usr/bin/env python3
"""Check Coral system source preservation, vocabulary and real-netlist elaboration."""
from pathlib import Path
from collections import Counter
import csv
import re
import pyslang

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / 'experiment/propagation-expansion-20261103/coral'
SPEC = ROOT / 'benchmark/coral-npu/spec/propagation/rvvcore_system_spec.sv'
OLD = ROOT / 'benchmark/coral-npu/spec/rvvcore_spec.sv'
NETLIST = ROOT / 'benchmark/coral-npu/netlist/design.v'


def entries(path):
    text = re.sub(r'/\*.*?\*/|//[^\n]*', '', path.read_text(), flags=re.S)
    matches = re.findall(r'\b([A-Za-z_]\w*)\s*:\s*(assert|assume)\s+property\s*(.*?);', text, flags=re.S)
    return [(label, role, ' '.join(body.split())) for label, role, body in matches]

old = {label: (role, body) for label, role, body in entries(OLD)}
new = entries(SPEC)
labels = [r[0] for r in new]
assert len(labels) == len(set(labels)), 'duplicate labels'
bodies = [(role, body) for _, role, body in new]
assert len(bodies) == len(set(bodies)), 'duplicate property bodies'
with (ROOT / 'experiment/benchmark-adjustment-1103/coral-top-vocabulary.csv').open() as f:
    selected = list(csv.DictReader(f))
assert Counter(r['role'] for r in selected) == {'assert': 63, 'assume': 50}
current = {label: (role, body) for label, role, body in new}
for row in selected:
    label = row['label']
    assert old[label] == (row['role'], row['body']) == current[label], label
with (OUT / 'new-requirements.csv').open() as f:
    requirements = list(csv.DictReader(f))
assert set(labels) == {r['label'] for r in selected + requirements}
for row in requirements:
    assert current[row['label']] == (row['role'], '(' + ' '.join(row['body'].split()) + ')')
clean = re.sub(r'/\*.*?\*/|//[^\n]*', '', SPEC.read_text(), flags=re.S)
assert not re.search(r'\bu_dut\s*\.', clean), 'hierarchical DUT reference'
assert not re.search(r'\b(?:assign|function|task)\b', clean), 'unreviewed helper'

reports = []
for top, spec in [('rvvcore_system_spec', SPEC), ('decode_ari_spec', ROOT / 'benchmark/coral-npu/spec/decode_ari_spec.sv')]:
    d = pyslang.Driver(); d.addStandardArgs()
    args = f'--timescale=1ns/1ps --single-unit --allow-use-before-declare --allow-dup-initial-drivers --top {top} {NETLIST} {spec}'
    assert d.parseCommandLine(args) and d.processOptions() and d.parseAllSources()
    compilation = d.createCompilation()
    errors = [x for x in compilation.getAllDiagnostics() if x.isError()]
    message = pyslang.DiagnosticEngine.reportAll(d.sourceManager, errors)
    reports.append(f'{top}: {len(errors)} elaboration errors\n' + (message or ''))
    assert not errors, message
counts = Counter(role for _, role, _ in new)
reports.append(f"system: {counts['assert']} assertions, {counts['assume']} assumptions; preserved 63 assertions and 50 assumptions; {len(requirements)} additions; no repeated labels or bodies; no hierarchical references or helpers\n")
(OUT / 'source-check.txt').write_text('\n'.join(reports))
print('\n'.join(reports))
