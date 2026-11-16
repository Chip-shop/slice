#!/usr/bin/env python3
from pathlib import Path
import hashlib
import json
import re
import subprocess

OUT = Path('/home/leiqi/plena-experiment/lowering-series-355d529-20261115/size256-355d529-20261115')
EXPERIMENT = json.loads((OUT / 'experiment.json').read_text())
KIT = Path(EXPERIMENT['source_worktree']) / 'benchmark/plena-scaling'
SIZE = Path(EXPERIMENT['workspace']) / ('work/size' + str(EXPERIMENT['size']))
assert (SIZE / 'netlist/design.v').is_file()
assert not (SIZE / EXPERIMENT['lowered_dir_name']).exists(), 'Use a fresh directory for any retry.'
files = sorted((KIT / 'specs').glob('plena_isa_chip_*.sv'))
assert len(files) == 6
for path in files:
    assert hashlib.sha256(path.read_bytes()).hexdigest() == EXPERIMENT['spec_hashes'][path.name]
merged = subprocess.check_output(['awk', '-f', str(KIT / 'scripts/merge_specs.awk'), *map(str, files)])
assertions = len(re.findall(rb'\bassert\s+property\s*\(', merged))
assumptions = len(re.findall(rb'\bassume\s+property\s*\(', merged))
assert assertions == 123 and assumptions == 9, (assertions, assumptions)
destination = SIZE / EXPERIMENT['lowering_input_dir_name']
destination.mkdir(exist_ok=True)
(destination / 'merged.sv').write_bytes(merged)
task = f'''[options]
mode prove
depth 20
veval_ladder 5 10 20
[engines]
smtbmc boolector
[script]
read_verilog -formal -sv merged.sv
read_verilog -sv design.v
prep -top plena_scaling_spec
[files]
merged.sv {destination}/merged.sv
design.v {SIZE}/netlist/design.v
'''
(destination / 'task.sby').write_text(task)
(OUT / 'lowering-input.json').write_text(json.dumps({
    'task': str(destination / 'task.sby'), 'assertions': assertions, 'assumptions': assumptions,
    'merged_sha256': hashlib.sha256(merged).hexdigest(),
    'input_construction': 'Same official merged properties and task options, with only retired veval_reuse off omitted for current main; use documented -j32.'
}, indent=2) + '\n')
print('Prepared unchanged merged context:', assertions, 'assertions,', assumptions, 'assumptions.')
