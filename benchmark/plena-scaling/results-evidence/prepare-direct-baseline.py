import hashlib
import json
from pathlib import Path
import re
import sys

import product_support as support

KIT = Path('/home/leiqi/Veval/benchmark/plena-scaling')
OUT = Path(__file__).resolve().parent
ROOT = Path('/tmp/plena-direct-top-leiqi')
PROPERTY = 'm_mm__read_orientation'
size = int(sys.argv[1])
ROOT.mkdir(mode=0o700, exist_ok=True)
case = ROOT / f'size{size}'
case.mkdir(exist_ok=True)
netlist = KIT / f'work/size{size}/netlist/design.v'
if size == 256 and not netlist.is_file():
    netlist = Path('/tmp/plena-top-only-256-leiqi/netlist/design.v')
assert netlist.is_file()
product_path = lambda n: KIT / f'work/size{n}/runs/plena_isa_chip_matrix.{PROPERTY}.top.kind/result/transport/products/plena_spec.sv'
support.base = product_path(8).read_text()
support.original = support.header_ports(support.base)
validation = []
for prior_size in (16, 32, 64, 128):
    prior = product_path(prior_size)
    expected = prior.read_text()
    native_ports = support.actual_ports(KIT / f'work/size{prior_size}/netlist/design.v')
    generated, ties = support.build(native_ports)
    assert support.header_ports(generated) == support.header_ports(expected)
    assert {re.sub(r'\s+', '', tie) for tie in ties} == support.assumes(expected)
    assert support.assertion(generated) == support.assertion(expected)
    validation.append({'size': prior_size, 'ports_match': True, 'bindings_match': True, 'assertion_matches': True})

actual = support.actual_ports(netlist)
product, ties = support.build(actual)
assert support.assertion(product) == support.assertion(support.base)
(case / 'plena_spec.sv').write_text(product)
request_path = next((KIT / f'work/size64/runs/plena_isa_chip_matrix.{PROPERTY}.top.kind/result/attempts').glob('attempts/*/engine/request.json'))
request = json.loads(request_path.read_text())
request.pop('job', None)
request.pop('control', None)
request.pop('wall_limit_s', None)
request.update(
    product=str(case / 'plena_spec.sv'),
    design_files=[str(netlist)],
    work_dir=str(case / 'engine'),
    address_space_bytes=0,
    stages=[[f'prove_d{depth}', 'prove', depth, None] for depth in (5, 10, 20)],
)
(case / 'request.json').write_text(json.dumps(request, indent=2) + '\n')
evidence = {
    'size': size, 'lowering_run': False, 'design': str(netlist),
    'product_sha256': hashlib.sha256(product.encode()).hexdigest(),
    'source_product_sha256': hashlib.sha256(support.base.encode()).hexdigest(),
    'input_constraints': sorted(ties), 'validation': validation,
}
(case / 'interface-validation.json').write_text(json.dumps(evidence, indent=2) + '\n')
print(json.dumps({'size': size, 'request': str(case / 'request.json'), 'validation': validation}), flush=True)
