#!/usr/bin/env python3
"""Elaborate independently rooted Coral cases and check re-rooting inventory."""
from pathlib import Path
import csv,re,collections
import pyslang
ROOT=Path(__file__).resolve().parents[2]; here=ROOT/'experiment/propagation-expansion-20261103/coral'
with (ROOT/'benchmark/coral-npu/spec/propagation/cases.tsv').open() as f: cases=list(csv.DictReader(f,delimiter='\t'))
with (here/'disposition.csv').open() as f: rows=list(csv.DictReader(f))
with (here/'component-requirements.csv').open() as f: new=list(csv.DictReader(f))
with (here/'mac-input-contract.csv').open() as f: mac_contract=list(csv.DictReader(f))
assert len(rows)==802 and len({r['label'] for r in rows})==802
oldclean=re.sub(r'/\*.*?\*/|//[^\n]*','',(ROOT/'benchmark/coral-npu/spec/rvvcore_spec.sv').read_text(),flags=re.S)
old={label:' '.join(body.split()) for label,body in re.findall(r'\b(\w+)\s*:\s*assert\s+property\s*(.*?);',oldclean,re.S)}
for row in rows: assert old[row['label']]==row['original_body'],row['label']
vadd=next(r for r in rows if r['label']=='rvv_rules_result_vadd_e8')
lanes=[]
for i in reversed(range(16)):
 a=f'alu_uop[{9+i*8} +: 8]'
 b=f"((alu_uop[554:552] == 3'd0) ? alu_uop[{139+i*8} +: 8] : ((alu_uop[554:552] == 3'd3) ? {{{{3{{alu_uop[143]}}}}, alu_uop[143:139]}} : alu_uop[146:139]))"
 lanes.append(f"8'({a} + {b})")
expanded='$past({' + ', '.join(lanes) + '})'
assert vadd['before_inline'].count('$past(cf_reference_0)')==1
assert vadd['before_inline'].replace('$past(cf_reference_0)',expanded)==vadd['translated_body']
# Exhaust all byte operands for the three enabled vadd forms.  The old
# reference extends a 5-bit immediate before 8-bit truncation.
for form in (0,3,4):
 for a in range(256):
  for b in range(256):
   old_b=b if form!=3 else ((b&31) - (32 if b&16 else 0)) & 255
   inline_b=b if form!=3 else ((0xe0 if b&16 else 0) | (b&31))
   assert (a+old_b)&255 == (a+inline_b)&255
assert all(r['status'] in ('migrated','duplicate-template','needs-context') and r['reason'] for r in rows)
log=[]
for c in cases:
 path=ROOT/c['spec']; s=path.read_text(); clean=re.sub(r'/\*.*?\*/|//[^\n]*','',s,flags=re.S)
 entries=re.findall(r'\b(\w+)\s*:\s*(assert|assume)\s+property\s*(.*?);',clean,re.S)
 count=collections.Counter(x[1] for x in entries); assert count['assert']==int(c['asserts']) and count['assume']==int(c['assumes'])
 assert len({x[0] for x in entries})==len(entries)
 assert len({(x[1],''.join(x[2].split())) for x in entries})==len(entries),'duplicate body'
 if c['scope']!='system':
  bodymap={label:' '.join(body.split()) for label,_,body in entries}
  for row in rows:
   if row['case']==('coral-mac' if c['case_id']=='coral-mac-contract' else c['case_id']) and row['status']=='migrated':assert bodymap[row['target']]==row['translated_body'],row['label']
 if c['scope']!='system':
  assert not re.search(r'\bu_dut\s*\.\s*\w+\s*\.',clean),'deep reference'
  if c['case_id'] in ('coral-alu','coral-shift','coral-mask','coral-mac','coral-mac-contract','coral-div8','coral-div16','coral-div32'):
   original=(ROOT/'benchmark/coral-npu/spec/rvvcore_spec.sv').read_text()
   helper=original[original.index('  function automatic [63:0] cf_round'):original.index('  // rule: RVV.result.vadd.e8')]
   assert helper in s, 'numeric functions changed'
  if c['case_id']!='coral-alu':assert not re.search(r'\bu_dut\s*\.',clean),'non-port reference'
  else:
   assert set(re.findall(r'\bu_dut\s*\.\s*(\w+)',clean)) <= {'result_p1','result_valid_p1'}
  expected={r['label'] for r in rows if r['case']==('coral-mac' if c['case_id']=='coral-mac-contract' else c['case_id']) and r['status']=='migrated'}
  if c['case_id']=='coral-mac-contract':
   expected.update(r['label'] for r in mac_contract)
   base=(ROOT/'benchmark/coral-npu/spec/propagation/coral_mac_spec.sv').read_text()
   get=lambda t:{x[0]:' '.join(x[2].split()) for x in re.findall(r'\b(\w+)\s*:\s*(assert|assume)\s+property\s*(.*?);',re.sub(r'/\*.*?\*/|//[^\n]*','',t,flags=re.S),re.S) if x[1]=='assert'}
   assert get(s)==get(base), 'contract P differs from unassumed case'
   extra=[]
   for r in mac_contract:
    extra.extend([f"  // Upstream contract: {r['semantics']}",f"  // Source: {r['source']}",f"  {r['label']}: assume property ({r['body']});"])
   expected_source=base.replace('module coral_mac_spec(', 'module coral_mac_contract_spec(', 1)[:-len('endmodule\n')]+'\n'.join(extra)+'\nendmodule\n'
   assert s==expected_source, 'contract wrapper or reset differs from base' 
   for r in mac_contract:
    assert bodymap[r['label']]== '('+' '.join(r['body'].split())+')'
   net=(ROOT/c['design']).read_text()
   start=net.index('module \\rvv_backend_mulmac$RvvCore.backend.u_mulmac ');end=net.index('\nendmodule',start);upstream=net[start:end]
   for fragment in ('assign mac_pipe_data_en = mac_valid;', 'assign mac_valid = _05_;', 'assign _05_ = _15_;', 'assign _01_ = mac_valid | _03_;', 'assign _03_ = res_valid_ex2rob & res_ready_rob2ex;', 'assign mac_pipe_vld_en = _01_;', '.mac_pipe_data_en(mac_pipe_data_en[0])', '.mac_pipe_vld_en(mac_pipe_vld_en[0])', '.rs2mac_uop_valid(mac_valid[0])'):
    assert fragment in upstream,fragment
  expected.update(r['label'] for r in new if 'coral-'+r['case']==c['case_id'])
  assert expected=={e[0] for e in entries},c['case_id']
 d=pyslang.Driver();d.addStandardArgs()
 args=f"--timescale=1ns/1ps --single-unit --allow-use-before-declare --allow-dup-initial-drivers --top {c['top']} {ROOT/c['design']} {path}"
 assert d.parseCommandLine(args) and d.processOptions() and d.parseAllSources()
 comp=d.createCompilation(); errors=[x for x in comp.getAllDiagnostics() if x.isError()]; msg=pyslang.DiagnosticEngine.reportAll(d.sourceManager,errors)
 log.append(f"{c['case_id']}: {count['assert']} assert, {count['assume']} assume; {len(errors)} elaboration errors")
 if errors:print(msg);raise SystemExit(1)
log.append('inventory: '+str(dict(collections.Counter(r['status'] for r in rows))))
(here/'component-check.txt').write_text('\n'.join(log)+'\n');print('\n'.join(log))
