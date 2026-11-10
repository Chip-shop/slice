#!/usr/bin/env python3
"""Type-check benchmark SVA against real saved netlists, without a solver.

PLENA_STUDY must contain netlist/{design.v,tl_pkg.sv}, rtl/compat and the
matching rtl/src headers. Never elaborate the 155-bit specification on the
old 114-bit PLENA design. Evidence is written only beneath experiment/.
"""
from pathlib import Path
import argparse
import re
import pyslang

ROOT=Path(__file__).resolve().parents[2]
p=argparse.ArgumentParser(description=__doc__)
p.add_argument('design',choices=['coral','plena'])
p.add_argument('--netlist',type=Path)
p.add_argument('--plena-study',type=Path)
p.add_argument('--output',type=Path,default=ROOT/'experiment/specification-coverage-20261101')
a=p.parse_args();out=a.output.resolve()
if not out.is_relative_to(ROOT/'experiment'):
 p.error('--output must be beneath veval/experiment/')
out.mkdir(parents=True,exist_ok=True)
if a.design=='coral':
 spec=ROOT/'benchmark/coral-npu/spec/rvvcore_spec.sv'
 netlist=(a.netlist or ROOT/'benchmark/coral-npu/netlist/design.v').resolve()
 args=f'--top rvvcore_spec {netlist} {spec}'
else:
 if not a.plena_study:p.error('plena requires --plena-study for matching inputs')
 study=a.plena_study.resolve();spec=ROOT/'benchmark/PLENA_full/spec/plena_current_spec.sv'
 netlist=(a.netlist or study/'netlist/design.v').resolve()
 args=(f'--top plena_spec -I{study}/rtl/compat -I{study}/rtl/src/definitions '
       f'-I{study}/rtl/src/memory/HBM/TileLink_Lib '
       f'{study}/netlist/tl_pkg.sv {netlist} {spec}')
d=pyslang.Driver();d.addStandardArgs()
assert d.parseCommandLine('--timescale=1ns/1ps --single-unit --allow-use-before-declare --allow-dup-initial-drivers '+args)
assert d.processOptions() and d.parseAllSources()
c=d.createCompilation();errors=[x for x in c.getAllDiagnostics() if x.isError()]
message=pyslang.DiagnosticEngine.reportAll(d.sourceManager,errors)
(out/f'{a.design}-elaboration.txt').write_text(message or 'No elaboration errors.\n')
text=re.sub(r'/\*.*?\*/|//[^\n]*','',spec.read_text(),flags=re.S);asserts=len(re.findall(r':\s*assert\s+property\b',text));assumes=len(re.findall(r':\s*assume\s+property\b',text))
print(f'{a.design}: {len(errors)} elaboration errors; {asserts} source assertions, {assumes} assumptions')
if errors:print(message[:3000])
raise SystemExit(bool(errors))
