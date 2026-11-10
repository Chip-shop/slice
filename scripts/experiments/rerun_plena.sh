#!/usr/bin/env bash
# Recheck affected saved PLENA Jobs. Bash schedules; the frozen adapter solves.
set -Eeuo pipefail
root=${CONSFLOW_ROOT:-$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../.." && pwd)}
action=${1:?prepare|run|report}; shift
if [[ $action == --help ]]; then
  echo 'rerun_plena.sh prepare|run|report STUDY [--entry ID] [--main-only] [--workers N --pool-memory-gib N --admission-gib N --reserve-gib N]'
  echo 'Machine settings only. HWMCC Job limits are 3600 s / 120 GB / 16 physical cores.'
  exit 0
fi
study=$(realpath -m -- "${1:?directory under experiment/}"); shift
[[ $study == "$root/experiment/"* ]] || exit 2
machine_updates=()
selected_entry=
main_only=false
while (($#)); do
  if [[ $1 == --main-only ]]; then
    [[ $action == run ]] || exit 2
    main_only=true; shift; continue
  fi
  [[ $# -ge 2 ]] || { echo "Missing value: $1" >&2; exit 2; }
  case $1 in
    --entry)
      [[ $action == run && $2 =~ ^[a-z0-9][a-z0-9-]*$ ]] || exit 2
      selected_entry=$2; shift 2; continue;;
    --workers) field=max_workers; [[ $2 =~ ^[1-9][0-9]?$ ]] && (( $2<=64 )) || exit 2;;
    --pool-memory-gib) field=pool_memory_gib;;
    --admission-gib) field=admission_gib;;
    --reserve-gib) field=reserve_gib;;
    *) echo "Unknown machine setting: $1" >&2; exit 2;;
  esac
  [[ $2 =~ ^[0-9]+([.][0-9]+)?$ ]] || exit 2
  machine_updates+=("INSERT OR REPLACE INTO metadata VALUES ('$field','$2');")
  shift 2
done
resource_source=$root/scripts/experiments/resources.sh
[[ ! -f $study/resources.sh ]] || resource_source=$study/resources.sh
source "$resource_source"
cd "$root"
campaign=$root/experiment/isca-20261014-01
generation=$root/experiment/isca-20261011-01
image=sha256:94d4e3288b177c28fca6af93814132d7d2c878e711e65f79f0d6dcb30a3e786f
q() { local value=${1//\'/\'\'}; printf "'%s'" "$value"; }
sql() { sqlite3 -cmd '.timeout 30000' "$study/results.sqlite" "$1"; }
apply_machine_settings() { local statement; for statement in "${machine_updates[@]}"; do sql "$statement"; done; }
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
      ('resource_policy','hwmcc-2025'),('max_workers','4'),('timeout_s','$HWMCC_WALL_S'),
      ('job_memory_bytes','$HWMCC_MEMORY_BYTES'),('job_physical_cores','$HWMCC_PHYSICAL_CORES'),
      ('pool_memory_gib','192'),('admission_gib','22'),('reserve_gib','30'),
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
    # The container enforces aggregate resident memory; RLIMIT_AS would add a
    # different, per-process virtual-address-space restriction.
    jq --argjson seconds "$HWMCC_WALL_S" '.engine.timeout_s=$seconds | .engine.memory_gb=null | .engine.ladder |= map(.[3]=null) | del(.job_id)' "$input" > "$study/tmp/job-body.json"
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
  cp -- "$resource_source" "$study/resources.sh"
  build_affinity_exec "$root" "$study/tools/affinity-exec"
  git rev-parse HEAD > "$study/source-commit.txt"
  sha256sum "$study/sby_engine.py" "$study/retention.py" "$study/runner-source.sh" "$study/resources.sh" "$study/tools/affinity-exec" > "$study/runtime.sha256"
  apply_machine_settings
  report
  echo 'Prepared 245 arm entries, 212 distinct Jobs; HWMCC per-Job limits; machine scheduling in metadata.'
  exit 0
fi
if [[ $action == report ]]; then report; exit 0; fi
[[ $action == run ]] || exit 2
exec 9>"$study/run.lock"; flock -n 9
[[ $(sql "SELECT count(*) FROM jobs WHERE status='running';") == 0 ]] || { echo 'A prior run was interrupted; inspect running rows before resuming.' >&2; exit 2; }
job_filter=
if [[ -n $selected_entry ]]; then
  [[ $(sql "SELECT count(*) FROM sqlite_master WHERE type='table' AND name='entry_jobs';") == 1 ]] || {
    echo 'Prepare the campaign entry index before using --entry.' >&2; exit 2;
  }
  [[ $(sql "SELECT count(*) FROM entry_queue WHERE entry_id=$(q "$selected_entry");") == 1 ]] || {
    echo "Unknown specification entry: $selected_entry" >&2; exit 2;
  }
  job_filter=" AND job_id IN (SELECT job_id FROM entry_jobs WHERE entry_id=$(q "$selected_entry"))"
fi
if [[ $main_only == true ]]; then
  job_filter+=" AND job_id IN (SELECT job_id FROM members WHERE arm IN ('local','all-depth','direct'))"
fi
policy=$(sql "SELECT value FROM metadata WHERE key='resource_policy';")
[[ $policy == hwmcc-2025 || $policy == unit-test ]] || {
  echo 'Historical study: use its saved runner. Prepare a new study for changed resource settings.' >&2; exit 2;
}
apply_machine_settings
max_workers=$(worker_limit)
saved_image=$(sql "SELECT value FROM metadata WHERE key='image';")
[[ -z $saved_image ]] || image=$saved_image
job_memory=$(sql "SELECT value FROM metadata WHERE key='job_memory_bytes';")
job_cores=$(sql "SELECT value FROM metadata WHERE key='job_physical_cores';")
job_wall=$(sql "SELECT value FROM metadata WHERE key='timeout_s';")
pool_bytes=$(gib_bytes "$(sql "SELECT value FROM metadata WHERE key='pool_memory_gib';")")
admission_bytes=$(gib_bytes "$(sql "SELECT value FROM metadata WHERE key='admission_gib';")")
reserve_bytes=$(gib_bytes "$(sql "SELECT value FROM metadata WHERE key='reserve_gib';")")
[[ $job_memory =~ ^[1-9][0-9]*$ && $job_cores =~ ^[1-9][0-9]*$ && $job_wall =~ ^[1-9][0-9]*$ ]]
if [[ $policy == hwmcc-2025 ]]; then
  [[ $job_memory == "$HWMCC_MEMORY_BYTES" && $job_cores == "$HWMCC_PHYSICAL_CORES" && $job_wall == "$HWMCC_WALL_S" ]] || {
    echo 'HWMCC job limits differ; machine scheduling must be configured separately.' >&2; exit 2;
  }
fi
(( pool_bytes>=job_memory && admission_bytes<pool_bytes )) || { echo 'Machine pool must accommodate one Job and its admission estimate.' >&2; exit 2; }
[[ -x $study/tools/affinity-exec ]]
sql "CREATE TABLE IF NOT EXISTS job_resources(case_id INTEGER,attempt INTEGER,job_memory_bytes INTEGER,
     peak_tree_bytes INTEGER,job_oom INTEGER,pool_oom INTEGER,cpu_list TEXT,wall_limit_s INTEGER,
     PRIMARY KEY(case_id,attempt));"
exec > >(tee -a "$study/workflow.txt") 2>&1
engine=(podman --root "$root/experiment/container-store" --runroot "$root/experiment/container-runroot")
pool_key=$(printf '%s' "$study" | sha256sum); pool_key=${pool_key:0:16}
pool_slice=consflow${pool_key}.slice
group= peak=0 failed=0
declare -A active=()
cleanup() {
  local rc=$?
  trap - EXIT INT TERM
  while IFS= read -r owned; do
    [[ -z $owned ]] || "${engine[@]}" rm -f --time 0 "$owned" >/dev/null 2>&1 || true
  done < <("${engine[@]}" ps -aq --filter "label=io.consflow.pool=$pool_key")
  for pid in "${!active[@]}"; do wait "$pid" || true; done
  [[ -z $group ]] || systemctl --user stop "$pool_slice" || true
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
else
  mounts+=(--mount "type=bind,src=$campaign,dst=$campaign,ro" --mount "type=bind,src=$generation,dst=$generation,ro")
fi
mounts+=(--mount "type=bind,src=$study,dst=$study,rw")
# Native runtime images need no project Python overrides. Historical studies
# retain the two paired overrides they were prepared with.
if [[ -f $study/sby_engine.py || -f $study/retention.py ]]; then
  [[ -f $study/sby_engine.py && -f $study/retention.py ]]
  mounts+=(--mount "type=bind,src=$study/sby_engine.py,dst=$root/scripts/sby_engine.py,ro" \
    --mount "type=bind,src=$study/retention.py,dst=$root/scripts/engines/retention.py,ro")
fi
group=$(start_memory_pool "$pool_slice" "$pool_bytes")
printf '%s\n' "$group" > "$study/cgroup.txt"
sql "INSERT INTO pool VALUES ($(q "$(date --iso-8601=seconds)"),NULL,0,'running');"
worker() {
  local number=$1 job=$2 attempt=$3 exclusive=$4 directory start end wall rc=0 result oom_before oom_after
  local container= job_group= cpus peak_tree=0 job_oom=0
  local -a results
  trap - EXIT INT TERM
  directory=$study/work/$(printf '%04d' "$number")/try-$attempt
  mkdir -p "$directory"
  trap '[[ -z $container ]] || "${engine[@]}" rm -f --time 0 "$container" >/dev/null 2>&1 || true' EXIT
  cpus=$(job_cpu_list "$job_cores" "$((number-1))")
  jq -e --argjson wall "$job_wall" '.engine.timeout_s == $wall and .engine.memory_gb == null' "$job" >/dev/null || {
    echo 'Job differs from saved time/aggregate-memory protocol' >&2; return 2;
  }
  container=$("${engine[@]}" run -d --name "cf${pool_key}j${number}a${attempt}" \
    --label "io.consflow.pool=$pool_key" --cgroup-parent="$pool_slice" --read-only --network=none \
    --cgroupns=host --security-opt=label=disable --userns=keep-id --user "$(id -u):$(id -g)" \
    --pids-limit=-1 --memory="$job_memory" --memory-swap="$job_memory" \
    --tmpfs /tmp:rw,nosuid,nodev,size=64m,mode=1777 "${mounts[@]}" "$image" /usr/bin/sleep infinity)
  printf '%s\n' "$container" > "$directory/container.id"
  local init_pid
  init_pid=$("${engine[@]}" inspect --format '{{.State.Pid}}' "$container")
  job_group=/sys/fs/cgroup$(awk -F:: '$1==0 {print $2}' "/proc/$init_pid/cgroup")
  [[ $job_group == "$group/"* ]]
  [[ $(cat "$job_group/memory.max") == "$job_memory" && $(cat "$job_group/memory.swap.max") == 0 ]]
  # Podman applies the limit both to its systemd scope and the inner
  # container group. Observe the whole scope: either group can hit it first.
  while [[ $(dirname -- "$job_group") != "$group" ]]; do job_group=$(dirname -- "$job_group"); done
  [[ $(cat "$job_group/memory.max") == "$job_memory" ]]
  start=$(date +%s.%N)
  oom_before=$(awk '$1=="oom" {print $2}' "$group/memory.events.local")
  sql "INSERT INTO attempts(case_id,attempt,started) VALUES ($number,$attempt,$(q "$(date --iso-8601=seconds)"));"
  printf '[%s] START %s %s\n' "$(date +%T)" "$number" "$(jq -r '.target.source_entry+" @ "+.target.instance' "$job")"
  "${engine[@]}" exec "$container" "$study/tools/affinity-exec" "$cpus" \
    /usr/bin/bash "$study/engine.sh" "$job" "$directory" > "$directory/launch.log" 2>&1 || rc=$?
  end=$(date +%s.%N); wall=$(awk -v a="$start" -v b="$end" 'BEGIN {printf "%.6f",b-a}')
  oom_after=$(awk '$1=="oom" {print $2}' "$group/memory.events.local")
  peak_tree=$(cat "$job_group/memory.peak")
  job_oom=$(awk '$1=="oom" {print $2}' "$job_group/memory.events")
  sql "INSERT INTO job_resources VALUES ($number,$attempt,$job_memory,$peak_tree,$job_oom,$((oom_after-oom_before)),$(q "$cpus"),$job_wall);"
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
  if (( job_oom && oom_after==oom_before )); then
    sql "UPDATE jobs SET status='completed',outcome='completed',verdict='unknown',
      reason='Individual Job cgroup memory limit reached; no completed proof or counterexample'
      WHERE case_id=$number AND (outcome!='completed' OR coalesce(verdict,'unknown')='unknown');"
  fi
  sql "UPDATE attempts SET finished=$(q "$(date --iso-8601=seconds)"),result_path=(SELECT result_path FROM jobs WHERE case_id=$number),
    outcome=(SELECT outcome FROM jobs WHERE case_id=$number),verdict=(SELECT verdict FROM jobs WHERE case_id=$number),
    elapsed_s=(SELECT elapsed_s FROM jobs WHERE case_id=$number),outer_wall_s=$wall,
    peak_rss_kb=(SELECT peak_rss_kb FROM jobs WHERE case_id=$number),reason=(SELECT reason FROM jobs WHERE case_id=$number),
    pool_oom=$((oom_after-oom_before)) WHERE case_id=$number AND attempt=$attempt;"
  if (( oom_after>oom_before && !exclusive )); then
    # Pool pressure does not establish exhaustion of this Job's own limit.
    sql "UPDATE jobs SET status='pending',exclusive=1,reason='Shared pool OOM; repeat alone before adopting an undecided/error result'
      WHERE case_id=$number AND (outcome!='completed' OR coalesce(verdict,'unknown')='unknown');"
  fi
  printf '[%s] DONE %s %s\n' "$(date +%T)" "$number" "$(sql "SELECT status||' '||coalesce(outcome,'')||' '||coalesce(verdict,'')||' '||coalesce(elapsed_s,outer_wall_s) FROM jobs WHERE case_id=$number;")"
  "${engine[@]}" rm -f --time 0 "$container" >/dev/null
  container=
  trap - EXIT
}
start_s=$SECONDS; sampled=-1
printf '[%s] At most %s workers; each Job: %ss / %s bytes / %s physical cores; machine pool: %s bytes.\n' \
  "$(date --iso-8601=seconds)" "$max_workers" "$job_wall" "$job_memory" "$job_cores" "$pool_bytes"
[[ -z $selected_entry ]] || printf 'Specification entry: %s.\n' "$selected_entry"
[[ $main_only != true ]] || echo 'Main comparisons only: Deepest, remaining below-top depths, Top. Ablation is deferred.'
while :; do
  for pid in "${!active[@]}"; do
    if ! kill -0 "$pid" 2>/dev/null; then
      wait "$pid" || true
      sql "UPDATE jobs SET status='infrastructure-failed',outcome='error',reason='worker exited before saving a terminal row' WHERE case_id=${active[$pid]} AND status='running';"
      unset 'active[$pid]'
    fi
  done
  configured_workers=$(worker_limit)
  if [[ $configured_workers != "$max_workers" ]]; then
    printf '[%s] Worker limit %s -> %s; active checks continue.\n' "$(date --iso-8601=seconds)" "$max_workers" "$configured_workers"
    max_workers=$configured_workers
  fi
  pending=$(sql "SELECT count(*) FROM jobs WHERE status='pending' $job_filter;")
  (( pending || ${#active[@]} )) || break
  if [[ -e $study/PAUSE ]] && (( ${#active[@]}==0 )); then break; fi
  used=$(cat "$group/memory.current"); (( used<=peak )) || peak=$used
  if (( SECONDS>sampled )); then
    swap=$(cat "$group/memory.swap.current"); oom=$(awk '$1=="oom_kill" {print $2}' "$group/memory.events")
    sql "INSERT INTO samples VALUES ($((SECONDS-start_s)),$used,$swap,${#active[@]},$oom);"
    sampled=$((SECONDS+4))
  fi
  available=$(awk '$1=="MemAvailable:" {printf "%.0f",$2*1024}' /proc/meminfo)
  exclusive=$(sql "SELECT count(*) FROM jobs WHERE exclusive=1 AND status IN ('pending','running') $job_filter;")
  if (( pending && ${#active[@]}<max_workers && used+admission_bytes<pool_bytes && available>reserve_bytes+admission_bytes )) && [[ ! -e $study/PAUSE ]]; then
    if (( exclusive && ${#active[@]} )); then sleep 1; continue; fi
    line=$(sql "SELECT case_id||char(9)||job_path||char(9)||(attempt+1)||char(9)||exclusive FROM jobs WHERE status='pending' $job_filter
      AND priority <= (SELECT min(priority) FROM jobs WHERE status IN ('pending','running') $job_filter) ORDER BY exclusive DESC,priority,source_entry,instance LIMIT 1;")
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
[[ $(sql "SELECT count(*) FROM jobs WHERE (status IN ('infrastructure-failed','running') OR outcome='error') $job_filter;") == 0 ]]
