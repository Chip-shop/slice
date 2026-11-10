#!/usr/bin/env python3
"""Authoring audit: catalog completeness, live inputs, scope, and bit witnesses.

Reachability in a sequential parent is not established by these input witnesses.
Formal generation and measurement results are intentionally not read here.
"""
import ast
import collections
import csv
import re
from pathlib import Path

from spec_authoring import ROOT, properties

OUT = ROOT / 'experiment/systematic-1103/audit'
OUT.mkdir(parents=True, exist_ok=True)
summary, witnesses = [], []

# Reuse only the independently reviewed field-constraint parser, not its
# top-level corpus walk or either authoring implementation.
source = ROOT / 'test/tools/coral_assumption_spec_check.py'
tree = ast.parse(source.read_text())
functions = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == 'field_condition']
namespace = {'re': re}
exec(compile(ast.Module(body=functions, type_ignores=[]), str(source), 'exec'), namespace)
condition = namespace['field_condition']


def split_boolean(text, operator):
    depth = 0
    for i, char in enumerate(text):
        if char == '(':
            depth += 1
        elif char == ')':
            depth -= 1
        elif depth == 0 and text.startswith(operator, i):
            return text[:i].strip(), text[i+len(operator):].strip()
    return None


def actual_boolean(text, packet, valid):
    """Evaluate the small, explicit profile grammar; unknown syntax fails."""
    text = text.strip()
    while text.startswith('(') and text.endswith(')'):
        depth = 0
        for i, char in enumerate(text):
            depth += (char == '(') - (char == ')')
            if depth == 0:
                break
        if i != len(text)-1:
            break
        text = text[1:-1].strip()
    for op in ('||', '&&'):
        parts = split_boolean(text, op)
        if parts:
            a, b = (actual_boolean(p, packet, valid) for p in parts)
            return (a or b) if op == '||' else (a and b)
    if text == 'inst_valid':
        return bool(valid & 1)
    m = re.fullmatch(r'inst_valid\[(\d+)\]', text)
    if m:
        return bool(valid & (1 << int(m[1])))
    if text in ('valid_ari', 'valid_lsu'):
        kind = (packet >> 87) & 3
        return bool(valid & 1) and (kind == 2 if text == 'valid_ari' else kind in (0, 1))
    mask, value = condition(text)
    return packet & mask == value


def profile_expression(body):
    assert body.startswith('@(posedge clk) ')
    body = body.removeprefix('@(posedge clk) ')
    body = body.replace('u_dut.inst_cq2de', 'inst').replace('u_dut.inst_valid_cq2de', 'inst_valid')
    return body.replace('u_dut.valid_ari', 'valid_ari').replace('u_dut.valid_lsu', 'valid_lsu')


def apply_profile(mask, value, slot, assumptions):
    base = 89 * slot
    global_mask, packet, valid = mask << base, value << base, 1 << slot
    for assumption in assumptions:
        guard, consequence = profile_expression(assumption).split(' |-> ')
        if actual_boolean(guard, packet, valid):
            m, v = condition(consequence)
            assert not ((packet ^ v) & global_mask & m), (assumption, 'profile excludes input')
            global_mask |= m
            packet = (packet & ~m) | v
    for assumption in assumptions:
        guard, consequence = profile_expression(assumption).split(' |-> ')
        assert not actual_boolean(guard, packet, valid) or actual_boolean(consequence, packet, valid), assumption
    return (packet >> base) & ((1 << 89)-1)


# Controlled checks: read the actual changed value; reject a contradictory
# profile rather than silently reusing the author's expected constants.
_mask, _value = condition("inst[88:87] == 2'd2")
_witness = apply_profile(_mask, _value, 0, ["@(posedge clk) inst_valid |-> inst[28:21] == 8'd2"])
assert (_witness >> 21) & 255 == 2
try:
    apply_profile(_mask, _value, 0, ["@(posedge clk) inst_valid |-> inst[88:87] == 2'd1"])
except AssertionError:
    pass
else:
    raise AssertionError('Contradictory profile was accepted')

for design in ('coral-npu', 'PLENA_full'):
    directory = ROOT / 'benchmark' / design / 'spec/systematic'
    cases = list(csv.DictReader((directory / 'cases.tsv').open(), delimiter='\t'))
    records = list(csv.DictReader((directory / 'rules.csv').open()))
    assert len({c['case_id'] for c in cases}) == len(cases)
    assert len({(r['case_id'], r['label']) for r in records}) == len(records)
    for c in cases:
        entries = properties(ROOT / c['spec'])
        labels = {l: (role, body) for l, role, body in entries}
        rows = [r for r in records if r['case_id'] == c['case_id']]
        included = [r for r in rows if r['included'] == '1']
        assert set(labels) == {r['label'] for r in included}, c['case_id']
        assert len({(role, body) for _, role, body in entries}) == len(entries), c['case_id']
        for r in rows:
            assert all(r[k] for k in ('requirement', 'family', 'origin', 'dut', 'form', 'environment'))
            if r['included'] == '0':
                assert r['alias_of'] in labels
            else:
                assert labels[r['label']][0] == r['role']
        na = sum(role == 'assert' for _, role, _ in entries)
        nm = sum(role == 'assume' for _, role, _ in entries)
        assert na == int(c['asserts']) and nm == int(c['assumes'])
        summary.append(dict(case=c['case_id'], assertions=na, assumptions=nm,
                            requirement_ids=len({r['requirement'] for r in included if r['role'] == 'assert'}),
                            identical_aliases=len(rows)-len(included), status='pass'))
        if not c['case_id'].startswith('coral-sys-dec-'):
            continue
        assumptions = [b for _, role, b in entries if role == 'assume']
        for r in included:
            if r['role'] != 'assert' or not r['label'].startswith('rvv_rules_accept_'):
                continue
            label = r['label']
            body = labels[label][1]
            slot = int(r['instance'].removeprefix('slot-'))
            # Read the actual source expression and undo just the documented
            # packet position, independently of the author's reindex routine.
            base = 89 * slot
            def field(m):
                high, low = int(m[1]) - base, int(m[2] or m[1]) - base
                assert 0 <= low <= high < 89, label
                return 'inst[' + str(high) + (':' + str(low) if m[2] else '') + ']'
            before = body.split(' |-> ', 1)[0].removeprefix('@(posedge clk) ')
            before = re.sub(r'(?:u_dut\.inst_cq2de|inst)\[(\d+)(?::(\d+))?\]', field, before)
            before = re.sub(r'u_dut\.valid_(?:ari|lsu)|u_dut\.inst_valid_cq2de\[\d+\]|inst_valid\[\d+\]', 'inst_valid', before)
            terms = before.split(' && ')
            mask = value = 0
            for term in terms:
                m, v = condition(term)
                assert not ((value ^ v) & mask & m), (label, term, 'contradictory input constraints')
                mask |= m
                value |= v
            # Use the actual assumptions, not a hard-coded copy of the profile.
            # Other slots are idle in this concrete interface witness.
            value = apply_profile(mask, value, slot, assumptions)
            assert all(value & condition(t)[0] == condition(t)[1] for t in terms)
            witnesses.append(dict(case=c['case_id'], label=label, slot=slot, inst_hex=f'{value:023x}',
                                  parent_reachability='not-claimed', status='nonempty-interface-input'))

for name, rows in [('catalog.csv', summary), ('decode-witnesses.csv', witnesses)]:
    with (OUT / name).open('w', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator='\n')
        writer.writeheader()
        writer.writerows(rows)
print(f'{len(summary)} catalogs, {sum(r["assertions"] for r in summary)} assertions, '
      f'{sum(r["assumptions"] for r in summary)} assumptions, {len(witnesses)} input witnesses: passed')
