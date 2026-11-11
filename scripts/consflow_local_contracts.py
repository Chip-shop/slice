#!/usr/bin/env python3
"""Develop checked local contracts from normal source RTL/spec input.

Example: --source test/tools/handshake_valid_unit.sv --design
 test/tools/handshake_valid_unit_design.v --top handshake_valid_unit
 --entry handshake_valid_unit.p_holds_while_stalled
 --instance handshake_valid_unit.u_dut.valid_reg --interface e --work DIR
The source sentence and target are never supplied as candidate input.
"""
import argparse
import hashlib
import json
import re
import subprocess
import sys
import time
from pathlib import Path

import consflow_lift as lift
import consflow_product as product
import local_contracts as relations
import sby_engine

ROOT=Path(__file__).resolve().parents[1]
VEVAL=ROOT/'build/veval'


def save(path,data):
    Path(path).parent.mkdir(parents=True,exist_ok=True)
    Path(path).write_text(json.dumps(data,indent=2)+'\n')


def run(argv,work,name):
    started=time.monotonic()
    done=subprocess.run([str(v) for v in argv],cwd=ROOT,capture_output=True,text=True)
    Path(work).mkdir(parents=True,exist_ok=True)
    Path(work,name+'.stdout').write_text(done.stdout)
    Path(work,name+'.stderr').write_text(done.stderr)
    save(Path(work,name+'.command.json'),{'argv':[str(v) for v in argv],'exit':done.returncode,'wall_s':time.monotonic()-started})
    if done.returncode:raise RuntimeError(name+' failed: '+done.stderr[-1500:])
    return done


def generate(source,design,top,work,certificate_hops=8,placement=None,tier2_notes=False):
    work=Path(work).resolve();out=work/'out';log=work/'log';cert=work/'certificate.json'
    def modules(path):
        raw=re.sub(r"/\*.*?\*/|//[^\n]*", "", Path(path).read_text(), flags=re.S)
        return set(re.findall(r"\bmodule\s+(\\\S+|[A-Za-z_]\w*)", raw))
    defined=modules(source)
    sources=[source]+[d for d in design if not modules(d).issubset(defined)]
    extra=[] if placement is None else ['--placement',placement]
    if tier2_notes:extra.append('--tier2-notes')
    run([VEVAL,'transport',*sources,'--top',top,'--out',out,'--log',log,'--no-symeval','--certificate',cert,'--certificate-hops',str(certificate_hops),*extra],work,'transport')
    done=run([VEVAL,'sigma',*sources,'--top',top,'--json'],work,'sigma')
    sigma=json.loads(done.stdout);save(work/'sigma.json',sigma)
    certificate=json.loads(cert.read_text())
    checked=relations.annotate(log,out,certificate,sigma,source);save(work/'correspondence.json',checked)
    return out,log,certificate,sigma


def jobs(out,log,design,work,root):
    argv=[sys.executable,ROOT/'scripts/consflow_jobs.py','--out',out,'--log',log,'--jobs',Path(work)/'jobs','--engine','sby','--timeout','180','--ladder','[["prove_d5", "prove", 5, null]]','--whole-design',root,'--whole-design-policy','keep']
    for d in design:argv += ['--design',d]
    run(argv,work,'jobs')
    return json.loads(Path(work,'jobs/index.json').read_text())


def attempt(job_path,work):
    done=run([sys.executable,ROOT/'scripts/engine_adapter.py','run','--job',job_path,'--out',Path(work)/'attempts'],work,'adapter')
    path=done.stdout.strip().split('\t')[-1]
    result=json.loads(Path(path).read_text())
    return lift.ProofNode('workflow',result,path)


def selected(index,work,entry,instance):
    row=next(r for r in index['jobs'] if r['source_entry']==entry and r['instance']==instance)
    return Path(work)/'jobs'/row['file']


def variant(original,destination,environment=None,omit=()):
    """Generate a new product from a preserved source product; no source edits."""
    text=Path(original).read_text()
    for label in omit:
        marker=re.search(r'^  '+re.escape(label)+r':\s*assume\s+property\s*\(',text,re.M)
        if marker is None:raise RuntimeError('omit did not name an assume: '+label)
        end=sby_engine.balanced_end(text,marker.end()-1)+1
        if text[end:end+1]!=';':raise RuntimeError('malformed assume block')
        start=text.rfind('  // Tier-1 --',0,marker.start())
        if start<0:raise RuntimeError('missing generated assume provenance block')
        text=text[:start]+text[end+1:]
        text=re.sub(r'^  // premises:([^\n]*)',lambda m:'  // premises: '+' '.join(n for n in m.group(1).split() if n!=label),text,flags=re.M)
    if environment:
        if environment['check']['status']!='checked':raise RuntimeError('unvalidated environment candidate')
        ident='env:'+hashlib.sha256(json.dumps(environment,sort_keys=True).encode()).hexdigest()
        environment['id']=ident
        block='\n  // from: environment.generated_relation\n  // route: peripheral-combinational\n  // arrival: checked-environment-consequence\n  // proof: checked-conditional\n  // environment-relation: '+ident+'\n  a_local_environment: assume property (@(posedge clk)\n      always ('+environment['candidate']+'));\n\n'
        text=text.replace('endmodule',block+'endmodule')
    Path(destination).parent.mkdir(parents=True,exist_ok=True);Path(destination).write_text(text)
    return environment


def static(log):
    return lift.StaticMap(lift.load(str(Path(log)/'graph.json')),lift.load(str(Path(log)/'discharge.json')),lift.load(str(Path(log)/'transport.json')))


def startup_reset_variant(original,destination):
    """Explicit authored continuous startup scenario, not a recovered relation.

    Existing point-delay encoding emits a continuous assume guarded by the
    initialized sampling-age bit. With the initial reset premise this fixes
    reset continuously to startup age, excluding between-edge reassertion.
    """
    parsed=sby_engine.parse_product(Path(original));reset=sby_engine.detect_reset(parsed)
    if not reset:raise RuntimeError('startup scenario requires an actual initial reset contract')
    released=reset['port'] if reset['polarity']=='active-low' else '!'+reset['port']
    record={'origin':'pilot-authored-scenario','status':'assumed-conditional',
            'scenario':'startup-only','clock':'clk','reset_port':reset['port'],
            'reset_polarity':reset['polarity'],'initial_predicate':reset['assume'],
            'continuous_release_predicate':'!veval_started || '+released,
            'sampling_age':'initialized 0; set to 1 at first posedge clk; never lowered',
            'scope':'continuous startup reset restriction; no arbitrary between-edge reset pulses',
            'relation_proved_from_RTL':False}
    ident='env:'+hashlib.sha256(json.dumps(record,sort_keys=True).encode()).hexdigest();record['id']=ident
    text=Path(original).read_text()
    block='\n  // Tier-1 -- authored verification scenario\n  // from: experiment.startup_reset\n  // route: pilot-authored-scenario\n  // arrival: assumed-startup-reset\n  // proof: assumed-conditional\n  // environment-relation: '+ident+'\n  a_startup_reset: assume property (@(posedge clk)\n      always [1:1] '+released+');\n\n'
    Path(destination).parent.mkdir(parents=True,exist_ok=True)
    Path(destination).write_text(text.replace('endmodule',block+'endmodule'))
    compiled=sby_engine.build_wrapper(sby_engine.parse_product(Path(destination)),[])
    record['compiled_release_lines']=[line for line in compiled['text'].splitlines() if 'assume' in line and released in line]
    if not any('if (veval_started)' in line and 'assume' in line and released in line for line in record['compiled_release_lines']):
        raise RuntimeError('startup scenario did not compile to continuous sampling-age restriction')
    return record


def trigger_cover(node,design,work,antecedent,auxiliary_role='original-antecedent-cover'):
    """Separate auxiliary cover uses the actual treatment assumptions/reset."""
    work=Path(work);work.mkdir(parents=True,exist_ok=True)
    manifest,_=lift.verified_product(node)
    parsed=sby_engine.parse_product(Path(manifest['path']))
    wrapper=sby_engine.build_wrapper(parsed,[])['text']
    wrapper=wrapper.replace('endmodule','  always @(posedge clk) cover ('+antecedent+');\nendmodule')
    (work/'cover.v').write_text(wrapper)
    names=[]
    for i,d in enumerate(design):
        dest='design%d.v'%i;(work/dest).write_text(Path(d).read_text());names.append(dest)
    configuration='[options]\nmode cover\ndepth 8\n\n[engines]\nsmtbmc boolector\n\n[script]\nread_verilog -formal -sv '+' '.join(names+['cover.v'])+'\nprep -top '+parsed['module']+'\n\n[files]\n'+'\n'.join(names+['cover.v'])+'\n'
    (work/'trigger.sby').write_text(configuration)
    from engines.config import default_oss_bin,look_up
    import os
    env=dict(os.environ);env['PATH']=str(default_oss_bin())+os.pathsep+env['PATH']
    started=time.monotonic();done=subprocess.run([look_up('sby',default_oss_bin()),'-f','trigger.sby'],cwd=work,capture_output=True,text=True,env=env,timeout=180)
    (work/'stdout').write_text(done.stdout);(work/'stderr').write_text(done.stderr)
    status=(work/'trigger/status').read_text().strip() if (work/'trigger/status').exists() else None
    outcome='witness-found' if status and status.startswith('PASS') else 'no-hit-within-bound' if status and status.startswith('FAIL') and 'Unreached cover statement' in done.stdout else 'execution-error-or-unknown'
    row={'auxiliary':auxiliary_role,'mode':'cover','depth':8,'step_bound':'0 through 7',
         'outcome':outcome,'status':status,'exit':done.returncode,'wall_s':time.monotonic()-started,'antecedent':antecedent,'witnesses':[str(p) for p in (work/'trigger').rglob('*.vcd')]}
    save(work/'result.json',row);return row


def experiment(source,design,top,entry,instance,interface,work,certificate_hops=8,reset_scenario=None):
    started=time.monotonic();work=Path(work).resolve()
    out,log,cert,sigma=generate(source,design,top,work/'control',certificate_hops)
    if reset_scenario:
        scenario_records=[]
        for path in out.rglob('*_spec.sv'):
            scenario_records.append(startup_reset_variant(path,path))
        save(work/'reset-scenario.json',scenario_records)
    state=static(log);root=state.design_under_study()
    index=jobs(out,log,design,work/'control',root)
    control=attempt(selected(index,work/'control',entry,instance),work/'control')
    parent=state.nodes[instance].get('parent')
    if not parent:raise RuntimeError('environment experiment needs a parent')
    parent_node=attempt(selected(index,work/'control',entry,parent),work/'parent')
    original=next(p for p in out.rglob('*_spec.sv') if product.manifest(p)['instance']==instance)
    environment=relations.generate_environment(cert,sigma,source,instance,interface,relations.port_types(original))
    r,_,_,_=relations.peripheral(cert,sigma,instance);origin=r.root(('Verilog::$root.'+instance+'.'+interface,0))
    overstrong=relations.validate_environment(cert,sigma,source,instance,origin,('const',False));save(work/'overstrong-equal-zero.json',overstrong)
    treatment_out=work/'treatment/out';treatment_out.mkdir(parents=True,exist_ok=True)
    variant(original,treatment_out/original.name,environment=environment);save(work/'environment.json',environment)
    treatment_index=jobs(treatment_out,log,design,work/'treatment',root)
    treatment=attempt(selected(treatment_index,work/'treatment',entry,instance),work/'treatment')
    # Recover the ORIGINAL antecedent from source syntax, then independently
    # locate each atom through bit equality. No expected property text input.
    source_text=relations.source_entries(source)[entry.split('.')[-1]]['text']
    active=None
    if source_text.startswith('disable iff'):
        head=re.match(r'disable\s+iff\s*\(',source_text);end=sby_engine.balanced_end(source_text,head.end()-1)
        active='!('+source_text[head.end():end]+')'
        source_text=source_text[end+1:].strip()
    if '|=>' not in source_text:raise RuntimeError('cover requires original nonoverlap antecedent')
    src_antecedent=source_text.split('|=>',1)[0].strip()
    if active:src_antecedent='('+active+') && ('+src_antecedent+')'
    renames={}
    src_env=r.env(top);dst_env=r.env(instance)
    for name,(bits,signed) in src_env.items():
        matches=[n for n,(b,s) in dst_env.items() if b==bits and s==signed]
        if len(matches)==1:renames[name]=matches[0]
    antecedent=re.sub(r'\b[A-Za-z_]\w*\b',lambda m:renames.get(m.group(0),m.group(0)),src_antecedent)
    cover=trigger_cover(treatment,design,work/'trigger-cover',antecedent)
    nodes=[control,parent_node,treatment];idx=lift.Index(nodes)
    result={'control':{'verdict':control.verdict,'result_ref':control.path,'wall_s':control.result['timing']['elapsed_s']},'parent':{'verdict':parent_node.verdict,'result_ref':parent_node.path,'wall_s':parent_node.result['timing']['elapsed_s'],'d2':lift.evaluate(parent_node,state,idx).as_json()},'treatment':{'verdict':treatment.verdict,'result_ref':treatment.path,'wall_s':treatment.result['timing']['elapsed_s'],'premises':treatment.premises,'d2':lift.evaluate(treatment,state,idx).as_json()},'environment_ref':str(work/'environment.json'),'overstrong_ref':str(work/'overstrong-equal-zero.json'),'trigger_cover':cover,'total_wall_s':time.monotonic()-started}
    save(work/'experiment.json',result);return result


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--source',required=True);p.add_argument('--design',required=True,action='append');p.add_argument('--top',required=True)
    p.add_argument('--entry',required=True);p.add_argument('--instance',required=True);p.add_argument('--interface',required=True);p.add_argument('--work',required=True)
    p.add_argument('--certificate-hops',type=int,default=8)
    p.add_argument('--reset-scenario',choices=['startup-only'],help='explicit authored continuous verification environment, not an RTL-derived fact')
    args=p.parse_args()
    try:
        result=experiment(args.source,args.design,args.top,args.entry,args.instance,args.interface,args.work,args.certificate_hops,args.reset_scenario)
    except relations.Unsupported as error:
        result={"outcome":"no-candidate","reason":str(error)}
        save(Path(args.work)/"no-candidate.json",result)
        print(json.dumps(result,indent=2));return 2
    print(json.dumps(result,indent=2));return 0

if __name__=='__main__':sys.exit(main())
