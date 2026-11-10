#!/usr/bin/env python3
"""Check the authored environment study against old clauses and real RTL.

No solver verdict is asserted here. Decoder input witnesses establish that
each antecedent is nonempty under A and the real parent dispatch equations.
"""
import collections
import csv
import re
from pathlib import Path

import pyslang
from source_scope_check import check_source_scope

ROOT = Path(__file__).resolve().parents[2]
HERE = ROOT / 'benchmark/coral-npu/spec/assumption-propagation'
OUT = ROOT / 'experiment/coral-source-scope-20261103'
OUT.mkdir(parents=True, exist_ok=True)


def clean(text):
    return re.sub(r'/\*.*?\*/|//[^\n]*', '', text, flags=re.S)


def statements(text):
    es = re.findall(r'\b(\w+)\s*:\s*(assert|assume)\s+property\s*(.*?);', clean(text), re.S)
    assert len(es) == len({label for label, _, _ in es}), 'duplicate label'
    return {label: (role, ' '.join(body.split())) for label, role, body in es}


def antecedent(body):
    assert body.startswith('(@(posedge clk) ') and body.endswith(' |-> lcmd_valid)'), body
    return body[len('(@(posedge clk) '):-len(' |-> lcmd_valid)')].split(' && ')


def field_condition(term):
    """Parse the actual clauses independently into integer mask/value pairs."""
    if term == 'inst_valid':
        return 0, 0
    m = re.fullmatch(r"inst\[(\d+):(\d+)\] == (\d+)'([bdh])([0-9a-f]+)", term)
    if m:
        high, low, width = map(int, m.group(1, 2, 3))
        assert width == high - low + 1
        value = int(m[5], {'b': 2, 'd': 10, 'h': 16}[m[4]])
        assert 0 <= value < 1 << width
        return ((1 << width) - 1) << low, value << low
    m = re.fullmatch(r"inst\[(\d+)\] == 1'b([01])", term)
    if m:
        return 1 << int(m[1]), int(m[2]) << int(m[1])
    m = re.fullmatch(r'(!?)inst\[(\d+)\]', term)
    if m:
        return 1 << int(m[2]), (0 if m[1] else 1) << int(m[2])
    raise AssertionError('Unreviewed antecedent grammar: ' + term)


with (HERE / 'cases.tsv').open() as f:
    cases = list(csv.DictReader(f, delimiter='\t'))
with (HERE / 'clauses.csv').open() as f:
    provenance = list(csv.DictReader(f))
source = (ROOT / 'benchmark/coral-npu/spec/rvvcore_spec.sv').read_text()
original = statements(source)
net = (ROOT / cases[0]['design']).read_text()
start = net.index('module \\rvv_backend_mulmac$RvvCore.backend.u_mulmac ')
parent_mac = net[start:net.index('\nendmodule', start)]
start = net.index('module \\rvv_backend_mac_unit$RvvCore.backend.u_mulmac.INST_MAC[0].u_mac ')
child_mac = net[start:net.index('\nendmodule', start)]
binding = re.search(r'\\INST_MAC\[0\]\.u_mac\s*\((.*?)\);', parent_mac, re.S)[1]
ports = dict(re.findall(r'\.(\w+)\(([^)]+)\)', binding))
fields = dict(re.findall(r'assign (\w+) = rs2mac_uop_data(\[\d+:\d+\]);', child_mac))


def actual_parent_name(match):
    name, select = match.groups()
    if name in fields:
        # The parent's lane-zero packet is connected without an offset.
        assert ports['rs2mac_uop_data'] == 'mac_uop[405:0]'
        result = 'mac_uop' + fields[name]
    else:
        result = ports[name]
    if select:
        bus = re.fullmatch(r'(\w+)\[(\d+):(\d+)\]', result)
        assert bus and bus[3] == '0', result
        result = bus[1] + select
    if result.startswith(('mac_pipe_', 'mac_valid', 'mac_uop')):
        result = 'u_dut.' + result
    return result.replace('rst_n', 'rstn')


texts = {c['case_id']: (ROOT / c['spec']).read_text() for c in cases}
tables = {k: statements(v) for k, v in texts.items()}
assert len(cases) == 2
assert {(r['case_id'], r['label']) for r in provenance} == {
    (case, label) for case, es in tables.items() for label in es}
assert len(provenance) == sum(map(len, tables.values()))
for row in provenance:
    assert tables[row['case_id']][row['label']] == (row['role'], row['body'])
    assert row['origin'] and row['note'] and row['authored_scope']
for label, (role, body) in tables['coral-mulmac-env'].items():
    if role == 'assert' and label in original:
        # Numerical expansion is checked independently by
        # coral_mac_reference_check.py against the old SV functions and
        # the actual RTL packet layout, not the author's field table.
        assert body.startswith('(@(posedge clk) disable iff (!rstn || trap_flush_rvv) ')
        assert '|=> res_valid_ex2rob[0] && res_ex2rob[144:17]==$past(' in body
        before = original[label][1].split('$past(', 1)[0]
        before = re.sub(r'u_dut\.backend\.u_mulmac\.\\INST_MAC\[0\]\.u_mac\s*\.\s*(\w+)(\[\d+:\d+\])?', actual_parent_name, before)
        assert before == body.split('$past(', 1)[0], 'changed reset, guard, timing or result: ' + label
        assert body.endswith('))') and 'cf_reference_' not in body
    elif role == 'assume':
        assert not re.search(r'\b(mac2rob|rs2mac)', body), 'child port used in high A'
    else:
        assert label in {'coral_mac_dispatch_produces_valid', 'coral_mac_bubble_clears_valid',
                         'coral_mac_stall_retains_valid'}
control_bodies = {
    'coral_mac_dispatch_produces_valid': 'u_dut.mac_valid[0] |=> res_valid_ex2rob[0]',
    'coral_mac_bubble_clears_valid': 'u_dut.mac_pipe_vld_en[0] && !u_dut.mac_valid[0] |=> !res_valid_ex2rob[0]',
    'coral_mac_stall_retains_valid': '!u_dut.mac_pipe_vld_en[0] |=> $stable(res_valid_ex2rob[0])',
}
for label, expression in control_bodies.items():
    assert tables['coral-mulmac-env'][label] == ('assert',
        '(@(posedge clk) disable iff (!rstn || trap_flush_rvv) ' + expression + ')')

decode = tables['coral-decode-env']
common = ['!inst[29]', "inst[28:21] == 8'd1", "inst[20:14] == 7'd0", "inst[5:0] == 6'd0"]
assert {b for role, b in decode.values() if role == 'assume'} == {
    '(@(posedge clk) u_dut.valid_' + kind + ' |-> ' + t + ')'
    for kind in ('ari', 'lsu') for t in common}
old_accept = {}
for kind in ('ari', 'lsu'):
    for label, (role, body) in statements((HERE.parent / f'propagation/coral_{kind}_spec.sv').read_text()).items():
        if role == 'assert' and label.startswith('rvv_rules_accept_'):
            old_accept[label] = kind, body
assert len(old_accept) == 436
width_ops = {'vadd', 'vsub', 'vrsub', 'vminu', 'vmin', 'vmaxu', 'vmax', 'vand', 'vor', 'vxor',
             'vsll', 'vsrl', 'vsra', 'vsaddu', 'vsadd', 'vssubu', 'vssub', 'vaaddu', 'vaadd', 'vasubu', 'vasub'}
new_count = 0
witnesses = []
for row in provenance:
    if row['case_id'] != 'coral-decode-env' or row['role'] != 'assert':
        continue
    origin = row['origin'].split('#')[1]
    kind, before = old_accept[origin]
    after = row['body'].replace('u_dut.valid_' + kind, 'inst_valid').replace(
        'u_dut.lcmd_valid_' + kind, 'lcmd_valid')
    assert 'u_dut' not in after, 'unexpected source interface'
    before_terms, after_terms = antecedent(before), antecedent(after)
    expected = [t for t in before_terms if t not in common]
    assert all(before_terms.count(t) == 1 for t in common)
    if row['status'] == 'new-width-instance':
        new_count += 1
        op = origin.removeprefix('rvv_rules_accept_').rsplit('_', 1)[0]
        assert kind == 'ari' and op in width_ops
        sew = {'16': 1, '32': 2}[row['label'].rsplit('_e', 1)[1]]
        expected = [t.replace("inst[8:6] == 3'd0", f"inst[8:6] == 3'd{sew}") for t in expected]
    else:
        assert row['status'] == 'factored-existing'
    assert expected == after_terms, row['label']
    # Each antecedent includes child valid. The actual parent dispatch
    # equals that valid, so its four conditional assumptions imply C here;
    # when child valid is false both old and new implications are vacuous.
    assert 'inst_valid' in after_terms
    mask = value = 0
    for term in common + after_terms:
        m, v = field_condition(term)
        assert ((value ^ v) & mask & m) == 0, (row['label'], term, 'unsatisfiable antecedent')
        mask |= m
        value |= v
    assert all(value & field_condition(t)[0] == field_condition(t)[1] for t in common + after_terms)
    major = value >> 87 & 3
    assert major == 2 if kind == 'ari' else major in (0, 1)
    witnesses.append(dict(label=row['label'], parent_inst_valid=1, inst_hex=f'{value:023x}',
                          target='u_' + kind + '_decode', child_inst_valid=1,
                          all_four_assumptions=True, antecedent=True))
assert new_count == 102 and len(witnesses) == 538
# A packet that violates C is allowed while idle. With a valid packet, the
# actual major-opcode dispatch selects the four corresponding constraints.
idle_packet = (1 << 89) - 1
assert any(idle_packet & field_condition(t)[0] != field_condition(t)[1] for t in common)
for major in range(4):
    inst_valid = False
    valid_ari = inst_valid and major == 2
    valid_lsu = inst_valid and major in (0, 1)
    assert not valid_ari and not valid_lsu
start = net.index('module \\rvv_backend_decode_unit$RvvCore.backend.u_decode_de1.DECODE_UNIT[0].u_decode_unit ')
block = net[start:net.index('\nendmodule', start)]
for fragment in ('assign _01_ = inst_valid & _05_;', "assign _05_ = inst[88:87] == 2'h2;",
                 'assign valid_ari = _01_;', 'assign _00_ = ! inst[88:87];',
                 "assign _02_ = inst[88:87] == 2'h1;", 'assign _03_ = _00_ | _02_;',
                 'assign _04_ = inst_valid & _03_;', 'assign valid_lsu = _04_;',
                 '.inst_valid(valid_ari)', '.inst_valid(valid_lsu)', '.inst(inst)'):
    assert fragment in block, 'parent dispatch relation changed: ' + fragment
start = net.index('module \\rvv_backend_mulmac$RvvCore.backend.u_mulmac ')
block = net[start:net.index('\nendmodule', start)]
for fragment in ('assign mac_pipe_data_en = mac_valid;', 'assign _01_ = mac_valid | _03_;',
                 'assign _03_ = res_valid_ex2rob & res_ready_rob2ex;', 'assign mac_pipe_vld_en = _01_;',
                 '.mac_pipe_data_en(mac_pipe_data_en[0])', '.mac_pipe_vld_en(mac_pipe_vld_en[0])',
                 '.rs2mac_uop_valid(mac_valid[0])'):
    assert fragment in block, 'parent control relation changed: ' + fragment
start = net.index('module \\rvv_backend_mac_unit$RvvCore.backend.u_mulmac.INST_MAC[0].u_mac ')
block = net[start:net.index('\nendmodule', start)]
for fragment in ('.c(trap_flush_rvv)', '.d(rs2mac_uop_valid)', '.e(mac_pipe_vld_en)',
                 '.q(rs2mac_uop_valid_d1)', '.rst_n(rst_n)',
                 'assign mac2rob_uop_valid = rs2mac_uop_valid_d1;'):
    assert fragment in block, fragment
with (OUT / 'decoder-input-witnesses.csv').open('w', newline='') as f:
    writer = csv.DictWriter(f, fieldnames=list(witnesses[0]))
    writer.writeheader()
    writer.writerows(witnesses)

log = []
for case in cases:
    es = tables[case['case_id']]
    counts = collections.Counter(role for role, _ in es.values())
    assert (counts['assert'], counts['assume']) == (int(case['asserts']), int(case['assumes']))
    assert len(es) == len(set(es.values())), 'duplicate statement under a second label'
    driver = pyslang.Driver()
    driver.addStandardArgs()
    args = f"--timescale=1ns/1ps --single-unit --allow-use-before-declare --allow-dup-initial-drivers --top {case['top']} {ROOT/case['design']} {ROOT/case['spec']}"
    assert driver.parseCommandLine(args) and driver.processOptions() and driver.parseAllSources()
    comp = driver.createCompilation()
    errors = [d for d in comp.getAllDiagnostics() if d.isError()]
    if errors:
        print(pyslang.DiagnosticEngine.reportAll(driver.sourceManager, errors))
        raise SystemExit(1)
    references = check_source_scope(comp, driver.sourceManager, ROOT/case['spec'], case['top'])
    assert references, 'expected actual top shared-bus references'
    log.append(f"{case['case_id']}: {counts['assert']} P / {counts['assume']} A; real-netlist elaboration: 0 errors")
log += ['436 common-precondition equivalences checked; 102 additional SEW instances checked.',
        '538/538 input antecedents nonempty under all four assumptions and actual parent dispatch.',
        'Eight parent assumptions are dispatch-guarded; idle packets remain unconstrained.',
        'Source A/P and all helpers contain no references below the selected DUT.',
        'The old 802-property core entry is withdrawn. This check establishes no DUT proof verdict.']
(OUT / 'source-check.txt').write_text('\n'.join(log) + '\n')
print('\n'.join(log))
