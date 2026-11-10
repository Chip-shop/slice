#!/usr/bin/env python3
"""Known interface dependencies; advisory annotation cannot change any Job/product."""
import argparse,hashlib,json,os,sqlite3,subprocess,tempfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
ap=argparse.ArgumentParser();ap.add_argument('--build',required=True);ap.add_argument('--out',required=True);a=ap.parse_args()
build=Path(a.build).resolve();parent=Path(a.out).resolve();parent.mkdir(parents=True,exist_ok=True);work=Path(tempfile.mkdtemp(prefix='run-',dir=parent))
env=dict(os.environ,CONSFLOW_BUILD_DIR=str(build));env['PATH']=str(Path.home()/'.local/bin')+':'+str(Path.home()/'.local/oss-cad-suite/bin')+':'+env['PATH']
def run(cmd,name):
 p=subprocess.run(list(map(str,cmd)),cwd=ROOT,env=env,capture_output=True,text=True,timeout=90);(work/(name+'.log')).write_text(p.stdout+p.stderr);assert p.returncode==0,(name,p.stdout[-500:],p.stderr[-1000:])
rtl=work/'rtl.sv';rtl.write_text('''
module sibling(input a, output y); assign y=~a; endmodule
module leaf(input clk,x,en,input [1:0] d,output y,output reg z,output [1:0] v);
assign y=x&en; always @(posedge clk) z<=x&en; assign v=d; endmodule
module device(input clk,a,x,en,input [1:0] d,output y0,y1,y2,y3,y4,output z0,z1,z2,z3,z4,output [1:0] v0,v1,v2,v3,v4);
wire n;reg q;always @(posedge clk)q<=a;sibling u_s(.a(a),.y(n));
leaf u_sibling(clk,x,n,{n,d[0]},y0,z0,v0);
leaf u_register(clk,x,q,d,y1,z1,v1);
leaf u_free(clk,x,en,d,y2,z2,v2);
leaf u_constant(clk,x,1'b0,d,y3,z3,v3);
leaf u_self(clk,x,y4,d,y4,z4,v4);
endmodule
''')
spec=work/'spec.sv';props=[]
for i in range(5):
 props += [f'comb{i}: assert property (@(posedge clk) y{i});',f'reg{i}: assert property (@(posedge clk) z{i});']
spec.write_text('module sample(input clk,a,x,en,input[1:0] d,output y0,y1,y2,y3,y4,output z0,z1,z2,z3,z4,output[1:0] v0,v1,v2,v3,v4); device u_dut(.*);\n'+'\n'.join(props)+'\nendmodule\n')
run([build/'veval','transport',spec,rtl,'--top','sample','--out',work/'products','--log',work/'log'],'transport')
def hashes():return {p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in (work/'products').iterdir() if p.is_file()}
before=hashes();transport=json.loads((work/'log/transport.json').read_text())
cmd=[build/'consflow_jobs','--out',work/'products','--log',work/'log','--jobs',work/'jobs','--design',rtl]
run(cmd,'jobs');assert hashes()==before
marks=json.loads((work/'log/transport-environment.json').read_text())['rows'];found={(r['property'],r['instance']):r for r in marks}
for i,instance in enumerate(['u_sibling','u_register','u_free','u_constant','u_self']):
 for kind in ['comb','reg']:
  r=found[(f'sample.{kind}{i}','sample.u_dut.'+instance)]
  assert r['environment_status']=='checked',r
  assert r['environment_missing']==(i<2),r
  if i<2:
   assert r['environment_path_kind']==kind,r
   assert [p['port'] for p in r['environment_ports']]==['en'],r
   if i==0:assert r['environment_ports'][0]['siblings']==['u_s.y'],r
   else:assert r['environment_ports'][0]['registers']==['q'],r
changed=json.loads((work/'log/transport.json').read_text())
for r in changed['transports']:
 for k in list(r):
  if k.startswith('environment_'):del r[k]
assert changed==transport,'annotation changed original transport data'
oldjobs={p.name:p.read_bytes() for p in (work/'jobs').glob('*.json')}
oldlog={p.relative_to(work/'log'):p.read_bytes() for p in (work/'log').rglob('*') if p.is_file()}
run(cmd,'repeat-jobs')
assert oldjobs=={p.name:p.read_bytes() for p in (work/'jobs').glob('*.json')},'annotation changed Job identity or bytes'
assert oldlog=={p.relative_to(work/'log'):p.read_bytes() for p in (work/'log').rglob('*') if p.is_file()},'reused annotation rewrote the sealed lowering ledger'
with sqlite3.connect(work/'log/consflow.sqlite') as db:
 assert db.execute("select sum(missing) from environment_dependencies").fetchone()[0]==4
# The selected bit of an unread bus matters, but reading any part of the
# same input port suppresses the flag (the specified port-level audit rule).
queries=[]
for label,sentence in [('bit0','v[0]'),('bit1','v[1]'),('read-en','y || en'),('read-port-part','v[1] || d[0]')]:
 queries.append(dict(property=label,instance='sample.u_dut.u_sibling',path='u_sibling',module='leaf',sentence=sentence))
(work/'queries.json').write_text(json.dumps(dict(queries=queries)))
script=f'read_verilog -sv {rtl}; hierarchy -top device; proc; write_verilog {work/"before.v"}; consflow_environment {work/"queries.json"} {work/"selected.json"}; write_verilog {work/"after.v"}'
run(['yosys','-m',build/'consflow_environment.so','-p',script],'selected-bits')
assert (work/'before.v').read_bytes()==(work/'after.v').read_bytes(),'audit changed the Yosys design'
for row in json.loads((work/'selected.json').read_text())['rows']:
 assert row['environment_missing']==(row['property']=='bit1'),row
print('14 dependency cases; products/Jobs/netlist unchanged; JSON/SQLite agree:',work)
