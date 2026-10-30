#!/usr/bin/env python3
"""Real saved support shapes; controlled local audits/clock, no native/backend."""
import copy
import json
from pathlib import Path
import sys
import subprocess
import types
from types import SimpleNamespace
from unittest.mock import patch
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT/'scripts'))
import consflow_lift as lift
import consflow_contract as contract
import source_sigma as sigma
fixture = json.loads((ROOT/'test/corpora/qualification-support-evaluation/actual-support-shape.json').read_text())
checks = []
def check(ok, name):
    checks.append({'name': name, 'pass': bool(ok)})
def node(case):
    r = case['result']
    return SimpleNamespace(proof_id=r['identity']['attempt_id'], attempt_id=r['identity']['attempt_id'],
        job_id=r['identity']['job_id'], arm_id='workflow', entry=r['target']['source_entry'],
        instance=r['target']['instance'], outcome=r['outcome'], verdict=r['verdict'],
        method=r['evidence']['method_token'], product=r['product'], premises=copy.deepcopy(r['premises']),
        inputs={x['role']+':'+x['sha256'] for x in r['verified_inputs']}, engine='sby',
        path=case['ref']['path'], result=copy.deepcopy(r))
a,b = [node(x) for x in fixture['cases']]
edges = fixture['edges']
# Selected owners/premise tiers are controlled from real saved edge occurrences.
selected = {n.proof_id:[e['to'] for e in edges if e['from']==n.proof_id] for n in (a,b)}
for n in (a,b):
    n.premises = [{'kind':'transported-assume', 'label':n.entry, 'scope':n.instance}]
local = []
def context(n,*args,**kwargs):
    local.append(n.proof_id)
    return []
def tiers(n,p,s,i):
    return 'unconditional', selected.get(n.proof_id, [])
static = SimpleNamespace(route=lambda *a: {'result':'full','route':[{}]}, design_under_study=lambda:'source-root')
patches = [patch.object(lift,'correspondence_context',context),
           patch.object(lift,'source_context',lambda n:(True,[],{})),
           patch.object(lift,'environment_context',lambda *a,**k:{'confirmed':True,'reasons':[]}),
           patch.object(lift,'premise_tier',tiers),
           patch.object(lift,'history_difference',lambda *a:{'kind':'unchanged'})]
for p in patches:p.start()
try:
    idx=lift.Index([a,b])
    j=lift.evaluate(a,static,idx)
    check(not j.ok and local==[a.proof_id], 'actual refuted shape audits local only, no owner expansion')
    check(j.support==selected[a.proof_id] and len(j.support_qualification)==len(j.support), 'all duplicate direct support occurrences retained')
    check(all(x['status']=='not-evaluated' and x['reason']=='current-attempt-not-proof' for x in j.support_qualification), 'explicit skipped qualifications never claim soundness')
    check(all(x['owner_instance']==b.instance and x['from_instance']==a.instance for x in j.support_qualification), 'origin and owner instance remain attached')
    old=copy.deepcopy(a)
    a.verdict='proved';a.method=next(iter(lift.UNBOUNDED_TOKENS));local.clear()
    j=lift.evaluate(a,static,idx)
    check(not j.ok and local.count(b.proof_id)==len(selected[a.proof_id]), 'proved parent audits each selected nonproof owner without cache')
    check(all(x['status']=='refused' for x in j.support_qualification), 'nonproof owner cannot discharge proved parent')
    b.verdict='proved';b.method=a.method;local.clear()
    j=lift.evaluate(a,static,idx)
    check(not j.ok and any('usable' in x or 'cycle' in x for x in j.reasons), 'proved cyclic support remains rejected')
    check(not lift.evaluate(a,static,idx,seen={a.proof_id}).ok, 'path seen cannot authorize self support')
    selected[b.proof_id]=[]
    check(lift.evaluate(a,static,idx).ok, 'proved acyclic selected owner remains usable')
    other=copy.deepcopy(b);other.arm_id='another';other.proof_id+='other'
    check(lift.Index([other]).proof_for(a.arm_id,b.entry,b.instance) is None, 'owner selection remains arm specific')
    idx2=lift.Index([old,b]);check(idx2.proof_for(b.arm_id,b.entry,b.instance) is b, 'proved candidate still selected by original Index')
    with patch.object(lift,'source_context',lambda n:(False,['controlled bad Job'],{})):
        check(not lift.evaluate(a,static,idx).ok, 'controlled invalid Job context still refuses')
    with patch.object(lift,'correspondence_context',lambda *a,**k:['controlled changed Product']):
        check(not lift.evaluate(a,static,idx).ok, 'controlled changed Product still refuses')
    baseline = types.ModuleType('support_baseline')
    baseline.__file__ = str(ROOT/'scripts/consflow_lift.py')
    code = subprocess.run(['git','show','a143dc3:scripts/consflow_lift.py'], cwd=ROOT,
                          check=True, capture_output=True, text=True).stdout
    exec(compile(code, baseline.__file__, 'exec'), baseline.__dict__)
    with patch.object(baseline,'correspondence_context',context), patch.object(baseline,'source_context',lambda n:(True,[],{})), patch.object(baseline,'environment_context',lambda *a,**k:{'confirmed':True,'reasons':[]}), patch.object(baseline,'premise_tier',tiers):
        for outcome, verdict in [('completed','refuted'),('completed','proved'),('not-run','unknown')]:
            candidate=copy.deepcopy(a);candidate.outcome=outcome;candidate.verdict=verdict
            new=lift.evaluate(candidate,static,idx);oldj=baseline.evaluate(candidate,static,idx)
            check((new.ok,new.tier,new.support)==(oldj.ok,oldj.tier,oldj.support),
                  'controlled baseline eligibility/tier/support comparison: '+outcome+'/'+verdict)
    # Actual clock control: no native/read calls; spend only local audit time.
    now=[100.0]
    def spend(n,*args,**kw):
        local.append(n.proof_id);now[0]+=0.3;return []
    budget=sigma.QualificationBudget(0.5)
    with patch.object(sigma.time,'monotonic',lambda:now[0]),patch.object(lift,'correspondence_context',spend):
        with budget.stage('pure-python-support') as stage:
            j=lift.evaluate(a,static,idx)
    check(not j.ok and stage.reason and budget.remaining_s==0, 'continuous deadline stops pure Python owner traversal')
    local.clear();budget=sigma.QualificationBudget(0.2)
    with patch.object(sigma.time,'monotonic',lambda:now[0]),patch.object(lift,'correspondence_context',spend):
        ledger=lift.build({'id':'controlled','log':None,'attempt_roots':[]},
            [{'arm_id':'workflow','role':'workflow','measurement_scope':'full'}],static,[a,b],qualification=budget)
    check(len(ledger['attempts'])==2 and len(ledger['proof_nodes'])==2 and sum(len(z['source']['landings']) for p in ledger['properties'] for z in p['arms'])==2, 'deadline fallback preserves complete raw membership')
    check(all(p['arms'][0]['source']['status']=='unknown' for p in ledger['properties']), 'expired fold cannot retain source promotion')
    check(all(not x['d2']['eligible'] for x in ledger['proof_nodes']), 'expired fold invalidates all eligibility')
    check(not contract.validate_lift(ledger), 'partial fallback remains legal consflow-lift/1')
    check(len(local)==1, 'fallback does not reevaluate tree or unvisited node')
    check([x['verdict'] for x in ledger['attempts']]==['proved','proved'], 'raw Result verdicts unchanged by budget refusal')
    budget=sigma.QualificationBudget(0.2)
    with patch.object(sigma.time,'monotonic',lambda:now[0]),patch.object(lift,'correspondence_context',spend):
        ledger=lift.build({'id':'controlled','log':None,'attempt_roots':[]},
            [{'arm_id':'workflow','role':'workflow','measurement_scope':'full'},
             {'arm_id':'empty','role':'workflow','measurement_scope':'full'}],
            static,[a,b],qualification=budget)
    check(all(p['arms'][1]['source']['status']=='not-generated' and not p['arms'][1]['source']['landings'] for p in ledger['properties']), 'expired budget preserves empty-arm not-generated')
    check(all(p['arms'][0]['source']['status']=='unknown' for p in ledger['properties']) and all(not x['d2']['eligible'] for x in ledger['proof_nodes']), 'empty-arm fix preserves all populated-arm eligibility revocation')
    check(not contract.validate_lift(ledger), 'empty-arm expired ledger remains schema valid')
    # A completed source's evidence must survive a later node interruption.
    selected[a.proof_id]=[];local.clear();budget=sigma.QualificationBudget(0.5)
    with patch.object(sigma.time,'monotonic',lambda:now[0]),patch.object(lift,'correspondence_context',spend):
        ledger=lift.build({'id':'controlled','log':None,'attempt_roots':[]},
            [{'arm_id':'workflow','role':'workflow','measurement_scope':'full'}],static,[a,b],qualification=budget)
    landings=[z for p in ledger['properties'] for ar in p['arms'] for z in ar['source']['landings']]
    check(any(z['history'].get('kind')=='unchanged' for z in landings), 'completed local landing audit retained after subsequent deadline')
    check(all(not z['d2']['eligible'] for z in landings), 'completed local proof unusable after fold deadline')
    old.instance='source-root';old.result['trace']={'normalized':'controlled-trace'}
    with patch.object(lift,'root_context',return_value={'confirmed':True,'reasons':[]}) as rc:
        status=lift.source_status(old.entry,old.arm_id,[old],static,lift.Index([old]))
    check(status['status']=='refuted' and rc.call_count==2, 'D2 nonproof shortcut does not bypass independent root refutation checks')
    check(lift.classify_ancestor(old,lift.Judgement(False))[0] is None, 'audited refuted replay still progresses independently of D2')
    old.result['evidence']['status_token']=lift.UNAUDITED_TOKEN
    check(lift.classify_ancestor(old,lift.Judgement(False))[0]=='not-decided-at', 'unaudited counterexample still rejected')
    check(lift.source_effect({'stop_reason':'root-reached'},False)['source_status']=='refuted-below', 'root source effect still requires original context')
finally:
    for p in reversed(patches):p.stop()
print(json.dumps({'scope':'saved support shape plus controlled local/clock/metadata boundaries; no native/backend/profile', 'passed':sum(x['pass'] for x in checks), 'total':len(checks),'checks':checks},indent=2))
sys.exit(0 if all(x['pass'] for x in checks) else 1)
