#!/usr/bin/env python3
"""Failure notifications must not be confused with normal pauses/completion."""
import os
from pathlib import Path
import sqlite3
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / 'scripts/experiments/campaign_exit_notify.sh'
with tempfile.TemporaryDirectory(prefix='notify-check-') as tmp:
    root=Path(tmp);run=root/'campaign';(run/'matrix').mkdir(parents=True)
    db=sqlite3.connect(run/'matrix/results.sqlite')
    db.executescript('''CREATE TABLE metadata(key,value);
      INSERT INTO metadata VALUES ('measurement_scope','primary');
      CREATE TABLE members(job_id,arm);
      INSERT INTO members VALUES ('main','local'),('extra','ablation');
      CREATE TABLE jobs(job_id,status,outcome);
      INSERT INTO jobs VALUES ('main','completed','completed'),('extra','pending',NULL);''')
    db.commit()
    cases=sqlite3.connect(run/'cases.sqlite')
    cases.executescript("CREATE TABLE cases(phase); INSERT INTO cases VALUES ('main-finished');")
    cases.commit()
    calls=root/'calls';fake=root/'bark'
    fake.write_text('#!/bin/bash\nprintf "%s\\n" "$*" >> "$NOTIFY_CALLS"\nexit "${NOTIFY_RC:-0}"\n')
    fake.chmod(0o755)
    env=dict(os.environ,CONSFLOW_BARK_COMMAND=str(fake),NOTIFY_CALLS=str(calls))
    def invoke(code,expected,**extra):
        before=len(calls.read_text().splitlines()) if calls.exists() else 0
        result=subprocess.run(['bash',str(SCRIPT),str(run),str(code)],env=dict(env,**extra),capture_output=True,text=True)
        after=len(calls.read_text().splitlines()) if calls.exists() else 0
        assert after-before==expected,(code,result.stdout,result.stderr)
        return result
    assert invoke(0,0).returncode==0  # Deferred ablation is not an accident.
    db.execute("UPDATE jobs SET outcome='error' WHERE job_id='main'");db.commit()
    assert invoke(0,0).returncode==0
    assert 'failures=1; no completion alert' in (run/'operator/health/notifications.log').read_text()
    db.execute("UPDATE jobs SET outcome='completed' WHERE job_id='main'");db.commit()
    assert invoke(7,1).returncode==0
    assert '--level timeSensitive' in calls.read_text()
    db.execute("UPDATE jobs SET status='pending' WHERE job_id='main'");db.commit()
    assert invoke(0,1).returncode==0  # Clean exit with work remaining is a stop.
    (run/'PAUSE').touch();assert invoke(1,0).returncode==0;(run/'PAUSE').unlink()
    (run/'matrix/PAUSE').touch();assert invoke(0,0).returncode==0;(run/'matrix/PAUSE').unlink()
    assert invoke(1,1,NOTIFY_RC='9').returncode==1
    assert 'notification failed; no automatic resend' in (run/'operator/health/notifications.log').read_text()
    db.execute('DROP TABLE jobs');db.commit()
    assert invoke(1,1).returncode==0  # SQL failure cannot silence the alert.
    # Exercise exactly the EXIT trap installed in the campaign runner.
    (run/'scripts').mkdir();(run/'scripts/campaign_exit_notify.sh').symlink_to(SCRIPT)
    trap_line=next(l.strip() for l in (ROOT/'scripts/experiments/systematic_campaign.sh').read_text().splitlines() if l.strip().startswith("trap 'rc=$?; trap - EXIT;"))
    before=len(calls.read_text().splitlines())
    proc=subprocess.run(['bash','-c','run=$1\n'+trap_line+'\nexit 17','check',str(run)],env=env)
    assert proc.returncode==17 and len(calls.read_text().splitlines())==before+1
print('9 notification checks passed; no real Bark requests sent.')
