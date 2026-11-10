#!/usr/bin/env bash
# A resource fixture, not a formal result. Exercise the public adaptive wrapper.
set -Eeuo pipefail
root=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../.." && pwd)
study=$(mktemp -d "$root/experiment/adaptive-pool-check-XXXXXX")
printf 'Evidence: %s\n' "$study"
source "$root/scripts/experiments/resources.sh"
mkdir -p "$study"/{jobs,tools,tmp}
cp "$root/scripts/experiments/"{rerun_plena,resources}.sh "$study/"
mv "$study/rerun_plena.sh" "$study/runner-source.sh"
cp "$root/build/consflow_adaptive_pool" "$study/tools/adaptive-pool"
build_affinity_exec "$root" "$study/tools/affinity-exec"
touch "$study/extra-mounts.txt"
cat > "$study/fixture.py" <<'PY'
import json,os,sys,time
from pathlib import Path
job=json.loads(Path(sys.argv[1]).read_text()); start=time.monotonic()
memory=bytearray(8*1024*1024)
time.sleep(10)
out=Path(sys.argv[2])/'attempts'/'fixture';out.mkdir(parents=True)
(out/'result.json').write_text(json.dumps({
    'identity':{'job_id':job['job_id']},'outcome':'completed','verdict':'unknown',
    'reason':{'text':'controlled adaptive resource fixture; no solver'},
    'timing':{'elapsed_s':time.monotonic()-start},'resources':{},
    'effective_cpus':sorted(os.sched_getaffinity(0))}))
PY
printf '#!/usr/bin/env bash\nset -Eeuo pipefail\nexec /usr/bin/python3 %q "$@"\n' "$study/fixture.py" > "$study/engine.sh"
sqlite3 "$study/results.sqlite" <<SQL
PRAGMA journal_mode=WAL;
CREATE TABLE metadata(key TEXT PRIMARY KEY,value TEXT);
CREATE TABLE members(arm,source_entry,instance,priority INTEGER,old_result,source_job,job_id);
CREATE TABLE jobs(case_id INTEGER PRIMARY KEY,job_id TEXT,source_entry,instance,priority INTEGER,job_path,
 status TEXT DEFAULT 'pending',attempt INTEGER DEFAULT 0,exclusive INTEGER DEFAULT 0,result_path,outcome,verdict,
 elapsed_s REAL,outer_wall_s REAL,peak_rss_kb INTEGER,reason);
CREATE TABLE attempts(case_id INTEGER,attempt INTEGER,started,finished,result_path,outcome,verdict,
 elapsed_s REAL,outer_wall_s REAL,peak_rss_kb INTEGER,reason,pool_oom INTEGER,PRIMARY KEY(case_id,attempt));
CREATE TABLE pool(started,finished,peak_bytes INTEGER,status);
CREATE TABLE samples(elapsed_s REAL,memory_bytes INTEGER,swap_bytes INTEGER,active_workers INTEGER,oom_kill INTEGER);
INSERT INTO metadata VALUES ('resource_policy','hwmcc-2025'),('max_workers','2'),('timeout_s','3600'),
 ('job_memory_bytes','120000000000'),('job_physical_cores','16'),('pool_memory_gib','192'),
 ('admission_gib','22'),('reserve_gib','30'),
 ('image','sha256:94d4e3288b177c28fca6af93814132d7d2c878e711e65f79f0d6dcb30a3e786f');
SQL
for ((n=1;n<=18;n++)); do
  id=$(printf '%064d' "$n")
  jq -n --arg id "$id" --arg entry "fixture.n$n" \
    '{job_id:$id,target:{source_entry:$entry,instance:"fixture"},engine:{timeout_s:3600,memory_gb:null}}' > "$study/jobs/$n.json"
  sqlite3 "$study/results.sqlite" "INSERT INTO jobs(case_id,job_id,source_entry,instance,priority,job_path)
    VALUES($n,'$id','fixture.n$n','fixture',1,'$study/jobs/$n.json');
    INSERT INTO members VALUES('local','fixture.n$n','fixture',1,NULL,'$study/jobs/$n.json','$id');"
done
sha256sum "$study"/jobs/*.json > "$study/jobs.sha256"
env -u WORKERS CONSFLOW_ROOT="$root" ADAPTIVE_MAX_WORKERS=8 \
  bash "$root/scripts/experiments/adaptive_pool.sh" "$study" --workers 2 > "$study/test-output.txt" 2>&1
sha256sum --check --status "$study/jobs.sha256"
python3 - "$study" <<'PY'
import json,sqlite3,sys
from pathlib import Path
p=Path(sys.argv[1]);db=sqlite3.connect(p/'results.sqlite')
one=lambda s:db.execute(s).fetchone()[0]
assert one("SELECT count(*) FROM jobs WHERE status='completed' AND verdict='unknown' AND attempt=1")==18
assert one('SELECT max(active_workers) FROM samples')>=4
assert one('SELECT max(workers) FROM adaptive_samples')>2
assert one('SELECT max(workers) FROM adaptive_samples')<=8
assert one('SELECT sum(job_oom+pool_oom) FROM job_resources')==0
assert one('SELECT count(*) FROM job_resources WHERE job_memory_bytes=120000000000 AND wall_limit_s=3600')==18
for path,cpus in db.execute('SELECT a.result_path,r.cpu_list FROM attempts a JOIN job_resources r USING(case_id,attempt)'):
    assert json.loads(Path(path).read_text())['effective_cpus']==sorted(map(int,cpus.split(',')))
assert one("SELECT value FROM metadata WHERE key='job_physical_cores'")=='16'
print('PASS: 18 Jobs once each; adaptive growth to',one('SELECT max(active_workers) FROM samples'),
      'simultaneous Jobs; unchanged Job budgets/CPU affinity; no OOM')
PY
