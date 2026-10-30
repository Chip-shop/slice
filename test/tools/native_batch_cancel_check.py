#!/usr/bin/env python3
"""Cancel and resume real generated unit Jobs without inventing verdicts."""
import argparse
from pathlib import Path
import os
import signal
import sqlite3
import subprocess
import time

ROOT=Path(__file__).resolve().parents[2]
p=argparse.ArgumentParser();p.add_argument('--campaign',required=True);p.add_argument('--out',required=True);p.add_argument('--build',default=str(ROOT/'build'));a=p.parse_args()
source,out,build=Path(a.campaign).resolve(),Path(a.out).resolve(),Path(a.build).resolve()
assert out.is_relative_to(ROOT/'experiment') and not out.exists()
out.mkdir(parents=True)
env=dict(os.environ,CONSFLOW_BUILD_DIR=str(build),OSS_CAD_BIN=str(Path.home()/'.local/oss-cad-suite/bin'))
env['PATH']=env['OSS_CAD_BIN']+':'+env['PATH']
binary=str(build/'consflow_batch')
subprocess.run([binary,'prepare','--out',str(out),'--jobs',str(source/'full/jobs'),'--database',str(source/'full/log/consflow.sqlite')],env=env,check=True,stdout=subprocess.DEVNULL)
db=sqlite3.connect(out/'results.sqlite')
with (out/'cancel.log').open('w') as log:
    process=subprocess.Popen([binary,'run','--out',str(out)],env=env,stdout=log,stderr=subprocess.STDOUT)
    for _ in range(1000):
        if db.execute("select count(*) from runtime_queue where status='running'").fetchone()[0]:break
        assert process.poll() is None, 'batch finished before cancellation checkpoint'
        time.sleep(.005)
    else:raise AssertionError('cancellation checkpoint not reached')
    process.send_signal(signal.SIGTERM)
    assert process.wait(timeout=10)==130
assert not db.execute("select * from runtime_queue where status='failed'").fetchall()
with (out/'resume.log').open('w') as log:
    subprocess.run([binary,'run','--out',str(out)],env=env,check=True,stdout=log,stderr=subprocess.STDOUT,timeout=100)
assert not db.execute("select * from runtime_queue where status!='complete'").fetchall()
assert db.execute("select count(*) from runtime_epochs where status='cancelled'").fetchone()[0]==1
print('Native batch cancellation/resume passed on real unit Jobs')
