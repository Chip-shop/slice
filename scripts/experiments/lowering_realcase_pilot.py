#!/usr/bin/env python3
"""One real specialized instance: three fixed-scenario functional arms.

Case material is fixed before runs. No baseline hardwork/speedup estimates.
Source/design/target semantics are the same in all three arms.
"""
import argparse
import hashlib
import json
import shutil
import sys
import time
import copy
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'scripts'))
import consflow_local_contracts as dev
import consflow_product as product
import consflow_lift as lift
import local_contracts as relations
import sby_engine
import consflow_contract as contract
from engines.trace import read_vcd,vcd_steps
import lowering_realcase_manual as manual


def run(case_dir,work):
    started=time.monotonic();case_dir=Path(case_dir).resolve();work=Path(work).resolve();work.mkdir(parents=True,exist_ok=True)
    case=json.loads((case_dir/'case-card.json').read_text())
    extraction=json.loads((case_dir/'extraction.json').read_text())
    if product.sha256(case_dir/'design.v')!=extraction['output_sha256']:
        raise ValueError('extracted specialized design differs from fixed extraction')
    actual_source=relations.source_entries(case_dir/'source.sv')
    if actual_source['p_hold_cancel']['text']!=case['source_sentence']:
        raise ValueError('source target changed from pre-run fixed contract')
    for path,digest in case['input_sha256'].items():
        if product.sha256(ROOT/path)!=digest:raise ValueError('original input changed: '+path)
    for name in ('case-card.json','manual-assets.json','source.sv','design.v','extraction.json'):
        if case_dir/name != work/name:shutil.copyfile(case_dir/name,work/name)
    source=work/'source.sv';design=[work/'design.v'];entry=case['source_entry'];instance=case['target_instance'];top=case['source_top']
    rows={};nodes={};arm_work={};states={};products={};checks=[]
    def check(ok,name):
        checks.append({'name':name,'passed':bool(ok)})
    for arm in ('ports-only','manual','automatic'):
        arm_start=time.monotonic();base=work/arm;gen_start=time.monotonic()
        out,log,cert,sigma=dev.generate(str(source),design,top,base/'generation',16)
        correspondence=json.loads((base/'generation/correspondence.json').read_text())
        check(all(r['status']=='checked' for r in correspondence),arm+' full independent correspondence')
        scenario=[]
        for path in out.rglob('*_spec.sv'):scenario.append(dev.startup_reset_variant(path,path))
        dev.save(base/'reset-scenario.json',scenario)
        original=next(p for p in out.rglob('*_spec.sv') if product.manifest(p)['instance']==instance)
        env=None;manual_target=None
        if arm=='manual':
            env,manual_source=manual.prepare(source,cert,sigma,entry,instance,original,work/'manual-assets.json',base/'manual-preparation')
            manual_target=manual.normalize_target(manual_source,design,base/'manual-normalization')
            manual.replace_target(original,original,'p_hold_cancel',manual_target)
            check_rows=relations.annotate(log,out,cert,sigma,source)
            check(all(r['status']=='checked' for r in check_rows),'manual supplied sentence independently matches original source')
        elif arm=='automatic':
            env=relations.generate_environment(cert,sigma,source,instance,'e',relations.port_types(original))
        selected_out=out
        if env:
            selected_out=base/'variant-out';selected_out.mkdir(parents=True,exist_ok=True)
            dev.variant(original,selected_out/original.name,environment=env);dev.save(base/'environment.json',env)
        generation_s=time.monotonic()-gen_start
        state=dev.static(log);job_start=time.monotonic();index=dev.jobs(selected_out,log,design,base,state.design_under_study());job_generation_s=time.monotonic()-job_start
        node=dev.attempt(dev.selected(index,base,entry,instance),base)
        judgement=lift.evaluate(node,state,lift.Index([node]))
        nodes[arm]=node;states[arm]=state;products[arm]=lift.verified_product(node)[0];arm_work[arm]=base
        rows[arm]={'verdict':node.verdict,'result_ref':node.path,'d2':judgement.as_json(),
                   'target':product.manifest(products[arm]['path'])['targets']['p_hold_cancel'],
                   'compiled_premises':node.premises,'generation_check_s':generation_s,'job_generation_s':job_generation_s,
                   'adapter_elapsed_s':node.result['timing']['elapsed_s'],'total_wall_s':time.monotonic()-arm_start,
                   'configuration':{'symeval':False,'peripheral_recovery':arm=='automatic','manual_assets':arm=='manual','reset_scenario':'startup-only','certificate_hops':16},
                   'manual_target':manual_target,'environment':env}
    # The same generated source and real parent, with the common scenario.
    base=arm_work['ports-only'];log=base/'generation/log';out=base/'generation/out'
    parent=states['ports-only'].nodes[instance]['parent']
    index=json.loads((base/'jobs/index.json').read_text());pnode=dev.attempt(dev.selected(index,base,entry,parent),work/'parent')
    rows['parent']={'verdict':pnode.verdict,'result_ref':pnode.path,'d2':lift.evaluate(pnode,states['ports-only'],lift.Index([pnode])).as_json(),'adapter_elapsed_s':pnode.result['timing']['elapsed_s']}
    treatment=nodes['automatic']
    # Parse original antecedent and bind through checked raw bits. This is an
    # auxiliary witness, separate from the target proof.
    source_body=relations.source_entries(source)['p_hold_cancel']['text'];head=source_body.index('(');end=sby_engine.balanced_end(source_body,head)
    active='!('+source_body[head+1:end]+')';ante=source_body[end+1:].split('|=>',1)[0].strip()
    cert=json.loads((arm_work['automatic']/'generation/certificate.json').read_text());sigma=json.loads((arm_work['automatic']/'generation/sigma.json').read_text())
    r,_,_,_=relations.peripheral(cert,sigma,instance);src=r.env(top);dst=r.env(instance)
    rename={n:next(iter(matches)) for n,(bits,signed) in src.items() if len(matches:=[m for m,(b,s) in dst.items() if b==bits and signed==s])==1}
    import re
    antecedent=re.sub(r'\b[A-Za-z_]\w*\b',lambda m:rename.get(m.group(),m.group()),'('+active+') && ('+ante+')')
    trigger=dev.trigger_cover(treatment,design,work/'trigger-cover',antecedent,'leaf-original-antecedent')
    parent_trigger=dev.trigger_cover(pnode,design,work/'parent-trigger-cover','('+active+') && ('+ante+')','parent-source-context-antecedent')
    forbidden=dev.trigger_cover(treatment,design,work/'forbidden-reset-cover','veval_started && !rst_n','forbidden-post-start-reset')
    original=Path(products['automatic']['path']);missing=work/'missing-schedule/out'/original.name
    dev.variant(original,missing,omit=['a_startup_reset'])
    index=dev.jobs(missing.parent,arm_work['automatic']/'generation/log',design,work/'missing-schedule',states['automatic'].design_under_study())
    missing_node=dev.attempt(dev.selected(index,work/'missing-schedule',entry,instance),work/'missing-schedule')
    negative=dev.trigger_cover(missing_node,design,work/'missing-schedule-cover','veval_started && !rst_n','controlled-missing-schedule-post-start-reset')
    # Physical-time interpretation of the ACTUAL compiled predicates: the
    # pair is evaluated continuously, not only at selected clock edges.
    parsed=sby_engine.parse_product(Path(products['automatic']['path']));wrapper=sby_engine.build_wrapper(parsed,[])['text']
    initial=bool(re.search(r'always @\* assume \(veval_started \|\| !rst_n\);',wrapper))
    release=bool(re.search(r'always @\* if \(veval_started\) assume \(\(?rst_n\)?\);',wrapper))
    schedule=[{'started':s,'rst_n':rst,'initial_predicate':bool(s or not rst),'release_predicate':bool(not s or rst),'allowed':bool((s or not rst) and (not s or rst))} for s in (0,1) for rst in (0,1)]
    pulse={'query':'post-start inter-edge pulse: started=1, rst_n=0','allowed':False,'actual_initial_predicate_found':initial,'actual_continuous_release_found':release,'truth_table':schedule,'scope':'continuous compiled predicates; default SBY additionally checks sampled realization, not arbitrary unconstrained event-driven async traces'}
    dev.save(work/'reset-discriminator.json',pulse)
    origin=r.root(('Verilog::$root.'+instance+'.e',0));strong=relations.validate_environment(cert,sigma,source,instance,origin,('const',False));dev.save(work/'overstrong-equal-zero.json',strong)
    def premise_pairs(node):return sorted((p.get('label') or '',p['text']) for p in node.premises)
    check(rows['ports-only']['verdict']=='refuted','real ports-only local refutation')
    check(rows['manual']['verdict']=='proved','real manual local induction proof')
    check(rows['automatic']['verdict']=='proved','real automatic local induction proof')
    check(rows['parent']['verdict']=='proved','independent parent induction proof')
    check(premise_pairs(nodes['manual'])==premise_pairs(nodes['automatic']),'manual and automatic exact compiled premise agreement')
    check(rows['manual']['target']['sentence']==rows['automatic']['target']['sentence']==rows['ports-only']['target']['sentence'],'three arms exact complete target agreement')
    check(all(not rows[a]['d2']['eligible'] for a in rows),'authored/generated conditions prevent unsupported source promotion')
    check(trigger['exit']==0 and bool(trigger['witnesses']),'actual original antecedent trigger witness')
    check(parent_trigger['exit']==0 and bool(parent_trigger['witnesses']),'actual parent source-context trigger under stalled sink')
    signals,frames=read_vcd(parent_trigger['witnesses'][0]);steps,error=vcd_steps(signals,frames)
    top_vars={d['name']:key for key,d in signals.items() if len(d['scope'])==1}
    witness=[{'step':s['step'],**{name:int(s['values'][key],2) for name,key in top_vars.items() if name in ('rst_n','outready','outvalid','c','invalid','veval_started') or name.startswith('veval_prem_')}} for s in steps if top_vars['rst_n'] in s['values']]
    dev.save(work/'parent-trigger-summary.json',{'vcd':parent_trigger['witnesses'][0],'steps':witness,'sampling':'SBY sampled-clock steps; continuous startup schedule excludes between-edge pulses'})
    check(not error and witness[0]['rst_n']==0 and witness[0]['veval_started']==0 and all(s['rst_n']==1 for s in witness[1:]),'source-context witness has original startup reset then continuous release')
    check(all(s['outready']==0 for s in witness) and any(s['rst_n']==1 and s['outvalid']==1 and s['c']==0 for s in witness),'source-context witness reaches original antecedent with sink stalled')
    check(all(v==1 for s in witness for n,v in s.items() if n.startswith('veval_prem_')),'source-context witness satisfies all compiled premises')
    check(forbidden['outcome']=='no-hit-within-bound' and not forbidden['witnesses'],'startup scenario has no post-start reset cover hit at steps 0 through 7')
    check(negative['exit']==0 and bool(negative['witnesses']),'missing continuous schedule admits post-start reset cover')
    check(initial and release and all(row['allowed']==(row['started']==row['rst_n']) for row in schedule),'actual compiled pair continuously excludes inter-edge pulse')
    check(strong['status']=='refuted' and strong['counterexample'] is not None,'overstrong equal-zero has independent legal counterexample')
    index=json.loads((arm_work['automatic']/'jobs/index.json').read_text());job=copy.deepcopy(json.loads(dev.selected(index,arm_work['automatic'],entry,instance).read_text()))
    next(p for p in job['premises'] if p['label']=='a_startup_reset')['discharge_status']='checked-conditional'
    job['job_id']=contract.job_id(job)
    errors=product.verify(job,product.manifest(products['automatic']['path']))
    dev.save(work/'controlled-false-scenario-proof.json',{'controlled_edit':'authored assumed scenario relabeled as checked; otherwise valid Job identity','errors':errors})
    check(any('discharge_status' in e['path'] for e in errors),'authored scenario cannot be falsely relabeled as independently checked')
    result={'case':case,'arms':rows,'trigger_cover':trigger,'parent_trigger_cover':parent_trigger,'forbidden_reset_cover':forbidden,'missing_schedule_cover':negative,'checks':checks,'passed':sum(c['passed'] for c in checks),'failed':sum(not c['passed'] for c in checks),'total_wall_s':time.monotonic()-started}
    dev.save(work/'comparison.json',result)
    print(json.dumps({'passed':result['passed'],'failed':result['failed'],'arms':{a:r['verdict'] for a,r in rows.items()},'total_wall_s':result['total_wall_s']},indent=2))
    return 1 if result['failed'] else 0


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--case-dir',required=True);parser.add_argument('--work',required=True);args=parser.parse_args()
    sys.exit(run(args.case_dir,args.work))
