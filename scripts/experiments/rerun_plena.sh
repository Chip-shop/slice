#!/usr/bin/env bash
# Recheck affected saved PLENA Jobs. Bash schedules; the frozen adapter solves.
set -Eeuo pipefail
root=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../.." && pwd)
action=${1:?prepare|run|report}; shift
study=$(realpath -m -- "${1:?directory under experiment/}"); shift
[[ $study == "$root/experiment/"* ]] || exit 2
cd "$root"
campaign=$root/experiment/isca-20261014-01
generation=$root/experiment/isca-20261011-01
image=sha256:94d4e3288b177c28fca6af93814132d7d2c878e711e65f79f0d6dcb30a3e786f
q() { local value=${1//\'/\'\'}; printf "'%s'" "$value"; }
sql() { sqlite3 -cmd '.timeout 30000' "$study/results.sqlite" "$1"; }
worker_limit() {
  local count
  count=$(sql "SELECT coalesce((SELECT value FROM metadata WHERE key='max_workers'),'2');")
  if [[ ! $count =~ ^[1-9][0-9]?$ ]] || (( count>64 )); then
    echo 'metadata.max_workers must be an integer from 1 to 64.' >&2
    return 2
  fi
  printf '%s\n' "$count"
}
report() {
  sqlite3 -readonly -header -csv "$study/results.sqlite" \
    'SELECT m.arm,m.source_entry,m.instance,j.* FROM members m JOIN jobs j USING(job_id) ORDER BY m.priority,m.source_entry,m.instance;' > "$study/checks.csv"
  sql "SELECT m.arm,j.status,coalesce(j.verdict,j.outcome,'') answer,count(*) FROM members m JOIN jobs j USING(job_id) GROUP BY m.arm,j.status,answer;"
}

if [[ $action == prepare ]]; then
  [[ ! -e $study ]] || { echo 'Use a fresh study directory.' >&2; exit 2; }
  mkdir -p "$study/jobs" "$study/work" "$study/tmp"
  scope=$root/experiment/plena-memory-20261028/affected-saved-checks.csv
  [[ -f $scope ]]
  sql "PRAGMA journal_mode=WAL;
    CREATE TABLE metadata(key TEXT PRIMARY KEY,value TEXT);
    CREATE TABLE affected(arm,band,source,instance,outcome,verdict,handoff,wrapper_package,sby_reads_generated,result);
    CREATE TABLE members(arm,source_entry,instance,priority INTEGER,old_result,source_job,job_id,
      UNIQUE(arm,source_entry,instance));
    CREATE TABLE jobs(case_id INTEGER PRIMARY KEY,job_id TEXT UNIQUE,source_entry,instance,priority INTEGER,
      job_path,status DEFAULT 'pending',attempt INTEGER DEFAULT 0,exclusive INTEGER DEFAULT 0,
      result_path,outcome,verdict,elapsed_s REAL,outer_wall_s REAL,peak_rss_kb INTEGER,reason);
    CREATE TABLE attempts(case_id INTEGER,attempt INTEGER,started,finished,result_path,outcome,verdict,
      elapsed_s REAL,outer_wall_s REAL,peak_rss_kb INTEGER,reason,pool_oom INTEGER,PRIMARY KEY(case_id,attempt));
    CREATE TABLE pool(started,finished,peak_bytes INTEGER,status);
    CREATE TABLE samples(elapsed_s REAL,memory_bytes INTEGER,swap_bytes INTEGER,active_workers INTEGER,oom_kill INTEGER);
    ATTACH $(q "$root/experiment/result-repair-20261026/recount/results.sqlite") AS previous;
    INSERT INTO metadata VALUES ('source_run',$(q "$campaign")),('image',$(q "$image")),
      ('max_workers','2'),('timeout_s','3600'),('memory_gib','192'),('pool_memory_gib','192'),
      ('policy','affected below-top checks and matched Top cohort; exact Jobs shared across arms; Top last');" >/dev/null
  sqlite3 "$study/results.sqlite" <<SQL
.mode csv
.import --skip 1 "$scope" affected
SQL
  sql "INSERT INTO members(arm,source_entry,instance,priority,old_result,source_job)
    SELECT arm,source,instance,CASE arm WHEN 'local' THEN 1 WHEN 'ablation' THEN 2 ELSE 3 END,
      result,replace(result,'/result.json','/request.json') FROM affected
    WHERE band='below-top' AND handoff='verilog';
    ATTACH $(q "$root/experiment/result-repair-20261026/recount/results.sqlite") AS previous;
    INSERT INTO members(arm,source_entry,instance,priority,source_job)
    SELECT 'direct',entry,instance,4,$(q "$campaign/queues/PLENA_full/")||json_extract(data,'$.work_id')||'.json'
    FROM previous.raw WHERE design='PLENA_full' AND arm='direct' AND entry IN
      (SELECT entry FROM previous.raw WHERE design='PLENA_full' AND arm='local' AND depth>0);
    DROP TABLE affected;"
  [[ $(sql "SELECT group_concat(n,',') FROM (SELECT count(*) n FROM members GROUP BY priority ORDER BY priority);") == 33,25,81,106 ]]
  while IFS=$'\t' read -r arm source instance priority input; do
    [[ -f $input ]] || { echo "Missing saved Job: $input" >&2; exit 2; }
    jq '.engine.timeout_s=3600 | .engine.memory_gb=192 | .engine.ladder |= map(.[3]=null) | del(.job_id)' "$input" > "$study/tmp/job-body.json"
    identity=$(jq -cSj . "$study/tmp/job-body.json" | sha256sum); identity=${identity%% *}
    cmp <(jq -S 'del(.job_id,.engine.timeout_s,.engine.memory_gb) | .engine.ladder |= map(.[3]=null)' "$input") \
        <(jq -S 'del(.job_id,.engine.timeout_s,.engine.memory_gb) | .engine.ladder |= map(.[3]=null)' "$study/tmp/job-body.json")
    sql "INSERT OR IGNORE INTO jobs(job_id,source_entry,instance,priority) VALUES ($(q "$identity"),$(q "$source"),$(q "$instance"),$priority);
      UPDATE jobs SET priority=min(priority,$priority) WHERE job_id=$(q "$identity");
      UPDATE members SET job_id=$(q "$identity") WHERE arm=$(q "$arm") AND source_entry=$(q "$source") AND instance=$(q "$instance");"
    number=$(sql "SELECT case_id FROM jobs WHERE job_id=$(q "$identity");")
    job=$study/jobs/$(printf '%04d' "$number").json
    jq --arg id "$identity" '.job_id=$id' "$study/tmp/job-body.json" > "$job"
    sql "UPDATE jobs SET job_path=$(q "$job") WHERE case_id=$number;"
  done < <(sql "SELECT arm||char(9)||source_entry||char(9)||instance||char(9)||priority||char(9)||source_job FROM members ORDER BY priority,source_entry,instance;")
  rm -- "$study/tmp/job-body.json"
  [[ $(sql 'SELECT count(*) FROM jobs;') == 212 ]]
  cp -- "$root/scripts/sby_engine.py" "$study/sby_engine.py"
  cp -- "$root/scripts/engines/retention.py" "$study/retention.py"
  sed "s|$root/experiment/plena-memory-20261028/tmp|$study/tmp|" \
    "$root/experiment/plena-memory-20261028/engine.env" > "$study/engine.env"
  cat > "$study/engine.sh" <<'ENGINE'
#!/usr/bin/env bash
set -Eeuo pipefail
study=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
source "$study/engine.env"
exec /usr/bin/python3 -B scripts/engine_adapter.py run --job "$1" --out "$2" --cleanup-margin 10
ENGINE
  cp -- "${BASH_SOURCE[0]}" "$study/runner-source.sh"
  git rev-parse HEAD > "$study/source-commit.txt"
  sha256sum "$study/sby_engine.py" "$study/retention.py" "$study/runner-source.sh" > "$study/runtime.sha256"
  report
  echo 'Prepared 245 arm entries, 212 distinct Jobs; 2 workers; 3600 s per Job; shared 192 GiB.'
  exit 0
fi
if [[ $action == report ]]; then report; exit 0; fi
[[ $action == run ]] || exit 2
exec 9>"$study/run.lock"; flock -n 9
[[ $(sql "SELECT count(*) FROM jobs WHERE status='running';") == 0 ]] || { echo 'A prior run was interrupted; inspect running rows before resuming.' >&2; exit 2; }
max_workers=$(worker_limit)
exec > >(tee -a "$study/workflow.txt") 2>&1
engine=(podman --root "$root/experiment/container-store" --runroot "$root/experiment/container-runroot")
container= group= peak=0 failed=0
declare -A active=()
cleanup() {
  local rc=$?
  trap - EXIT INT TERM
  if [[ -n $container ]]; then
    "${engine[@]}" stop --time 15 "$container" >/dev/null 2>&1 || true
    "${engine[@]}" rm "$container" >/dev/null 2>&1 || true
  fi
  for pid in "${!active[@]}"; do wait "$pid" || true; done
  report || true
  printf '%s\n' "$rc" > "$study/exit-status.txt"
  exit "$rc"
}
trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM
mounts=()
if [[ -f $study/extra-mounts.txt ]]; then
  while IFS= read -r path; do
    [[ $path == "$root/experiment/"* && -d $path ]] || exit 2
    mounts+=(--mount "type=bind,src=$path,dst=$path,ro")
  done < "$study/extra-mounts.txt"
fi
container=$("${engine[@]}" run -d --name "$(basename -- "$study")" --read-only --network=none \
  --cgroupns=host --security-opt=label=disable --userns=keep-id --user "$(id -u):$(id -g)" \
  --pids-limit=-1 --memory=192g --memory-swap=192g --tmpfs /tmp:rw,nosuid,nodev,size=64m,mode=1777 \
  --mount "type=bind,src=$campaign,dst=$campaign,ro" --mount "type=bind,src=$generation,dst=$generation,ro" \
  --mount "type=bind,src=$study,dst=$study,rw" \
  --mount "type=bind,src=$study/sby_engine.py,dst=$root/scripts/sby_engine.py,ro" \
  --mount "type=bind,src=$study/retention.py,dst=$root/scripts/engines/retention.py,ro" \
  "${mounts[@]}" "$image" /usr/bin/sleep infinity)
printf '%s\n' "$container" > "$study/container.id"
pid=$("${engine[@]}" inspect --format '{{.State.Pid}}' "$container")
group=/sys/fs/cgroup$(awk -F:: '$1==0 {print $2}' "/proc/$pid/cgroup")
while [[ $(cat "$group/memory.max") == max && $group != /sys/fs/cgroup ]]; do group=$(dirname "$group"); done
[[ $(cat "$group/memory.max") == 206158430208 && $(cat "$group/memory.swap.max") == 0 ]] || exit 2
printf '%s\n' "$group" > "$study/cgroup.txt"
sql "INSERT INTO pool VALUES ($(q "$(date --iso-8601=seconds)"),NULL,0,'running');"
worker() {
  local number=$1 job=$2 attempt=$3 exclusive=$4 directory start end wall rc=0 result oom_before oom_after
  local -a results
  trap - EXIT INT TERM
  directory=$study/work/$(printf '%04d' "$number")/try-$attempt
  mkdir -p "$directory"
  start=$(date +%s.%N)
  oom_before=$(awk '$1=="oom_kill" {print $2}' "$group/memory.events")
  sql "INSERT INTO attempts(case_id,attempt,started) VALUES ($number,$attempt,$(q "$(date --iso-8601=seconds)"));"
  printf '[%s] START %s %s\n' "$(date +%T)" "$number" "$(jq -r '.target.source_entry+" @ "+.target.instance' "$job")"
  "${engine[@]}" exec "$container" /usr/bin/bash "$study/engine.sh" "$job" "$directory" > "$directory/launch.log" 2>&1 || rc=$?
  end=$(date +%s.%N); wall=$(awk -v a="$start" -v b="$end" 'BEGIN {printf "%.6f",b-a}')
  oom_after=$(awk '$1=="oom_kill" {print $2}' "$group/memory.events")
  shopt -s nullglob; results=("$directory"/attempts/*/result.json)
  if (( ${#results[@]} == 1 )) && jq -e --arg id "$(jq -r .job_id "$job")" '.identity.job_id==$id' "${results[0]}" >/dev/null; then
    result=${results[0]}
    sql "CREATE TEMP TABLE answer AS SELECT json(readfile($(q "$result"))) j;
      UPDATE jobs SET status='completed',result_path=$(q "$result"),
        outcome=(SELECT json_extract(j,'$.outcome') FROM answer),verdict=(SELECT json_extract(j,'$.verdict') FROM answer),
        elapsed_s=(SELECT json_extract(j,'$.timing.elapsed_s') FROM answer),outer_wall_s=$wall,
        peak_rss_kb=(SELECT json_extract(j,'$.resources.peak_memory.value_kb') FROM answer),
        reason=(SELECT coalesce(json_extract(j,'$.verdict_reason'),json_extract(j,'$.reason.text')) FROM answer) WHERE case_id=$number;"
  else
    sql "UPDATE jobs SET status='infrastructure-failed',outcome='error',outer_wall_s=$wall,reason='adapter exit $rc; no unique matching Result' WHERE case_id=$number;"
  fi
  sql "UPDATE attempts SET finished=$(q "$(date --iso-8601=seconds)"),result_path=(SELECT result_path FROM jobs WHERE case_id=$number),
    outcome=(SELECT outcome FROM jobs WHERE case_id=$number),verdict=(SELECT verdict FROM jobs WHERE case_id=$number),
    elapsed_s=(SELECT elapsed_s FROM jobs WHERE case_id=$number),outer_wall_s=$wall,
    peak_rss_kb=(SELECT peak_rss_kb FROM jobs WHERE case_id=$number),reason=(SELECT reason FROM jobs WHERE case_id=$number),
    pool_oom=$((oom_after-oom_before)) WHERE case_id=$number AND attempt=$attempt;"
  if (( oom_after>oom_before && !exclusive )); then
    # A shared-pool OOM is not evidence that this individual Job needs >192 GiB.
    sql "UPDATE jobs SET status='pending',exclusive=1,reason='Shared pool OOM; repeat alone before adopting an undecided/error result'
      WHERE case_id=$number AND (outcome!='completed' OR coalesce(verdict,'unknown')='unknown');"
  fi
  printf '[%s] DONE %s %s\n' "$(date +%T)" "$number" "$(sql "SELECT status||' '||coalesce(outcome,'')||' '||coalesce(verdict,'')||' '||coalesce(elapsed_s,outer_wall_s) FROM jobs WHERE case_id=$number;")"
}
start_s=$SECONDS; sampled=-1
printf '[%s] Running PLENA: at most %s workers, shared 192 GiB, one-hour Jobs, no campaign deadline; Top last.\n' "$(date --iso-8601=seconds)" "$max_workers"
while :; do
  for pid in "${!active[@]}"; do
    if ! kill -0 "$pid" 2>/dev/null; then
      if ! wait "$pid"; then
        sql "UPDATE jobs SET status='infrastructure-failed',outcome='error',reason='worker exited before saving a terminal row' WHERE case_id=${active[$pid]} AND status='running';"
      fi
      unset 'active[$pid]'
    fi
  done
  configured_workers=$(worker_limit)
  if [[ $configured_workers != "$max_workers" ]]; then
    printf '[%s] Worker limit %s -> %s; active checks continue.\n' "$(date --iso-8601=seconds)" "$max_workers" "$configured_workers"
    max_workers=$configured_workers
  fi
  pending=$(sql "SELECT count(*) FROM jobs WHERE status='pending';")
  (( pending || ${#active[@]} )) || break
  if [[ -e $study/PAUSE ]] && (( ${#active[@]}==0 )); then break; fi
  used=$(cat "$group/memory.current"); (( used<=peak )) || peak=$used
  if (( SECONDS>sampled )); then
    swap=$(cat "$group/memory.swap.current"); oom=$(awk '$1=="oom_kill" {print $2}' "$group/memory.events")
    sql "INSERT INTO samples VALUES ($((SECONDS-start_s)),$used,$swap,${#active[@]},$oom);"
    sampled=$((SECONDS+4))
  fi
  available=$(awk '$1=="MemAvailable:" {printf "%.0f",$2*1024}' /proc/meminfo)
  exclusive=$(sql "SELECT count(*) FROM jobs WHERE exclusive=1 AND status IN ('pending','running');")
  if (( pending && ${#active[@]}<max_workers && used+51539607552<206158430208 && available>77309411328 )) && [[ ! -e $study/PAUSE ]]; then
    if (( exclusive && ${#active[@]} )); then sleep 1; continue; fi
    line=$(sql "SELECT case_id||char(9)||job_path||char(9)||(attempt+1)||char(9)||exclusive FROM jobs WHERE status='pending'
      AND priority <= (SELECT min(priority) FROM jobs WHERE status IN ('pending','running')) ORDER BY exclusive DESC,priority,source_entry,instance LIMIT 1;")
    if [[ -n $line ]]; then
      IFS=$'\t' read -r number job attempt single <<< "$line"
      sql "UPDATE jobs SET status='running',attempt=$attempt WHERE case_id=$number;"
      worker "$number" "$job" "$attempt" "$single" & active[$!]=$number
    fi
  fi
  sleep 1
done
peak=$(cat "$group/memory.peak")
state=finished; [[ ! -e $study/PAUSE ]] || state=paused
sql "UPDATE pool SET finished=$(q "$(date --iso-8601=seconds)"),peak_bytes=$peak,status=$(q "$state") WHERE finished IS NULL;"
report
echo "Measurement queue $state. Source qualification, counterexample confirmation and paper folding are the next step."
[[ $(sql "SELECT count(*) FROM jobs WHERE status='infrastructure-failed' OR outcome='error';") == 0 ]]
