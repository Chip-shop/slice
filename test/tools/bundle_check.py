#!/usr/bin/env python3
"""One lowering, two real methods, relocation, cleanup and one-shot reuse."""
from pathlib import Path
import hashlib
import fcntl
import json
import os
import shutil
import signal
import time
import sqlite3
import subprocess
import sys
import tempfile

veval, checker, root, work = (Path(p).resolve() for p in sys.argv[1:])
is_macos = sys.platform == "darwin"
memory = "0" if is_macos else "2"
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
env['CONSFLOW_JOBS']=shutil.which('false')
try:
    assert 'reuse' in run(veval,'lower','test.sby','--out','lowered').stdout
finally:
    if previous_helper is None: env.pop('CONSFLOW_JOBS')
    else: env['CONSFLOW_JOBS']=previous_helper
(w/'mutated.sv').write_text(spec.read_text().replace('p_clear_zeroes: assert','p_clear_zeroes_changed: assert'))
(w/'mutated.sby').write_text((w/'test.sby').read_text().replace(str(spec),str(w/'mutated.sv')))
assert 'inputs changed' in run(veval,'lower','mutated.sby','--out','lowered',good=False).stderr
if is_macos:
    manifest = json.loads((bundle / "manifest.json").read_text())
    assert {s["stage"] for s in manifest["stages"]} == {"transport", "jobs"}
    assert all(s["cleanup_confirmed"] and s["supervision_scope"] == "session"
               for s in manifest["stages"])
    assert not list(bundle.glob(".generate"))
    with sqlite3.connect(f'file:{bundle}/lowering.sqlite?mode=ro', uri=True) as db:
        statuses = db.execute("SELECT DISTINCT status FROM environment_dependencies").fetchall()
        assert statuses == [("checked",)], statuses
    task = w / "native.sby"
    task.write_text((w / "test.sby").read_text().replace("smtbmc boolector", "smtbmc z3"))
    check_args = [veval, "check", task, "--out", "native", "--lowering", bundle,
                  "--strategy", "top", "--property", "p_clear_zeroes", "--property", "p_stream_sets"]

    def assert_native_report(path):
        report = json.loads(path.read_text())
        properties = {p["entry"]: p for p in report["properties"]}
        assert report["status"] == "finished", report
        assert report["schema"] == "veval-check-report/2" and report["result_scope"] == "module", report
        for entry, verdict in (("sby_unit.p_clear_zeroes", "proved"), ("sby_unit.p_stream_sets", "refuted")):
            row = properties[entry]
            assert row["status"] == "checked", row
            assert any(a["scope"] == "module" and a.get("outcome") == "completed" and
                       a.get("verdict") == verdict for a in row["attempts"]), row

    run(*check_args)
    assert_native_report(w / "native/check.json")
    run(*check_args, "--resume")
    assert_native_report(w / "native/check.json")
    assert before == {str(p.relative_to(bundle)): digest(p) for p in bundle.rglob("*") if p.is_file()}

    # The config and outputs use Chinese names, spaces and CRLF. SBY
    # expands [files] variables after splitting the line into two fields.
    source_dir = w / "RTL 输入"
    source_dir.mkdir()
    for variable, original, name in (("VEVAL_TEST_SPEC", spec, "规范 模块.sv"),
                                     ("VEVAL_TEST_RTL", design, "设计 电路.v")):
        target = source_dir / name
        shutil.copyfile(original, target)
        env[variable] = str(target)
    unicode_task = w / "原生 验证.sby"
    config = task.read_text().replace(str(spec), "${VEVAL_TEST_SPEC}").replace(str(design), "${VEVAL_TEST_RTL}")
    unicode_task.write_bytes(config.replace("\n", "\r\n").encode())
    unicode_bundle = w / "降阶 产物"
    run(veval, "lower", unicode_task, "--out", unicode_bundle)
    assert json.loads((unicode_bundle / "manifest.json").read_text())["key"] == manifest["key"]
    moved = unicode_bundle.rename(w / "已移动 产物")
    run(checker, "--bundle", moved, "--out", "复用 结果", "--select", "top",
        "--property", "p_clear_zeroes", "--property", "p_stream_sets", "--memory", memory)
    with sqlite3.connect(w / "复用 结果/results.sqlite") as db:
        assert db.execute("SELECT label, verdict FROM checks ORDER BY label").fetchall() == [
            ("p_clear_zeroes", "proved"), ("p_stream_sets", "refuted")]

    # Interrupt an active stage by killing the driver without allowing it to
    # run cleanup. Its supervisor must stop the stage and publish its receipt.
    adapter = veval.with_name("consflow_engine")
    helper = w / "interrupt-engine"
    helper.write_text(f"""#!/bin/sh
if [ ! -f '{w / "stage.pid"}' ]; then
    echo $$ > '{w / "stage.pid"}'
    exec /bin/sleep 30
fi
exec '{adapter}' "$@"
""")
    helper.chmod(0o700)
    env["CONSFLOW_ENGINE"] = str(helper)
    interrupted = [*check_args]
    interrupted[interrupted.index("--out") + 1] = "interrupted"
    driver = subprocess.Popen([str(x) for x in interrupted], cwd=w, env=env,
                              stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    # The stage runs from the source root. Use an absolute marker so it remains
    # local to this fixture.
    marker = w / "stage.pid"
    try:
        deadline = time.monotonic() + 15
        while not marker.is_file() and driver.poll() is None and time.monotonic() < deadline:
            time.sleep(0.025)
        assert marker.is_file(), "solver stage did not start"
        child_pid = int(marker.read_text())
        driver.send_signal(signal.SIGKILL)
        driver.wait(timeout=5)
        deadline = time.monotonic() + 12
        receipt = {}
        while time.monotonic() < deadline:
            for file in (w / "interrupted/commands").glob("*/command.json"):
                stage = json.loads(file.read_text())
                if stage["stage"] == "attempt":
                    receipt = stage
            if receipt.get("cleanup_confirmed"):
                break
            time.sleep(0.025)
        assert receipt.get("status") == "interrupted" and receipt["cleanup_confirmed"], receipt
        try:
            os.kill(child_pid, 0)
        except ProcessLookupError:
            pass
        else:
            raise AssertionError("solver survived driver SIGKILL")
    finally:
        if driver.poll() is None:
            driver.kill()
            driver.wait(timeout=5)
    run(*interrupted, "--resume")
    assert_native_report(w / "interrupted/check.json")
    print("PASS: macOS lowering, proof, refutation, driver death cleanup and resume")
    sys.exit(0)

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
          '--property','p_stream_sets','--method',method,'--timeout','30','--memory',memory,'--workers','2']
    run(*args)
    with sqlite3.connect(w/method/'results.sqlite') as db:
        rows=db.execute('SELECT source_entry,verdict,peak_bytes,memory_bytes,evidence FROM checks').fetchall()
        assert len(rows)==3 and sum(r[1]=='proved' for r in rows)==1 and sum(r[1]=='refuted' for r in rows)==2
        for r in rows:
            if is_macos:
                assert r[2] is None and r[3] is None
            else:
                assert 0 < r[2] <= 2*2**30 and r[3]==2*2**30
            evidence=json.loads(r[4])
            assert evidence['receipt']['cleanup_confirmed']
            assert evidence['receipt']['memory_max_bytes'] == (None if is_macos else 2*2**30)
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
      '--method','pdr','--timeout','30','--memory',memory,'--keep-work']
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
# One-shot checking reports the selected module's proof from the saved bundle.
if is_macos:
    (w/'test.sby').write_text((w/'native.sby').read_text())
for p in bundle.rglob('*'):
    p.chmod(0o555 if p.is_dir() else 0o444)
bundle.chmod(0o555)
run(veval,'check','test.sby','--out','one-shot','--strategy','top','--property','p_clear_zeroes','--lowering',bundle)
report=json.loads((w/'one-shot/check.json').read_text())
assert report['schema']=='veval-check-report/2' and report['result_scope']=='module',report
selected=next(p for p in report['properties'] if p['entry']=='sby_unit.p_clear_zeroes')
assert selected['status']=='checked' and any(a['scope']=='module' and a.get('outcome')=='completed' and
    a.get('verdict')=='proved' for a in selected['attempts']),selected
if is_macos:
    refused = run(checker, '--bundle', bundle, '--out', 'memory-limit',
                  '--property', 'p_clear_zeroes', '--memory', '1', good=False)
    assert 'memory limits are unavailable on macOS' in refused.stderr
# Unknown/no-landing selection is an explicit failure, not a vacuous success.
run(checker,'--bundle',bundle,'--out','bad','--property','does_not_exist',good=False)
run(checker,'--bundle',bundle,'--out','no-landing','--select','deepest','--property','p_clear_zeroes',good=False)
assert before == {str(p.relative_to(bundle)): digest(p) for p in bundle.rglob('*') if p.is_file()}
# The saved-bundle selector must check both sibling branches too.
branch_bundle=w/'branch-lowered'
run(veval,'lower',root/'test/workflow/handshake_pair.sby','deepest','--out',branch_bundle)
branches=run(checker,'--bundle',branch_bundle,'--select','deepest','--property','p_link_held',
             '--memory',memory,'--list').stdout.splitlines()
base='handshake_pair_unit.u_dut.rdt_alu_ctrl_t'
assert {line.split('\t')[1] for line in branches} == {base+'0_reg',base+'1_reg'},branches
run(checker,'--bundle',branch_bundle,'--out','branches','--select','deepest','--property','p_link_held',
    '--method','kind','--solver','z3','--depths','5','--timeout','30','--memory',memory)
with sqlite3.connect(w/'branches/results.sqlite') as db:
    assert db.execute('SELECT instance,verdict FROM checks ORDER BY instance').fetchall() == [
        (base+'0_reg','proved'),(base+'1_reg','refuted')]
print('PASS: once-only generation, relocation, kind/PDR answers, cleanup, pause/resume, standalone SBY and all deepest branches')
