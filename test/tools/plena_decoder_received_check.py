#!/usr/bin/env python3
"""Check option B on the real decoder subtree, without formal solving.

Slang elaboration and Verilator assertions use the generated source directly.
The diagnostic wrapper only counts native assertion failures/activations and
optionally corrupts an output connection as a controlled checker test.
"""
import argparse
import csv
import os
from pathlib import Path
import re
import subprocess
import sys

import pyslang
from spec_authoring import Netlist, ROOT, properties

SOURCE_DIR = ROOT / 'benchmark/PLENA_full/spec/decoder-received'
SPEC = SOURCE_DIR / 'plena_decoder_received_spec.sv'
DESIGN = ROOT / 'experiment/systematic-1103/plena-fixed/netlist/design.v'
MODULE = 'decoder$plena.decoder_init'


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--out', type=Path, required=True)
    args = ap.parse_args()
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=False)
    rows = list(csv.DictReader((SOURCE_DIR / 'rules.csv').open()))
    rules = properties(SPEC)
    assert len(rows) == 88 and len(rules) == 96
    assert {r['label'] for r in rows} <= {label for label, _, _ in rules}
    text = SPEC.read_text()
    bare = re.sub(r'/\*.*?\*/|//[^\n]*', '', text, flags=re.S)
    assert not re.search(r'\b(assume|restrict)\b', bare)
    assert '##[1:3]' not in bare and 'instr_mem_tl_' not in bare
    net = Netlist(DESIGN)
    own = net.declarations(MODULE)
    for name, deeper in re.findall(r'\bu_dut\.([\w$]+)((?:\s*\.[\w$]+)?)', bare):
        assert name in own and not deeper, (name, deeper)
    assert not re.search(r'\b(?:always|always_ff|initial|cf_word)\b', bare)
    for label, role, body in rules:
        assert role == 'assert'
        assert body.count('|=>') == 1
        if not label.startswith('b_'):
            assert 'u_dut.decode_instr_valid &&' in body
    # Check enum encodings against the actual source header, not assumed order.
    header = (ROOT / 'experiment/systematic-1103/plena-fixed/rtl/src/definitions/operation.svh').read_text()
    for name, value in [('M',1),('V',2),('S_INT',3),('S_FP',4),('C',5),('H',6)]:
        assert re.search(r'\b'+name+r"\s*=\s*3'h"+str(value), header), name

    selected = set()
    def visit(name):
        if name in selected:
            return
        selected.add(name)
        for child, _, _ in net.instances(name):
            visit(child)
    visit(MODULE)
    design = out / 'design.v'
    design.write_text('\n'.join(net.text[net.modules[n][0]:net.modules[n][2]+len('\nendmodule')]
                                for n in sorted(selected)) + '\n')
    (out / 'modules.txt').write_text(str(DESIGN) + '\n' + '\n'.join(sorted(selected)) + '\n')
    driver = pyslang.Driver()
    driver.addStandardArgs()
    assert driver.parseCommandLine('--single-unit --timescale=1ns/1ps --allow-use-before-declare '
                                   '--allow-dup-initial-drivers --top plena_decoder_received_spec '
                                   + str(design) + ' ' + str(SPEC))
    assert driver.processOptions() and driver.parseAllSources()
    compilation = driver.createCompilation()
    errors = [d for d in compilation.getAllDiagnostics() if d.isError()]
    report = pyslang.DiagnosticEngine.reportAll(driver.sourceManager, errors)
    (out / 'elaboration.txt').write_text(report or '0 elaboration errors\n')
    assert not errors, 'See elaboration.txt'

    # Independent input-history oracle is simulation-only, not source state
    # that the transport engine would have to move into the selected DUT.
    observer = (SOURCE_DIR / 'simulation-observer.sv.inc').read_text()
    assert 'cf_word <= instruction_from_imem;' in observer
    assert 'cf_skid_word <= instruction_from_imem;' in observer
    assert not re.search(r'cf_(?:skid_)?word\s*<=\s*u_dut\.', observer)
    pattern = re.compile(r'\b(\w+)\s*:\s*assert\s+property\s*\((.*?)\);', re.S)
    observer_labels = [m[1] for m in pattern.finditer(observer)]
    assert len(observer_labels) == 4
    labels = [label for label, _, _ in rules] + observer_labels
    n = len(labels)
    extra = (f'output logic [{32*n-1}:0] audit_hits = \'0, '
             f'output logic [{32*n-1}:0] audit_fails = \'0, '
             'input logic audit_corrupt_int, output wire [19:0] audit_expected_pc, '
             'output wire audit_fresh, output wire audit_skid_capture, '
             'output wire audit_skid_release, output wire audit_dispatch, '
             'output wire audit_raw_stall, output wire audit_word_valid, ')
    probe = text.replace('module plena_decoder_received_spec(', 'module decoder_b_probe(' + extra, 1)
    probe = probe.replace('\nendmodule', '\n' + observer + '\nendmodule')
    # Preserve all assertions exactly, adding a non-aborting failure action.
    activation = []
    def instrument(match):
        label, body = match[1], match[2]
        i = labels.index(label)
        head = '@(posedge clk) '
        expression = ' '.join(body.split())
        assert expression.startswith(head), label
        expr = expression[len(head):]
        disabled = expr.startswith('disable iff (rst) ')
        if disabled:
            expr = expr.removeprefix('disable iff (rst) ')
        op = '|=>' if '|=>' in expr else '|->'
        antecedent, _ = expr.split(op)
        count = f'audit_hits[{32*i} +: 32] <= audit_hits[{32*i} +: 32] + 1;'
        if op == '|=>':
            guard = f"    if (rst) audit_pending_{i} <= 1'b0;\n    else " if disabled else '    '
            activation.append(f"  logic audit_pending_{i} = 1'b0;\n"
                              f'  always @(posedge clk) begin\n'
                              f'{guard}begin\n      if (audit_pending_{i}) {count}\n'
                              f'      audit_pending_{i} <= ({antecedent});\n    end\n  end')
        else:
            activation.append(f'  always @(posedge clk) if (!rst && ({antecedent})) {count}')
        return (f'{label}: assert property ({body}) else '
                f'audit_fails[{32*i} +: 32] <= audit_fails[{32*i} +: 32] + 1;')
    probe = pattern.sub(instrument, probe)
    assert len(activation) == n
    # A diagnostic-only fault at the output wire, not a change to DUT RTL or
    # benchmark. ADD_INT (1) is observed as SUB_INT (3) when explicitly enabled.
    probe = probe.replace('.assigned_int_op(assigned_int_op)', '.assigned_int_op(audit_raw_int)', 1)
    additions = '''
  wire [3:0] audit_raw_int;
  assign assigned_int_op = audit_corrupt_int && audit_raw_int == 4'd1 ? 4'd3 : audit_raw_int;
  assign audit_expected_pc = u_dut.expected_decode_pc[19:0];
  assign audit_fresh = cf_fresh_capture;
  assign audit_skid_capture = cf_skid_capture;
  assign audit_skid_release = cf_skid_release;
  assign audit_dispatch = cf_dispatch;
  assign audit_raw_stall = u_dut.scalar_raw_stall;
  assign audit_word_valid = cf_word_valid;
'''
    probe = probe.replace('\nendmodule', additions + '\n'.join(activation) + '\nendmodule')
    (out / 'probe.sv').write_text(probe)
    (out / 'check.cpp').write_text(r'''
#include "Vdecoder_b_probe.h"
#include "verilated.h"
#include <cstdint>
#include <iostream>
#include <string>
int main(int argc, char** argv) {
  Verilated::commandArgs(argc, argv);
  Vdecoder_b_probe d;
  bool corrupt = argc > 1 && std::string(argv[1]) == "corrupt";
  d.audit_corrupt_int = corrupt;
  d.clk = 0; d.rst = 0; d.instruction_ready = 0;
  d.instruction_from_imem = 0; d.instruction_addr_from_imem = 0;
  d.pipeline_stall = 0; d.system_stall_flag = 0;
  d.v_elem_busy = 0; d.v_drain_settle = 0;
  uint64_t fresh=0, skid_rd=0, skid_loop=0, release=0, dispatch=0;
  uint64_t held=0, raw_held=0, reset_pending=0;
  auto tick = [&]() {
    d.clk=0; d.eval();
    if(!d.rst) {
      fresh+=d.audit_fresh;
      skid_rd+=d.audit_skid_capture && !d.pipeline_stall;
      skid_loop+=d.audit_skid_capture && d.pipeline_stall;
      release+=d.audit_skid_release; dispatch+=d.audit_dispatch;
      held+=d.pipeline_stall && d.audit_word_valid;
      raw_held+=d.audit_raw_stall && d.audit_word_valid;
    } else reset_pending+=d.audit_word_valid;
    d.clk=1; d.eval(); d.clk=0; d.eval();
  };
  for(unsigned opcode=0; opcode<64; ++opcode)
    for(unsigned function=0; function<16; ++function)
      for(unsigned profile=0; profile<2; ++profile) {
        d.rst=1; d.instruction_ready=0; d.pipeline_stall=0;
        d.v_elem_busy=0; d.v_drain_settle=0; d.system_stall_flag=0;
        tick(); tick(); d.rst=0;
        for(unsigned cycle=0; cycle<48; ++cycle) {
          d.pipeline_stall=profile && cycle>=7 && cycle<15;
          d.v_elem_busy=profile && cycle>=19 && cycle<26;
          d.v_drain_settle=profile && cycle>=32 && cycle<36;
          d.instruction_ready=!(profile && (cycle==3 || cycle==29));
          // Changing payload while stalled checks that output attribution
          // follows the captured word, not the currently visible bus word.
          unsigned used_opcode = profile && cycle>=10 && cycle<14 ? 0x21 : opcode;
          unsigned rd=(cycle%15)+1, rs1=((cycle+3)%15)+1, rs2=((cycle+5)%15)+1;
          d.instruction_from_imem=used_opcode | (rd<<6) | (rs1<<10) | (rs2<<14)
              | ((cycle%16)<<18) | (function<<22) | ((cycle%32)<<26);
          d.instruction_addr_from_imem=d.audit_expected_pc;
          if(profile && cycle==27) d.instruction_addr_from_imem+=8; // stale/nonmatching fetch
          d.rst=profile && cycle==39; // cancel a live reference record
          tick();
        }
      }
  std::cout << "index,hits,failures\n";
  for(unsigned i=0;i<''' + str(n) + r''';++i)
    std::cout<<i<<','<<d.audit_hits[i]<<','<<d.audit_fails[i]<<'\n';
  std::cerr<<"fresh="<<fresh<<" skid_rd="<<skid_rd<<" skid_loop="<<skid_loop
           <<" release="<<release<<" dispatch="<<dispatch<<" held="<<held
           <<" raw_held="<<raw_held<<" reset_pending="<<reset_pending<<'\n';
  d.final(); return 0;
}
''')
    oss = Path(os.environ.get('OSS_CAD_BIN', str(Path.home() / '.local/oss-cad-suite/bin')))
    env = dict(os.environ, PATH=str(oss)+':'+os.environ['PATH'])
    command = [str(oss/'verilator'), '--cc', '--exe', '--build', '--assert', '-j', '4',
               '-Wno-fatal', '--top-module', 'decoder_b_probe', '--Mdir', str(out/'obj'),
               str(design), str(out/'probe.sv'), str(out/'check.cpp')]
    with (out/'build.log').open('w') as stream:
        subprocess.run(command, cwd=ROOT, env=env, stdout=stream, stderr=subprocess.STDOUT, check=True)
    known = {r['label'] for r in rows if r['known_design_discrepancy']}
    results = []
    for mode in ('baseline', 'corrupt'):
        with (out/(mode+'.csv')).open('w') as stdout, (out/(mode+'-events.txt')).open('w') as stderr:
            subprocess.run([str(out/'obj/Vdecoder_b_probe'), mode], stdout=stdout, stderr=stderr, check=True)
        counts = list(csv.DictReader((out/(mode+'.csv')).open()))
        assert len(counts) == n
        for row in counts:
            row['label'] = labels[int(row['index'])]
            row['mode'] = mode
            results.append(row)
        failed = {r['label'] for r in results if r['mode']==mode and int(r['failures'])}
        expected = known | ({'isa_map_assigned_int_s_add'} if mode=='corrupt' else set())
        (out/(mode+'-failures.txt')).write_text('\n'.join(sorted(failed))+'\n')
        # Save every result before checking expectations; unexpected RTL or
        # checker behavior must be investigated, not suppressed.
        with (out/'assertions.csv').open('w', newline='') as stream:
            writer=csv.DictWriter(stream,fieldnames=list(results[0]),lineterminator='\n')
            writer.writeheader(); writer.writerows(results)
        assert failed == expected, (mode, 'unexpected or missing failures', sorted(failed ^ expected))
        assert all(int(row['hits']) for row in counts), (mode, 'untriggered',
                      [labels[int(row['index'])] for row in counts if not int(row['hits'])])
        events=dict(re.findall(r'(\w+)=(\d+)', (out/(mode+'-events.txt')).read_text()))
        assert len(events)==8 and all(int(value)>0 for value in events.values()), events
    (out/'result.txt').write_text('PASS: 96 benchmark assertions and 4 independent observer assertions triggered in real-subtree simulation; '
        'only the two pre-recorded M_TMV requirements fail. Output corruption additionally '
        'fails the ADD_INT mapping check. All eight reception/hold/reset event classes exercised. '
        'No formal solving; finite 2-state simulation only.\n')
    print((out/'result.txt').read_text().strip())


if __name__ == '__main__':
    main()
