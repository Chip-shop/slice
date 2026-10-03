#!/usr/bin/env python3
"""T17 normal typed field generation and actual printed-AP semantic checks.

All answers are test oracles; none are inputs to transport. No chip campaigns.
Pyslang is development-only. Core veval and default CTest do not depend on it.
"""
import argparse
import copy
import hashlib
import importlib.metadata
import json
import re
import shutil
import sys
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(ROOT/'scripts'),str(ROOT/'test/tools')]
import consflow_local_contracts as dev
import consflow_lift as lift
import sva_support_table as support
import pyslang
from adapter_common import Report


def compile_sv(files):
    compilation=pyslang.Compilation()
    for file in files:compilation.addSyntaxTree(pyslang.SyntaxTree.fromFile(str(file)))
    engine=pyslang.DiagnosticEngine(compilation.sourceManager)
    errors=[str(x.code) for x in compilation.getAllDiagnostics()
            if engine.getSeverity(x.code,x.location) in
            (pyslang.DiagnosticSeverity.Error,pyslang.DiagnosticSeverity.Fatal)]
    if errors:raise RuntimeError('pyslang rejected actual input: '+str(errors))
    return compilation


def predicates(scope,label,values):
    context=pyslang.EvalContext(pyslang.ASTContext(scope,pyslang.LookupLocation.max))
    context.pushEmptyFrame()
    for symbol in scope:
        if isinstance(symbol,(pyslang.VariableSymbol,pyslang.NetSymbol)):
            context.createLocal(symbol,pyslang.ConstantValue(pyslang.SVInt(
                symbol.type.bitWidth,values.get(symbol.name,0),symbol.type.isSigned)))
    result=[]
    def expression(node):
        if isinstance(node,pyslang.TimingControl):return pyslang.VisitAction.Skip
        if isinstance(node,pyslang.Expression):
            result.append({'text':str(node.syntax).strip(),'type':str(node.type),
                           'value':str(node.eval(context))})
            return pyslang.VisitAction.Skip
    def statement(node):
        if isinstance(node,pyslang.ConcurrentAssertionStatement):
            if re.search(r'\b'+re.escape(label)+r':\s*(assert|assume)',str(node.syntax)):
                node.visit(expression)
            return pyslang.VisitAction.Skip
    scope.visit(statement)
    return result


def selected(records,entry,instance):
    return next(r for r in records if r['source_property']==entry and
                r['instance']==instance and r['status']=='full')


def suite(work,consumers=True):
    work=Path(work).resolve();work.mkdir(parents=True,exist_ok=True)
    corp=work/'inputs';shutil.copytree(ROOT/'test/corpora/generation-field',corp)
    signed=corp/'signed_layout_unit.sv';shutil.copy2(ROOT/'test/tools/signed_layout_unit.sv',signed)
    report=Report();check=report.check;artifacts={};table=support.Table(str(work/'support-table'));evidence={'production':{},'values':[], 'semantic_negatives':[]}
    ranges=['range_field_'+x for x in ('desc0','asc0','desc8','asc8','descneg','ascneg','target_asc')]
    cases=[(top,[corp/'range_field_matrix.sv'],[]) for top in ranges]
    cases += [('typed_field_case',[corp/'typed_field_case.sv'],[]),
              ('parameter_field_case',[corp/'parameter_field_case.sv'],[]),
              ('public_field_case',[corp/'public_field_case.sv',corp/'public_modules.sv'],[]),
              ('coral_field_case',[corp/'coral_field_case.sv',corp/'coral_modules.v'],[]),
              ('signed_layout_unit',[signed],[]),('clock_field_case',[corp/'clock_field_case.sv'],[])]
    for tag,include,defines in [('include_ab',['a','b'],[]),('include_ba',['b','a'],[]),('include_define',['a'],['FIELD_SWAP=0'])]:
        flags=[a for name in include for a in ('-I',corp/'include-config'/name)]
        flags += [a for name in defines for a in ('-D',name)]
        cases.append((tag,[corp/'include_field_case.sv'],flags))
    for name,files,flags in cases:
        top='include_field_case' if name.startswith('include_') else name
        unit=work/name;out=unit/'out';log=unit/'log'
        done=dev.run([ROOT/'build/veval','transport',*files,'--top',top,'--out',out,'--log',log,'--symeval',*flags],unit,'transport')
        records=lift.symeval_records(log)
        read=dev.run([ROOT/'build/veval','sigma',*files,'--top',top,'--json',*flags],unit,'read')
        monitor=dev.run([ROOT/'build/veval','automaton',*files,'--top',top,*flags],unit,'monitor')
        table.cell(name,'T17 sourced or disclosed unit','1-read','veval','supported' if read.returncode==0 else 'run-error','actual original compilation', 'supported',[str(unit/'read.stdout')])
        for record in records:
            entry=record['source_property'];case=entry+'@'+record['instance']
            table.cell(case,'T17 field','2-monitor','veval','supported' if entry+':' in monitor.stdout else 'unsupported','original full source monitor',None,[str(unit/'monitor.stdout')])
            table.cell(case,'T17 field','3-transport','normal-field','supported' if record['status']=='full' else 'unsupported',record['reason'],expected_route(name,record),[str(log/'symeval.json')])
            if record['status']=='full':
                printed=Path(record['field']['context']['smt2']).parent/'printed-target.sv'
                compile_sv([printed])
                table.cell(case,'T17 field','4-consume','pyslang','supported','actual printed interface/assertion parses', 'supported',[str(printed)])
                table.cell(case,'T17 field','5-semantics','typed-AP-equivalence','supported','all actual AP mismatches UNSAT on SAT original R, not a source hardware proof','supported',[str(log/'symeval.json')])
            else:
                table.cell(case,'T17 field','4-consume','-','not-applicable','no full emitted sentence')
                table.cell(case,'T17 field','5-semantics','-','not-checked','projection or premise unavailable')
        artifacts[name]=(unit,files,top,records)
        full=[r for r in records if r['status']=='full']
        check(all(r.get('_field_validation',{}).get('checked') for r in full),name+': normal /3 exact printed AP records accepted by actual semantic reader')
        evidence['production'][name]=[{'entry':r['source_property'],'instance':r['instance'],'status':r['status'],'target':r['target_text'],'reason':r['reason']} for r in records]
        if name in ranges:
            labels=['p_part'] if name.endswith('target_asc') else ['p_part','p_plus','p_minus','p_order']
            for label in labels:
                r=selected(records,top+'.'+label,top+'.u_sink')
                check('{ d[8:7], d[4:4] }' in r['target_text'],top+'.'+label+': exact manual physical read mapping across target fragments')
                if label in ('p_part','p_minus','p_order'):check('disable iff (!allow)' in r['target_text'],top+'.'+label+': all source guard bits bind to actual allow port')
                if label=='p_minus':check(r['field']['source_role']=='assume' and r['field']['target_role']=='assume',top+': authored source assume stays assume')
            if not name.endswith('target_asc'):
                check(not any(r['source_property']==top+'.p_missing' and r['instance']==top+'.u_sink' and r['status']=='full' for r in records),top+': missing source high bits do not receive guessed values')
        if name=='clock_field_case':
            selected(records,top+'.p_good',top+'.u_sink')
            for label in ('p_wrong_clock','p_guard_missing','p_negedge','p_macro'):
                bad=[r for r in records if r['source_property']==top+'.'+label and r['instance']==top+'.u_sink']
                check(bool(bad) and all(r['status']!='full' for r in bad),label+': fail closed through the actual generation path')
        if name.startswith('include_'):
            r=selected(records,top+'.p_data',top+'.u_sink')
            config=r['field']['frontend_configuration'];expected_swap=name=='include_ab'
            check(('{ d[1:1], d[2:2] }' in r['target_text'])==expected_swap,name+': actual include order/define changes normal target, never supplied as layout answer')
            check(any(x['path'].endswith('packing.svh') for x in r['field']['frontend_inputs']),name+': macro-only opened header is in input byte identity')
        if name in ('clock_field_case',) or name.startswith('include_'):continue
        compilation=compile_sv(files);scope=next(x.body for x in compilation.getRoot().topInstances if x.name==top)
        for r in full:
            directory=Path(r['field']['context']['smt2']).parent
            parsed=compile_sv([directory/'printed-target.sv']);target=parsed.getRoot().topInstances[0].body
            source_values={'clk':1,'guard':1,'rst_n':1,'source':0xA6,'x':0x48,'s':0x48,'a':0xA,'b':0x50,'signed_exp_a':0x48,'grant':1,'isa':0xF}
            instance=r['instance'].rsplit('.',1)[-1]
            known=0xA1B if name.startswith('range_field') else {'u_z':0xA548,'u_s':0x5AC8,'u_t':0xA8,'u_sink_a':0x52D0,'u_sink_b':0xA5A00,'priority_reg':2}.get(instance,0)
            source=predicates(scope,r['source_property'].rsplit('.',1)[-1],source_values)
            target_values=predicates(target,'checked_target',{'clk':1,'allow':1,'rst_n':1,'d':known,'exp_a':0xC8})
            # The last combinational predicate is the declared data predicate.
            # Implication antecedents are kept separately; no trace claim.
            ok=bool(source and target_values) and source[-1]['value']==target_values[-1]['value']
            check(ok,name+': independent actual source/printed AST data value '+r['source_property'].rsplit('.',1)[-1])
            evidence['values'].append({'entry':r['source_property'],'instance':r['instance'],'source':source,'printed':target_values,'ok':ok})

    negatives=[('range_field_desc8','p_order','u_sink','[8:7]','[7:6]','offset'),
        ('range_field_asc8','p_order','u_sink','{ d[8:7], d[4:4] }','{ d[4:4], d[8:7] }','order'),
        ('typed_field_case','p_sext','u_s',"signed'","unsigned'",'sign'),
        ('typed_field_case','p_sext','u_s',"8'(signed'(d[6:0]))","4'(signed'(d[3:0]))",'width'),
        ('parameter_field_case','p_a','u_sink_a','d[6:4]','d[11:9]','parameter-offset'),
        ('parameter_field_case','p_b','u_sink_b','d[11:9]','d[6:4]','parameter-offset')]
    for top,label,instance,before,after,kind in negatives:
        unit,files,_,records=artifacts[top];r=selected(records,top+'.'+label,top+'.'+instance)
        indices=','.join(str(x['invar_conjunct']) for x in r['field']['relation'])
        for mode,body in [('correct',r['target_text']),('wrong',r['target_text'].replace(before,after))]:
            d=work/'semantic'/(top+'-'+label+'-'+kind)/mode;d.mkdir(parents=True)
            file=d/'body.txt';file.write_text(body)
            dev.run([ROOT/'build/field_query_probe',*files,'--top',top,'--entry',r['source_property'],'--instance',r['instance'],'--body-file',file,'--relations',indices,'--out',d,'--active-context'],d,'query')
            actual=json.loads((d/'check.json').read_text());expected='equivalent' if mode=='correct' else 'refuted'
            check(actual['status']==expected,kind+' '+mode+': actual re-elaborated original R / source / printed AP semantic query')
            evidence['semantic_negatives'].append({'kind':kind,'mode':mode,'status':actual['status'],'check':str(d/'check.json')})

    # /3 source data/header/config/parameters are semantic reader inputs.
    unit,_,_,rows=artifacts['include_ab'];record=next(r for r in rows if r['status']=='full')
    header=next(Path(x['path']) for x in record['field']['frontend_inputs'] if x['path'].endswith('packing.svh'))
    original=header.read_bytes()
    try:
        header.write_bytes(original+b'\n// controlled header identity mutation\n')
        try:lift.symeval_records(unit/'log');refused=False
        except (ValueError,KeyError,OSError):refused=True
        check(refused,'actual macro-only include byte change invalidates prior /3 source qualification')
    finally:header.write_bytes(original)
    scope_negative(work,artifacts,check,evidence)
    if consumers:consumer_cases(work,corp,check,evidence)
    document={'schema':'veval-sva-support-table/1','scope':'T17 actual field generation; AP equivalence and hardware observer roles are distinct','counts':support.counts(table.cells),'cells':table.cells}
    dev.save(work/'support-table/support-table.json',document)
    (work/'support-table/support-table.md').write_text(support.markdown(document))
    evidence['pyslang_version']=importlib.metadata.version('pyslang')
    dev.save(work/'acceptance.json',{'checks_passed':report.passes,'failures':report.failures,'evidence':evidence})
    return report.finish()


def expected_route(name,record):
    """Oracle is source-case/instance specification, never observed status."""
    label=record['source_property'].rsplit('.',1)[-1];leaf=record['instance'].rsplit('.',1)[-1]
    if name.startswith('range_field'):
        return 'supported' if leaf=='u_sink' and label!='p_missing' else 'unsupported'
    if name=='parameter_field_case':
        return 'supported' if (label,leaf) in (('p_a','u_sink_a'),('p_b','u_sink_b')) else 'unsupported'
    if name=='coral_field_case':return 'supported'
    if name=='public_field_case':return 'supported' if leaf=='u_sink' else 'unsupported'
    if name=='signed_layout_unit':return 'supported'
    if name=='clock_field_case':return 'supported' if leaf=='u_sink' and label=='p_good' else 'unsupported'
    if name.startswith('include_'):return 'supported'
    if name=='typed_field_case':
        known={('p_zext','u_z'),('p_sext','u_s'),('p_trunc','u_t'),('p_trunc','u_z'),('p_unsigned','u_s'),('p_missing','u_z')}
        return 'supported' if (label,leaf) in known else 'unsupported'
    return None


def scope_negative(work,artifacts,check,evidence):
    unit,files,top,records=artifacts['parameter_field_case']
    a=selected(records,top+'.p_a',top+'.u_sink_a');b=selected(records,top+'.p_b',top+'.u_sink_b')
    check(not any(r['status']=='full' and (r['source_property'],r['instance']) in
          ((top+'.p_a',top+'.u_sink_b'),(top+'.p_b',top+'.u_sink_a')) for r in records),
          'normal candidates never pair same leaf names across distinct parameter instances')
    indices=sorted({x['invar_conjunct'] for r in (a,b) for x in r['field']['relation']})
    dest=work/'semantic/parameter-scope-cross';dest.mkdir(parents=True)
    body=dest/'body.txt';body.write_text(a['target_text'])
    dev.run([ROOT/'build/field_query_probe',*files,'--top',top,'--entry',a['source_property'],
             '--instance',b['instance'],'--body-file',body,'--relations',','.join(map(str,indices)),
             '--out',dest,'--active-context'],dest,'query')
    result=json.loads((dest/'check.json').read_text())
    check(result['status']=='refuted','parameter scope cross-wire has concrete SAT mismatch under both original instance relations')
    evidence['parameter_scope_negative']=str(dest/'check.json')
    # Real source high bits missing from this truncated target; zero filling
    # the required read is a semantic error, beyond the normal refusal.
    _,files,top,records=artifacts['typed_field_case'];r=selected(records,top+'.p_trunc',top+'.u_t')
    dest=work/'semantic/missing-bits-zero-fill';dest.mkdir(parents=True)
    body=dest/'body.txt';body.write_text("always !(3'b000 == 3'b000)")
    dev.run([ROOT/'build/field_query_probe',*files,'--top',top,'--entry',top+'.p_missing',
             '--instance',top+'.u_t','--body-file',body,'--relations',','.join(str(x['invar_conjunct']) for x in r['field']['relation']),
             '--out',dest],dest,'query')
    result=json.loads((dest/'check.json').read_text())
    check(result['status']=='refuted','missing high bits cannot be replaced by zero: actual source-to-printed AP SAT counterexample')
    evidence['missing_bit_negative']=str(dest/'check.json')


def reader_cli_negatives(unit,attempts,check,evidence):
    base=unit/'log';records=json.loads((base/'symeval.json').read_text())
    manifest=json.loads((base/'symeval-products.json').read_text())
    summary=[]
    def parameter(r):r['field']['target_parameters'].append({'name':'WRONG_PARAMETER','value':'999'})
    def scope(r):r['instance']=r['instance']+'_wrong_scope'
    def compiler(r):r['field']['frontend_configuration']['defines'].append('WRONG=1')
    def cover(r):r['field']['ap_pairs'].pop()
    changes={'valid':lambda r:None,'wrong-parameters':parameter,'wrong-instance':scope,
             'wrong-frontend-config':compiler,'missing-AP':cover,
             'unknown-schema':lambda r:r.update(schema='consflow-symeval/99')}
    for name,mutation in changes.items():
        dest=unit/'reader-probes'/name;log=dest/'log';log.mkdir(parents=True)
        for path in base.iterdir():
            if path.is_file():shutil.copy2(path,log/path.name)
        values=copy.deepcopy(records);row=next(r for r in values if r['status']=='full');mutation(row)
        path=log/'symeval.json';path.write_text(json.dumps(values,indent=2)+'\n')
        meta=copy.deepcopy(manifest);meta['records_file']=str(path);meta['records_sha256']=hashlib.sha256(path.read_bytes()).hexdigest()
        config=log/'effective_config.json';meta['effective_config_file']=str(config)
        (log/'symeval-products.json').write_text(json.dumps(meta,indent=2)+'\n')
        import subprocess,time
        argv=[sys.executable,str(ROOT/'scripts/consflow_lift.py'),'fold','--log',str(log),'--attempts',str(attempts),'--scope','ready-products','--out',str(dest/'fold.json')]
        start=time.monotonic();run=subprocess.run(argv,cwd=ROOT,capture_output=True,text=True)
        (dest/'stdout').write_text(run.stdout);(dest/'stderr').write_text(run.stderr)
        dev.save(dest/'command.json',{'argv':argv,'exit':run.returncode,'wall_s':time.monotonic()-start})
        check(run.returncode==(0 if name=='valid' else 1),'actual CLI fold reader '+name+' discriminator')
        summary.append({'name':name,'exit':run.returncode})
    # Change actual resolved invocation metadata and re-hash its outer binding:
    # field identity still belongs to the previous compiler configuration.
    dest=unit/'reader-probes/actual-config-change';shutil.copytree(base,dest/'log')
    log=dest/'log';config=log/'effective_config.json';value=json.loads(config.read_text());value['frontend']['defines'].append('WRONG=1');config.write_text(json.dumps(value,indent=2)+'\n')
    meta=json.loads((log/'symeval-products.json').read_text());meta['records_file']=str(log/'symeval.json');meta['effective_config_file']=str(config);meta['effective_config_sha256']=hashlib.sha256(config.read_bytes()).hexdigest();(log/'symeval-products.json').write_text(json.dumps(meta,indent=2)+'\n')
    import subprocess
    argv=[sys.executable,str(ROOT/'scripts/consflow_lift.py'),'fold','--log',str(log),'--attempts',str(attempts),'--scope','ready-products','--out',str(dest/'fold.json')]
    run=subprocess.run(argv,cwd=ROOT,capture_output=True,text=True);(dest/'stdout').write_text(run.stdout);(dest/'stderr').write_text(run.stderr);dev.save(dest/'command.json',{'argv':argv,'exit':run.returncode})
    check(run.returncode==1,'actual CLI rejects resolved compiler-config change even when outer config hash is refreshed')
    evidence['reader_cli_probes']=summary


def consumer_cases(work,corp,check,evidence):
    evidence['consumers']={}
    for top in ('coral_role_case','coral_proved_case','signed_delayed_consumption_case'):
        files=[corp/(top+'.sv'),corp/('signed_layout_unit.sv' if top.startswith('signed_') else 'coral_modules.v')]
        unit=work/'consumers'/top;out=unit/'out';log=unit/'log'
        dev.run([ROOT/'build/veval','transport',*files,'--top',top,'--out',out,'--log',log,'--symeval'],unit,'transport')
        records=lift.symeval_records(log);state=dev.static(log)
        design=unit/'design.v';design.write_text('\n'.join(re.sub(r'\w+\s*:\s*(?:assert|assume)\s+property\s*\(.*?\);','',f.read_text(),flags=re.S) for f in files))
        evidence['consumers'][top]={}
        for engine in ('sby','ebmc'):
            dest=unit/engine;argv=[sys.executable,ROOT/'scripts/consflow_jobs.py','--out',out,'--log',log,'--jobs',dest/'jobs','--engine',engine,'--timeout','180','--ladder','[["prove_d5","prove",5,null]]','--design',design,'--whole-design',state.design_under_study(),'--whole-design-policy','keep']
            if engine=='ebmc':argv+=['--method','bmc'];argv[argv.index('--ladder')+1]='[["bmc_d5","bmc",5,null]]'
            dev.run(argv,dest,'jobs');index=json.loads((dest/'jobs/index.json').read_text())
            entry=top+('.p_observed_next' if top.startswith('signed_') else '.p_observed');instance=top+('.u_exp' if top.startswith('signed_') else '.u_arb.priority_reg')
            node=dev.attempt(dev.selected(index,dest,entry,instance),dest)
            check(node.verdict==('proved' if engine=='sby' else 'bounded-clean'),top+': real '+engine+' observation consumer, exact compiled premises/target')
            data={'verdict':node.verdict,'result':node.path}
            if engine=='sby':
                before=lift.evaluate(node,state,lift.Index([node],records))
                if top.startswith('coral_'):
                    source=top+('.p_source' if top=='coral_role_case' else '.p_provable')
                    owner=dev.attempt(dev.selected(index,dest,source,top+'.u_arb'),unit/'owner')
                    after=lift.evaluate(node,state,lift.Index([node,owner],records))
                    check(owner.verdict==('refuted' if top=='coral_role_case' else 'proved'),top+': actual independent original-source owner verdict')
                    check(after.ok==(top=='coral_proved_case'),top+': original source owner licenses/refuses local assume consumption')
                    data.update({'owner':owner.path,'qualification_before':before.as_json(),'qualification_after':after.as_json()})
                    command=[sys.executable,ROOT/'scripts/consflow_lift.py','fold','--log',log,'--attempts',dest/'attempts','--attempts',unit/'owner/attempts','--scope','ready-products','--out',unit/'fold-current.json']
                    dev.run(command,unit,'fold-current')
                    folded=json.loads((unit/'fold-current.json').read_text())
                    entries=folded['properties']
                    observed=next(x for x in entries if x['entry']==entry)
                    landing=next(x for x in observed['arms'][0]['source']['landings'] if x['instance']==instance)
                    check(landing['d2']['eligible']==(top=='coral_proved_case'),top+': actual CLI fold source qualification matches precise owner')
                    data['actual_cli_fold']=str(unit/'fold-current.json')
                    if top=='coral_proved_case':reader_cli_negatives(unit,dest/'attempts',check,evidence)

                else:check(before.ok and before.tier=='conditional-granted','authored assumptions retain explicit conditional granted consumer')
            evidence['consumers'][top][engine]=data


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--evidence',required=True,type=Path);parser.add_argument('--no-consumers',action='store_true')
    args=parser.parse_args();return suite(args.evidence,not args.no_consumers)
if __name__=='__main__':sys.exit(main())
