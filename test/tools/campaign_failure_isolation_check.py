#!/usr/bin/env python3
"""Exercise the production entry loop with controlled terminal Job outcomes."""
from pathlib import Path
import os
import sqlite3
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[2]
text = (ROOT / 'scripts/experiments/systematic_campaign.sh').read_text()
functions = text[text.index('measure_entry() {'):text.index('\ncase $action in')]
for scenario, status, outcome, rc, expected_entries, expected_exit in [
    ('encoding', 'completed', 'error', 1, 2, 0),
    ('worker', 'infrastructure-failed', 'error', 1, 2, 0),
    ('timeout', 'completed', 'completed', 0, 2, 0),
    ('interrupted', 'pending', 'error', 1, 0, 1),
    ('control-error', 'completed', 'error', 2, 0, 2),
    ('unexplained-error', 'completed', 'completed', 1, 0, 1),
]:
    with tempfile.TemporaryDirectory(prefix='entry-failure-') as tmp:
        run = Path(tmp)
        (run / 'matrix').mkdir()
        db = sqlite3.connect(run / 'matrix/results.sqlite')
        db.executescript('''CREATE TABLE jobs(job_id,status,outcome);
          INSERT INTO jobs VALUES ('one','pending',NULL),('two','pending',NULL);
          CREATE TABLE members(job_id,arm);
          INSERT INTO members VALUES ('one','local'),('two','direct');
          CREATE TABLE entry_jobs(job_id,entry_id);
          INSERT INTO entry_jobs VALUES ('one','first'),('two','second');
          CREATE TABLE entry_queue(entry_id,ordinal);
          INSERT INTO entry_queue VALUES ('first',1),('second',2);''')
        db.commit(); db.close()
        cases = sqlite3.connect(run / 'cases.sqlite')
        cases.executescript("CREATE TABLE cases(id,phase); INSERT INTO cases VALUES ('first','generated'),('second','generated');")
        cases.commit(); cases.close()
        harness = run / 'test.sh'
        harness.write_text('''#!/bin/bash
set -Eeuo pipefail
run=$1
q() { printf "'%s'" "$1"; }
sql() { sqlite3 "$run/cases.sqlite" "$1"; }
matrix_sql() { sqlite3 "$run/matrix/results.sqlite" "$1"; }
measurement_scope() { echo primary; }
primary_filter=" AND job_id IN (SELECT job_id FROM members WHERE arm IN ('local','all-depth','direct'))"
entry_index() { :; }
sync_results() { :; }
finish_entry() { echo "$1" >> "$run/finished"; }
matrix() {
  local entry=$4
  if [[ $entry == first ]]; then
    matrix_sql "UPDATE jobs SET status='$TEST_STATUS',outcome='$TEST_OUTCOME' WHERE job_id='one';"
    return "$TEST_EXIT"
  fi
  matrix_sql "UPDATE jobs SET status='completed',outcome='completed' WHERE job_id='two';"
}
''' + functions + '\nmeasure\n')
        result = subprocess.run(['bash', str(harness), str(run)], capture_output=True, text=True,
            env=dict(os.environ, TEST_STATUS=status, TEST_OUTCOME=outcome, TEST_EXIT=str(rc)))
        completed = (run / 'finished').read_text().splitlines() if (run / 'finished').exists() else []
        assert result.returncode == expected_exit and len(completed) == expected_entries, (scenario, result, completed)
print('PASS: independent entries survive per-Job failures; incomplete/control failures still stop; timeouts continue.')
