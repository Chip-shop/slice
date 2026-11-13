#!/usr/bin/env python3
"""Expand complete decoder and vector MAC catalogs before running transport.

This is a development-time author, not the ConsFlow lowerer. Contexts repeat
requirements deliberately; rules.csv records canonical identities separately.
"""
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path.insert(0, str(ROOT / 'test/tools'))
from spec_authoring import Corpus, Netlist, identifiers, properties

net = Netlist(ROOT / 'benchmark/coral-npu/netlist/design.v')
corpus = Corpus(HERE, net)
components = HERE.parent / 'propagation'
environment = HERE.parent / 'assumption-propagation'
DU = 'rvv_backend_decode_unit$RvvCore.backend.u_decode_de1.DECODE_UNIT[0].u_decode_unit'
DE = 'rvv_backend_decode$RvvCore.backend.u_decode_de1'
BE = 'rvv_backend$RvvCore.backend'
MM = 'rvv_backend_mulmac$RvvCore.backend.u_mulmac'
COMMON = ['!inst[29]', "inst[28:21] == 8'd1", "inst[20:14] == 7'd0", "inst[5:0] == 6'd0"]
WIDTH_OPS = {'vadd', 'vsub', 'vrsub', 'vminu', 'vmin', 'vmaxu', 'vmax',
             'vand', 'vor', 'vxor', 'vsll', 'vsrl', 'vsra', 'vsaddu', 'vsadd',
             'vssubu', 'vssub', 'vaaddu', 'vaadd', 'vasubu', 'vasub'}


def shift(text, source, target, offset):
    def select(m):
        a, op, b = m.groups()
        if not op:
            return f'{target}[{int(a) + offset}]'
        if op.strip() == '+:':
            return f'{target}[{int(a) + offset} +: {b}]'
        return f'{target}[{int(a) + offset}:{int(b) + offset}]'
    return re.sub(r'(?<![\w.])' + re.escape(source) + r'\[(\d+)(?:\s*(:|\+:)\s*(\d+))?\]', select, text)


catalog = []
for unit in ('ari', 'lsu'):
    path = components / f'coral_{unit}_spec.sv'
    for label, role, body in properties(path):
        assert role == 'assert'
        origin = str(path.relative_to(ROOT)) + '#' + label
        family = ('arithmetic' if unit == 'ari' else 'memory') + '-'
        family += 'accept' if label.startswith('rvv_rules_accept') else 'field' if 'map_' in label else 'control-reject'
        # A component-local rule implicitly belongs to that dispatch domain.
        # At the selected parent output mux, explicitly retain that domain.
        if unit == 'ari' and label in ('rvvcore_decode_zve32x_no_fp_decode', 'rvvcore_decode_masked_vadd_vd_not_v0'):
            body = body.replace('inst_valid && ', "inst_valid && inst[88:87] == 2'b10 && ", 1)
        catalog.append((label, body, unit, family, origin, 'existing-rule'))
        op = label.removeprefix('rvv_rules_accept_').rsplit('_', 1)[0]
        if label.startswith('rvv_rules_accept_') and unit == 'ari' and op in WIDTH_OPS:
            assert body.count("inst[8:6] == 3'd0") == 1
            for sew in (1, 2):
                catalog.append((label + f'_e{8 << sew}', body.replace("inst[8:6] == 3'd0", f"inst[8:6] == 3'd{sew}"),
                                unit, family, origin, 'existing-expanded-width'))
assert len(catalog) == 753


def at_decode(body, unit, view, slot):
    if view == 'unit-shared':
        return identifiers(body, {'inst_valid': f'u_dut.valid_{unit}',
                                  'lcmd_valid': f'u_dut.lcmd_valid_{unit}', 'lcmd': f'u_dut.lcmd_{unit}'})
    if view == 'unit-ports':
        return body
    inst = 'inst' if view == 'stage-ports' else 'u_dut.inst_cq2de'
    lcmd = 'lcmd' if view == 'stage-ports' else 'u_dut.lcmd_de2lcq'
    valid = 'inst_valid' if view == 'stage-ports' else 'u_dut.inst_valid_cq2de'
    outvalid = 'lcmd_valid' if view == 'stage-ports' else 'u_dut.lcmd_valid_de2lcq'
    body = shift(shift(body, 'inst', inst, 89 * slot), 'lcmd', lcmd, 137 * slot)
    return identifiers(body, {'inst_valid': f'{valid}[{slot}]', 'lcmd_valid': f'{outvalid}[{slot}]'})


for view, module, slots in [('unit-ports', DU, 1), ('unit-shared', DU, 1),
                            ('stage-ports', DE, 2), ('backend-shared', BE, 2)]:
    for profiled in (False, True):
        case = 'coral-sys-dec-' + view + ('-env' if profiled else '')
        corpus.begin(case, module, form=view, environment='vl1-lmul1-vstart0-vill0' if profiled else 'none')
        for slot in range(slots):
            if profiled:
                for unit, guard in [('ari', "inst[88:87] == 2'd2"), ('lsu', "(inst[88:87] == 2'd0 || inst[88:87] == 2'd1)")]:
                    for tag, term in zip(('vtype', 'vl', 'vstart', 'lmul'), COMMON):
                        body = f'@(posedge clk) inst_valid && {guard} |-> {term}'
                        corpus.emit(f'env_{unit}_{tag}_s{slot}', at_decode(body, unit, view, slot),
                                    f'profile-{unit}-{tag}', 'configuration-profile',
                                    'RVV acceptance preconditions factored from the source catalog',
                                    role='assume', instance=f'slot-{slot}')
            for label, body, unit, family, origin, note in catalog:
                if profiled:
                    if not label.startswith('rvv_rules_accept_'):
                        continue
                    for term in COMMON:
                        assert body.count(' && ' + term) == 1, label
                        body = body.replace(' && ' + term, '', 1)
                corpus.emit(label + f'_s{slot}', at_decode(body, unit, view, slot), label,
                            family, origin, instance=f'slot-{slot}',
                            note=note + '; repeated context, not an additional instruction')
        corpus.finish()


# Full 128-bit arithmetic requirements. Preserve the signed casts, saturation,
# rounding and latency of all 27 previously checked formulas, not selected bits.
numeric = [(l, b) for l, r, b in properties(environment / 'coral_assume_mulmac_spec.sv')
           if r == 'assert' and l.startswith('rvv_rules_result_')]
assert len(numeric) == 27
gate = 'u_dut.mac_valid[0] && u_dut.mac_pipe_vld_en[0] && u_dut.mac_pipe_data_en[0]'

for view, module in [('shared', MM), ('ports', MM), ('backend', BE)]:
    corpus.begin('coral-sys-mac-' + view, module, form=view)
    uv = 'uop_valid_rs2ex' if view == 'ports' else '(~u_dut.fifo_almost_empty_rs2mul)'
    ui = 'mac_uop_rs2ex' if view == 'ports' else 'u_dut.uop_rs2mul'
    rv = 'res_valid_ex2rob' if view != 'backend' else 'u_dut.res_valid_mul'
    rr = 'res_ready_rob2ex' if view != 'backend' else 'u_dut.res_ready_mul'
    result = 'res_ex2rob' if view != 'backend' else 'u_dut.res_mul'
    flush = 'trap_flush_rvv' if view != 'backend' else 'u_dut.trap_flush_rvv'
    ready = [f'(!{rv}[{lane}] || {rr}[{lane}])' for lane in (0, 1)]
    def input_valid(lane):
        return f'uop_valid_rs2ex[{lane}]' if view == 'ports' else f'!u_dut.fifo_almost_empty_rs2mul[{lane}]'
    routes = [(0, 0)] if view == 'shared' else [(0, 0), (1, 0), (1, 1)]
    if view == 'shared':
        routes.append((1, 1))
    for lane, packet in routes:
        if view == 'shared':
            dispatch = f'u_dut.mac_valid[{lane}] && u_dut.mac_pipe_vld_en[{lane}] && u_dut.mac_pipe_data_en[{lane}]'
            source = 'u_dut.mac_uop'
        else:
            source = ui
            dispatch = f'{input_valid(packet)} && {ready[lane]}'
            if lane == 1:
                dispatch += ' && ' + (ready[0] if packet == 1 else f'!{ready[0]}')
        for label, body in numeric:
            assert gate in body
            body = body.replace(gate, '(' + dispatch + ')', 1)
            body = shift(body, 'u_dut.mac_uop', source, 406 * packet)
            body = shift(body, 'res_ex2rob', result, 148 * lane)
            body = identifiers(body, {'rstn': 'rst_n', 'res_valid_ex2rob[0]': f'{rv}[{lane}]', 'trap_flush_rvv': flush})
            corpus.emit(f'{label}_l{lane}_p{packet}', body, label, 'vector-mac-result',
                        'benchmark/coral-npu/spec/assumption-propagation/coral_assume_mulmac_spec.sv#' + label,
                        instance=f'lane-{lane}/packet-{packet}', note='Full-vector formula; actual dispatch route; no added assumptions')
    for lane in (0, 1):
        if view == 'shared':
            valid, enable = f'u_dut.mac_valid[{lane}]', f'u_dut.mac_pipe_vld_en[{lane}]'
        else:
            valid = (f'({input_valid(0)} && {ready[0]})' if lane == 0 else
                     f'({ready[1]} && ({ready[0]} ? {input_valid(1)} : {input_valid(0)}))')
            enable = f'({valid} || ({rv}[{lane}] && {rr}[{lane}]))'
        clock = f'@(posedge clk) disable iff (!rst_n || {flush}) '
        rules = [
            ('dispatch', f'{valid} |=> {rv}[{lane}]'),
            ('bubble', f'{enable} && !{valid} |=> !{rv}[{lane}]'),
            ('hold', f'!{enable} |=> $stable({rv}[{lane}])'),
        ]
        for name, body in rules:
            corpus.emit(f'mac_{name}_l{lane}', clock + body, 'mac-control-' + name, 'mac-control',
                        'rvv_backend_mulmac dispatch equations and cdffr valid stage', instance=f'lane-{lane}')
        corpus.emit(f'mac_reset_flush_l{lane}', f'@(posedge clk) (!rst_n || {flush}) |=> !{rv}[{lane}]',
                    'mac-reset-flush', 'mac-control', 'rvv_backend_mac_unit valid stage reset/flush', instance=f'lane-{lane}')
    corpus.finish()

corpus.save()
