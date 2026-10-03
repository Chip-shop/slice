#!/usr/bin/env python3
"""Pending main-run sourced weak-until public consumer control; no PLENA run."""
import argparse,copy,hashlib,importlib.util,json,os,sys
from pathlib import Path
H=Path(__file__).resolve().parent
ROOT=Path(__file__).resolve().parents[2]
sys.dont_write_bytecode=True
sys.path.insert(0,str(ROOT/'scripts'))
import consflow_contract as contract
import sby_engine as sby
def read(p):return json.loads(Path(p).read_text())
def write(p,v):Path(p).write_text(json.dumps(v,indent=2)+'\n')
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def main():
 ap=argparse.ArgumentParser();ap.add_argument('--out',required=True);ap.add_argument('--evidence-bundle',required=True);ap.add_argument('--runtime-root',required=True);ap.add_argument('--input-root',required=True);ap.add_argument('--execute',action='store_true');args=ap.parse_args()
 if not args.execute:raise SystemExit('explicit --execute and exclusive backend window required')
 if Path(args.runtime_root).resolve()!=ROOT:raise SystemExit('runtime root must match executing checkout')
 out=Path(args.out).resolve();out.mkdir(parents=True,exist_ok=False);fixture=ROOT/'test/corpora/plena-source-consumption';driver=fixture/'weak_until_driver.v'
 sys.path.insert(0,str(ROOT/'scripts/experiments'));import evaluation_measurement as m
 m.configure(ROOT,args.evidence_bundle);helper=ROOT/'scripts/experiments/evaluation_measurement.py'
 env=os.environ.copy();env['OSS_CAD_BIN']=env.get('OSS_CAD_BIN',str(Path.home()/'.local/oss-cad-suite/bin'));env['PATH']=env['OSS_CAD_BIN']+':'+env['PATH'];checks=[];results=[]
 def check(ok,name,detail=None):
  checks.append({'name':name,'passed':bool(ok),'detail':detail});write(out/'checks.json',checks)
  if not ok:raise RuntimeError(name)
 def command(name,argv):
  record=m.run([str(x) for x in argv],out/name,30,8,env);cleanup=read(out/(name+'.cleanup.json'));check(not cleanup['remaining_owned_processes'] and not cleanup['terminated_owned_zombies'],name+' actual cleanup confirmed');check(record['exit']==0 and not record['outer_stop'],name+' command complete',record)
  return read(out/(name+'.command.json'))
 original=Path(args.input_root)/'benchmark/PLENA_full/spec/plena_spec.sv';source_inventory=Path(args.evidence_bundle)/'S0/PLENA_full-source-entries.json';rc=next(x for x in read(source_inventory)['entries'] if x['entry']=='plena_spec.rc_m_ele_d_after_a')
 write(out/'source-provenance.json',{'original_source':str(original),'original_source_sha256':sha(original),'original_entry':rc,'fixture_hashes':{str(p):sha(p) for p in fixture.iterdir() if p.is_file()},'lineage':'original non-overlap weak-until shape preserved; boundary-qualified test assert role and exact original assume role separately exercised','no_original_spec_or_design_change':True,'budget':'each public Job20s8GiB/prove_d5; each outer command30s8GiB,serial; source unit only','PATH':env['PATH'],'runner_sha256':sha(__file__)})
 originals={}
 for name,source,case,label in [('assert',fixture/'assert_source.sv',0,'p_source_until'),('assume',fixture/'assume_source.sv',4,'p_assume_consumer'),('assume-absent',fixture/'assume_absent_control.sv',4,'p_assume_consumer')]:
  folder=out/name;folder.mkdir();rtl=folder/'design.v';rtl.write_text(driver.read_text().replace('localparam integer CASE = 0;',f'localparam integer CASE = {case};'))
  command(name+'-transport',[ROOT/'build/veval','transport',source,rtl,'--top','weak_until_source','--out',folder/'products','--log',folder/'log'])
  command(name+'-jobs',[sys.executable,ROOT/'scripts/consflow_jobs.py','--out',folder/'products','--log',folder/'log','--jobs',folder/'jobs','--design',rtl,'--engine','sby','--method','smtbmc','--solver','boolector','--timeout','20','--memory','8','--ladder','[["prove_d5","prove",5,20]]'])
  index=read(folder/'jobs/index.json');row=next(x for x in index['jobs'] if x['label']==label and x['instance']=='weak_until_source.u_dut');job=read(folder/'jobs'/row['file']);product=Path(next(x['path'] for x in job['inputs'] if x['role']=='product'));parsed=sby.parse_product(product)
  if name!='assume-absent':check(any('until' in b['body'] for b in parsed['blocks']),name+' real product retains weak until')
  if name=='assume':check(any(b['label']=='rc_m_ele_d_after_a' and b['kind']=='assume' and 'until' in b['body'] for b in parsed['blocks']),'source assume retained in actual product')
  originals[name]=(job,rtl)
 cases=[('never-right-always-left','assert',0,'proved'),('immediate-right-bad-left','assert',1,'proved'),('left-bad-before-later-right','assert',2,'refuted'),('repeated-reset-is-not-abort','assert',3,'refuted'),('assume-consumed','assume',4,'proved'),('assume-absent-discriminator','assume-absent',4,'refuted')]
 for name,origin,case,expected in cases:
  job,rtl=originals[origin];job=copy.deepcopy(job)
  if origin=='assert' and case:
   variant=out/(name+'.v');variant.write_text(driver.read_text().replace('localparam integer CASE = 0;',f'localparam integer CASE = {case};'));item=next(x for x in job['inputs'] if x['role']=='design' and x['path']==str(rtl));item.update(path=str(variant),sha256=sha(variant))
  job['job_id']=contract.job_id(job);check(not contract.validate_job(job),name+' valid public Job');path=out/(name+'-job.json');write(path,job);record=command(name,[sys.executable,ROOT/'scripts/engine_adapter.py','run','--job',path,'--out',out/name/'attempts']);found=list((out/name/'attempts').rglob('result.json'));check(len(found)==1,name+' unique actual Result');result=read(found[0]);row={'case':name,'expected':expected,'source_family':origin,'Job':str(path),'Job_sha256':sha(path),'Result':str(found[0]),'Result_sha256':sha(found[0]),'outcome':result['outcome'],'verdict':result['verdict'],'evidence':result['evidence'],'timing':result['timing'],'outer_command':record};results.append(row);write(out/'actual-results.json',results)
  check(result['outcome']=='completed' and result['verdict']==expected,name+' actual backend answer',result['evidence'])
  cell_path=Path(result['raw']['record']);cell=read(cell_path);top=cell_path.parent/'top.v';text=top.read_text();write(out/(name+'-compiled.json'),{'cell':str(cell_path),'cell_sha256':sha(cell_path),'top':str(top),'top_sha256':sha(top),'compiled_wrapper':cell.get('wrapper'),'actual_Result_product_compiled_assumes':result.get('product',{}).get('compiled_assumes'),'helper_state_declarations':[line for line in text.splitlines() if 'veval_until_pending_' in line or 'veval_d' in line or 'veval_started' in line],'raw_trace_artifacts':result.get('trace')})
  if origin!='assume-absent':check('veval_until_pending_' in text,name+' actual compiled safety state present')
  if origin=='assume':check('rc_m_ele_d_after_a (assume)' in text and 'rc_m_ele_d_after_a' in result['product']['compiled_assumes'],'actual assume compiled and independently discriminated by absent-premise refutation')
 write(out/'summary.json',{'passed':sum(x['passed'] for x in checks),'failed':sum(not x['passed'] for x in checks),'actual_results':results,'runtime_refs':{str(p):sha(p) for p in [ROOT/'build/veval',ROOT/'scripts/sby_engine.py',ROOT/'scripts/engine_adapter.py',helper,Path(__file__)]},'scope':'tiny sourced assert/assume public controls only; not formal PLENA verdict or full-isolation pair'})
 print(json.dumps({'passed':sum(x['passed'] for x in checks),'failed':sum(not x['passed'] for x in checks),'cases':len(results)}))
if __name__=='__main__':main()
