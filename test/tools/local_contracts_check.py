#!/usr/bin/env python3
"""Sourced real backend acceptance for local-contracts wave 1.

Hardware sources are the unchanged handshake/sby/partial/whole-design-sole
unit corpora, each carrying its own original RTL provenance. The slice
consumer adds a TEST-ONLY observation over partial_unit's actual lane shape;
it is not a new architectural requirement. Controlled edits below are
consumer/correspondence negatives, never hardware findings or solver output.
"""
import argparse
import copy
import json
import re
import sys
import time
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(ROOT/'scripts'),str(ROOT/'test/tools')]
import consflow_lift as lift
import consflow_product as product
import consflow_local_contracts as dev
import local_contracts as relations
from adapter_common import Report


def design_only(source,dest):
    text=Path(source).read_text()
    text=re.sub(r'\w+\s*:\s*(?:assert|assume)\s+property\s*\(.*?\);','',text,flags=re.S)
    dest.write_text('// EXTRACTED TEST DESIGN from '+str(source)+'; property statements omitted for SBY RTL reader.\n'+text)
    return str(dest)


def suite(work):
    work=Path(work).resolve();work.mkdir(parents=True,exist_ok=True);started=time.monotonic();report=Report();check=report.check;summary={}
    # W3 runs from untouched normal source input. There is no candidate input.
    handshake=dev.experiment('test/tools/handshake_valid_unit.sv',['test/tools/handshake_valid_unit_design.v'],'handshake_valid_unit','handshake_valid_unit.p_holds_while_stalled','handshake_valid_unit.u_dut.valid_reg','e',work/'handshake')
    check(handshake['control']['verdict']=='refuted','real original leaf control refuted')
    check(handshake['treatment']['verdict']=='proved','real treatment proved under the auto relation')
    check(handshake['parent']['verdict']=='proved','independent parent proved original property')
    check(not handshake['treatment']['d2']['eligible'],'new environment identity keeps source promotion conditional')
    check(handshake['trigger_cover']['status'].startswith('PASS') and bool(handshake['trigger_cover']['witnesses']),'original antecedent has a real treatment cover witness')
    env=json.loads((work/'handshake/environment.json').read_text());strong=json.loads((work/'handshake/overstrong-equal-zero.json').read_text())
    check(env['check']['status']=='checked' and env['check']['legal_valuations']==4,'peripheral query checked with four legal symbolic-output valuations')
    check(strong['status']=='refuted' and strong['counterexample'] is not None,'overstrong e==0 independently rejected')
    summary['handshake']=handshake

    # W1 genuine weaker environment: generate a new product omitting a
    # source assumption, actually compile it, and use the ordinary lift path.
    hwork=work/'handshake/control';hlog=hwork/'log';hout=hwork/'out'
    omission=work/'omission';out=omission/'out';out.mkdir(parents=True,exist_ok=True)
    original=hout/'handshake_ff_spec.sv'
    dev.variant(original,out/original.name,omit=['a_sink_stalled'])
    hstate=dev.static(hlog)
    index=dev.jobs(out,hlog,['test/tools/handshake_valid_unit_design.v'],omission,hstate.design_under_study())
    node=dev.attempt(dev.selected(index,omission,'handshake_valid_unit.p_ready_when_empty','handshake_valid_unit.u_dut'),omission)
    judgement=lift.evaluate(node,hstate,lift.Index([node]));fold=lift.source_status(node.entry,'workflow',[node],hstate,lift.Index([node]))
    check(node.verdict=='proved' and judgement.ok and fold['status']=='verified','real safe omission proof qualifies through ordinary source fold')
    check(not any(p['kind']=='transported-assume' for p in node.premises),'omitted sink assumption was actually absent from compiled product')
    summary['safe_omission']={'result_ref':node.path,'verdict':node.verdict,'d2':judgement.as_json(),'source_status':fold['status'],'compiled_premises':node.premises,'kind':'safe omission, not partial-expression weakening'}

    # W1 explicit empty graph context from unchanged sourced PLENA clear-arm
    # corpus. No fixture edits create this positive, and no reset is invented.
    empty=work/'empty';empty.mkdir(parents=True,exist_ok=True)
    edesign=design_only('test/tools/whole_design_sole_unit.sv',empty/'design.v')
    eout,elog,ecert,esigma=dev.generate('test/tools/whole_design_sole_unit.sv',[edesign],'whole_design_sole_unit',empty)
    estate=dev.static(elog);index=dev.jobs(eout,elog,[edesign],empty,estate.design_under_study())
    enode=dev.attempt(dev.selected(index,empty,'whole_design_sole_unit.p_leaf_clear_zeroes','whole_design_sole_unit.u_dut.u_leaf'),empty)
    judgement=lift.evaluate(enode,estate,lift.Index([enode]));fold=lift.source_status(enode.entry,'workflow',[enode],estate,lift.Index([enode]))
    check(estate.nodes[enode.instance]['premises']==[] and enode.premises==[],'known actual landing explicitly records and compiles empty environment')
    check(enode.verdict=='proved' and judgement.ok and fold['status']=='verified','real empty environment proof qualifies through ordinary source fold')
    summary['empty']={'result_ref':enode.path,'verdict':enode.verdict,'d2':judgement.as_json(),'source_status':fold['status'],'reset':enode.setup_reset}

    # W2 original PLENA nonzero input slice consumes as its original role,
    # while a test-only output observation creates a real automatic Job.
    partial=work/'partial';partial.mkdir(parents=True,exist_ok=True)
    raw=Path('test/tools/partial_unit.sv').read_text()
    query="\n    // TEST-ONLY conversion/consumer observation, known from lane's copied registered OR.\n    p_lane_observed: assert property (@(posedge clk)\n        in_top_element[23:20] != 4'h0 |=> o_lane);\n"
    raw=raw.replace('module partial_unit(', 'module partial_consumer_unit(')
    end=raw.rfind('endmodule');raw=raw[:end]+query+raw[end:]
    source=partial/'source.sv';source.write_text('// TEST-ONLY extension of unchanged test/tools/partial_unit.sv. RTL and original property statements copied verbatim; wrapper renamed.\n'+raw)
    pdesign=design_only(source,partial/'design.v')
    pout,plog,pcert,psigma=dev.generate(str(source),[pdesign],'partial_consumer_unit',partial)
    pstate=dev.static(plog);index=dev.jobs(pout,plog,[pdesign],partial,pstate.design_under_study())
    pnode=dev.attempt(dev.selected(index,partial,'partial_consumer_unit.p_lane_observed','partial_consumer_unit.u_lane2'),partial)
    judgement=lift.evaluate(pnode,pstate,lift.Index([pnode]))
    check(pnode.verdict=='proved' and judgement.ok,'real nonzero slice generated target is compiled and used by normal qualification')
    check({p['label'] for p in pnode.premises}=={'p_lane_high','p_lane_low'},'original slice assertions retain host-assume landing and are actually consumed')
    checked=[r for r in json.loads((partial/'correspondence.json').read_text()) if r['instance']==pnode.instance]
    check(all(r['status']=='checked' for r in checked),'raw elaborated bit equalities independently check original slices and automatic observation')
    summary['partial']={'source':str(source),'result_ref':pnode.path,'verdict':pnode.verdict,'d2':judgement.as_json(),'correspondence':checked,'role':'original p_lane_high/low assume-only; new observation test-only assertion'}

    # W1 root refutation, using fresh sourced RTL and actual SBY.
    rootwork=work/'root';rout,rlog,rcert,rsigma=dev.generate('test/tools/sby_unit.sv',['test/tools/sby_unit_design.v'],'sby_unit',rootwork)
    rstate=dev.static(rlog);index=dev.jobs(rout,rlog,['test/tools/sby_unit_design.v'],rootwork,rstate.design_under_study())
    rnode=dev.attempt(dev.selected(index,rootwork,'sby_unit.p_stream_sets','sby_unit.u_dut'),rootwork)
    rindex=lift.Index([rnode]);context=lift.root_context(rnode,rstate)
    fold=lift.source_status(rnode.entry,'workflow',[rnode],rstate,rindex)
    check(rnode.verdict=='refuted' and context['confirmed'] and fold['status']=='refuted','real audited root refutation qualifies with actual source sentence/context')
    # CONTROLLED evidence edits over this real compiled reset environment.
    # Missing field identities must not identify an anonymous reset premise.
    for field in ({}, {'derived_entry': None}, {'derived_entry': ''}):
        unrelated={'schema':'consflow-symeval/3','id':'field:controlled-unrelated',
                   'instance':rnode.instance,'status':'failed','field':field}
        env=lift.environment_context(rnode,rstate,[unrelated])
        check(env['confirmed'],'unrelated failed /3 with absent identity does not contaminate real reset/binding context: %r' % field)
    premise=next(p for p in rnode.premises if p.get('kind')=='transported-assume')
    name=premise['source_entry'];state=copy.deepcopy(rstate)
    state.route(name,rnode.instance)['route'].append({'kind':'symeval','relation':'field:controlled-required'})
    env=lift.environment_context(rnode,state,[])
    check(not env['confirmed'] and any('no /3 record' in r for r in env['reasons']),
          'actual field premise route still refuses a missing certificate')
    bad_record={'schema':'consflow-symeval/3','id':'field:controlled-required',
                'instance':rnode.instance,'status':'failed','field':{'derived_entry':name}}
    env=lift.environment_context(rnode,state,[bad_record])
    check(not env['confirmed'] and any('no validated /3 certificate' in r for r in env['reasons']),
          'actual field premise identity still refuses a failed certificate')
    bad_record['field']['derived_entry']=name+'.wrong'
    env=lift.environment_context(rnode,state,[bad_record])
    check(not env['confirmed'] and any('no /3 record' in r for r in env['reasons']),
          'actual field premise cannot borrow an unrelated named certificate')
    summary['root']={'result_ref':rnode.path,'root_context':context,'source_status':fold['status']}
    manifest={'schema':'consflow-lift-manifest/1','run_id':'local-contracts-root',
              'inputs':{'sources':['test/tools/sby_unit.sv'],'design':['test/tools/sby_unit_design.v'],
                        'top':'sby_unit','out':str(rout),'products':str(rout),'log':str(rlog)},
              'targets':[rnode.entry],
              'engine':{'name':'sby','method':'smtbmc','solver':'boolector','timeout_s':180,
                        'ladder':[['prove_d5','prove',5,None]]},
              'arms':[{'arm_id':'direct','role':'direct','measurement_scope':'ready-products'}]}
    dev.save(rootwork/'manifest.json',manifest)
    ledger=rootwork/'online-ledger.json';online_work=rootwork/'online';online_work.mkdir(parents=True,exist_ok=True)
    dev.run([sys.executable,ROOT/'scripts/consflow_lift.py','run','--manifest',rootwork/'manifest.json',
             '--arm','direct','--work',online_work,'--ledger',ledger],rootwork,'online-run')
    online=json.loads(ledger.read_text());online_source=next(p for p in online['properties'] if p['entry']==rnode.entry)['arms'][0]['source']['status']
    replay=lift.replay_run(manifest,'workflow',[str(rootwork/'attempts')],str(rootwork/'replay'))
    dev.save(rootwork/'replay.json',replay)
    replay_source=replay['chains'][0]['source_effect']['source_status']
    check(online_source==fold['status']==replay_source=='refuted','fold, real online run and replay agree on qualified root refutation')
    summary['root']['online_source']=online_source;summary['root']['replay_source']=replay_source

    probes=[]
    # CONTROLLED META EDITS; retained source/backend verdict is not re-run.
    def probe(name,ok,detail):
        check(ok,name);probes.append({'test_edit':name,'passed':ok,'detail':detail})
    bad=copy.deepcopy(rnode);bad.premises=[];bad.result['premises']=[];bad.result['product']['verified_premises']=[]
    c=lift.root_context(bad,rstate);f=lift.source_status(bad.entry,'workflow',[bad],rstate,lift.Index([bad]))
    probe('controlled missing original root environment refuses source refutation',not c['confirmed'] and f['status']=='refuted-below',c)
    # Same entry/label, internally consistent alternate target: the
    # correspondence saved against original source must reject the sentence.
    bad=copy.deepcopy(rnode);changed=bad.sentence.replace('acc_out','!acc_out');bad.sentence=changed;bad.result['target']['sentence']=changed;bad.job['target']['sentence']=changed
    original_manifest,_=lift.verified_product(rnode);snapshot=work/'controlled-wrong-target.sv';snapshot.write_text(Path(original_manifest['path']).read_text().replace(original_manifest['targets'][rnode.label]['sentence'],changed))
    for v in bad.result['verified_inputs']:
        if v['role']=='product':v['snapshot_path']=str(snapshot)
    c=lift.root_context(bad,rstate)
    probe('controlled wrong root target with same identity/context refuses source refutation',not c['confirmed'] and any('correspondence' in r for r in c['reasons']),c)
    # A qualifying proof beside an unqualified root refutation cannot conflict.
    conflict_state=copy.deepcopy(hstate)
    bad.entry=node.entry;bad.instance=node.instance
    bad.result['target']['source_entry']=node.entry;bad.result['target']['instance']=node.instance
    bad.job['target']['source_entry']=node.entry;bad.job['target']['instance']=node.instance
    f=lift.source_status(node.entry,'workflow',[node,bad],conflict_state,lift.Index([node,bad]))
    probe('controlled unqualified root refutation cannot form false conflict',f['status']=='verified',{'source_status':f['status']})
    for name,mutate in [
        ('missing environment field',lambda s:s.nodes[enode.instance].pop('premises')),
        ('unknown compiled premise',lambda s:None),
        ('wrong initial-state context',lambda s:None),
    ]:
        state=copy.deepcopy(estate);n=copy.deepcopy(enode);mutate(state)
        if name=='unknown compiled premise':
            n.premises.append({'kind':'environment-relation','source_entry':'uncommissioned.a','text':'always (e == 0)'})
            n.result['premises']=n.premises;n.result['product']['verified_premises']=n.premises
        if name=='wrong initial-state context':n.setup_reset['initial_state']='reset-asserted-at-0'
        j=lift.evaluate(n,state,lift.Index([n]));probe('controlled '+name+' refuses empty proof promotion',not j.ok,j.as_json())

    # W2 controlled correspondence variants over the very same source/evidence.
    head,entries=product.parse_product(pout/'lane_spec.sv');target=next(e for e in entries if e['label']=='p_lane_observed');target['_ports']=relations.port_types(pout/'lane_spec.sv')
    for name,mutate in [
        ('nonzero bit offset',lambda e:e.update(body=e['body'].replace('elem[7:4]','elem[3:0]'))),
        ('semantic port signedness',lambda e:e['_ports']['elem'].update(signed=True)),
        ('sampling edge',lambda e:e.update(clock_edge='negedge')),
        ('temporal delay/guard',lambda e:e.update(body=e['body'].replace('[1:1]','[2:2]'))),
    ]:
        t=copy.deepcopy(target);mutate(t);row=relations.check(pcert,str(source),target['source_entry'],head['instance'],t,psigma)
        probe('controlled '+name+' mismatch refuses checked correspondence',row['status']!='checked',row)
    capped=copy.deepcopy(pcert);capped['evidence']['complete']=False;row=relations.check(capped,str(source),target['source_entry'],head['instance'],target,psigma)
    probe('controlled incomplete certificate remains unverified',row['status']!='checked',row)
    failed=copy.deepcopy(pstate);failed.route(pnode.entry,pnode.instance)['correspondence']['status']='refuted';j=lift.evaluate(pnode,failed,lift.Index([pnode]))
    probe('checked-run relation failure blocks source use and keeps raw local proof',not j.ok and pnode.verdict=='proved',j.as_json())
    # W3 candidate negative over the original equations is a real relation
    # query; unsupported syntax/fragment tests are controlled certificate edits.
    hcert=json.loads((hwork/'certificate.json').read_text());hsigma=json.loads((hwork/'sigma.json').read_text())
    # Inject a leaf-body q constraint: the independent cut must ignore it.
    addition={'id':'=','sub':[{'id':'symbol','namedSub':{'identifier':{'id':'Verilog::$root.handshake_valid_unit.u_dut.valid_reg.q'},'type':{'id':'bool'}}},{'id':'constant','namedSub':{'value':{'id':'false'},'type':{'id':'bool'}}}]}
    # A direct cut-output constant is rejected, rather than treating q as
    # an internal body invariant. Output-symbol driver is never admissible.
    # Existing cut excludes q==internal body equations by scope.
    edited=copy.deepcopy(hcert);addition['sub'][1]={'id':'symbol','namedSub':{'identifier':{'id':'Verilog::$root.handshake_valid_unit.u_dut.valid_reg.internal_body'},'type':{'id':'bool'}}};edited['evidence']['equalities'].append(addition)
    generated=relations.generate_environment(edited,hsigma,'test/tools/handshake_valid_unit.sv','handshake_valid_unit.u_dut.valid_reg','e',relations.port_types(hout/'cdffr_spec.sv'))
    probe('controlled leaf combinational body is excluded from peripheral query',generated['check']['legal_valuations']==4,generated['check'])
    # Controlled formula probes of the bounded weakening checker; these do
    # not claim an automatically generated partial assumption production case.
    bit_a=('bits',False,(('a',0),));bit_b=('bits',False,(('b',0),))
    weaken=relations.implication(('always',('and',bit_a,bit_b)),('always',bit_a))
    strengthen=relations.implication(('always',bit_a),('always',('and',bit_a,bit_b)))
    probe('controlled always conjunction weakening is independently checked',weaken['status']=='checked',weaken)
    probe('controlled reverse implication rejects unsafe strengthening',strengthen['status']=='refuted',strengthen)
    hhead,hentries=product.parse_product(hout/'cdffr_spec.sv')
    htarget=next(e for e in hentries if e['label']=='p_holds_while_stalled');htarget['_ports']=relations.port_types(hout/'cdffr_spec.sv')
    for name,change in [('source guard removal',lambda t:t.update(body=t['body'].replace('rst_n && ',''))),
                        ('wrong initial reset predicate',lambda t:t.update(_initial_reset={'source_entry':'handshake_valid_unit.reset_contract_power_on','predicate':'rst_n'})),
                        ('wrong clock binding',lambda t:t.update(clock='c'))]:
        t=copy.deepcopy(htarget);change(t);row=relations.check(hcert,'test/tools/handshake_valid_unit.sv',t['source_entry'],hhead['instance'],t,hsigma)
        probe('controlled '+name+' refuses correspondence',row['status']!='checked',row)
    bad=copy.deepcopy(rnode);bad.result['evidence']['status_token']='refuted-unaudited';row=lift.root_context(bad,rstate)
    probe('controlled failed backend premise audit refuses root promotion',not row['confirmed'],row)
    bad=copy.deepcopy(enode);bad.verdict='bounded-clean';bad.result['verdict']='bounded-clean';j=lift.evaluate(bad,estate,lift.Index([bad]))
    probe('controlled bounded-clean remains unusable as proof',not j.ok,j.as_json())
    null=copy.deepcopy(estate);null.nodes[enode.instance]['premises']=None;j=lift.evaluate(enode,null,lift.Index([enode]))
    probe('controlled null environment differs from explicit empty list',not j.ok,j.as_json())
    # Even a semantically equivalent commutation is checked by an actual
    # finite query, not called refuted merely for differing ASTs.
    row=relations.expression_equivalence(('always',('and',bit_a,bit_b)),('always',('and',bit_b,bit_a)))
    probe('controlled commuted Boolean operands independently establish equivalence',row['status']=='checked',row)
    # A cut child's own constant driver must not constrain its output.
    constant=copy.deepcopy(hcert);addition['sub'][1]={'id':'constant','namedSub':{'value':{'id':'false'},'type':{'id':'bool'}}};constant['evidence']['equalities'].append(addition)
    generated=relations.generate_environment(constant,hsigma,'test/tools/handshake_valid_unit.sv','handshake_valid_unit.u_dut.valid_reg','e',relations.port_types(hout/'cdffr_spec.sv'))
    probe('controlled child-owned constant output driver stays outside peripheral query',generated['check']['legal_valuations']==4,generated['check'])
    # Controlled redundant/contradictory tie edits use the existing sourced
    # outready atom. Literal roots must never become free query dimensions.
    tied=copy.deepcopy(hcert)
    def find_source_outready(tree):
        if tree.get('id')=='symbol' and relations.identifier(tree)=='Verilog::$root.handshake_valid_unit.outready':return tree
        for operand in tree.get('sub',[]):
            found=find_source_outready(operand)
            if found:return found
        return None
    original_symbol=next(s for t in hcert['evidence']['equalities'] if (s:=find_source_outready(t)) is not None)
    tie={'id':'=','sub':[copy.deepcopy(original_symbol),{'id':'constant','namedSub':{'value':{'id':'false'},'type':copy.deepcopy(relations.typename(original_symbol))}}]}
    tied['evidence']['equalities'].append(tie)
    generated=relations.generate_environment(tied,hsigma,'test/tools/handshake_valid_unit.sv','handshake_valid_unit.u_dut.valid_reg','e',relations.port_types(hout/'cdffr_spec.sv'))
    probe('controlled redundant source tie preserves literal and four legal valuations',generated['check']['legal_valuations']==4,generated['check'])
    contradiction=copy.deepcopy(hcert);tie['sub'][1]['namedSub']['value']['id']='true';contradiction['evidence']['equalities'].append(tie)
    refused=False
    try:relations.generate_environment(contradiction,hsigma,'test/tools/handshake_valid_unit.sv','handshake_valid_unit.u_dut.valid_reg','e',relations.port_types(hout/'cdffr_spec.sv'))
    except relations.Unsupported:refused=True
    probe('controlled contradictory source tie produces no candidate',refused,{'refused':refused})
    summary['probes']=probes;summary['passed']=report.passes;summary['failures']=report.failures;summary['total_wall_s']=time.monotonic()-started
    dev.save(work/'acceptance.json',summary)
    return report.finish()


def main():
    p=argparse.ArgumentParser();p.add_argument('--evidence',required=True);a=p.parse_args();return suite(a.evidence)

if __name__=='__main__':sys.exit(main())
