#!/usr/bin/env python3
"""PLENA FP12: keep a conditional's width inside concatenation after re-reading."""
import sys
import argparse,json,os,re,shutil,subprocess,tempfile
from pathlib import Path
JOB_MEMORY = ["--no-memory-limit"] if sys.platform == "darwin" else ["--memory", "4"]

ROOT=Path(__file__).resolve().parents[2]
def main():
 ap=argparse.ArgumentParser();ap.add_argument('--build',required=True);ap.add_argument('--out',required=True);args=ap.parse_args()
 build=Path(args.build).resolve();parent=Path(args.out).resolve();parent.mkdir(parents=True,exist_ok=True)
 out=Path(tempfile.mkdtemp(prefix='run-',dir=parent))
 env=dict(os.environ,CONSFLOW_BUILD_DIR=str(build));env['PATH']=str(Path.home()/'.local/oss-cad-suite/bin')+':'+str(Path.home()/'.local/bin')+':'+env['PATH']
 yosys=shutil.which('yosys',path=env['PATH']);assert yosys
 def run(argv,folder,label):
  p=subprocess.run(list(map(str,argv)),cwd=ROOT,env=env,capture_output=True,text=True,timeout=120)
  (folder/(label+'.log')).write_text(p.stdout+p.stderr)
  assert p.returncode==0,(label,p.stdout[-600:],p.stderr[-1500:]);return p
 ports='input clk,signbit,select_zero,input[31:0] exponent,input[63:0] fraction,output[11:0] value'
 fn='''function automatic [11:0] reference(input s,z,input[31:0]e,input[63:0]f);
 logic[5:0] tiny_e; logic[4:0] tiny_f;
 tiny_e=z ? 6'b0 : 6'(e);tiny_f=5'(f);
 reference={s,tiny_e,tiny_f};endfunction
 '''
 count=0
 for bad in (False,True):
  p=out/('bad' if bad else 'good');p.mkdir()
  truth="wire[5:0] narrow_e=select_zero ? 6'b0 : exponent;wire[4:0]narrow_f=fraction;\nwire[11:0] expected={signbit,narrow_e,narrow_f};\n"
  (p/'rtl.sv').write_text('module leaf('+ports+');\n'+truth+"assign value=expected"+(" ^ 12'h800" if bad else '')+';endmodule\nmodule mid('+ports+');leaf u_leaf(.*);endmodule\n')
  (p/'spec.sv').write_text('module sample('+ports+');mid u_dut(.*);\n'+fn+'p: assert property (@(posedge clk) value==reference(signbit,select_zero,exponent,fraction));endmodule\n')
  run([build/'veval','transport',p/'spec.sv',p/'rtl.sv','--top','sample','--out',p/'products','--log',p/'log'],p,'transport')
  product=(p/'products/leaf_spec.sv').read_text()
  run([build/'consflow_jobs','--out',p/'products','--log',p/'log','--jobs',p/'jobs','--design',p/'rtl.sv','--timeout','30',*JOB_MEMORY],p,'jobs')
  row=next(x for x in json.loads((p/'jobs/index.json').read_text())['jobs'] if x['instance']=='sample.u_dut.u_leaf')
  result=run([build/'consflow_engine','run','--job',p/'jobs'/row['file'],'--out',p/'solve','--keep-work'],p,'solve')
  rp=Path(result.stdout.strip().splitlines()[-1].split(' ',1)[1]);r=json.loads(rp.read_text())
  assert r['outcome']=='completed' and r['verdict']==('refuted' if bad else 'proved'),r
  count+=1
  # Re-read the generated function through the actual monitor, then universally
  # compare both select branches and every signed/data input against independent RTL.
  m=p/'monitor';m.mkdir();standalone=re.sub(r'\bleaf u_dut\(.*?\);','',product,flags=re.S).replace('output logic','input logic')
  (m/'source.sv').write_text(standalone)
  run([build/'consflow_sva_monitor',m/'source.sv','--top','leaf_spec','--clock','clk','--prefix','cf','--out',m],m,'monitor')
  meta=dict(l.split('\t',1) for l in (m/'monitor.tsv').read_text().splitlines() if not l.startswith('generated\t'))
  (m/'check.sv').write_text('module check('+ports.replace('output[11:0] value','output ok')+');\n'+truth+'wire[11:0] value=expected'+(" ^ 12'h800" if bad else '')+';\n'+(m/'monitor.v').read_text()+'\nassign ok='+meta['expr']+';endmodule\n')
  result=run([yosys,'-p',f'read_verilog -formal -sv {m}/check.sv; prep -top check; sat -seq 2 -prove ok 1'],m,'meaning')
  assert ('no model found: SUCCESS' in result.stdout)==(not bad)
  assert 'no model found: SUCCESS' in result.stdout or 'model found: FAIL' in result.stdout
  count+=1
 print(f'{count} conditional-concatenation product/monitor checks passed; {out}')
if __name__=='__main__':main()
