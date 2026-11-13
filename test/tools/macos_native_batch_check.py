import os, pathlib, shlex, shutil, sqlite3, subprocess, sys, tempfile, time
root, build = (pathlib.Path(p).resolve() for p in sys.argv[1:])
if any(shutil.which(tool) is None for tool in ("sby", "yosys", "yosys-smtbmc", "z3", "ltl2tgba")):
    print("SKIP: the native batch test needs SBY, Yosys, Z3 and Spot")
    sys.exit(77)
test_directory = tempfile.TemporaryDirectory(prefix='veval-native-batch-')
work = pathlib.Path(test_directory.name).resolve()
env=dict(os.environ)
def run(*args):
 p=subprocess.run([str(a) for a in args],env=env,capture_output=True,text=True,timeout=60)
 assert p.returncode==0,(args,p.stdout,p.stderr)
 return p.stdout
veval=build/'veval'
jobs=build/'consflow_jobs'
batch=build/'consflow_batch'
spec=root/'test/tools/sby_unit.sv'
rtl=root/'test/tools/sby_unit_design.v'
run(veval,'transport',spec,rtl,'--top','sby_unit','--out',work/'products','--log',work/'log','--placement','split')
run(jobs,'--out',work/'products','--log',work/'log','--design',rtl,'--jobs',work/'jobs','--solver','z3','--timeout','15','--no-memory-limit')
out=work/'batch'
run(batch,'prepare','--out',out,'--jobs',work/'jobs','--database',work/'log/consflow.sqlite','--select','all')
(out/'PAUSE').touch()
run(batch,'run','--out',out,'--workers','2')
with sqlite3.connect(out/'results.sqlite') as db:
 assert db.execute("SELECT count(*) FROM runtime_queue WHERE status='complete'").fetchone()==(0,)
(out/'PAUSE').unlink()
run(batch,'run','--out',out,'--workers','2')
with sqlite3.connect(out/'results.sqlite') as db:
 rows=db.execute("SELECT entry,status,outcome,verdict FROM runtime_queue").fetchall()
 assert len(rows)>=2 and all(r[1]=='complete' for r in rows),rows
 assert {'proved','refuted'} <= {r[3] for r in rows},rows
 before=db.execute("SELECT count(*) FROM attempts").fetchone()
run(batch,'run','--out',out,'--workers','2')
with sqlite3.connect(out/'results.sqlite') as db:
 assert db.execute("SELECT count(*) FROM attempts").fetchone()==before
print("PASS: macOS batch pause, parallel proof and refutation, resume",out)
adapter=build/'consflow_engine'
fake=work/'shim'
fake.mkdir()
marker=work/'child.pid'
sleeping=fake/'consflow_engine'
sleeping.write_text(f"""#!/bin/sh
if [ ! -e {shlex.quote(str(marker))} ]; then
    printf '%s\\n' "$$" > {shlex.quote(str(marker))}
    exec /bin/sleep 30
fi
exec {shlex.quote(str(adapter))} "$@"
""")
sleeping.chmod(0o755)
for name in ('veval','consflow_sby','consflow_constants','consflow_sva_monitor','consflow_yosys_identifier',
             'consflow_live_trace','consflow_observation.so','consflow_relations.so','consflow_live2safety.so','consflow_batch'):
 (fake/name).symlink_to(build/name)
crash=work/'crash'
run(batch,'prepare','--out',crash,'--jobs',work/'jobs','--database',work/'log/consflow.sqlite','--select','all')
env['CONSFLOW_BUILD_DIR']=str(fake)
parent=subprocess.Popen([str(batch),'run','--out',str(crash)],env=env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
try:
 end=time.monotonic()+15
 while not marker.exists() and parent.poll() is None and time.monotonic()<end:
  time.sleep(.02)
 assert marker.exists(),'adapter never started'
 child=int(marker.read_text())
 parent.kill()
 parent.wait(timeout=5)
 run(batch,'run','--out',crash)
 try: os.getsid(child)
 except ProcessLookupError: pass
 else: raise AssertionError(f'adapter child {child} survived coordinator death')
 with sqlite3.connect(crash/'results.sqlite') as db:
  rows=db.execute("SELECT status,outcome,verdict FROM runtime_queue").fetchall()
  assert all(r[0]=='complete' and r[1]=='completed' for r in rows),rows
 print('PASS: batch coordinator SIGKILL cleanup and immediate resume')
finally:
 if parent.poll() is None:
  parent.kill()
  parent.wait(timeout=5)
