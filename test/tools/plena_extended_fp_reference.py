#!/usr/bin/env python3
"""Exercise extended FP12 references against actual pinned netlist subtrees.

This is simulation, not formal proof. No default-parameter resynthesis is used.
All generated data stays under experiment/. Nonzero means a reference, harness,
or DUT discrepancy to investigate; it is never silently counted as agreement.
"""

import argparse
from pathlib import Path
import random
import re
import subprocess
import sys

import pyslang


ROOT = Path(__file__).resolve().parents[2]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--plena-study', type=Path, required=True)
    parser.add_argument('--output', type=Path,
                        default=ROOT/'experiment/plena-spec-results-20261101/fp-check')
    parser.add_argument('--helpers', type=Path)
    parser.add_argument('--families', default='add,mul,reciprocal')
    parser.add_argument('--diagnose-reciprocal-count', action='store_true',
                        help='Diagnostic simulation only: force the two undriven leading-zero-count bits to zero; never a result for unmodified RTL')
    args = parser.parse_args()
    study, out = args.plena_study.resolve(), args.output.resolve()
    if not out.is_relative_to(ROOT/'experiment'):
        parser.error('--output must be beneath experiment/')
    out.mkdir(parents=True, exist_ok=True)
    spec = (ROOT/'benchmark/PLENA_full/spec/plena_current_spec.sv').read_text()
    if args.helpers:
        spec = args.helpers.read_text()
    helpers = '\n'.join(re.findall(r'  function automatic.*?  endfunction', spec, re.S))
    if 'cf_ext_fp12_add' not in helpers:
        parser.error('extended references absent; use --helpers before integration')

    driver = pyslang.Driver()
    driver.addStandardArgs()
    command = ('--single-unit --allow-use-before-declare --allow-dup-initial-drivers '
               f'--top plena {study}/netlist/design.v')
    assert driver.parseCommandLine(command)
    assert driver.processOptions() and driver.parseAllSources()
    compilation = driver.createCompilation()
    errors = [d for d in compilation.getAllDiagnostics() if d.isError()]
    if errors:
        print(pyslang.DiagnosticEngine.reportAll(driver.sourceManager, errors))
        return 1
    # Latencies are sampled cycles from fp_cp_* pipeline registers in pinned RTL.
    requested = set(args.families.split(','))
    definitions = {'add': ('fp_cp_adder', 6), 'mul': ('fp_cp_mult', 4),
                   'reciprocal': ('fp_cp_reciprocal', 5)}
    if not requested <= definitions.keys():
        parser.error('unknown family')
    if args.diagnose_reciprocal_count and requested != {'reciprocal'}:
        parser.error('the controlled reciprocal diagnosis requires --families reciprocal')
    selected = {}

    def walk(instance):
        for member in instance.body:
            if isinstance(member, pyslang.InstanceSymbol):
                name = member.definition.name
                for family in sorted(requested):
                    if name.startswith(definitions[family][0]+'$plena.scalar_machine_init.'):
                        if family in selected:
                            raise RuntimeError(f'ambiguous scalar instance for {family}')
                        selected[family] = member
                walk(member)

    walk(compilation.getRoot().topInstances[0])
    if set(selected) != requested:
        raise RuntimeError(f'missing instances: {requested - set(selected)}')
    names = set()

    def closure(instance):
        names.add(instance.definition.name)
        for member in instance.body:
            if isinstance(member, pyslang.InstanceSymbol):
                closure(member)

    for instance in selected.values():
        closure(instance)
    source = (study/'netlist/design.v').read_text()
    modules = {m[1].lstrip('\\'): m[0]
               for m in re.finditer(r'(?ms)^module\s+(\S+).*?^endmodule', source)}
    (out/'dut.v').write_text('\n'.join(modules[n] for n in sorted(names)))
    (out/'instances.txt').write_text('\n'.join(
        f'{family}\t{selected[family].definition.name}\t{definitions[family][1]}'
        for family in sorted(selected))+'\n')

    pairs = []
    for x in range(4096):
        pairs.extend((x, y) for y in (0, 0x3e0, x ^ 0x800))
    for ea in range(64):
        for eb in range(64):
            for sign in range(4):
                pairs.append((((sign & 1) << 11) | (ea << 5) | ((ea*7+eb) & 31),
                              ((sign >> 1) << 11) | (eb << 5) | ((eb*3+ea) & 31)))
    rng = random.Random(20261101)
    pairs.extend((rng.randrange(4096), rng.randrange(4096)) for _ in range(8192))
    rows = [(a, b, i & 4095, 1, 0) for i, (a, b) in enumerate(pairs)]
    # Separate traffic phase keeps exhaustive unary/encoding sweeps intact.
    for i in range(1024):
        rows.append((rng.randrange(4096), rng.randrange(4096), rng.randrange(4096),
                     int(i % 7 != 3), int(i in (300, 301, 700))))
    rows.extend([(0, 0, 0, 0, 0)]*8)
    (out/'vectors.hex').write_text(''.join(
        f'{((reset<<37)|(valid<<36)|(x<<24)|(b<<12)|a):010x}\n'
        for a, b, x, valid, reset in rows))
    n = len(rows)
    tb = ['module tb;', 'reg clk=0; always #5 clk=~clk;',
          'reg rst=1, valid=0; reg [11:0] a=0,b=0,x=0;', helpers,
          f'reg [37:0] vectors[0:{n-1}];',
          f'reg vh[0:{n-1}],rh[0:{n-1}];',
          'integer i,j,k,live,total_errors;']
    for family in sorted(requested):
        name = selected[family].definition.name
        ports = '.data_a(a),.data_b(b)' if family != 'reciprocal' else '.data_in(x)'
        tb += [f'wire [11:0] {family}_data; wire {family}_valid;',
               f'\\{name} dut_{family} (.clk(clk),.rst(rst),.data_in_valid(valid),'
               f'{ports},.data_out({family}_data),.data_out_valid({family}_valid));',
               f'reg [11:0] {family}_expected[0:{n-1}];',
               f'integer {family}_data_errors=0,{family}_valid_errors=0,{family}_checks=0;']
    tb += ['initial begin']
    if args.diagnose_reciprocal_count:
        tb += ['  force dut_reciprocal.fp_reciprocal_inst.leading_zeros[5:4]=2\'b00;',
               '  $display("CONTROL ONLY: undriven leading_zeros[5:4] forced to zero; not unmodified RTL");']
    tb += ['  $readmemh("vectors.hex",vectors);',
           '  repeat(2) @(negedge clk);', f'  for(i=0;i<{n};i=i+1) begin',
           '    {rst,valid,x,b,a}=vectors[i]; rh[i]=rst; vh[i]=valid;']
    for family in sorted(requested):
        actual_args = 'x' if family == 'reciprocal' else 'a,b'
        tb.append(f'    {family}_expected[i]=cf_ext_fp12_{family}({actual_args});')
    tb.append('    @(posedge clk); #1;')
    for family in sorted(requested):
        latency = definitions[family][1]
        tb += [f'    j=i-{latency-1};',
               '    if(j>=0) begin', '      live=vh[j];',
               '      for(k=j;k<=i;k=k+1) if(rh[k]) live=0;',
               f'      if({family}_valid !== (live!=0)) begin',
               f'        if({family}_valid_errors<3) $display("{family} valid mismatch i=%0d got=%b expected=%b",i,{family}_valid,(live!=0));',
               f'        {family}_valid_errors={family}_valid_errors+1;', '      end',
               '      if(live) begin', f'        {family}_checks={family}_checks+1;',
               f'        if({family}_data !== {family}_expected[j]) begin',
               f'          if({family}_data_errors<5) $display("{family} data mismatch i=%0d input=%h got=%h expected=%h",i,vectors[j],{family}_data,{family}_expected[j]);',
               f'          {family}_data_errors={family}_data_errors+1;',
               '        end', '      end', '    end']
    tb += ['    @(negedge clk);', '  end', '  total_errors=0;']
    for family in sorted(requested):
        tb += [f'  $display("{family}: checks=%0d data_mismatches=%0d valid_mismatches=%0d",{family}_checks,{family}_data_errors,{family}_valid_errors);',
               f'  total_errors=total_errors+{family}_data_errors+{family}_valid_errors;']
    tb += ['  if(total_errors!=0) $fatal(1,"Discrepancies require investigation");',
           '  $finish;', 'end', 'endmodule']
    (out/'tb.sv').write_text('\n'.join(tb)+'\n')
    bins = Path.home()/'.local/oss-cad-suite/bin'
    compiled = subprocess.run([str(bins/'iverilog'), '-g2012', '-s', 'tb', '-o',
                               'test.vvp', 'tb.sv', 'dut.v'], cwd=out,
                              capture_output=True, text=True)
    (out/'compile.txt').write_text(compiled.stdout+compiled.stderr)
    if compiled.returncode:
        print(compiled.stderr[:3000])
        return compiled.returncode
    result = subprocess.run([str(bins/'vvp'), 'test.vvp'], cwd=out,
                            capture_output=True, text=True)
    (out/'result.txt').write_text(result.stdout+result.stderr)
    print(result.stdout)
    return result.returncode


if __name__ == '__main__':
    sys.exit(main())
