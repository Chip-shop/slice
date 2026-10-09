#!/usr/bin/env python3
"""Exercise existing flat/nested consumer paths on the sourced signed PE corpus."""
import os
from pathlib import Path
import sys
root = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(root / 'scripts'))
import sby_engine as sby
out = Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True)
for mode, module, relative in [('flat', 'observation_desc', 'q'),
                               ('nested', 'nested_range_design', 'group.leaf.q')]:
    instance = 'wrapper.u_dut'
    observation = dict(schema='consflow-observation/1', module=module,
        instance=instance, relative=relative, reference='u_dut.' + relative,
        symbol='Verilog::$root.' + instance + '.' + relative,
        width=4, signed=True, offset=8, increasing=False)
    product = dict(instance=instance, observations=[observation], ports={},
        signed_ports=set(), blocks=[dict(kind='assert',label='p',body='u_dut.'+relative+' == 0')],
        prelude='// module: '+module+'\nmodule wrapper(input clk, rst, en, input signed [3:0] d, output o);\n'
                +module+' u_dut(.clk(clk), .rst(rst), .en(en), .d(d), .o(o));\n')
    request = dict(design_files=[str(root/'test/corpora/nested-observation/nested-range-design.v')],
        systemverilog=False, wall_limit_s=20, address_space_bytes=0,
        oss_cad_bin=str(Path(sys.argv[2]).parent))
    case = out/mode; case.mkdir(exist_ok=True)
    audit=sby.expose_observations(product,request,case,{'p'})
    assert audit['module'] == module
    assert 'u_dut.'+relative not in product['blocks'][0]['body']
print('ordinary flat and nested observation preprocessing: PASS')

# A complete leaf module copied from the same frozen Coral specialization tree.
# Unlike the decoder-name selection test, this exercises hierarchy -check and
# the actual typed observation consumer with all RTL dependencies present.
module = 'adder$RvvCore.backend.u_pmtrdt.gen_pmtrdt_unit[0].u_pmtrdt_unit0.genblk1.u_rdt.gen_viota_res[0].u_adder'
observation = dict(schema='consflow-observation/1', module=module,
    instance=instance, relative='_04_', reference='u_dut._04_',
    symbol='Verilog::$root.' + instance + '._04_', width=9, signed=False,
    offset=0, increasing=False)
product = dict(instance=instance, observations=[observation], ports={},
    signed_ports=set(), blocks=[dict(kind='assert', label='p', body='u_dut._04_ == 0')],
    prelude='// module: ' + module + '\nmodule wrapper(input [31:0] a, b, input [3:0] cin, output [31:0] sum, output [3:0] cout);\n'
            + '\\' + module + ' u_dut(.a(a), .b(b), .cin(cin), .sum(sum), .cout(cout));\n')
request = dict(design_files=[str(root/'test/corpora/coral-word-scc/fragment.v')],
    systemverilog=False, wall_limit_s=20, address_space_bytes=0,
    oss_cad_bin=str(Path(sys.argv[2]).parent))
case = out/'bracketed'; case.mkdir(exist_ok=True)
audit = sby.expose_observations(product, request, case, {'p'})
assert audit['module'] == module
assert 'u_dut._04_' not in product['blocks'][0]['body']
print('real bracketed module observation preprocessing: PASS')
