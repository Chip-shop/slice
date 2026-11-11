#!/usr/bin/env python3
"""One lowering, two real methods, relocation, cleanup and one-shot reuse."""
from pathlib import Path
import hashlib
import fcntl
import json
import os
import shutil
import sqlite3
import subprocess
import sys
import tempfile

veval, checker, root, work = (Path(p).resolve() for p in sys.argv[1:])
work.mkdir(parents=True, exist_ok=True)
w = Path(tempfile.mkdtemp(prefix='bundle-', dir=work))
env = dict(os.environ, PATH=str(Path.home()/'.local/bin') + ':' + str(Path.home()/'.local/oss-cad-suite/bin') + ':' + os.environ['PATH'])

def run(*args, good=True):
    p = subprocess.run([str(x) for x in args], cwd=w, env=env, capture_output=True, text=True, timeout=180)
    if (p.returncode == 0) != good:
        raise AssertionError(f'{args}\n{p.stdout}\n{p.stderr}')
    return p

def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()

spec = root/'test/tools/sby_unit.sv'
design = root/'test/tools/sby_unit_design.v'
(w/'test.sby').write_text(f'''[options]
mode prove
depth 5
timeout 30
veval_reuse off
[engines]
smtbmc boolector
[script]
read_verilog -formal -sv spec.sv
read_verilog -sv design.v
prep -top sby_unit
[files]
spec.sv {spec}
design.v {design}
''')
run(veval, 'lower', 'test.sby', '--out', 'lowered')
bundle = w/'lowered'
before = {str(p.relative_to(bundle)): digest(p) for p in bundle.rglob('*') if p.is_file()}
assert not list(bundle.rglob('*.sby')) and not list(bundle.rglob('*_spec.sv'))
assert len(before) < 15
with sqlite3.connect(f'file:{bundle}/lowering.sqlite?mode=ro', uri=True) as db:
    assert db.execute('SELECT count(*) FROM check_templates').fetchone()[0] >= 3
    assert db.execute('SELECT count(*) FROM source_properties WHERE kind="assert"').fetchone()[0] == 5
    assert not db.execute("SELECT path FROM bundle_files WHERE path IN ('log/transport.json','log/graph.json','log/reach.json','log/discharge.json')").fetchall()
# Solver and timeout changes do not alter generation identity.
(w/'changed.sby').write_text((w/'test.sby').read_text().replace('smtbmc boolector', 'abc pdr').replace('timeout 30','timeout 60'))
assert 'reuse' in run(veval, 'lower', 'changed.sby', '--out', 'lowered').stdout
assert before == {str(p.relative_to(bundle)): digest(p) for p in bundle.rglob('*') if p.is_file()}
# Existing products remain usable when the generating helper is replaced (or
# unavailable); it must not be invoked just to reuse an immutable bundle.
previous_helper=env.get('CONSFLOW_JOBS')
env['CONSFLOW_JOBS']='/bin/false'
try:
    assert 'reuse' in run(veval,'lower','test.sby','--out','lowered').stdout
finally:
    if previous_helper is None: env.pop('CONSFLOW_JOBS')
    else: env['CONSFLOW_JOBS']=previous_helper
(w/'mutated.sv').write_text(spec.read_text().replace('p_clear_zeroes: assert','p_clear_zeroes_changed: assert'))
(w/'mutated.sby').write_text((w/'test.sby').read_text().replace(str(spec),str(w/'mutated.sv')))
assert 'inputs changed' in run(veval,'lower','mutated.sby','--out','lowered',good=False).stderr
# Copying the self-contained bundle works after the original path disappears.
shutil.move(bundle, w/'moved')
bundle=w/'moved'
# A second one-shot caller waiting for the generation lock must still obey
# its task deadline. It cannot silently wait for a long lowering to finish.
(w/'pending-bundle').mkdir()
with (w/'pending-bundle/lock').open('w') as lock:
    fcntl.flock(lock,fcntl.LOCK_EX)
    p=subprocess.run([str(veval),'check','test.sby','--out','lock-cap','--lowering',str(w/'pending-bundle'),
                      '--wall-cap','6'],cwd=w,env=env,capture_output=True,text=True,timeout=12)
    assert p.returncode==2,p.stdout+p.stderr
    report=json.loads((w/'lock-cap/check.json').read_text())
    assert report['status']=='capped' and 'waiting for lowering' in report['reason'],report
for method in ['kind', 'pdr']:
    args=[checker,'--bundle',bundle,'--out',method,'--select','all','--property','p_clear_zeroes',
          '--property','p_stream_sets','--method',method,'--timeout','30','--memory','2','--workers','2']
    run(*args)
    with sqlite3.connect(w/method/'results.sqlite') as db:
        rows=db.execute('SELECT source_entry,verdict,peak_bytes,memory_bytes,evidence FROM checks').fetchall()
        assert len(rows)==3 and sum(r[1]=='proved' for r in rows)==1 and sum(r[1]=='refuted' for r in rows)==2
        for r in rows:
            assert 0 < r[2] <= 2*2**30 and r[3]==2*2**30
            evidence=json.loads(r[4])
            assert evidence['receipt']['cleanup_confirmed']
            assert evidence['receipt']['memory_max_bytes']==2*2**30
            assert evidence['raw'] and evidence['result']['evidence']['raw_status']
            assert method!='pdr' or evidence['job']['engine']['method']=='abc pdr'
        saved=rows
    assert not list((w/method).rglob('*.sby')) and not list((w/method/'work').glob('*'))
    run(*args)
    with sqlite3.connect(w/method/'results.sqlite') as db:
        assert db.execute('SELECT source_entry,verdict,peak_bytes,memory_bytes,evidence FROM checks').fetchall()==saved
# Pause before admission, then resume exactly the same pending queue. Keep one
# runnable .sby to verify the optional inspection path as well as cleanup.
(w/'retained').mkdir()
(w/'retained/PAUSE').touch()
args=[checker,'--bundle',bundle,'--out','retained','--select','top','--property','p_clear_zeroes',
      '--method','pdr','--timeout','30','--memory','2','--keep-work']
assert run(*args, good=False).returncode == 75
with sqlite3.connect(w/'retained/results.sqlite') as db:
    assert db.execute('SELECT status FROM checks').fetchall() == [('pending',)]
assert not list((w/'retained').rglob('*.sby'))
(w/'retained/PAUSE').unlink()
run(*args)
configs=list((w/'retained/work').rglob('*.sby'))
assert configs
config=configs[0]
p=subprocess.run(['sby','-f','-d',str(w/'standalone-sby'),str(config)],cwd=config.parent,
                 env=env,capture_output=True,text=True,timeout=60)
assert p.returncode==0, p.stdout+p.stderr
assert (w/'standalone-sby/status').read_text().split()[0]=='PASS'
# The source-qualification workflow still reports the selected root proof.
for p in bundle.rglob('*'):
    p.chmod(0o555 if p.is_dir() else 0o444)
bundle.chmod(0o555)
run(veval,'check','test.sby','--out','one-shot','--strategy','top','--property','p_clear_zeroes','--lowering',bundle)
report=json.loads((w/'one-shot/check.json').read_text())
assert any(p['entry']=='sby_unit.p_clear_zeroes' and p['status']=='verified' for p in report['properties'])
# Unknown/no-landing selection is an explicit failure, not a vacuous success.
run(checker,'--bundle',bundle,'--out','bad','--property','does_not_exist',good=False)
run(checker,'--bundle',bundle,'--out','no-landing','--select','deepest','--property','p_clear_zeroes',good=False)
assert before == {str(p.relative_to(bundle)): digest(p) for p in bundle.rglob('*') if p.is_file()}
print('PASS: once-only generation, relocation, kind/PDR answers, per-check cgroups, cleanup, pause/resume, standalone SBY and one-shot qualification')
