#!/usr/bin/env python3
"""Check PLENA source preservation, vocabulary and real-netlist elaboration only."""
from collections import Counter
from pathlib import Path
import csv,re,sys
import pyslang
from plena_field_identity import fields
R=Path(__file__).resolve().parents[2]
S=R/'benchmark/PLENA_full/spec/propagation'
O=R/'experiment/propagation-expansion-20261103/plena'
T=R/'experiment/systematic-1103/plena-fixed'
def uncomment(t): return re.sub(r'/\*.*?\*/|//[^\n]*','',t,flags=re.S)
def properties(t):
 return [(m.group(1),m.group(2),m.group(3).strip()) for m in re.finditer(r'\b(\w+)\s*:\s*(assert|assume)\s+property\s*(\(.*?\))\s*;',uncomment(t),re.S)]
def canonical(t): return re.sub(r'\s+','',t)
def check_unique(entries, name):
 labels=Counter(label for label,_,_ in entries)
 bodies=Counter(canonical(body) for _,_,body in entries)
 duplicate_labels=[label for label,n in labels.items() if n>1]
 duplicate_bodies=[[label for label,_,body in entries if canonical(body)==key]
                   for key,n in bodies.items() if n>1]
 assert not duplicate_labels,(name,'duplicate labels',duplicate_labels)
 assert not duplicate_bodies,(name,'duplicate bodies',duplicate_bodies)

source_text=(R/'benchmark/PLENA_full/spec/plena_current_spec.sv').read_text()
rows=list(csv.DictReader((R/'experiment/benchmark-adjustment-1103/plena-top-vocabulary.csv').open()))
new=properties((S/'plena_system_spec.sv').read_text())
bylabel={x[0]:x for x in new}
source={x[0]:x for x in properties(source_text)}
check_unique(new,'system')
assert len(rows)==218
withdrawn={r['label'] for r in csv.DictReader((S/'legacy-timing-review.csv').open())}
assert len(withdrawn)==88 and withdrawn <= {r['label'] for r in rows}
assert not withdrawn.intersection(bylabel)
for label in withdrawn:
 assert source[label][1]=='assert' and '##[1:3]' in source[label][2],label
for x in rows:
 if x['label'] in withdrawn: continue
 assert x['label'] in bylabel, x['label']
 a=bylabel[x['label']]
 original=source[x['label']]
 assert a[1]==original[1] and canonical(fields(a[2],'new'))==canonical(fields(original[2],'old')),x['label']
 assert a[1]==x['role'] and canonical(fields(a[2],'new'))==canonical(fields(x['body'],'old')),x['label']
assert Counter(x[1] for x in new)=={'assert':112,'assume':24}
requirements=list(csv.DictReader((O/'requirements.csv').open()))
assert {x['label'] for x in requirements}==set(bylabel)-{x['label'] for x in rows}
allowed={'exe_stage_op','decode_stage_op','assigned_int_op','gp_out_1','gp_out_2','m_out_valid_r','m_out_valid','m_write_request_r','m_write_request','m_waddr_r','m_waddr','m_out_v_fp_r','m_out_v_fp','m_sram_wen','m_sram_req'}
for label,role,body in new:
 refs=re.findall(r'\bu_plena\.([\w$]+)((?:\s*\.[\w$]+)?)',body)
 for name,extra in refs:
  assert name in allowed and not extra,(label,name,extra)
print('System: 106 retained original assertions and all 24 assumptions preserved by named-field identity; six new assertions; 88 unjustified fetch-latency clauses separately retained for review; no duplicate labels; permitted direct top references only.')
print('System: no duplicate normalized bodies.')
prefix_text=(S/'plena_prefix_spec.sv').read_text()
prefix=properties(prefix_text)
check_unique(prefix,'prefix')
assert Counter(role for _,role,_ in prefix)=={'assert':10},'prefix must contain 10 assertions and no assumptions'
labels={'plena_results_prefix_lane0','plena_results_prefix_lane1_equal_exp'} | {f'plena_results_prefix_exact_lane_{n}' for n in range(8)}
assert {label for label,_,_ in prefix}==labels,'prefix property set differs from source'
def translate(text):
 return text.replace('u_plena.vector_machine_init.prefix_scan_unit.','u_prefix.').replace(
     'disable iff (rst || u_prefix.rst)','disable iff (rst)')
for label,role,body in prefix:
 original=source[label]
 assert role==original[1] and canonical(body)==canonical(translate(original[2])),label
# Compare the entire helper/function/wire and eight-property block, not just
# assertion references: any altered numerical helper or intermediate fails.
marker='  function automatic [2:0] cf_ext_mv_decode_small'
original_block=source_text[source_text.index(marker):source_text.index('endmodule',source_text.index(marker))]
local_block=prefix_text[prefix_text.index(marker):prefix_text.index('  function automatic [11:0] cf_fp12_pack(',prefix_text.index(marker))]
assert canonical(uncomment(local_block))==canonical(uncomment(translate(original_block))), 'prefix helper or property block differs from allowed substitutions'
a='  function automatic [11:0] cf_fp12_pack(';b='  function automatic [11:0] cf_fp12_mul('
assert canonical(uncomment(prefix_text[prefix_text.index(a):prefix_text.index('  wire [11:0] cf_ext_mv_prefix_sum01',prefix_text.index(a))]))==canonical(uncomment(source_text[source_text.index(a):source_text.index(b,source_text.index(a))]))
pattern=r'wire \[11:0\] cf_ext_mv_prefix_sum01\s*=.*?;'
assert canonical(uncomment(re.search(pattern,prefix_text,re.S).group()))==canonical(uncomment(translate(re.search(pattern,source_text,re.S).group())))
print('Prefix: 10 assertions, 0 assumptions; unique labels/bodies; original properties and complete helper block preserved under the two permitted substitutions.')
def compile_one(top,args):
 d=pyslang.Driver();d.addStandardArgs()
 assert d.parseCommandLine('--timescale=1ns/1ps --single-unit --allow-use-before-declare --allow-dup-initial-drivers --top '+top+' '+args)
 assert d.processOptions() and d.parseAllSources()
 c=d.createCompilation();errors=[x for x in c.getAllDiagnostics() if x.isError()]
 msg=pyslang.DiagnosticEngine.reportAll(d.sourceManager,errors)
 (O/(top+'-elaboration.txt')).write_text(msg or 'No elaboration errors.\n')
 print(top,':',len(errors),'elaboration errors')
 if errors: print(msg[:8000]);sys.exit(1)
compile_one('plena_system_spec',f'-I{T}/rtl/compat -I{T}/rtl/src/definitions -I{T}/rtl/src/memory/HBM/TileLink_Lib {T}/netlist/tl_pkg.sv {T}/netlist/design.v {S}/plena_system_spec.sv')
compile_one('plena_prefix_spec',f'{R}/experiment/plena-spec-results-20261101/terra/dut.v {S}/plena_prefix_spec.sv')
