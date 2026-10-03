#!/usr/bin/env python3
"""T24 bounded OS controls and real sourced sby_unit timeout/normal Jobs.

One persistent namespace retains the observer after each adapter exits. The
hardware/properties are the existing PLENA/Tiny/Coral sourced unit corpus.
"""
import argparse,json,pathlib,subprocess,sys,time,resource,os
from unittest.mock import patch,Mock
ROOT=pathlib.Path(__file__).resolve().parents[2]
sys.path[:0]=[str(ROOT/'scripts'),str(ROOT/'test/tools')]
from engines import attempt as ap
import consflow_lift as lift
from adapter_common import retune

def main():
 a=argparse.ArgumentParser();a.add_argument('--out',required=True);a.add_argument('--mechanisms-only',action='store_true');args=a.parse_args();r=pathlib.Path(args.out).resolve();r.mkdir(parents=True,exist_ok=False)
 resource.setrlimit(resource.RLIMIT_AS,(8*1024**3,8*1024**3));end=time.monotonic()+120
 checks=[];artifacts={}
 def check(ok,label):
  checks.append({'passed':bool(ok),'label':label});print(('ok ' if ok else 'FAIL ')+label,flush=True)
  (r/'checks.json').write_text(json.dumps(checks,indent=2)+'\n')
  if not ok:raise AssertionError(label)
 def run(argv,name,cap=30):
  start=time.monotonic();d=subprocess.run([str(x) for x in argv],capture_output=True,text=True,cwd=ROOT,timeout=min(cap,end-start));(r/(name+'.stdout')).write_text(d.stdout);(r/(name+'.stderr')).write_text(d.stderr);(r/(name+'.command.json')).write_text(json.dumps({'argv':[str(x) for x in argv],'wall_s':time.monotonic()-start,'exit_code':d.returncode},indent=2)+'\n');assert d.returncode==0,d.stderr;return d
 # Controlled process is explicitly not a hardware claim.
 sup=ap.Supervisor(ap.Budget(ap.now(),None,2));proc=sup.spawn([sys.executable,'-c','import signal,time; signal.signal(signal.SIGTERM,signal.SIG_IGN); print("ready",flush=True); time.sleep(20)'],stdout=subprocess.PIPE,text=True)
 assert proc.stdout.readline().strip()=='ready'
 started=ap.now();rec=sup.cancel(proc,started+2);sup.reap_all(started+2);artifacts['ignore_term']=sup.summary()
 check(proc.returncode==-9,'controlled TERM-ignore escalates KILL and direct wait completes')
 check(not rec['survivors'] and rec['after']==[],'same namespace final identity snapshot is empty')
 check(ap.now()-started<=2.05,'TERM/KILL/wait remains inside existing 2s window (plus measurement granularity)')
 check(all(row['starttime_ticks'] is not None for row in rec['before']),'original owned identities include kernel birth token')
 # Refresh a stale historical survivor after the session is already empty.
 rec['survivors']=[proc.pid];rec['status']='incomplete: historical snapshot';sup.reap_all(started+2)
 check(sup.summary()['status']=='reaped' and rec['survivors']==[],'finish refreshes even an already empty prior session')
 with patch.object(ap,'process_identity',side_effect=PermissionError('controlled read denial')):
  sup.reap_all(ap.now())
 check(sup.summary()['status'].startswith('incomplete'),'unreadable ownership is explicit incomplete, not success')
 try:lift.require_finished_cleanup({'timing':{'cleanup':sup.summary()}})
 except RuntimeError:check(True,'continuous task gate rejects incomplete ownership evidence')
 else:check(False,'continuous task gate bypass')
 with patch('builtins.open',side_effect=PermissionError('controlled member stat denial')):
  try:ap.read_stat(999999)
  except PermissionError:check(True,'member stat EACCES is not interpreted as disappeared')
  else:check(False,'member stat denial suppressed')
 with patch.object(ap,'read_stat',side_effect=PermissionError('controlled member scan denial')):
  sup.reap_all(ap.now())
 check('member snapshot unavailable' in sup.reaped[-1]['status'],'finish reports failed member scan as incomplete')
 with patch('builtins.open',side_effect=FileNotFoundError('controlled vanished PID')):
  check(ap.read_stat(999999) is None,'actual ENOENT disappearance remains a safe race')
 p=sup.children[proc.pid]
 with patch.object(ap,'process_identity',return_value=dict(sup.identities[p.pid],starttime_ticks=sup.identities[p.pid]['starttime_ticks']+1)):
  rec2=sup.cancel(p,ap.now()+.1)
 check('identity changed' in rec2['status'] and 'killed' not in rec2,'reused PID birth token never receives a signal')
 sup2=ap.Supervisor(ap.Budget(ap.now(),None,2));done=sup2.spawn([sys.executable,'-c','pass']);done.wait();rec2=sup2.cancel(done,ap.now()+2)
 check(rec2['direct_child_returncode']==0 and rec2['status']=='reaped','already exited child collects and records success')
 identity={'pid':444,'state':'R','ppid':1,'pgid':444,'sid':444,'starttime_ticks':123}
 with patch.object(ap,'now',return_value=100),patch.object(ap,'session_members',return_value=[444]),patch.object(ap,'process_table',return_value=[identity]),patch.object(ap,'process_identity',return_value=identity),patch.object(ap.os,'kill') as killed,patch.object(ap.time,'sleep') as slept:
  expired=ap.reap_session(444,99)
 check(expired['survivors']==[444] and expired['status'].startswith('incomplete'),'controlled exhausted deadline reports live residue accurately')
 check(not slept.called and any(c.args[1]==9 for c in killed.call_args_list),'exhausted cleanup does not restart a grace window')
 artifacts['expired-controlled-snapshot']=expired
 fake=Mock(pid=444);fake.poll.return_value=None;fake.wait.side_effect=subprocess.TimeoutExpired('controlled child',0)
 mid=ap.Supervisor(ap.Budget(ap.now(),None,2));mid.children[444]=fake;mid.identities[444]=identity
 calls=[PermissionError('controlled mid-cancel member denial')]
 def transient(*args,**kwargs):
  if calls:raise calls.pop()
  return [444]
 with patch.object(ap,'process_identity',return_value=identity),patch.object(ap,'process_table',return_value=[identity]),patch.object(ap,'session_members',side_effect=transient),patch.object(ap.os,'kill'):
  incomplete=mid.cancel(fake,ap.now()+.03)
 check(incomplete['status'].startswith('incomplete') and incomplete.get('scan_errors'),'mid-cancel scan denial returns incomplete instead of throwing away timeout path')
 artifacts['mid-cancel-controlled']=incomplete
 (r/'mechanisms.json').write_text(json.dumps(artifacts,indent=2)+'\n')
 if args.mechanisms_only:
  (r/'summary.json').write_text(json.dumps({'checks':checks,'passed':len(checks),'scope':'controlled OS branches only; sourced results retained in unit-v1'},indent=2)+'\n');return 0
 run([ROOT/'build/veval','transport',ROOT/'test/tools/sby_unit.sv',ROOT/'test/tools/sby_unit_design.v','--top','sby_unit','--out',r/'out','--log',r/'log'],'transport')
 run([sys.executable,ROOT/'scripts/consflow_jobs.py','--out',r/'out','--log',r/'log','--design',ROOT/'test/tools/sby_unit_design.v','--jobs',r/'jobs','--whole-design','sby_unit.u_dut','--engine','sby','--solver','boolector','--timeout','10','--memory','8'],'jobs')
 idx=json.loads((r/'jobs/index.json').read_text());row=next(x for x in idx['jobs'] if x['label']=='p_clear_zeroes' and x['instance']=='sby_unit.u_dut.u_pe');job=json.loads((r/'jobs'/row['file']).read_text())
 # No property or RTL change: budget is a new exact Job identity.
 for n,limit in [('timeout-one',1),('timeout-two',1),('normal',10)]:
  ladder=[['bmc_d2000','bmc',2000,None]] if n.startswith('timeout') else [['prove_d5','prove',5,None]]
  jobpath=retune(job,str(r),n,timeout_s=limit,memory_gb=8,ladder=ladder)
  argv=[sys.executable,str(ROOT/'scripts/engine_adapter.py'),'run','--job',jobpath,'--out',str(r/n)];start=time.monotonic();tracked={}
  with (r/(n+'.stdout')).open('w') as out,(r/(n+'.stderr')).open('w') as err:
   child=subprocess.Popen(argv,stdout=out,stderr=err,cwd=ROOT)
   while child.poll() is None:
    assert time.monotonic()<end,'external group cap exhausted'
    identities=[]
    for path in pathlib.Path('/proc').iterdir():
     if path.name.isdigit():
      try:q=ap.process_identity(int(path.name))
      except (OSError,ValueError):continue
      if q:identities.append(q)
    owned={child.pid};progress=True
    while progress:
     progress=False
     for q in identities:
      if q['ppid'] in owned and q['pid'] not in owned:owned.add(q['pid']);progress=True
    for q in identities:
     if q['pid'] in owned:tracked[(q['pid'],q['starttime_ticks'])]=q
    time.sleep(.01)
   assert child.returncode==0,(r/(n+'.stderr')).read_text()
  resultpath=pathlib.Path((r/(n+'.stdout')).read_text().strip().split('\t')[-1]);result=json.loads(resultpath.read_text());final=[]
  for (pid,birth),before in tracked.items():
   actual=ap.process_identity(pid)
   final.append({'before':before,'after':actual,'state':'gone' if actual is None else 'reused' if actual['starttime_ticks']!=birth else 'zombie' if actual['state']=='Z' else 'live'})
  record={'argv':argv,'wall_s':time.monotonic()-start,'result':str(resultpath),'outcome':result['outcome'],'verdict':result['verdict'],'verdict_reason':result.get('verdict_reason'),'evidence':result['evidence'],'adapter_cleanup':result['timing']['cleanup'],'same_namespace_final':final}
  (r/(n+'.json')).write_text(json.dumps(record,indent=2)+'\n')
  check(not any(x['state']=='live' for x in final),n+': no tracked owned live PID/starttime before next task')
  check(not any(x.get('survivors') for x in result['timing']['cleanup'].get('reaped') or []),n+': actual adapter final survivor list empty')
  lift.require_finished_cleanup(result)
  if n.startswith('timeout'):check(result.get('verdict_reason')=='timeout' and result['verdict']=='unknown',n+': real sourced Job timeout retains raw unknown and explicit timeout')
  else:check(result['verdict']=='proved',n+': same original sourced Job proves normally')
 # Exercise the actual SBY ladder caller on the saved real product. Only
 # the first stage outcome is mocked; no engine is run by this control.
 import sby_engine as helper
 import contextlib
 from types import SimpleNamespace
 request=json.loads((pathlib.Path(record['result']).parent/'engine/request.json').read_text())
 control=r/'controlled-stage-control.json';control.write_text(json.dumps({'deadline_monotonic':None,'stop':False}))
 request.update(work_dir=str(r/'controlled-stage'),control=str(control),supervised=False,stages=[['first','prove',5,None],['later','prove',5,None]])
 req=r/'controlled-stage-request.json';req.write_text(json.dumps(request,indent=2)+'\n')
 first={'stage':'first','mode':'prove','depth':5,'status':'TIMEOUT','engine_detail':{},'wall_s':0.1,'reaped':{'status':'incomplete: controlled member scan unavailable','survivors':[]}}
 with patch.object(helper,'run_stage',return_value=first) as launched,patch.object(helper,'tool_versions',return_value={}), (r/'controlled-stage.stdout').open('w') as stdout,contextlib.redirect_stdout(stdout):
  helper.cell(SimpleNamespace(request=str(req)))
 cell=json.loads((r/'controlled-stage/cell.json').read_text())
 check(launched.call_count==1 and cell['stages'][1]['status']=='NOT-STARTED','actual SBY ladder refuses later rung after incomplete scan with empty survivors')
 check(cell['stages'][0]['status']=='TIMEOUT','actual controlled ladder keeps original first TIMEOUT evidence')
 (r/'summary.json').write_text(json.dumps({'passed':len(checks),'checks':checks,'scope':'controlled OS branches plus actual source Jobs; no Coral retry','external_group_cap_s':120,'namespace':os.readlink('/proc/self/ns/pid')},indent=2)+'\n')
 return 0
if __name__=='__main__':raise SystemExit(main())
