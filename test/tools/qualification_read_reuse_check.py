#!/usr/bin/env python3
"""Actual fixed-fact shapes, mocked read/reset boundary; no native/backend."""
import ast
import copy
import subprocess
import tempfile
import hashlib
import json
from pathlib import Path
import sys
from types import SimpleNamespace
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'scripts'))
import consflow_lift as lift
import consflow_product as product
import source_sigma
fixture=json.loads((ROOT/'test/corpora/qualification-read-reuse/actual-fixed-facts.json').read_text())
node=SimpleNamespace(instance=fixture['instance'],entry='controlled.test',label='controlled',job={'job_id':fixture['job_id']},setup_clock='clk',setup_edge='posedge',setup_model='single-declared-clock')
landing=dict(instance=node.instance,module=fixture['module'],premises=[],fixed_bindings=[f['design_binding']['relation'] for f in fixture['facts'].values()])
static=SimpleNamespace(nodes={node.instance:landing},graph={},route=lambda *args:None)
manifest={'assumes':fixture['facts']}
sigma={'edges':[dict(instance=node.instance,module=fixture['module'],bindings=[dict(port=node.instance+'.'+f['design_binding']['port'],direction='in',kind='constant',parent_expr=f['text'].split('==')[1].strip()) for f in fixture['facts'].values()])]}
checks=[]
def check(value,name):
    assert value,name
    checks.append(name)

def environment(premises=None, value=None, head=None, budget=None, checker=None, failed=False, implementation=None):
    with patch.object(lift,'compiled_premise_audit',return_value=[]),patch.object(lift,'compiled_premises',return_value=fixture['premises'] if premises is None else premises),patch.object(lift,'verified_product',return_value=(head or manifest,'controlled actual fact fixture')),patch.object(lift,'reset_report',return_value={'reasons':[]}),patch.object(source_sigma,'from_job',return_value=(None if failed else (sigma if value is None else value),{'reason':'controlled read','wall_s':0.1})) as read:
        if implementation is not None:
            for name in ('compiled_premise_audit','compiled_premises','verified_product','reset_report'):
                implementation.__globals__[name]=getattr(lift,name)
        if checker:
            with patch.object(product,'check_design_binding',side_effect=checker): result=(implementation or lift.environment_context)(node,static)
        else: result=(implementation or lift.environment_context)(node,static)
        return result,read.call_count
original_snapshot=copy.deepcopy(sigma)
result,calls=environment()
check(result['confirmed'] and calls==1 and len(result['source_sigma_reads'])==1,'two actual facts one physical read')
check(all(r['design_binding_checked'] for r in result['premises']) and [r['source_sigma']['reused_within_environment'] for r in result['premises']]==[False,True],'each actual fact checked and indexed consumption')
check(sigma==original_snapshot,'snapshot unchanged')
result,calls=environment([])
check(result['confirmed'] and calls==0 and not result['source_sigma_reads'],'no facts no read')
result,calls=environment()
check(calls==1,'second invocation revalidates read boundary')
for index in (0,1):
    bad=copy.deepcopy(manifest);label=fixture['premises'][index]['label'];bad['assumes'][label]['text']='invalid'
    result,calls=environment(head=bad)
    check(not result['confirmed'] and calls==1 and result['premises'][1-index]['design_binding_checked'],'bad fact cannot hide other fact '+str(index))
bad=copy.deepcopy(manifest)
for f in bad['assumes'].values():f['text']='invalid'
result,calls=environment(head=bad)
check(not result['confirmed'] and calls==0,'basic invalid facts never read')
nonunique=copy.deepcopy(sigma);nonunique['edges'][0]['bindings'].append(copy.deepcopy(nonunique['edges'][0]['bindings'][0]))
result,calls=environment(value=nonunique)
check(not result['confirmed'] and calls==1 and result['premises'][1]['design_binding_checked'],'nonunique binding refused independently')
result,calls=environment(failed=True)
check(not result['confirmed'] and calls==1 and not any(r['design_binding_checked'] for r in result['premises']),'missing/read failure never promotes')
changed=copy.deepcopy(sigma);changed['edges'][0]['module']='wrong-source'
result,calls=environment(value=changed)
check(not result['confirmed'] and calls==1,'changed source across calls cannot use earlier snapshot')
class Clock:
    value=100.0
    def __call__(self):return self.value
clock=Clock();original_check=product.check_design_binding;count=[0]
def spend(fact,place):
    count[0]+=1
    answer=original_check(fact,place)
    if count[0]==3:clock.value+=2
    return answer
with patch.object(source_sigma.time,'monotonic',clock):
    budget=source_sigma.QualificationBudget(1,10)
    with budget.stage('controlled-environment'):
        result,calls=environment(checker=spend)
    check(not result['confirmed'] and calls==1 and not result['premises'][1]['design_binding_checked'] and budget.remaining_s==0,'reuse obeys continuous budget and cannot promote after exhaustion')
# Execute only the baseline environment function, not a historical backend.
baseline_text=subprocess.run(['git','show','938afa5:scripts/consflow_lift.py'],cwd=ROOT,check=True,capture_output=True,text=True).stdout
baseline_tree=ast.parse(baseline_text)
baseline_node=next(n for n in baseline_tree.body if isinstance(n,ast.FunctionDef) and n.name=='environment_context')
baseline_globals=dict(lift.__dict__)
exec(compile(ast.Module(body=[baseline_node],type_ignores=[]),'baseline_environment_context','exec'),baseline_globals)
baseline=baseline_globals['environment_context']
def semantic(context):
    context=copy.deepcopy(context)
    context.pop('source_sigma_reads',None)
    for row in context['premises']:row.pop('source_sigma',None)
    return context
for label,arguments in [('positive',{}),('no-facts',{'premises':[]}),('nonunique',{'value':nonunique}),('read-failed',{'failed':True}),('bad-facts',{'head':bad})]:
    old,old_reads=environment(implementation=baseline,**arguments)
    new,new_reads=environment(**arguments)
    check(semantic(old)==semantic(new),'baseline fact/conclusion equality excluding read refs: '+label)
    if label=='positive':check(old_reads==2 and new_reads==1,'physical read reduction measured at boundary')
# Input identity still governs reuse; generator binary identity does not.
with tempfile.TemporaryDirectory() as directory:
    temporary=Path(directory);(temporary/'build').mkdir()
    executable=temporary/'build/veval';executable.write_bytes(b'not executable: mocked boundary')
    design=temporary/'actual-unit.v'
    design.write_bytes((ROOT/'test/corpora/evaluation-readiness/pe12-observation-design.v').read_bytes())
    digest=lambda path:hashlib.sha256(path.read_bytes()).hexdigest()
    frontend={'top':'controlled','file_order':[str(design)],'input_identities':[{'path':str(design),'sha256':digest(design)}]}
    source_sigma._CACHE.clear()
    answer=SimpleNamespace(returncode=0,stdout=json.dumps(sigma),stderr='')
    with patch.object(source_sigma,'ROOT',temporary),patch.object(source_sigma,'BUILD',temporary/'build'),patch.object(source_sigma.subprocess,'run',return_value=answer) as boundary:
        first,audit=source_sigma.read(frontend,True)
        second,hit=source_sigma.read(frontend,True)
        check(first==second and hit['cache_hit'] and boundary.call_count==1,'actual source read verifies repeated cache content')
        key=next(iter(source_sigma._CACHE));source_sigma._CACHE[key][0]['edges']=[]
        recovered,audit=source_sigma.read(frontend,True)
        check(recovered['edges'] and not audit['cache_hit'] and boundary.call_count==2,'actual corrupted cache is rebuilt not reused')
        executable.write_bytes(b'changed native identity: still not executable')
        recovered,audit=source_sigma.read(frontend,True)
        check(recovered['edges'] and audit['cache_hit'] and boundary.call_count==2,'changed binary does not invalidate unchanged source inputs')
        design.write_bytes(design.read_bytes()+b'\n// changed bytes\n')
        rejected,audit=source_sigma.read(frontend,True)
        check(rejected is None and boundary.call_count==2,'changed source bytes refuse before mocked native')
    source_sigma._CACHE.clear()
print(json.dumps({'passed':len(checks),'checks':checks,'scope':'real fact shapes; read/reset/compiled metadata boundaries controlled; no proof'},indent=2))
