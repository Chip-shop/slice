#!/usr/bin/env python3
"""Coral |=> ##1: transport, print, native SVA compile and real SBY checks."""
import sys
import argparse
import json
import os
from pathlib import Path
import subprocess
import tempfile

JOB_MEMORY = ["--no-memory-limit"] if sys.platform == "darwin" else ["--memory", "4"]

ROOT = Path(__file__).resolve().parents[2]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--build', required=True)
    parser.add_argument('--out', required=True)
    args = parser.parse_args()
    build = Path(args.build).resolve()
    parent = Path(args.out).resolve()
    parent.mkdir(parents=True, exist_ok=True)
    output = Path(tempfile.mkdtemp(prefix='run-', dir=parent))
    env = dict(os.environ, CONSFLOW_BUILD_DIR=str(build))
    env['PATH'] = ':'.join([str(Path.home()/'.local/bin'),
                           str(Path.home()/'.local/oss-cad-suite/bin'), env['PATH']])

    def run(argv, folder, name):
        result = subprocess.run(list(map(str, argv)), cwd=ROOT, env=env,
                                capture_output=True, text=True, timeout=90)
        (folder/(name+'.log')).write_text(result.stdout+result.stderr)
        assert result.returncode == 0, (name, result.stdout[-800:], result.stderr[-1500:])
        return result

    for bad in (False, True):
        folder = output/('bad' if bad else 'good')
        folder.mkdir()
        # Shape provenance: coral-npu rvvcore_system_spec.sv,
        # rvvcore_unsupported_vtype_sets_vill. Boolean atoms replace data predicates.
        # An explicit two-register delay is the independent hardware oracle.
        (folder/'rtl.sv').write_text('''module leaf(input clk,rst,a,output b);
reg [1:0] pipe;
always @(posedge clk) if(rst) pipe<=0; else pipe<={pipe[0],a};
assign b=''' + ("1'b0" if bad else "rst ? 1'b0 : pipe[1]") + ''';
endmodule
module mid(input clk,rst,a,output b); leaf u_leaf(.*); endmodule
''')
        (folder/'spec.sv').write_text('''module sample(input clk,rst,a,output b);
mid u_dut(.*);
p: assert property (@(posedge clk) disable iff(rst) a |=> ##1 b);
endmodule
''')
        run([build/'veval', 'transport', folder/'spec.sv', folder/'rtl.sv',
             '--top', 'sample', '--out', folder/'products', '--log', folder/'log'], folder, 'transport')
        product = (folder/'products/leaf_spec.sv').read_text()
        assert 'always [1:1]' in product and '##' in product, product
        run([build/'consflow_jobs', '--out', folder/'products', '--log', folder/'log',
             '--jobs', folder/'jobs', '--design', folder/'rtl.sv', '--timeout', '30',
             *JOB_MEMORY], folder, 'jobs')
        row = next(j for j in json.loads((folder/'jobs/index.json').read_text())['jobs']
                   if j['instance'] == 'sample.u_dut.u_leaf')
        result = run([build/'consflow_engine', 'run', '--job', folder/'jobs'/row['file'],
                      '--out', folder/'solve', '--keep-work'], folder, 'solve')
        path = Path(result.stdout.strip().splitlines()[-1].split(' ', 1)[1])
        evidence = json.loads(path.read_text())
        assert evidence['outcome'] == 'completed', evidence
        assert evidence['verdict'] == ('refuted' if bad else 'proved'), evidence
    print(f'2 transported abort/delay SBY checks passed; {output}')


if __name__ == '__main__':
    main()
