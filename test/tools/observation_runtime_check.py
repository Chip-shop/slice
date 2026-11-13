"""Sourced runtime/retention checks; full netlist comparisons stay in this test."""
import argparse, json, os, subprocess, sys, tempfile, time
from pathlib import Path
root = Path(__file__).resolve().parents[2]
parser = argparse.ArgumentParser()
parser.add_argument('--out', required=True)
parser.add_argument('--build', default=os.environ.get('CONSFLOW_BUILD_DIR', str(root/'build')))
parser.add_argument('--native', action='store_true', help='exercise the C++ Job generator and adapter')
args = parser.parse_args()
native = Path(args.build).resolve()
out = Path(args.out).resolve()
out.mkdir(parents=True, exist_ok=True)
if any(out.iterdir()):
    # CTest reuses its configured output directory; each invocation gets fresh
    # products without deleting another invocation's diagnostic material.
    out = Path(tempfile.mkdtemp(prefix='case-', dir=out))
print('Observation test output:', out, flush=True)
(out/'tmp').mkdir()
env=dict(os.environ, TMPDIR=str(out/'tmp'), PYTHONDONTWRITEBYTECODE='1', OSS_CAD_BIN=str(Path.home()/'.local/oss-cad-suite/bin'), PATH=str(Path.home()/'.local/oss-cad-suite/bin')+':/usr/local/bin:'+os.environ['PATH'])
for var, name in [('CONSFLOW_SVA_MONITOR','consflow_sva_monitor'),('CONSFLOW_YOSYS_IDENTIFIER','consflow_yosys_identifier'),('CONSFLOW_ARRAY_OBSERVATION','consflow_array_observation'),('CONSFLOW_LIVE2SAFETY','consflow_live2safety.so'),('CONSFLOW_LIVE_TRACE','consflow_live_trace')]: env[var]=str(native/name)
env['CONSFLOW_OBSERVATION']=str(native/'consflow_observation.so')
def cmd(name,args):
    started=time.monotonic()
    done=subprocess.run(list(map(str,args)),cwd=root,env=env,text=True,capture_output=True,timeout=120)
    (out/(name+'.log')).write_text(done.stdout+done.stderr)
    if done.returncode: raise RuntimeError(name+': '+done.stderr[-2000:])
    return done.stdout,time.monotonic()-started
cases=[('flat','evaluation-readiness/pe12_observation_consumption_unit.sv','evaluation-readiness/pe12-observation-design.v','pe12_observation_consumption_unit',None, [('p_internal_identity','proved'),('p_internal_wrong','refuted')]),('nested','nested-observation/nested_observation_unit.sv','nested-observation/pe-pair-design.v','nested_observation_spec','nested-observation/unit.toml',[('p_internal_identity','proved'),('p_wrong_sibling','refuted'),('p_input_binding','proved')]),('range','nested-observation/nested_range_spec.sv','nested-observation/nested-range-design.v','nested_range_spec','nested-observation/unit.toml',[('p_hold','proved')]),('array','array-observation/array-spec.sv','array-observation/array-design.sv','array_spec','array-observation/unit.toml',[(s,'refuted') for s in ('p_d0','p_a0','p_dn8','p_an8')])]
cases.append(('escaped','observation-instance-paths/coral_path_adapter_spec.sv',
              'observation-instance-paths/coral-path-design.v','coral_path_adapter_spec',
              'observation-instance-paths/unit.toml',
              [('p_branch0_bit','proved'),('p_branch1_part','proved'),('p_wrong_sibling','refuted')]))
summary=[]
for name, src,rtl,top,cfg,labels in cases:
    lane=out/name
    corpus=root/'test/corpora'
    cmd(name+'-transport',[native/'veval','transport',corpus/src,corpus/rtl,'--top',top,'--out',lane/'products','--log',lane/'log']+(['--config',corpus/cfg] if cfg else []))
    generator=[native/'consflow_jobs'] if args.native else [sys.executable,'-B',root/'scripts/consflow_jobs.py']
    adapter=[native/'consflow_engine'] if args.native else [sys.executable,'-B',root/'scripts/engine_adapter.py']
    cmd(name+'-jobs',generator+['--out',lane/'products','--log',lane/'log','--design',corpus/rtl,'--jobs',lane/'jobs','--engine','sby','--method','smtbmc','--solver','boolector','--timeout','60',*(['--no-memory-limit'] if sys.platform == 'darwin' else ['--memory','2']),'--ladder','[["prove_d5","prove",5,null]]'])
    index=json.loads((lane/'jobs/index.json').read_text())
    for label,expected in labels:
        rows=[r for r in index['jobs'] if r['label']==label and r['instance']!=top]
        row=min(rows,key=lambda r:r['instance'].count('.'))
        stdout,wall=cmd(name+'-'+label,adapter+['run','--job',lane/'jobs'/row['file'],'--out',lane/'attempts'])
        path=Path(stdout.strip().splitlines()[-1].split(' ',1)[1] if args.native else stdout.strip().split('\t')[-1]); result=json.loads(path.read_text())
        files=[p for p in path.parent.rglob('*') if p.is_file()]
        obs=[p for p in files if p.name.startswith('observation-') or 'array-observation' in p.parts]
        item=dict(case=name,label=label,expected=expected,verdict=result['verdict'],outcome=result['outcome'],wall_s=wall,path=str(path),file_count=len(files),bytes=sum(p.stat().st_size for p in files),observation_bytes=sum(p.stat().st_size for p in obs))
        summary.append(item); (out/'summary.json').write_text(json.dumps(summary,indent=2)+'\n')
        print(name,label,result['outcome'],result['verdict'],round(wall,3),flush=True)
        assert result['outcome']=='completed' and result['verdict']==expected, result['reason']

        assert not (path.parent/'exec').exists(), 'per-attempt input copies returned'
        assert all(v['original_path']==v['execution_path']==v['snapshot_path'] for v in result['verified_inputs'])
        assert not list((path.parent/'engine').glob('*.work/model')), 'solver encodings retained'
        assert not (path.parent/'engine/observation-design.v').exists(), 'finished observation design retained'
        assert not (path.parent/'engine/observation-design.il').exists(), 'finished RTLIL design retained'
        assert not list(path.parent.rglob('observation-before*')), 'runtime full-netlist dump returned'
        assert not list(path.parent.rglob('observation-audit.json')), 'duplicate audit returned'
        assert result['resources']['peak_memory']['value_kb'] > 0
        if expected=='refuted':
            # Since 2026-10-15 (a2b77c8) a refuted attempt keeps a compact audit
            # of its counterexample and retains the normalized trace only when
            # CONSFLOW_RETAIN_DEBUG=1 is set; either form must be explicit.
            trace=result['trace']
            if trace['status']=='normalized':
                assert trace['normalized'] and Path(trace['normalized']).is_file(), trace
            else:
                assert trace['status']=='audited-not-retained' and ('audit completed' if args.native else 'checks passed') in trace['reason'], trace
        cell=json.loads((path.parent/'engine/cell.json').read_text())
        binding=cell['observations']
        write_design = 'write_rtlil ' if binding['design'].endswith('.il') else 'write_verilog -noattr '
        assert binding['schema']=='consflow-observation-binding/1'
        if args.native:
            assert result['limits']['memory_bytes']['requested']==(None if sys.platform == 'darwin' else 2*1024**3)
        else:
            assert binding['preprocess']['address_space_bytes']==(0 if sys.platform == 'darwin' else 2*1024**3)
        assert 'json_bit_bijections_by_module' not in binding
        if name != 'array':
            # Explicit developer-only independent construction and full readback.
            # Production neither emits these snapshots nor invokes these checks.
            checkdir=lane/('development-'+label); checkdir.mkdir()
            script=checkdir/'check.ys'
            development_script=(path.parent/'engine/observation.ys').read_text().replace(
                '\nconsflow_observe ', '\nwrite_json '+str(checkdir/'before.json')+'\nconsflow_observe ').replace(
                write_design+binding['design'],
                'write_json '+str(checkdir/'after.json')).replace(
                write_design+'"'+binding['design']+'"',
                'write_json '+str(checkdir/'after.json'))
            script.write_text(development_script)
            cmd(name+'-'+label+'-development',['yosys','-Q','-T','-s',script])
            sys.path.insert(0,str(root/'scripts'))
            from observation_binding import instrument, verify_readback
            before=json.loads((checkdir/'before.json').read_text())
            after=json.loads((checkdir/'after.json').read_text())
            expected_design,_=instrument(before,binding['module'],binding['mapping'])
            verify_readback(expected_design,after)
print('PASS: 13 sourced engine attempts; shared inputs, retained traces, and developer-only full readback')
