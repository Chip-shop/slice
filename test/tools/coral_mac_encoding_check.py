#!/usr/bin/env python3
"""Compile every generated numerical MAC obligation through the real backend.

Uses consflow_sby's prepare_only mode, then Yosys hierarchy checking. No solver
is launched and no proof/refutation is reported. Requests are diagnostic inputs,
not measured Jobs. Retain the small receipts, discard reconstructible RTLIL.
"""
import json
import argparse
from pathlib import Path
import shutil
import subprocess
import os

ROOT = Path(__file__).resolve().parents[2]
BASE = ROOT/'experiment/coral-source-scope-20261103'
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--jobs', type=Path, default=BASE/'mac/full/jobs')
parser.add_argument('--out', type=Path, default=BASE/'mac-encoding')
parser.add_argument('--instance', default='coral_assume_mulmac_spec.u_dut')
parser.add_argument('--build', type=Path, default=ROOT/'build')
args = parser.parse_args()
JOBS, OUT = args.jobs.resolve(), args.out.resolve()
OUT.mkdir(parents=True, exist_ok=True)
oss = Path.home()/'.local/oss-cad-suite/bin'
env = dict(os.environ, PATH=str(oss)+':'+os.environ.get('PATH', ''))
index = json.loads((JOBS/'index.json').read_text())
rows = []
for item in index['jobs']:
    job = json.loads((JOBS/item['file']).read_text())
    target = job['target']
    if target['instance'] != args.instance or not target['label'].startswith('rvv_rules_result_'):
        continue
    directory = OUT/target['label']; directory.mkdir(exist_ok=True)
    receipt = directory/'cell.json'
    if not receipt.exists():
        request = dict(job=job, label=target['label'], instance=target['instance'], module=target['module'],
                       product=next(i['path'] for i in job['inputs'] if i['role']=='product'),
                       design_files=[i['path'] for i in job['inputs'] if i['role']=='design'],
                       include_paths=[], defines=[], systemverilog=True, stages=[],
                       prepare_only=True, address_space_bytes=0, cleanup_margin_s=10,
                       engines='smtbmc boolector', oss_cad_bin=str(oss), work_dir=str(directory))
        (directory/'request.json').write_text(json.dumps(request, indent=2)+'\n')
        with (directory/'prepare.log').open('w') as log:
            subprocess.run([str(args.build.resolve()/'consflow_sby'), 'cell', '--request', str(directory/'request.json')],
                           env=env, stdout=log, stderr=log, check=True)
    data = json.loads(receipt.read_text())
    assert data['sby_verdict']=='prepared', (target['label'],data['sby_detail'])
    assert data['wrapper']['asserts']==[target['label']]
    assert len(data['wrapper']['assumes'])==2
    if not (directory/'yosys.passed').exists():
        observed = data.get('observations')
        design = ('read_rtlil "'+observed['design']+'"\n') if observed else ''.join(
            'read_verilog -sv -defer "'+i['path']+'"\n' for i in job['inputs'] if i['role']=='design')
        script = design + 'read_verilog -sv -formal "'+str(directory/'top.v')+'"\nhierarchy -check -top '+data['product']['module']+'\n'
        (directory/'compile.ys').write_text(script)
        with (directory/'yosys.log').open('w') as log:
            subprocess.run([str(oss/'yosys'), '-Q', '-T', '-s', str(directory/'compile.ys')],
                           env=env, stdout=log, stderr=log, check=True)
        (directory/'yosys.passed').write_text('native monitor + actual Yosys hierarchy passed; no solver\n')
        # The request, wrapper and compile logs reproduce these intermediates.
        for p in directory.rglob('*.il'):
            p.unlink()
    rows.append(target['label'])
assert len(rows)==27 and len(set(rows))==27
text = f'PASS: 27/27 numerical MAC obligations at {args.instance}: native monitor + Yosys hierarchy; both A compiled; no solver run.\n'
(OUT/'result.txt').write_text(text)
print(text, end='')
