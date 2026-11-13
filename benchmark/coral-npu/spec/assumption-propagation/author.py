#!/usr/bin/env python3
"""Author properties on the selected DUT's own interfaces; no solver calls.

This is a development-time specification generator, not the runtime lowerer.
Original requirements remain in their existing files. See README.md for scope.
"""
import csv
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
OLD = ROOT / 'benchmark/coral-npu/spec/rvvcore_spec.sv'
COMPONENTS = HERE.parent / 'propagation'
DESIGN = ROOT / 'benchmark/coral-npu/netlist/design.v'
SOURCE = OLD.read_text()
NET = DESIGN.read_text()
ENTRY = re.compile(r'\b(\w+)\s*:\s*(assert|assume)\s+property\s*(.*?);', re.S)


def clean(text):
    return re.sub(r'/\*.*?\*/|//[^\n]*', '', text, flags=re.S)


def entries(text):
    return {label: (role, body) for label, role, body in ENTRY.findall(clean(text))}


def wrapper(top, module):
    match = re.search(r'^module \\' + re.escape(module) + r'\s*\(([^;]+)\);', NET, re.M)
    assert match, module
    block = NET[match.end():NET.index('\nendmodule', match.end())]
    ports = [p.strip() for p in match[1].split(',')]
    decl = {n: (d, w.strip()) for d, w, n in re.findall(
        r'^  (input|output|inout)\s+(\[[^]]+\]\s+)?(\w+)\s*;', block, re.M)}
    assert set(ports) == set(decl)
    args = [] if 'clk' in ports else ['input logic clk']
    for name in ports:
        direction, width = decl[name]
        local = 'rstn' if name == 'rst_n' else name
        args.append(f'{direction} logic {width} {local}'.replace('  ', ' '))
    return ['// Authored by author.py. Source A/P use this DUT\'s own ports/shared buses only.',
            f'module {top}(' + ', '.join(args) + ');',
            f'  \\{module}  u_dut (',
            ',\n'.join(f'    .{p}({"rstn" if p == "rst_n" else p})' for p in ports) + ');']


rows, manifest = [], []


def record(case, label, role, family, status, origin, scope, body, note):
    rows.append(dict(case_id=case, label=label, role=role, family=family,
                     status=status, origin=origin, authored_scope=scope,
                     body=' '.join(body.split()), note=note))


def save(case, top, lines, scope):
    text = '\n'.join(lines) if isinstance(lines, list) else lines
    path = HERE / f'{top}.sv'
    path.write_text(text.rstrip() + '\n')
    es = entries(text)
    manifest.append([case, top, str(path.relative_to(ROOT)),
                     str(DESIGN.relative_to(ROOT)), '-', '-', scope,
                     sum(r == 'assert' for r, _ in es.values()),
                     sum(r == 'assume' for r, _ in es.values())])


# The previous 802-property core case explicitly named internal modules and
# has been withdrawn. The existing coral-system case remains the core entry.
old_entries = entries(SOURCE)


# These four terms were present in every one of the 436 old acceptance rules.
# Moving them into the shared parent environment changes neither A & P nor
# the accepted opcode samples. No output signal is used in an assumption.
COMMON = ['!inst[29]', "inst[28:21] == 8'd1", "inst[20:14] == 7'd0", "inst[5:0] == 6'd0"]
DECODE = 'rvv_backend_decode_unit$RvvCore.backend.u_decode_de1.DECODE_UNIT[0].u_decode_unit'
lines = wrapper('coral_assume_decode_spec', DECODE)
assumptions = [
    ('valid_vtype', COMMON[0], 'valid vtype (vill=0)'),
    ('one_element', COMMON[1], 'single active element (VL=1)'),
    ('start_zero', COMMON[2], 'start at element zero (vstart=0)'),
    ('unit_groups', COMMON[3], 'architectural LMUL=1 and effective group=1'),
]
for kind in ('ari', 'lsu'):
    for label, term, meaning in assumptions:
        label = 'coral_env_' + kind + '_' + label
        body = f'(@(posedge clk) u_dut.valid_{kind} |-> {term})'
        lines += [f'  // Workload profile on the parent dispatch interface: {meaning}; idle packets unconstrained.',
                  f'  {label}: assume property {body};']
        record('coral-decode-env', label, 'assume', 'configuration-profile', 'factored-precondition',
               'propagation/coral_{ari,lsu}_spec.sv: all 436 accept rules', 'decode-shared-dispatch', body,
               meaning + '; required only when the parent dispatches to this child.')

# Ordinary integer operations with no widening/narrowing/extension. The form
# and operand restrictions come from the existing RVV-v1.0-derived clauses.
WIDTH_OPS = {'vadd', 'vsub', 'vrsub', 'vminu', 'vmin', 'vmaxu', 'vmax',
             'vand', 'vor', 'vxor', 'vsll', 'vsrl', 'vsra', 'vsaddu', 'vsadd',
             'vssubu', 'vssub', 'vaaddu', 'vaadd', 'vasubu', 'vasub'}
width_templates = []
for kind in ('ari', 'lsu'):
    original_path = COMPONENTS / f'coral_{kind}_spec.sv'
    for label, (role, original) in entries(original_path.read_text()).items():
        if role != 'assert' or not label.startswith('rvv_rules_accept_'):
            continue
        prefix = '(@(posedge clk) '
        assert original.startswith(prefix) and original.endswith(' |-> lcmd_valid)')
        terms = original[len(prefix):-len(' |-> lcmd_valid)')].split(' && ')
        assert all(terms.count(c) == 1 for c in COMMON)
        local_terms = [t for t in terms if t not in COMMON]
        body = prefix + ' && '.join(local_terms) + ' |-> lcmd_valid)'
        # These are real shared wires declared by DECODE itself. Do not add
        # aliases to child signals or prescribe the lowerer's target instance.
        interface = {'inst_valid': f'u_dut.valid_{kind}', 'inst': 'inst',
                     'lcmd_valid': f'u_dut.lcmd_valid_{kind}'}
        body = re.sub(r'\b(inst_valid|inst|lcmd_valid)\b',
                      lambda m: interface[m[1]], body)
        new_label = label.replace('rvv_rules_accept_', 'coral_local_accept_', 1)
        lines += [f'  // Existing acceptance requirement: {label}; four shared preconditions now above.',
                  f'  {new_label}: assert property {body};']
        record('coral-decode-env', new_label, role, 'arithmetic-acceptance' if kind == 'ari' else 'memory-acceptance',
               'factored-existing', str(original_path.relative_to(ROOT)) + '#' + label,
               'decode-shared-interface', body,
               'Real parent wires; under the four source assumptions, exactly the original implication.')
        op = label.removeprefix('rvv_rules_accept_').rsplit('_', 1)[0]
        if kind == 'ari' and op in WIDTH_OPS:
            assert body.count("inst[8:6] == 3'd0") == 1
            width_templates.append((new_label, op, body, original_path, label))
for label, op, body, path, origin in width_templates:
    for sew in (1, 2):
        new_label = label + f'_e{8 << sew}'
        expanded = body.replace("inst[8:6] == 3'd0", f"inst[8:6] == 3'd{sew}")
        lines += [f'  // RVV v1.0 {op}: same instruction/form at SEW={8 << sew}, ELEN=32; no width-changing operation.',
                  f'  {new_label}: assert property {expanded};']
        record('coral-decode-env', new_label, 'assert', 'arithmetic-sew-extension',
               'new-width-instance', str(path.relative_to(ROOT)) + '#' + origin,
               'decode-shared-interface', expanded,
               f'Existing instruction/form template, new SEW={8 << sew} parameter; not a new opcode or chip.')
lines.append('endmodule')
save('coral-decode-env', 'coral_assume_decode_spec', lines, 'subsystem')


# Actual parent guarantees and requirements over lane-0 shared buses.
MULMAC = 'rvv_backend_mulmac$RvvCore.backend.u_mulmac'
lines = wrapper('coral_assume_mulmac_spec', MULMAC)
refs = '\n'.join(line for line in SOURCE.splitlines()
                 if re.match(r'\s*wire \[127:0\] cf_reference_[345] =', line))
reference_exprs = dict(re.findall(r'wire \[127:0\] (cf_reference_[345]) = (.*);',
                                 refs.replace('u_dut.backend.u_mulmac.', 'u_dut.')))


def mac_reference(operation, width, prefix):
    """Expand the existing reference's selected opcode, with identical 64-bit math.

    Assertions do not admit function calls in the current frontend. These are
    pure expressions over the same MAC inputs, not new RTL or helper state.
    A separate simulation check compares all 27 expressions to the old funcs.
    """
    elems = []
    form = prefix + 'mac_uop_funct3'
    for i in reversed(range(128 // width)):
        a = f'{prefix}mac_uop_vs2_data[{i * width} +: {width}]'
        v = f'{prefix}mac_uop_vs1_data[{i * width} +: {width}]'
        s = f'{prefix}mac_uop_vs1_data[{width - 1}:0]'
        d = f'{prefix}mac_uop_vs3_data[{i * width} +: {width}]'
        vector = f'({form} == 3\'d0 || {form} == 3\'d2)'
        z = lambda x: f"{{{64 - width}'d0, {x}}}"
        # Explicit signed casts preserve the old signed 64-bit temporaries.
        sign = lambda x: f"$signed(64'($signed({x})))"
        au, du, sa = z(a), z(d), sign(a)
        bu = f'({vector} ? {z(v)} : {z(s)})'
        sb = f'({vector} ? {sign(v)} : {sign(s)})'
        if operation == 'vmul': value = f'({au} * {bu})'
        elif operation == 'vmulhu': value = f'(({au} * {bu}) >> {width})'
        elif operation == 'vmulhsu': value = f'(({sa} * $signed({bu})) >>> {width})'
        elif operation == 'vmulh': value = f'(({sa} * {sb}) >>> {width})'
        elif operation == 'vmadd': value = f'({bu} * {du} + {au})'
        elif operation == 'vnmsub': value = f'({au} - {bu} * {du})'
        elif operation == 'vmacc': value = f'({au} * {bu} + {du})'
        elif operation == 'vnmsac': value = f'({du} - {au} * {bu})'
        elif operation == 'vsmul':
            product = f'({sa} * {sb})'
            base = f'$unsigned({product} >>> {width - 1})'
            high = f'(($unsigned({product}) >> {width - 2}) & 64\'d1)'
            lower = f'(($unsigned({product}) & 64\'d{(1 << (width - 2)) - 1}) != 0)'
            odd = f'(({base} & 64\'d1) != 0)'
            lost = f'(($unsigned({product}) & 64\'d{(1 << (width - 1)) - 1}) != 0)'
            mode = prefix + 'mac_uop_xrm'
            increment = (f"({mode} == 2'd0 ? {high} : "
                         f"{mode} == 2'd1 ? 64'({high} != 0 && ({lower} || {odd})) : "
                         f"{mode} == 2'd2 ? 64'd0 : 64'(!{odd} && {lost}))")
            rounded = f'({base} + {increment})'
            maximum = (1 << (width - 1)) - 1
            value = f"($signed({rounded}) > 64'sd{maximum} ? 64'sd{maximum} : {rounded})"
        else: raise AssertionError(operation)
        elems.append(f"{width}'({value})")
    return '{' + ', '.join(elems) + '}'


def parent_mac_interface(body):
    """Re-express the legacy rule using the parent's existing packed buses.

    The old scalar names identify the required fields while authoring. The
    emitted SVA contains neither child paths nor aliases hiding such paths.
    Bit ranges are checked independently against the real port connections.
    """
    fields = {
        'mac_top_vs_eew': ('u_dut.mac_uop', 132, 130),
        'mac_uop_funct6': ('u_dut.mac_uop', 402, 397),
        'mac_uop_funct3': ('u_dut.mac_uop', 396, 394),
        'mac_uop_xrm': ('u_dut.mac_uop', 393, 392),
        'mac_uop_vs1_data': ('u_dut.mac_uop', 391, 264),
        'mac_uop_vs2_data': ('u_dut.mac_uop', 261, 134),
        'mac_uop_vs3_data': ('u_dut.mac_uop', 129, 2),
        'mac2rob_uop_data': ('res_ex2rob', 147, 0),
    }
    scalars = {
        'rs2mac_uop_valid': 'u_dut.mac_valid[0]',
        'mac2rob_uop_valid': 'res_valid_ex2rob[0]',
        'mac_pipe_vld_en': 'u_dut.mac_pipe_vld_en[0]',
        'mac_pipe_data_en': 'u_dut.mac_pipe_data_en[0]',
        'rst_n': 'rstn', 'trap_flush_rvv': 'trap_flush_rvv',
    }
    def replace(match):
        name, select = match.groups()
        if name in scalars:
            assert select is None
            return scalars[name]
        bus, high, low = fields[name]
        if select is None:
            return f'{bus}[{high}:{low}]'
        part = re.fullmatch(r'(\d+)\s*(\+:|:)\s*(\d+)', select)
        assert part, select
        a, b = int(part[1]), int(part[3])
        upper, lower = (a + b - 1, a) if part[2] == '+:' else (a, b)
        assert 0 <= lower <= upper <= high - low, (name, select)
        return f'{bus}[{low + upper}:{low + lower}]'
    result = re.sub(r'u_dut\.\\INST_MAC\[0\]\.u_mac\s*\.\s*(\w+)(?:\[([^]]+)\])?', replace, body)
    assert 'INST_MAC' not in result
    return result

controls = [
    ('data_enable_is_dispatch', 'u_dut.mac_pipe_data_en[0] == u_dut.mac_valid[0]',
     'assign mac_pipe_data_en = mac_valid;'),
    ('dispatch_advances_valid', 'u_dut.mac_valid[0] |-> u_dut.mac_pipe_vld_en[0]',
     'mac_pipe_vld_en = mac_valid | (res_valid_ex2rob & res_ready_rob2ex) via _01_/_03_'),
]
for name, expr, origin in controls:
    label = 'coral_env_' + name
    body = '(@(posedge clk) ' + expr + ')'
    lines += ['  // RTL-derived parent guarantee on a shared control connection, not a child-output premise.',
              f'  {label}: assume property {body};']
    record('coral-mulmac-env', label, 'assume', 'parent-control-guarantee', 'rtl-derived',
           MULMAC + ': ' + origin, 'mulmac-shared-control', body,
           'Actual combinational parent guarantee; no claim of an independent ISA axiom.')
mac_labels = {l for l, (r, _) in entries((COMPONENTS / 'coral_mac_spec.sv').read_text()).items() if r == 'assert'}
for label in sorted(mac_labels):
    role, original = old_entries[label]
    body = original.replace('u_dut.backend.u_mulmac.', 'u_dut.')
    operation, width = re.fullmatch(r'rvv_rules_result_(\w+)_e(8|16|32)', label).groups()
    reference = mac_reference(operation, int(width), 'u_dut.\\INST_MAC[0].u_mac .')
    for name, expression in reference_exprs.items():
        body = re.sub(r'\b' + name + r'\b', lambda _: reference, body)
    body = parent_mac_interface(body)
    lines += [f'  // Original numerical rule and pipeline condition: {label}.', f'  {label}: assert property {body};']
    record('coral-mulmac-env', label, role, 'mac-result', 'reused',
           str(OLD.relative_to(ROOT)) + '#' + label, 'mulmac-shared-interface', body,
           'Lane 0 of the real parent buses; unchanged numerical and temporal requirement, with packed fields written explicitly.')
mac = 'u_dut.\\INST_MAC[0].u_mac '
# Distinct pipeline control requirements, not copies of the environment.
# In particular dispatch-to-output-valid needs the parent's enable guarantee.
protocol = [
    ('dispatch_produces_valid', f'{mac}.rs2mac_uop_valid |=> {mac}.mac2rob_uop_valid',
     'A dispatched micro-op produces a valid result tag on the next cycle.'),
    ('bubble_clears_valid', f'{mac}.mac_pipe_vld_en && !{mac}.rs2mac_uop_valid |=> !{mac}.mac2rob_uop_valid',
     'An enabled bubble clears the next-cycle valid tag.'),
    ('stall_retains_valid', f'!{mac}.mac_pipe_vld_en |=> $stable({mac}.mac2rob_uop_valid)',
     'A stalled valid pipeline retains its valid tag.'),
]
for name, expr, meaning in protocol:
    label = 'coral_mac_' + name
    body = f'(@(posedge clk) disable iff (!{mac}.rst_n || {mac}.trap_flush_rvv) {expr})'
    body = parent_mac_interface(body)
    lines += [f'  // RTL-derived pipeline interface requirement: {meaning}', f'  {label}: assert property {body};']
    record('coral-mulmac-env', label, 'assert', 'mac-valid-pipeline', 'new-interface-rule',
           MULMAC + '.INST_MAC[0].u_mac.u_valid_delay: cdffr enable/flush/reset interface',
           'mulmac-shared-interface', body, meaning + ' Free initial state; reset/flush abort matches the old numerical clauses.')
lines.append('endmodule')
save('coral-mulmac-env', 'coral_assume_mulmac_spec', lines, 'subsystem')

with (HERE / 'clauses.csv').open('w', newline='') as f:
    writer = csv.DictWriter(f, fieldnames=list(rows[0]))
    writer.writeheader()
    writer.writerows(rows)
with (HERE / 'cases.tsv').open('w', newline='') as f:
    writer = csv.writer(f, delimiter='\t', lineterminator='\n')
    writer.writerow(['case_id', 'top', 'spec', 'design', 'prelude', 'includes', 'scope', 'asserts', 'assumes'])
    writer.writerows(manifest)
for row in manifest:
    print(f'{row[0]}: {row[-2]} P / {row[-1]} A')
print(f'New SEW instances: {len(width_templates) * 2}; reused/factored requirements are separately labelled.')
