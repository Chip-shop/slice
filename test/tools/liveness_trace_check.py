#!/usr/bin/env python3
"""Saved real tiny VCD, controlled record negatives; no solver/native execution."""
import copy
import json
from pathlib import Path
import shutil
import sys
import tempfile
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'scripts'))
from engines import trace as tracer
from engines import sby
from engines import verdict
from engines.raw import RawOutcome
import consflow_contract as contract
checks=[]
def check(ok,name):
    checks.append({'name':name,'pass':bool(ok)})
with tempfile.TemporaryDirectory() as td:
    d=Path(td);(d/'model').mkdir()
    corpus=ROOT/'test/corpora/liveness-trace'
    for name in ['trace.vcd','top.v','audit.tsv']:shutil.copyfile(corpus/name,d/name)
    shutil.copyfile(corpus/'design_smt2.smt2',d/'model/design_smt2.smt2')
    actual_cell=json.loads((corpus/'cell.json').read_text())
    cell=copy.deepcopy(actual_cell)
    stage=cell['stages'][0]
    expected_loop=actual_cell['stages'][0]['liveness_trace']
    reduction=stage['liveness_reduction'];loop=stage['liveness_trace']
    generated=reduction['generated']
    stage['work_dir']=str(d)
    reduction['audit_ref']['path']=str(d/'audit.tsv')
    loop['audit_ref']['path']=str(d/'audit.tsv');loop['trace']=str(d/'trace.vcd')
    cell['wrapper']['path']=str(d/'top.v')
    job={'job_id':'a'*64,'target':{'top':'native_test','sentence':'disable iff(rst) (system_top_valid && system_left_valid |-> s_eventually acc_out)'},'setup':{'clock':'clk','clock_edge':'posedge','clock_model':'single-declared-clock','reset':{'kind':'none','initial_state':'arbitrary'}},'premises':[{'label':'env'}]}
    record=d/'cell.json'
    def normalize(value):
        record.write_text(json.dumps(value));return tracer.normalize(job,{'format':'vcd','path':str(d/'trace.vcd')},{'record':str(record),'attempt_id':'controlled-metadata-on-saved-VCD'})
    normalized,why=normalize(cell)
    check(normalized is not None and not why,'checked saved VCD normalizes')
    evidence=normalized['sampling']['evidence']['liveness']
    check(all(evidence[k]==expected_loop[k] for k in ('loop_start','loop_end','state_bits')),'loop bounds and full-state width survive')
    check('veval_live_phase' in generated and evidence['state_bits']==3,'actual initial-state phase participates in full state')
    check(evidence['audit_ref']['sha256'] and evidence['kind']=='lasso','audit identity and lasso kind preserved')
    check(all(x['role']=='encoding-gadget' for x in normalized['signals'] if x['local_name'] in generated),'reduction wires are encoding gadgets')
    check(not normalized['liftable'] and normalized['liftable_conditions']['lasso_replay_supported']['ok'] is False,'lasso never consumed as finite prefix')
    check(not contract.validate_trace(normalized),'optional extension is legal Trace/2')
    kept=sby._stage_records(cell)[0]
    check(kept['liveness_reduction']==reduction and kept['liveness_trace']==loop,'Result stage record keeps reduction and lasso')
    for key,value in [('loop_start',2),('loop_end',50),('loop_start',True),('state_bits',0),('status','unchecked'),('kind','prefix'),('trace',str(d/'another.vcd'))]:
        bad=copy.deepcopy(cell);bad['stages'][0]['liveness_trace'][key]=value
        trace,why=normalize(bad);check(trace is None and why,'bad lasso refused: '+key+'='+str(value))
    bad=copy.deepcopy(cell);del bad['stages'][0]['liveness_trace']
    check(normalize(bad)[0] is None,'missing loop refused even if wrapper says live')
    bad=copy.deepcopy(cell);bad['stages'][0]['liveness_reduction']['audit_ref']['path']=str(d/'other-audit.tsv')
    check(normalize(bad)[0] is None,'loop/audit binding mismatch refused')
    bad=copy.deepcopy(cell);bad['stages'][0]['liveness_trace']['audit_ref']['sha256']='0'*64
    check(normalize(bad)[0] is None,'changed audit bytes identity refused')
    bad=copy.deepcopy(normalized);bad['liftable']=True
    check(bool(contract.validate_trace(bad)),'schema refuses lasso marked liftable')
    bad=copy.deepcopy(normalized);bad['sampling']['evidence']['liveness']['loop_end']=1
    check(bool(contract.validate_trace(bad)),'schema refuses empty loop')
    ordinary=copy.deepcopy(cell);ordinary['wrapper'].pop('liveness');ordinary['stages'][0].pop('liveness_reduction');ordinary['stages'][0].pop('liveness_trace')
    check('liveness_reduction' not in sby._stage_records(ordinary)[0] and 'liveness_trace' not in sby._stage_records(ordinary)[0], 'ordinary safety stage record shape stays unchanged')
    plain,why=normalize(ordinary)
    check(plain is not None and not contract.validate_trace(plain),'ordinary safety shape still normalizes without extension')
    check('liveness' not in (plain['sampling']['evidence'] or {}) and 'lasso_replay_supported' not in plain['liftable_conditions'],'ordinary trace shape gains no liveness fields')
    def mapped(status, stages, traces=None):
        raw=RawOutcome(status=status, extra={'stage_records':stages}, trace_paths=traces or [])
        return verdict.decide_sby(raw,'sby')
    bounded=copy.deepcopy(stage);bounded.update(mode='bmc',status='PASS',depth=10)
    bounded['engine_detail']={'engine':'smtbmc boolector','basecase':'pass'}
    for status in ['bounded-clean-to-K=10','unknown-after-escalation','timeout','adapter-timeout','proved-by-induction']:
        dec=mapped(status,[bounded])
        check(dec.verdict=='unknown' and dec.bound['value'] is None,'live prefix cannot become bounded-clean: '+status)
    proof=copy.deepcopy(stage);proof.update(mode='prove',status='PASS',engines='smtbmc boolector')
    proof['engine_detail']={'engine':'smtbmc boolector','induction_closed':True,'induction':'pass'}
    check(mapped('proved-by-induction',[proof]).verdict=='proved','compiled live reduction with confirmed induction can prove')
    for key,value in [('status','unavailable'),('schema','other')]:
        bad=copy.deepcopy(proof);bad['liveness_reduction'][key]=value
        check(mapped('proved-by-induction',[bad]).verdict=='unknown','unconfirmed reduction cannot prove: '+key)
    traces=[{'path':str(d/'trace.vcd'),'format':'vcd'}]
    dec=mapped('refuted',[stage],traces)
    check(dec.verdict=='refuted' and dec.bound['value'] is None,'checked unique lasso can map refuted without a live bound')
    for key,value in [('status','unchecked'),('loop_end',1),('loop_start',True),('state_bits',2),('trace',str(d/'wrong.vcd'))]:
        bad=copy.deepcopy(stage);bad['liveness_trace'][key]=value
        check(mapped('refuted',[bad],traces).verdict=='unknown','live mapper rejects bad lasso: '+key)
    check(mapped('refuted',[stage,stage],traces).verdict=='unknown','ambiguous FAIL lasso cannot certify')
    no_loop=copy.deepcopy(stage);no_loop.pop('liveness_trace')
    check(mapped('refuted',[no_loop],traces).verdict=='unknown','missing loop cannot certify raw refuted token')
    safety=copy.deepcopy(bounded);safety.pop('liveness_reduction');safety.pop('liveness_trace')
    check(mapped('unknown-after-escalation',[safety]).verdict=='bounded-clean','ordinary safety completed prefix still bounded-clean')
    raw=RawOutcome(status='refuted',extra={'stage_records':[stage]},trace_paths=traces,
                   premise_audit={'checked':False,'outcome':None})
    audited,withheld=verdict.apply_audit(verdict.decide_sby(raw,'sby'),raw)
    check(audited.verdict=='unknown' and withheld,'interrupted/missing premise audit cannot publish checked lasso')
    raw.premise_audit={'checked':True,'outcome':'all-premises-hold','basis':'explicit compiled-empty wrapper'}
    audited,withheld=verdict.apply_audit(verdict.decide_sby(raw,'sby'),raw)
    check(audited.verdict=='refuted' and not withheld,'explicit empty-premise success still requires separately checked lasso')
    # Frame indices come from the producer's smt_step, not guessed timestamps.
    sig,frames=tracer.read_vcd(str(d/'trace.vcd'));steps,_=tracer.vcd_steps(sig,frames)
    ids={v['name']:k for k,v in sig.items() if v['name'] in generated}
    vals={x['step']:x['values'] for x in steps}
    check(vals[expected_loop['loop_start']][ids['veval_live_current']]==vals[expected_loop['loop_end']][ids['veval_live_current']]==vals[expected_loop['loop_end']][ids['veval_live_saved']] and vals[expected_loop['loop_end']][ids['veval_live_loop']]=='1','fixture really has nonempty full-state equality witness')
print(json.dumps({'scope':'saved tiny real VCD; record metadata controlled; no new proof/native/backend','passed':sum(x['pass'] for x in checks),'total':len(checks),'checks':checks},indent=2))
sys.exit(0 if all(x['pass'] for x in checks) else 1)
