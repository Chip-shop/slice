#!/usr/bin/env python3
"""Watch recovery and new incident identities without sending real Bark requests."""
import os
from pathlib import Path
import sqlite3
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / 'scripts/experiments/watch_campaign.sh'
with tempfile.TemporaryDirectory(prefix='campaign-watch-') as tmp:
    root = Path(tmp)
    run = root / 'experiment/campaign'
    (run / 'matrix').mkdir(parents=True)
    db = sqlite3.connect(run / 'matrix/results.sqlite')
    db.executescript('''CREATE TABLE metadata(key,value);
      INSERT INTO metadata VALUES ('measurement_scope','primary');
      CREATE TABLE members(job_id,arm);
      INSERT INTO members VALUES ('main','local'),('extra','ablation');
      CREATE TABLE jobs(case_id,job_id,status,outcome,verdict,attempt,priority);
      INSERT INTO jobs VALUES (1,'main','pending',NULL,NULL,0,1),
        (2,'extra','pending',NULL,NULL,0,2),(3,'old','completed','error',NULL,1,1);
      CREATE TABLE job_resources(case_id,attempt,job_memory_bytes,wall_limit_s);''')
    db.commit()
    cases = sqlite3.connect(run / 'cases.sqlite')
    cases.executescript("CREATE TABLE cases(id,phase,error); INSERT INTO cases VALUES ('entry','generated',NULL);")
    cases.commit()
    calls = root / 'calls'
    fake = root / 'bark'
    fake.write_text('#!/bin/bash\nprintf "%s\\n" "$1" >> "$NOTIFY_CALLS"\nexit "${NOTIFY_RC:-0}"\n')
    fake.chmod(0o755)
    env = dict(os.environ, CONSFLOW_ROOT=str(root), CONSFLOW_BARK_COMMAND=str(fake), NOTIFY_CALLS=str(calls))
    def invoke(action, expected, **extra):
        before = len(calls.read_text().splitlines()) if calls.exists() else 0
        result = subprocess.run(['bash', str(SCRIPT), action, str(run)], env=dict(env, **extra), capture_output=True, text=True, timeout=10)
        after = len(calls.read_text().splitlines()) if calls.exists() else 0
        assert result.returncode == 0 and after - before == expected, (action, result.stdout, result.stderr, before, after)
        return result.stdout + result.stderr
    dummy = subprocess.Popen(['sleep', '300'])
    try:
        # Start with the historical failure and a stopped runner.
        invoke('baseline', 0)
        invoke('notify', 0)
        # Use this Python process as the runner, including the exact run argument.
        dummy.terminate(); dummy.wait()
        dummy = subprocess.Popen(['python3', '-c', 'import time; time.sleep(300)', str(run)])
        (run / 'runner.pid').write_text(str(dummy.pid) + '\n')
        invoke('notify', 0)  # Recovery must not re-alert the same old failure.
        db.execute("UPDATE jobs SET case_id=4 WHERE case_id=3"); db.commit()
        invoke('notify', 1)  # Same count, different failed Job.
        invoke('notify', 0)
        db.execute('UPDATE jobs SET attempt=2 WHERE case_id=4'); db.commit()
        invoke('notify', 1)  # A failed retry is a new incident.
        dummy.terminate(); dummy.wait()
        invoke('notify', 1)
        assert '实验已停止' in calls.read_text()
        invoke('notify', 0)
        (run / 'PAUSE').touch(); invoke('notify', 0)
        (run / 'PAUSE').unlink()
        dummy = subprocess.Popen(['python3', '-c', 'import time; time.sleep(300)', str(run)])
        (run / 'runner.pid').write_text(str(dummy.pid) + '\n')
        invoke('notify', 0)
        db.execute("UPDATE jobs SET status='pending',outcome='error' WHERE case_id=4"); db.commit()
        invoke('notify', 0)  # Requeued transient errors are not terminal failures.
        db.execute("UPDATE jobs SET status='completed' WHERE case_id=4"); db.commit()
        assert 'notification failed; no automatic resend' in invoke('notify', 1, NOTIFY_RC='9')
        invoke('notify', 0)
        db.execute('DROP TABLE job_resources'); db.commit()
        invoke('notify', 1)  # A broken inspection is independently reported.
        invoke('notify', 0)
    finally:
        if dummy.poll() is None:
            dummy.terminate()
        dummy.wait()
        db.close(); cases.close()
print('PASS: incident identity, recovery, retry, stop, pause, requeue, Bark failure and SQL failure; no real notifications.')
