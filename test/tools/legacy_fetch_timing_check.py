#!/usr/bin/env python3
"""Directed real-RTL check of the legacy external-response latency premise.

No source requirement, DUT body, or formal assumption is edited. The selected
instruction buffer and its actual tl_master child are copied verbatim from
the corrected fixed PLENA netlist. This is a diagnostic simulation, not a
ConsFlow proof or an experiment outcome.
"""
import argparse
import os
from pathlib import Path
import subprocess

from spec_authoring import Netlist, ROOT

p = argparse.ArgumentParser()
p.add_argument('--out', required=True)
args = p.parse_args()
out = Path(args.out).resolve()
out.mkdir(parents=True, exist_ok=False)
source = ROOT / 'experiment/systematic-1103/plena-fixed/netlist/design.v'
net = Netlist(source)
module = 'instr_mem$plena.instr_mem_inst'
seen = set()

def collect(name):
    if name in seen:
        return
    seen.add(name)
    for child, _, _ in net.instances(name):
        collect(child)

collect(module)
with (out / 'design.v').open('w') as f:
    for name in sorted(seen):
        first, _, last, _ = net.modules[name]
        f.write(net.text[first:last + len('\nendmodule')] + '\n')
(out / 'modules.txt').write_text(str(source) + '\n' + '\n'.join(sorted(seen)) + '\n')
assert net.width(module, 'instr_tl_a_o') == 180
assert net.width(module, 'instr_tl_d_i') == 50
(out / 'wrapper.sv').write_text(r'''
module fetch_probe(input clk, rst, input d_valid, input [49:0] d_packet,
    output a_valid, output [4:0] a_source, output [3:0] a_size,
    output d_ready, output instruction_ready, output [31:0] instruction_out);
  wire [179:0] a_packet;
  // Actual TL_A_STRUCT(32,128,5,1) fields, from tl_util.svh.
  assign a_source = a_packet[169:165];
  assign a_size = a_packet[173:170];
  \instr_mem$plena.instr_mem_inst dut (
    .clk(clk), .rst(rst), .pc(20'd0),
    .instruction_out(instruction_out), .instruction_addr(),
    .instruction_ready(instruction_ready),
    .instr_tl_a_ready_i(1'b1), .instr_tl_a_valid_o(a_valid), .instr_tl_a_o(a_packet),
    .instr_tl_b_valid_i(1'b0), .instr_tl_b_i(143'b0), .instr_tl_b_ready_o(),
    .instr_tl_c_ready_i(1'b1), .instr_tl_c_valid_o(), .instr_tl_c_o(),
    .instr_tl_d_valid_i(d_valid), .instr_tl_d_i(d_packet), .instr_tl_d_ready_o(d_ready),
    .instr_tl_e_ready_i(1'b1), .instr_tl_e_valid_o(), .instr_tl_e_o());
endmodule
''')
(out / 'check.cpp').write_text(r'''
#include "Vfetch_probe.h"
#include <cstdint>
#include <deque>
#include <iostream>
#include <stdexcept>
#include <utility>
int main() {
  Vfetch_probe d;
  auto edge = [&] { d.clk=0; d.eval(); d.clk=1; d.eval(); d.clk=0; d.eval(); };
  d.rst=1; d.d_valid=0; d.d_packet=0;
  for(int i=0;i<3;++i)edge();
  d.rst=0;
  std::deque<std::pair<unsigned,unsigned>> requests;
  unsigned received=0, sent=0, first=0; bool first_seen=false;
  std::cout << "cycle,a_valid,d_valid,d_ready,instruction_ready,requests,responses,instruction\n";
  for(unsigned cycle=0;cycle<400;++cycle) {
    const bool hold=first_seen && cycle>first && cycle<=first+6;
    d.d_valid=!requests.empty() && !hold;
    if(d.d_valid) {
      const auto [source,size]=requests.front();
      // TL_D: AccessAckData, matched source/size, denied=corrupt=0, V_ADD_VV.
      d.d_packet=(uint64_t(1)<<47)|(uint64_t(size)<<40)|(uint64_t(source)<<35)|0x0d;
    }
    d.eval();
    const bool response=d.d_valid && d.d_ready;
    const bool request=d.a_valid;
    const auto src=d.a_source, size=d.a_size;
    std::cout << cycle << ',' << unsigned(d.a_valid) << ',' << unsigned(d.d_valid)
              << ',' << unsigned(d.d_ready) << ',' << unsigned(d.instruction_ready)
              << ',' << received << ',' << sent << ',' << d.instruction_out << '\n';
    if(first_seen && cycle>first && cycle<=first+3 && d.instruction_ready)
      throw std::runtime_error("unexpected ready in first three cycles");
    edge();
    if(response) { requests.pop_front(); ++sent; if(!first_seen){first=cycle;first_seen=true;} }
    if(request) { requests.emplace_back(src,size); ++received; }
    if(d.instruction_ready) {
      if(sent!=32 || d.instruction_out!=0x0d || !first_seen || cycle<=first+3)
        throw std::runtime_error("buffer completion/data check failed");
      std::cerr << "PASS: first accepted response at " << first
                << "; instruction becomes ready after 32 matched responses at " << cycle+1
                << "; no instruction available in the first three cycles\n";
      return 0;
    }
  }
  throw std::runtime_error("instruction buffer never completed");
}
''')
oss = Path(os.environ.get('OSS_CAD_BIN', str(Path.home() / '.local/oss-cad-suite/bin')))
env = dict(os.environ, PATH=str(oss) + ':' + os.environ['PATH'])
command = [str(oss / 'verilator'), '--cc', '--exe', '--build', '-j', '4',
           '-Wno-fatal', '--top-module', 'fetch_probe', '--Mdir', str(out/'obj'),
           str(out/'design.v'), str(out/'wrapper.sv'), str(out/'check.cpp')]
with (out/'build.log').open('w') as f:
    subprocess.run(command, cwd=ROOT, env=env, stdout=f, stderr=subprocess.STDOUT, check=True)
with (out/'cycles.csv').open('w') as f, (out/'result.txt').open('w') as e:
    subprocess.run([str(out/'obj/Vfetch_probe')], stdout=f, stderr=e, check=True)
print((out/'result.txt').read_text().strip())
