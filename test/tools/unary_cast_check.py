#!/usr/bin/env python3
"""Regression for PLENA FP12 exponent arithmetic: -(32'(signed_value))."""
import sys
import argparse
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile

JOB_MEMORY = ["--no-memory-limit"] if sys.platform == "darwin" else ["--memory", "4"]

ROOT = Path(__file__).resolve().parents[2]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--build', required=True)
    ap.add_argument('--out', required=True)
    args = ap.parse_args()
    build = Path(args.build).resolve()
    parent = Path(args.out).resolve(); parent.mkdir(parents=True, exist_ok=True)
    out = Path(tempfile.mkdtemp(prefix='run-', dir=parent))
    env = dict(os.environ, CONSFLOW_BUILD_DIR=str(build))
    env['PATH'] = str(Path.home()/'.local/oss-cad-suite/bin')+':'+str(Path.home()/'.local/bin')+':'+env['PATH']
    yosys = shutil.which('yosys', path=env['PATH'])
    assert yosys, 'Yosys is required'
    count = 0

    def run(argv, folder, name):
        p = subprocess.run(list(map(str, argv)), cwd=ROOT, env=env,
                           text=True, capture_output=True, timeout=90)
        (folder/(name+'.log')).write_text(p.stdout+p.stderr)
        assert p.returncode == 0, (name, p.stdout[-1000:], p.stderr[-2000:])
        return p

    # Derived from fp12_add_reference's widened signed exponent difference.
    # The independent RTL uses subtraction on explicitly extended operands.
    fn = '''function automatic signed [31:0] exponent_difference(
       input signed [6:0] a,b);
       exponent_difference=int'(a)-int'(b);
    endfunction
    '''
    for bad in (False, True):
        folder=out/('bad' if bad else 'good'); folder.mkdir()
        (folder/'rtl.sv').write_text('''module leaf(input clk,
          input signed [6:0] a,b,output signed [31:0] y);
          wire signed [31:0] wide_a={{25{a[6]}},a};
          wire signed [31:0] wide_b={{25{b[6]}},b};
          assign y=(wide_a-wide_b)'''+(" ^ 32'b1" if bad else '')+'''; endmodule
          module mid(input clk,input signed [6:0] a,b,output signed [31:0] y);
          leaf u_leaf(.*); endmodule
        ''')
        (folder/'spec.sv').write_text('''module sample(input clk,
          input signed [6:0] a,b,output signed [31:0] y);
          mid u_dut(.*);
        '''+fn+'''p: assert property (@(posedge clk) y==exponent_difference(a,b));
          endmodule
        ''')
        run([build/'veval','transport',folder/'spec.sv',folder/'rtl.sv',
             '--top','sample','--out',folder/'products','--log',folder/'log'], folder,'transport')
        product=(folder/'products/leaf_spec.sv').read_text()
        assert re.search(r"-\(32'\(", product), product
        count += 1
        run([build/'consflow_jobs','--out',folder/'products','--log',folder/'log',
             '--jobs',folder/'jobs','--design',folder/'rtl.sv','--timeout','30',*JOB_MEMORY],folder,'jobs')
        rows=json.loads((folder/'jobs/index.json').read_text())['jobs']
        row=next(r for r in rows if r['instance']=='sample.u_dut.u_leaf')
        p=run([build/'consflow_engine','run','--job',folder/'jobs'/row['file'],
               '--out',folder/'solve','--keep-work'],folder,'solve')
        result=json.loads(Path(p.stdout.strip().splitlines()[-1].split(' ',1)[1]).read_text())
        assert result['outcome']=='completed' and result['verdict']==('refuted' if bad else 'proved'),result
        count += 1
        # Compile the emitted product again through the public measurement
        # translator and exercise the actual monitor's combinational meaning.
        monitor=folder/'monitor'; monitor.mkdir()
        standalone=monitor/'standalone.sv'
        standalone.write_text(re.sub(r'\bleaf u_dut\(.*?\);','',product,flags=re.S)
                              .replace('output logic','input logic'))
        run([build/'consflow_sva_monitor',standalone,'--top','leaf_spec',
             '--clock','clk','--prefix','cf','--out',monitor],folder,'monitor')
        text=(monitor/'monitor.v').read_text()
        assert re.search(r"-\(32'\(",text),text
        receipt=dict(l.split('\t',1) for l in (monitor/'monitor.tsv').read_text().splitlines()
                     if not l.startswith('generated\t'))
        check=monitor/'check.sv'
        check.write_text('module check(input clk,input signed [6:0] a,b,output ok);\n'+
            "wire signed [31:0] wide_a={{25{a[6]}},a},wide_b={{25{b[6]}},b};\n"+
            "wire signed [31:0] y=(wide_a-wide_b)"+(" ^ 32'b1" if bad else '')+";\n"+
            text+'\nassign ok='+receipt['expr']+'; endmodule\n')
        p=run([yosys,'-p',f'read_verilog -formal -sv {check}; prep -top check; sat -seq 2 -prove ok 1'],folder,'yosys')
        assert ('no model found: SUCCESS' in p.stdout)==(not bad),p.stdout[-2000:]
        assert 'no model found: SUCCESS' in p.stdout or 'model found: FAIL' in p.stdout
        count += 1
    print(f'{count} unary sized-cast product/monitor checks passed; {out}')


if __name__=='__main__':
    main()
