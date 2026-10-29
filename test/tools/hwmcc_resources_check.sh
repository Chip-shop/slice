#!/usr/bin/env bash
# Exercise real cgroups/CPU affinity with small controlled resource workloads.
# The fixture emits only unknown: it is not a formal-verification result.
set -Eeuo pipefail
root=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../.." && pwd)
cd "$root"
source scripts/experiments/resources.sh
out=$(mktemp -d "$root/experiment/hwmcc-resources-check-XXXXXX")
printf 'Evidence: %s\n' "$out"
build_affinity_exec "$root" "$out/affinity-exec"
[[ $HWMCC_WALL_S == 3600 && $HWMCC_MEMORY_BYTES == 120000000000 && $HWMCC_PHYSICAL_CORES == 16 ]]
cpu_list=$(job_cpu_list 1 0)
"$out/affinity-exec" "$cpu_list" /usr/bin/bash -c 'grep Cpus_allowed_list /proc/self/status'

fixture() {
  local study=$1 cap=$2 pool_gib=$3 count=$4 workload=$5 cores=${6:-1} policy=${7:-unit-test} seconds=20
  [[ $policy != hwmcc-2025 ]] || seconds=3600
  mkdir -p "$study"/{jobs,tools,tmp}
  cp "$out/affinity-exec" "$study/tools/affinity-exec"
  touch "$study/sby_engine.py" "$study/retention.py" "$study/extra-mounts.txt"
  cat > "$study/fixture.py" <<'PY'
import json,os,resource,subprocess,sys,time
from pathlib import Path
job=json.loads(Path(sys.argv[1]).read_text());out=Path(sys.argv[2]);start=time.monotonic()
size=job['target']['fixture_mib']
children=[subprocess.Popen([sys.executable,'-c',
    f'import time;b=bytearray({size}*1024*1024);time.sleep(4)']) for _ in range(2)]
codes=[p.wait() for p in children]
if any(codes):sys.exit(1)
dest=out/'attempts'/'resource-fixture';dest.mkdir(parents=True)
result={'identity':{'job_id':job['job_id']},'outcome':'completed','verdict':'unknown',
        'reason':{'text':'controlled resource fixture, no solver'},
        'timing':{'elapsed_s':time.monotonic()-start},
        'resources':{'peak_memory':{'value_kb':resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss}},
        'effective_cpus':sorted(os.sched_getaffinity(0))}
(dest/'result.json').write_text(json.dumps(result))
PY
  cat > "$study/engine.sh" <<'SH'
#!/usr/bin/env bash
set -euo pipefail
study=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
exec /usr/bin/python3 "$study/fixture.py" "$@"
SH
  sqlite3 "$study/results.sqlite" <<SQL
CREATE TABLE metadata(key TEXT PRIMARY KEY,value TEXT);
CREATE TABLE members(arm,source_entry,instance,priority INTEGER,old_result,source_job,job_id);
CREATE TABLE jobs(case_id INTEGER PRIMARY KEY,job_id TEXT,source_entry,instance,priority INTEGER,job_path,
 status TEXT DEFAULT 'pending',attempt INTEGER DEFAULT 0,exclusive INTEGER DEFAULT 0,result_path,outcome,verdict,
 elapsed_s REAL,outer_wall_s REAL,peak_rss_kb INTEGER,reason);
CREATE TABLE attempts(case_id INTEGER,attempt INTEGER,started,finished,result_path,outcome,verdict,
 elapsed_s REAL,outer_wall_s REAL,peak_rss_kb INTEGER,reason,pool_oom INTEGER,PRIMARY KEY(case_id,attempt));
CREATE TABLE pool(started,finished,peak_bytes INTEGER,status);
CREATE TABLE samples(elapsed_s REAL,memory_bytes INTEGER,swap_bytes INTEGER,active_workers INTEGER,oom_kill INTEGER);
INSERT INTO metadata VALUES ('resource_policy','$policy'),('max_workers','2'),('timeout_s','$seconds'),
 ('job_memory_bytes','$cap'),('job_physical_cores','$cores'),('pool_memory_gib','$pool_gib'),
 ('admission_gib','0.015625'),('reserve_gib','1');
INSERT INTO metadata VALUES ('image','sha256:94d4e3288b177c28fca6af93814132d7d2c878e711e65f79f0d6dcb30a3e786f');
SQL
  for ((n=1;n<=count;n++)); do
    id=$(printf '%064d' "$n")
    size=$workload
    [[ $count != 3 || $n != 3 ]] || size=90
    jq -n --arg id "$id" --arg entry "resource_fixture.n$n" --argjson size "$size" --argjson seconds "$seconds" \
      '{job_id:$id,target:{source_entry:$entry,instance:"resource_fixture",fixture_mib:$size},engine:{timeout_s:$seconds,memory_gb:null}}' > "$study/jobs/$n.json"
    sqlite3 "$study/results.sqlite" "INSERT INTO jobs(case_id,job_id,source_entry,instance,priority,job_path)
      VALUES($n,'$id','resource_fixture.n$n','resource_fixture',1,'$study/jobs/$n.json');
      INSERT INTO members VALUES('unit-test','resource_fixture.n$n','resource_fixture',1,NULL,'$study/jobs/$n.json','$id');"
  done
  bash scripts/experiments/rerun_plena.sh run "$study" --workers 2 > "$study/test-output.txt" 2>&1
}

# Two jobs really overlap, but one job's two children cannot each use its cap.
fixture "$out/individual" 134217728 0.5 3 32
[[ $(sqlite3 "$out/individual/results.sqlite" "SELECT count(*) FROM jobs WHERE status='completed' AND verdict='unknown';") == 3 ]]
[[ $(sqlite3 "$out/individual/results.sqlite" 'SELECT job_oom>0 FROM job_resources WHERE case_id=3;') == 1 ]]
[[ $(sqlite3 "$out/individual/results.sqlite" 'SELECT sum(pool_oom) FROM job_resources;') == 0 ]]
[[ $(sqlite3 "$out/individual/results.sqlite" 'SELECT a.started<b.finished AND b.started<a.finished FROM attempts a,attempts b WHERE a.case_id=1 AND b.case_id=2;') == 1 ]]

# The pool is smaller than two jobs' possible use. Its OOM requeues the
# interrupted work alone, instead of calling it an individual memory failure.
fixture "$out/shared" 167772160 0.1875 2 65
[[ $(sqlite3 "$out/shared/results.sqlite" 'SELECT sum(pool_oom)>0 FROM job_resources;') == 1 ]]
[[ $(sqlite3 "$out/shared/results.sqlite" 'SELECT max(attempt)>1 FROM attempts;') == 1 ]]
[[ $(sqlite3 "$out/shared/results.sqlite" "SELECT count(*) FROM jobs WHERE status='completed' AND verdict='unknown';") == 2 ]]
# Exercise the actual production values, while allocating only a few MiB.
fixture "$out/production-limits" 120000000000 192 1 1 16 hwmcc-2025
[[ $(sqlite3 "$out/production-limits/results.sqlite" 'SELECT job_memory_bytes=120000000000 AND wall_limit_s=3600 FROM job_resources;') == 1 ]]
python3 - "$out" <<'PY'
import json,sqlite3,sys
from pathlib import Path
for study in ('individual','shared','production-limits'):
 db=sqlite3.connect(Path(sys.argv[1])/study/'results.sqlite')
 for path,cpus in db.execute('SELECT a.result_path,r.cpu_list FROM attempts a JOIN job_resources r USING(case_id,attempt) WHERE a.result_path IS NOT NULL'):
  assert json.loads(Path(path).read_text())['effective_cpus']==sorted(map(int,cpus.split(',')))
print('PASS: independent job memory, shared-pool recovery, real overlap and inherited CPU affinity')
PY
