#!/usr/bin/env python3
"""PLENA reset/idle/capture/first-output shape through generation and the backend."""
import sys
import argparse,json,os,subprocess,tempfile
from pathlib import Path
JOB_MEMORY = ["--no-memory-limit"] if sys.platform == "darwin" else ["--memory", "4"]

ROOT=Path(__file__).resolve().parents[2]
p=argparse.ArgumentParser();p.add_argument('--build',required=True);p.add_argument('--out',required=True);a=p.parse_args()
build=Path(a.build).resolve();out=Path(a.out).resolve();out.mkdir(parents=True,exist_ok=True);out=Path(tempfile.mkdtemp(prefix='run-',dir=out))
env=dict(os.environ,CONSFLOW_BUILD_DIR=str(build));env['PATH']=str(Path.home()/'.local/bin')+':'+str(Path.home()/'.local/oss-cad-suite/bin')+':'+env['PATH']
def run(args,folder,name):
 r=subprocess.run(list(map(str,args)),cwd=ROOT,env=env,capture_output=True,text=True,timeout=90);(folder/(name+'.log')).write_text(r.stdout+r.stderr)
 assert r.returncode==0,(name,r.stdout[-700:],r.stderr[-1500:]);return r.stdout
for bad in (False,True):
 folder=out/('bad' if bad else 'good');folder.mkdir()
 ports='input clk,rst,idle,fetch,step_ok,input [3:0] data,output out_valid,output [3:0] result'
 (folder/'rtl.sv').write_text('module leaf(input clk,rst,idle,fetch,step_ok,input[3:0] data,output reg out_valid,output reg[3:0] result);\nalways @(posedge clk)begin out_valid<=fetch;if(fetch)result<=data'+(" ^4'h1" if bad else '')+';end\nendmodule\nmodule mid('+ports+');leaf u_leaf(.*);endmodule\n')
 (folder/'spec.sv').write_text('module sample('+ports+');mid u_dut(.*);\nproperty captured;bit[3:0] word;\n(rst ##1 idle[*1:$] ##1 (fetch,word=data) ##1 (step_ok && !out_valid)[*0:$] ##1 (step_ok && out_valid)) |-> result==word;endproperty\np: assert property(@(posedge clk) captured);endmodule\n')
 run([build/'veval','transport',folder/'spec.sv',folder/'rtl.sv','--top','sample','--out',folder/'products','--log',folder/'log'],folder,'transport')
 run([build/'consflow_jobs','--out',folder/'products','--log',folder/'log','--jobs',folder/'jobs','--design',folder/'rtl.sv','--ladder','[["bmc8","bmc",8,null]]','--timeout','30',*JOB_MEMORY],folder,'jobs')
 index=json.loads((folder/'jobs/index.json').read_text());row=next(r for r in index['jobs'] if r['instance']=='sample.u_dut.u_leaf')
 product=(folder/'products/leaf_spec.sv').read_text();assert '[*' in product,product
 text=run([build/'consflow_engine','run','--job',folder/'jobs'/row['file'],'--out',folder/'solve','--keep-work'],folder,'solve')
 path=Path(text.strip().splitlines()[-1].split(' ',1)[1]);result=json.loads(path.read_text())
 assert result['outcome']=='completed',result
 assert result['verdict']==('refuted' if bad else 'bounded-clean'),result
print('2 generated PLENA-shaped repeated-antecedent checks: bounded PASS and reachable CE;',out)
