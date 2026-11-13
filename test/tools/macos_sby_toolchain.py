#!/usr/bin/env python3
"""Exercise real SBY with a shadowed Yosys and a plugin-matched toolchain."""
import json
import os
from pathlib import Path
import shlex
import shutil
import subprocess
import sys
import tempfile

veval, adapter = sys.argv[1:]
tools = {name: shutil.which(name) for name in ('yosys', 'yosys-smtbmc', 'sby', 'z3', 'ltl2tgba')}
missing = [name for name, path in tools.items() if not path]
if missing:
    print('missing dependency: ' + ', '.join(missing))
    sys.exit(77)


def run(args, env):
    p = subprocess.run(args, text=True, capture_output=True, timeout=60, env=env)
    if p.returncode:
        raise RuntimeError(f'{args}: exit {p.returncode}\n{p.stdout}\n{p.stderr}')
    return p.stdout


with tempfile.TemporaryDirectory(prefix='veval-sby-test-') as name:
    root = Path(name)
    selected = root / 'selected tools'
    selected.mkdir()
    for tool in ('yosys', 'yosys-smtbmc'):
        executable = selected / tool
        executable.write_text('#!/bin/sh\nexec ' + shlex.quote(tools[tool]) + ' "$@"\n')
        executable.chmod(0o755)
    shadow = root / 'shadow'
    shadow.mkdir()
    wrong = shadow / 'yosys'
    wrong.write_text('#!/bin/sh\necho wrong-yosys-invoked >&2\nexit 91\n')
    wrong.chmod(0o755)
    wrapper = selected / 'sby'
    wrapper.write_text('#!/bin/sh\nexport PATH=' + shlex.quote(str(shadow)) + ':"$PATH"\nexec ' +
                       shlex.quote(tools['sby']) + ' "$@"\n')
    wrapper.chmod(0o755)
    env = dict(os.environ, PATH=str(selected) + os.pathsep + os.environ.get('PATH', ''))
    spec = root / 'spec.sv'
    spec.write_text('module sample_spec(input logic clk, a, output logic y);\n'
                    ' sample_core u_dut(.clk(clk), .a(a), .y(y));\n'
                    ' p_capture: assert property (@(posedge clk) a |=> y);\nendmodule\n')
    good, bad = root / 'good.v', root / 'bad.v'
    for path, expression in ((good, 'a'), (bad, '!a')):
        path.write_text('module sample_core(input clk, input a, output reg y);\n'
                        ' always @(posedge clk) y <= ' + expression + ';\nendmodule\n')
    inductive_gap = root / 'inductive_gap.v'
    inductive_gap.write_text('module sample_core(input clk, input a, output reg y);\n'
                             ' reg [3:0] n = 0;\n'
                             ' always @(posedge clk) begin if (n < 7) n <= n + 1; '
                             'y <= n == 8 ? !a : a; end\nendmodule\n')
    products = root / 'products'
    run([veval, 'transport', str(spec), str(good), '--top', 'sample_spec',
         '--placement', 'split', '--out', str(products), '--log', str(root / 'log')], env)
    for label, design, expected in (('good', good, 'proved-by-induction'),
                                    ('bad', bad, 'refuted'),
                                    ('gap', inductive_gap, 'unknown-after-escalation')):
        work = root / label
        request = {'product': str(products / 'sample_core_spec.sv'), 'instance': 'sample_spec.u_dut',
                   'label': 'p_capture', 'module': 'sample_core', 'work_dir': str(work),
                   'design_files': [str(design)], 'include_paths': [], 'defines': [],
                   'systemverilog': True, 'wall_limit_s': 30, 'address_space_bytes': 0,
                   'oss_cad_bin': '', 'cleanup_margin_s': 2, 'engines': 'smtbmc z3',
                   'stages': [['prove_d5', 'prove', 5]]}
        reqfile = root / (label + '.json')
        reqfile.write_text(json.dumps(request))
        run([adapter, 'cell', '--request', str(reqfile)], env)
        result = json.loads((work / 'cell.json').read_text())
        if result['sby_verdict'] != expected:
            raise RuntimeError(f'{label}: expected {expected}, got {result["sby_verdict"]}: {result["sby_detail"]}\n' + (work / "prove_d5.stdout").read_text())
        stage = result['stages'][0]
        if label == 'gap' and (stage['engine_detail']['induction'] != 'FAIL' or
                               not stage['engine_detail']['basecase_completed']):
            raise RuntimeError('expected clean base case and failed induction: ' + repr(stage['engine_detail']))
        if list(work.rglob('trace_induct*')):
            raise RuntimeError('diagnostic induction traces should not be dumped')
        if not stage['reaped']['complete']:
            raise RuntimeError(f'{label}: stage cleanup incomplete: {stage["reaped"]}')
        if shlex.quote(str(selected / 'yosys')) not in (work / 'prove_d5.stdout').read_text():
            raise RuntimeError('SBY did not use the selected Yosys')
    # Exercise generated checks through the external native runner.
    whole_spec = root / 'whole.sv'
    whole_spec.write_text('module sample_spec(input logic clk, a, output logic y);\n'
                          ' sample_array u_dut(.clk(clk), .a(a), .y(y));\n'
                          ' p_capture: assert property (@(posedge clk) a |=> y);\nendmodule\n')
    refused_out = root / 'must-not-start'
    refused = subprocess.run([veval, 'transport', str(whole_spec), str(good), '--top', 'sample_spec',
                              '--prove', '--prove-memory', '0', '--escalate', 'sby',
                              '--out', str(refused_out)], text=True, capture_output=True, env=env)
    if refused.returncode == 0 or 'removed' not in refused.stderr or refused_out.exists():
        raise RuntimeError('retired embedded solver was not refused before work')
    for label, design, expected in (('good', good, 'proved'), ('bad', bad, 'refuted')):
        hierarchical = root / ('whole_' + label + '.v')
        hierarchical.write_text(design.read_text() +
                                'module sample_array(input clk, input a, output y);\n'
                                ' sample_core u_pe(.clk(clk), .a(a), .y(y));\nendmodule\n')
        out, log = root / ('out_' + label), root / ('log_' + label)
        run([veval, 'transport', str(whole_spec), str(hierarchical), '--top', 'sample_spec',
             '--placement', 'split', '--out', str(out),
             '--log', str(log)], env)
        build = Path(veval).parent
        jobs = root / ('jobs_' + label)
        run([str(build / 'consflow_jobs'), '--out', str(out), '--log', str(log),
             '--jobs', str(jobs), '--design', str(hierarchical), '--timeout', '30',
             '--no-memory-limit', '--solver', 'z3'], env)
        index = json.loads((jobs / 'index.json').read_text())['jobs']
        landing = next(row for row in index if row['instance'] == 'sample_spec.u_dut')
        output = run([str(build / 'consflow_engine'), 'run', '--job', str(jobs / landing['file']),
                      '--out', str(root / ('result_' + label))], env)
        result = json.loads(Path(output.strip().splitlines()[-1].split(' ', 1)[1]).read_text())
        if result['outcome'] != 'completed' or result['verdict'] != expected:
            raise RuntimeError('unexpected external-check result: ' + repr(result))
print('SBY used the selected Yosys; proof and counterexample passed')
