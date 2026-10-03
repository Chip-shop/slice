#!/usr/bin/env python3
"""No-hardware replay memory forwarding controls. Real one-ancestor evidence
is produced separately by readiness_replay_check.py, not by these mocks.
"""
import argparse,copy,json,math,sys,tempfile
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'scripts'))
import consflow_lift as lift
import consflow_contract as contract
import consflow_jobs as jobs

def main():
 p=argparse.ArgumentParser();p.add_argument('--job',required=True);p.add_argument('--out',required=True);a=p.parse_args()
 actual=json.loads(Path(a.job).read_text());assert not contract.validate_job(actual)
 checks=[]
 def check(name,ok):
  assert ok,name;checks.append(name)
 with tempfile.TemporaryDirectory(prefix='replay-memory-controls-') as tmp:
  w=Path(tmp);manifest={'inputs':{'design':['design.v'],'out':'products','log':'log','include_files':['header.svh']},
   'frontend':{'include_order':['includes'],'defines':{'DEFINED':'1'},'systemverilog':True},
   'engine':{'name':'sby','method':'smtbmc','solver':'boolector','timeout_s':20,'memory_gb':1,
     'ladder':[['prove_d5','prove',5,None]]}}
  captured=[]
  def generator(argv,**kw):
   captured.append(argv);d=Path(argv[argv.index('--jobs')+1]);d.mkdir(parents=True,exist_ok=True)
   (d/'index.json').write_text(json.dumps({'jobs':[],'skipped':[]}))
   return SimpleNamespace(returncode=0,stderr='',stdout='')
  static=SimpleNamespace(design_under_study=lambda:'root')
  with patch.object(lift.subprocess,'run',generator),patch.object(lift,'static_map',return_value=static),\
       patch.object(lift,'read_proof_nodes',return_value=[]),patch.object(lift,'symeval_records',return_value=[]):
   lift.replay_run(manifest,'one-arm',[],str(w/'public'))
   runner=SimpleNamespace(arm={'arm_id':'one-arm'},arm_row={},qualification=None,save=lambda:None,miss=lambda *x:None)
   lift.run_replay_stage(runner,manifest,{'out':'products','log':'log'},static,str(w/'runner'),str(w/'root'))
  for name,argv in zip(('public-replay','runner-replay'),captured):
   check(name+' explicit memory',argv[argv.index('--memory')+1]=='1')
   check(name+' timeout unchanged',argv[argv.index('--timeout')+1]=='20')
   check(name+' include/define',argv[argv.index('--include')+1]=='includes' and argv[argv.index('--define')+1]=='DEFINED=1')
  with patch.object(lift.subprocess,'run',generator):
   for memory in [.5,2,None]:
    m=copy.deepcopy(manifest);m['engine']['memory_gb']=memory
    lift.generate_jobs(m,'p','l',str(w/('m'+str(memory))),None)
    argv=captured[-1]
    check('generate memory '+str(memory),('--memory' not in argv) if memory is None else argv[argv.index('--memory')+1]==str(memory))
  args=SimpleNamespace(method='smtbmc',solver='boolector',solver_given=True,memory=None,engine='sby',timeout=20,ladder='[["prove_d5","prove",5,null]]')
  engine,_=jobs.engine_config(args);check('omitted memory retains public32',engine['memory_gb']==32)
  for memory in [0,-1,float('nan'),float('inf')]:
   bad=copy.deepcopy(actual);bad['engine']['memory_gb']=memory
   check('Job rejects invalid memory '+str(memory),any(e['path']=='engine.memory_gb' for e in contract.validate_job(bad)))
  # Two ancestor rows and repeat lookup are controlled orchestration, not
  # new real ancestor attempts. Each exact Job keeps the registered cap.
  index={'jobs':[],'skipped':[{'source_entry':'p','instance':'missing','reason':'no full landing'}]}
  for n in range(2):
   j=copy.deepcopy(actual);j['target']['instance']='root.a'+str(n);j['engine']['memory_gb']=1
   j['job_id']=contract.job_id(j);file='a%d.json'%n;(w/file).write_text(json.dumps(j))
   index['jobs'].append({'source_entry':'p','instance':j['target']['instance'],'job_id':j['job_id'],'file':file})
  seen=[]
  def controlled_attempt(path,out):
   j=json.loads(Path(path).read_text());seen.append(j)
   d=Path(out)/'attempts'/j['job_id'];d.mkdir(parents=True);r={'identity':{'job_id':j['job_id']}}
   f=d/'result.json';f.write_text(json.dumps(r));return str(f),r
  source=lift.AncestorSource('one-arm',index,str(w),[],str(w/'answer'))
  with patch.object(lift,'attempt',controlled_attempt):
   for n in range(2):check('controlled ancestor '+str(n),source.answer('p','root.a'+str(n))[0]=='executed')
   check('same Job retry reconnects',source.answer('p','root.a0')[0]=='reused' and len(seen)==2)
   check('no Job does not execute',source.answer('p','missing')[0]=='no-job' and len(seen)==2)
  check('all controlled ancestors retain memory and timeout',all(j['engine']['memory_gb']==1 and j['engine']['timeout_s']==20 for j in seen))
 out={'passed':len(checks),'failed':0,'controls':checks,'scope':'mocked public callers and controlled ancestor/retry; no hardware/backend'}
 Path(a.out).write_text(json.dumps(out,indent=2)+'\n');print('%d/%d PASS (no hardware)'%(len(checks),len(checks)))
if __name__=='__main__':main()
