#!/usr/bin/env python3
"""Actual original Coral escaped-cell closure consumption, no new contracts."""
import argparse,copy,hashlib,json,os,resource,subprocess,sys,time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'scripts'))
from observation_binding import BindingError,instrument,verify_additions,verify_readback,resolve_path
from observation_test_support import development_readback

def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def read(p):return json.loads(Path(p).read_text())
def main():
    parser=argparse.ArgumentParser();parser.add_argument('--out',required=True);args=parser.parse_args()
    work=Path(args.out).resolve();work.mkdir(parents=True,exist_ok=False);checks=[]
    def save(p,obj):Path(p).write_text(json.dumps(obj,indent=2)+'\n')
    def check(ok,name,detail=None):
        checks.append({'name':name,'pass':bool(ok),'detail':detail});save(work/'checks.json',checks)
        if not ok:raise AssertionError(name)
    fixture=ROOT/'test/corpora/observation-instance-paths'
    source=fixture/'coral_path_adapter_spec.sv';design=fixture/'coral-path-design.v'
    (work/'source.sv').write_bytes(source.read_bytes());(work/'design.v').write_bytes(design.read_bytes())
    save(work/'expectations.json',{'source_sha256':sha(source),'design_sha256':sha(design),
       'scope':'test-only original port binding/consumer mechanism; not architecture requirements',
       'before_backend':True,'answers':{'p_branch0_bit':'proved','p_branch1_part':'proved','p_wrong_sibling':'refuted'},
       'original_cell_key':'DECODE_UNIT[0].u_decode_unit',
       'root_inst_witness_decimal':str(1<<80),'branch0_bit80':1,'branch1_bit80':0})
    save(work/'implementation.json',{str(p.relative_to(ROOT)):sha(p) for p in
       [Path(os.environ.get('CONSFLOW_BUILD_DIR',str(ROOT/'build')))/'veval',Path(__file__),*sorted((ROOT/'scripts').rglob('*.py'))]})
    def command(name,argv):
        available=int(next(x.split()[1] for x in Path('/proc/meminfo').read_text().splitlines() if x.startswith('MemAvailable:')))*1024
        assert available>=30*1024**3
        argv=list(map(str,argv));begin=time.monotonic()
        def limits():resource.setrlimit(resource.RLIMIT_AS,(8*1024**3,8*1024**3))
        done=subprocess.run(argv,cwd=ROOT,capture_output=True,text=True,timeout=120,preexec_fn=limits)
        (work/(name+'.stdout')).write_text(done.stdout);(work/(name+'.stderr')).write_text(done.stderr)
        save(work/(name+'.command.json'),{'argv':argv,'exit_code':done.returncode,'wall_s':time.monotonic()-begin,
             'address_space_bytes':8*1024**3,'host_available_before_bytes':available,'implementation_sha256':sha(work/'implementation.json')})
        assert done.returncode==0,done.stderr
        return done.stdout
    lane=work/'original'
    command('transport',[Path(os.environ.get('CONSFLOW_BUILD_DIR',str(ROOT/'build')))/'veval','transport',source,design,'--top','coral_path_adapter_spec',
        '--config',fixture/'unit.toml','--out',lane/'products','--log',lane/'log'])
    command('jobs',[sys.executable,ROOT/'scripts/consflow_jobs.py','--out',lane/'products','--log',lane/'log',
        '--design',design,'--jobs',lane/'jobs','--engine','sby','--method','smtbmc','--solver','boolector',
        '--timeout','30','--memory','8','--ladder','[["prove_d5","prove",5,null]]'])
    index=read(lane/'jobs/index.json');results={};first=None
    for label,expected in [('p_branch0_bit','proved'),('p_branch1_part','proved'),('p_wrong_sibling','refuted')]:
        row=next(x for x in index['jobs'] if x['label']==label and x['instance']=='coral_path_adapter_spec.u_dut')
        output=command(label,[sys.executable,ROOT/'scripts/engine_adapter.py','run','--job',lane/'jobs'/row['file'],'--out',lane/'attempts'])
        path=Path(output.strip().split('\t')[-1]);result=read(path)
        cell=read(path.parent/'engine/cell.json');audit=development_readback(path.parent)
        check(result['outcome']=='completed' and result['verdict']==expected,label+' actual sourced answer',result['reason'])
        check(audit.get('mapping') and all(len(x['chain'])==3 for x in audit['mapping']),label+' three actual cell-key edges')
        branch=0 if label=='p_branch0_bit' else 1
        check(any(x['chain'][1]['cell']=='DECODE_UNIT[%d].u_decode_unit'%branch for x in audit['mapping']),label+' original escaped cell is one exact key')
        verify_additions(read(audit['before']),read(audit['routed']),audit['additions']);verify_readback(read(audit['routed']),read(audit['after']))
        check(bool(audit.get('json_bit_bijections_by_module')),label+' strict original driver/state/range readback')
        check(all(p['exit_code']==0 and p['address_space_bytes']==8*1024**3 for p in [audit['preprocess']]),label+' native preprocessing inherit bounded memory')
        results[label]={'result_ref':str(path),'outcome':result['outcome'],'verdict':result['verdict']}
        if first is None:first=audit
    before=read(first['before']);observations=[dict(x) for x in first['mapping']]
    leaf=observations[0];check(leaf['leaf_kind']=='input' and leaf['original_input_parent_connection'], 'original nested inst input has an actual parent-space connection')
    for name,value in [('truncated','u_decode.DECODE_UNIT.u_decode_unit.u_ari_decode.inst'),
          ('missing','u_decode.DECODE_UNIT[0].u_decode_unit.missing.inst'),
          ('dynamic','u_decode.DECODE_UNIT[i].u_decode_unit.u_ari_decode.inst')]:
        items=copy.deepcopy(observations);items[0]['relative']=value
        try:instrument(before,first['module'],items)
        except BindingError as exc:check(True,name+' fails before formal',str(exc))
        else:check(False,name+' must fail')
    for name,key,value in [('width','width',88),('offset','offset',1),('sign','signed',True),('direction','increasing',True)]:
        items=copy.deepcopy(observations);items[0][key]=value
        try:instrument(before,first['module'],items)
        except BindingError as exc:check(True,name+' typed mapping refuses before formal',str(exc))
        else:check(False,name+' must fail')
    broken=copy.deepcopy(before);edge=leaf['chain'][-1];broken['modules'][edge['parent_module']]['cells'][edge['cell']]['connections']['inst']=['x']*89
    try:instrument(broken,first['module'],observations)
    except BindingError as exc:check('parent connection' in str(exc),'unknown parent input refuses before formal',str(exc))
    else:check(False,'unknown input must fail')
    save(work/'summary.json',{'checks':checks,'passed':sum(x['pass'] for x in checks),'total':len(checks),'results':results,
         'scope':'Original specialized Coral closure; test-only observation relations; not whole Coral proof'})
    print('PASS %d/%d'%(len(checks),len(checks)))
if __name__=='__main__':main()
