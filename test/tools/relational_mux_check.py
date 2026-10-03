#!/usr/bin/env python3
"""Actual sourced PLENA mux feedback, standard task handoff and refusals.

The fragment is copied from the frozen original specialized netlist cone;
its full equation/provenance history is in the release-gate diagnostic. The
assertions below are test-only encoding discriminators, not architecture P.
"""
import argparse
import copy
import hashlib
import json
import os
from pathlib import Path
import sys
import time

ROOT = Path(__file__).resolve().parents[2]
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT / 'scripts'))
sys.path.insert(0, str(ROOT / 'scripts/experiments'))
import relational_mux as rel
import sby_engine as engine
import evaluation_measurement as measure
from observation_binding import verify_readback, BindingError


def read(path):
    return json.loads(Path(path).read_text())


def write(path, value):
    Path(path).write_text(json.dumps(value, indent=2) + '\n')


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', required=True)
    parser.add_argument('--runtime-root', required=True)
    parser.add_argument('--evidence-bundle', required=True)
    args = parser.parse_args()
    if Path(args.runtime_root).resolve() != ROOT:
        raise SystemExit('runtime root differs from executing checkout')
    out = Path(args.out).resolve()
    out.mkdir(parents=True, exist_ok=False)
    measure.configure(ROOT, Path(args.evidence_bundle).resolve())
    env = os.environ.copy()
    env['OSS_CAD_BIN'] = env.get('OSS_CAD_BIN', str(Path.home() / '.local/oss-cad-suite/bin'))
    env['PATH'] = env['OSS_CAD_BIN'] + ':' + env['PATH']
    fragment = ROOT / 'test/corpora/relational-mux/fragment.v'
    checks = []
    start = time.monotonic()

    def check(ok, name, detail=None):
        checks.append({'name': name, 'passed': bool(ok), 'detail': detail})
        write(out / 'checks.json', checks)
        if not ok:
            raise RuntimeError(name)

    write(out / 'identity.json', {
        'runtime_files': [{'path': str(p), 'sha256': sha(p)} for p in
                          [Path(__file__), ROOT / 'scripts/relational_mux.py',
                           ROOT / 'scripts/sby_engine.py', ROOT / 'scripts/observation_binding.py',
                           ROOT / 'scripts/experiments/evaluation_measurement.py']],
        'fixture': {'path': str(fragment), 'sha256': sha(fragment)},
        'budget': 'five serial tasks,20s/8GiB inside30s/8GiB command; group150s',
        'semantic_scope': 'frozen same-frame two-state netlist relation; test-only target controls'})
    cases = [
        ('reset', 'assume (rst); assert (q == 0);', 'PASS'),
        ('store', "assume (!rst && exe_stage_op[95:93] == 3'h5); assert (q == exe_stage_op[33:2]);", 'PASS'),
        ('wrong', "assume (!rst && exe_stage_op[95:93] == 3'h5 && exe_stage_op[33:2] == 32'h1); assert (q == 0);", 'FAIL'),
        ('undriven', 'assume (rst); assert (q == 0 || free);', 'PASS'),
        ('acyclic', 'assert (q == rst);', 'PASS'),
    ]
    for name, body, expected in cases:
        cell = out / name
        cell.mkdir()
        if name == 'acyclic':
            text = 'module relation_unit(input clk, input rst); wire q = rst; always @* begin ' + body + ' end endmodule\n'
            design = ''
        else:
            text = ('module relation_unit(input clk, input rst, input [113:0] exe_stage_op);\n'
                    'wire [31:0] q; fragment u_dut(.rst(rst),.exe_stage_op(exe_stage_op),.q(q));\n' +
                    ('wire free;\n' if name == 'undriven' else '') +
                    'always @* begin ' + body + ' end\nendmodule\n')
            design = 'read_verilog -formal ' + str(fragment)
        (cell / 'top.v').write_text(text)
        config = engine.write_sby(cell, 'relation_unit', design, ('prove_d5', 'prove', 5), 20)
        record = measure.run(['sby', '-f', '-d', str(cell / 'work'), str(config)], out / (name + '-command'), 30, 8, env)
        cleanup = read(out / (name + '-command.cleanup.json'))
        check(not cleanup['remaining_owned_processes'] and not cleanup['terminated_owned_zombies'] and not cleanup['interruption'], name + ' confirmed cleanup')
        raw = (cell / 'work/status').read_text().strip().split()[0]
        check(raw == expected and not record['outer_stop'], name + ' actual backend verdict', {'status': raw, 'record': record})
        audit = read(cell / 'work/src/veval_relation-audit.json')
        if name == 'acyclic':
            check(audit['status'] == 'no-cycles' and audit['internal_design_relation_count'] == 0, 'acyclic no-conversion path')
            check(not (cell / 'work/src/veval_relation-before.json').exists(), 'acyclic does not dump full graph')
        else:
            check(audit['status'] == 'checked' and audit['strict_complete_readback'] and audit['internal_design_relation_count'] > 0, name + ' actual SCC/readback checked')
            actual = read(cell / 'work/src/veval_relation-readback.json')
            internal = [c for m in actual['modules'].values() for c in m['cells'].values() if c['type'] == '$assume' and 'veval_internal_design_relation' in c['attributes']]
            check(all(c['connections']['EN'] == ['1'] for c in internal), name + ' all-frame relations enabled including initial/induction')
            check(all('veval_started' not in json.dumps(c) for c in internal), name + ' no reset/monitor guard on design equations')
            if name == 'undriven':
                check(sum(len(bits) for bits in audit['unchanged_original_undriven_bits'].values()) > 0,
                      'pre-existing undefined original net retained; no new undefined net')
            check((cell / 'work/model/design_smt2.smt2').is_file(), name + ' actual SMT model reached')
            smt = (cell / 'work/model/design_smt2.smt2').read_text()
            names = [n for m in actual['modules'].values() for n, c in m['cells'].items()
                     if c['type'] == '$assume' and 'veval_internal_design_relation' in c['attributes']]
            definitions = [line for line in smt.splitlines() if line.startswith('(define-fun')
                           and any(line.endswith('; ' + n) for n in names)]
            check(len(definitions) == len(names) and all('(not true)' in line for line in definitions),
                  name + ' actual SMT equations have unconditional EN in all frames', definitions)
        check(time.monotonic() - start < 150, 'source group budget retained')
    # Typed-data controls mutate the actual standard-SCC graph, never RTL.
    before = read(out / 'reset/work/src/veval_relation-before.json')
    module_name, original = next((m, c) for m, data in before['modules'].items()
                                 for c in data['cells'].values() if rel.ATTRIBUTE in c['attributes'])
    key = next(n for n, c in before['modules'][module_name]['cells'].items() if c is original)
    def reject(name, mutation):
        value = copy.deepcopy(before)
        mutation(value, value['modules'][module_name]['cells'][key])
        try:
            rel.prepare(value)
        except rel.Unsupported as exc:
            check(True, name + ' mocked strict refusal', str(exc))
        else:
            check(False, name + ' mocked strict refusal')
    reject('selector feedback', lambda b, c: c['connections'].update(S=[c['connections']['Y'][0]]))
    reject('non-mux', lambda b, c: c.update(type='$not'))
    reject('output input driver', lambda b, c: b['modules'][module_name]['ports'].update(extra={'direction': 'input', 'bits': c['connections']['Y']}))
    def initialized(b, c):
        b['modules'][module_name]['netnames']['control_init'] = {'bits': c['connections']['Y'], 'attributes': {'init': '0' * len(c['connections']['Y'])}}
    reject('initialization', initialized)
    reject('width mismatch', lambda b, c: c['connections'].update(A=[]))
    reject('name collision', lambda b, c: b['modules'][module_name]['netnames'].update(veval_relation_0_rhs={'bits': [999], 'attributes': {}}))
    try:
        rel.certify_membership(before, set())
    except rel.Unsupported:
        check(True, 'missing standard SCC membership refuses')
    else:
        check(False, 'missing standard SCC membership refuses')
    expected = read(out / 'reset/work/src/veval_relation-expected.json')
    changed = read(out / 'reset/work/src/veval_relation-readback.json')
    constraint = next(c for data in changed['modules'].values() for c in data['cells'].values()
                      if c['type'] == '$assume' and 'veval_internal_design_relation' in c['attributes'])
    constraint['connections']['EN'] = ['0']
    try:
        verify_readback(expected, changed)
    except BindingError:
        check(True, 'mocked disabled internal equation refuses complete readback')
    else:
        check(False, 'mocked disabled internal equation refuses complete readback')
    write(out / 'summary.json', {'passed': sum(c['passed'] for c in checks),
          'failed': sum(not c['passed'] for c in checks), 'wall_s': time.monotonic()-start,
          'backend_tasks': 5, 'checks': checks})
    print(json.dumps({'passed': len(checks), 'failed': 0, 'backend_tasks': 5}))


if __name__ == '__main__':
    main()
