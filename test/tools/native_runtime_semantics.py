#!/usr/bin/env python3
"""Native encoding checks using existing attributed PLENA/Coral/PE shapes."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'scripts'))
import consflow_contract as contract


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--out', required=True)
    ap.add_argument('--build', default=str(ROOT / 'build'))
    a = ap.parse_args()
    out, build = Path(a.out).resolve(), Path(a.build).resolve()
    assert out.is_relative_to(ROOT / 'experiment')
    out.mkdir(parents=True, exist_ok=True)
    oss = Path.home() / '.local/oss-cad-suite/bin'
    env = dict(os.environ, OSS_CAD_BIN=str(oss), CONSFLOW_BUILD_DIR=str(build))
    env['PATH'] = str(oss) + ':' + env['PATH']
    count = 0

    def run(argv, where):
        p = subprocess.run(list(map(str, argv)), capture_output=True, text=True, env=env, timeout=40)
        (where / 'command.log').write_text(p.stdout + p.stderr)
        assert p.returncode == 0, (argv, p.stdout, p.stderr)
        return p

    fragment = ROOT / 'test/corpora/relational-mux/fragment.v'
    # The same independent expected answers as relational_mux_check.py.
    cases = [
        ('reset', 'assume (rst); assert (q == 0);', 'PASS'),
        ('store', "assume (!rst && exe_stage_op[95:93] == 3'h5); assert (q == exe_stage_op[33:2]);", 'PASS'),
        ('wrong', "assume (!rst && exe_stage_op[95:93] == 3'h5 && exe_stage_op[33:2] == 32'h1); assert (q == 0);", 'FAIL'),
        ('undriven', 'assume (rst); assert (q == 0 || free);', 'PASS'),
        ('acyclic', 'assert (q == rst);', 'PASS')]
    for name, body, expected in cases:
        case = out / ('relation-' + name)
        case.mkdir(exist_ok=True)
        header = 'module relation_unit(input clk, input rst, input [113:0] exe_stage_op);\n'
        shape = ('wire q = rst;' if name == 'acyclic' else
                 'wire [31:0] q; fragment u_dut(.rst(rst),.exe_stage_op(exe_stage_op),.q(q));')
        (case / 'top.v').write_text(header + shape + ('wire free;' if name == 'undriven' else '') +
                                  '\nalways @* begin ' + body + ' end\nendmodule\n')
        (case / 'task.sby').write_text('[options]\nmode prove\ndepth 5\ntimeout 20\n\n[engines]\nsmtbmc boolector\n\n[script]\n' +
            ('read_verilog ' + str(fragment) + '\n' if name != 'acyclic' else '') +
            'read_verilog -formal ' + str(case / 'top.v') + '\nprep -top relation_unit -flatten\nplugin -i ' +
            str(build / 'consflow_relations.so') + '\nconsflow_relations relation.json\n')
        p = subprocess.run(['sby','-f','-d',str(case/'work'),str(case/'task.sby')], capture_output=True, text=True, env=env, timeout=30)
        (case/'command.log').write_text(p.stdout+p.stderr)
        assert (case/'work/status').read_text().split()[0] == expected, (name,p.stdout,p.stderr)
        audit = json.loads((case/'work/src/relation.json').read_text())
        assert audit['internal_design_relation_count'] == 0 if name == 'acyclic' else audit['internal_design_relation_count'] > 0
        count += 1

    corpus = ROOT / 'test/corpora/evaluation-readiness'
    rtlroot = ROOT/'benchmark/PLENA_full/rtl/src'
    includes = [rtlroot/'include', rtlroot/'src/definitions', rtlroot/'src/memory/HBM/TileLink_Lib']
    if not all(p.is_dir() for p in includes):
        # The tracked scaling template also carries the enum and TileLink
        # declarations used by this fixture. Their values are checked below.
        template = ROOT/'benchmark/plena-scaling/rtl-template/rtl/src'
        includes = [template/'definitions', template/'memory/HBM/TileLink_Lib']
    assert all(p.is_dir() for p in includes)
    memory = ['--no-memory-limit'] if sys.platform == 'darwin' else ['--memory', '4']
    for name in ('valid','false-driver'):
        case=out/('constants-'+name);case.mkdir(exist_ok=True)
        text=(corpus/'unit-constant-design.v').read_text()
        if name=='false-driver': text=text.replace("instr_mem_tl_d_i[5:0] <= 6'h34 && instr_mem_tl_d_i[5:0] != 6'h00", "1'b0")
        design=case/'design.v';design.write_text(text)
        run([build/'veval','transport',corpus/'unit_constant_consumption_unit.sv',design,'--top','unit_constant_consumption_unit',
             '--out',case/'products','--log',case/'log',*[arg for p in includes for arg in ['-I',p]]],case)
        run([build/'consflow_jobs','--out',case/'products','--log',case/'log','--jobs',case/'jobs','--design',design,
             '--timeout','20',*memory,*[arg for p in includes for arg in ['--include',p]]],case)
        index=json.loads((case/'jobs/index.json').read_text())
        row=next(r for r in index['jobs'] if r['label']=='p_allowed' and r['instance'].endswith('.u_dut'))
        p=run([build/'consflow_engine','run','--job',case/'jobs'/row['file'],'--out',case/'solve'],case)
        result=json.loads(Path(p.stdout.strip().splitlines()[-1].split(' ',1)[1]).read_text())
        assert result['verdict']==('proved' if name=='valid' else 'refuted'),result
        cell=json.loads(Path(result['raw']['record']).read_text())
        assert {b['name']:(b['width'],b['signed']) for b in cell['source_constants']['bindings']}=={'$unit::C_BREAK':(6,False),'$unit::INVALID_OPCODE':(6,False)}
        count+=1
    print('%d native relational-mux and compilation-unit constant cases passed'%count)


if __name__=='__main__':main()
