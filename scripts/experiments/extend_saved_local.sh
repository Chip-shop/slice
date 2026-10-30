#!/usr/bin/env bash
# Extend saved local Jobs using the unchanged historical engine image.
# Bash schedules; SQLite records attempts; the frozen adapter owns solver work.
set -Eeuo pipefail
root=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../.." && pwd)
source "$root/scripts/containers/common.sh"
image=sha256:94d4e3288b177c28fca6af93814132d7d2c878e711e65f79f0d6dcb30a3e786f
action=${1:?prepare|run|report}; shift
study=$(realpath -m -- "${1:?study directory}"); shift
[[ $study == "$root/experiment/"* ]] || { echo 'Output must be under experiment/' >&2; exit 2; }
q() { local s=${1//\'/\'\'}; printf "'%s'" "$s"; }
sql() { sqlite3 -cmd '.timeout 30000' "$study/results.sqlite" "$1"; }
export_table() { sqlite3 -readonly -header -csv "$study/results.sqlite" 'SELECT * FROM cases ORDER BY source_entry' > "$study/comparison.csv"; }
if [[ $action == prepare ]]; then
  run=$(realpath -- "${1:?campaign}")
  current=$(realpath -- "${2:?current conclusions database}")
  base=$(realpath -- "${3:?historical recount database}")
  [[ ! -e $study ]] || { echo 'Use a new study directory.' >&2; exit 2; }
  mkdir -p "$study/jobs" "$study/work" "$study/tmp"
  printf '%s\n' "$run" > "$study/campaign.txt"
  sql "PRAGMA journal_mode=WAL;
    ATTACH $(q "$current") AS current;
    ATTACH $(q "$base") AS old;
    CREATE TABLE cases AS SELECT s.entry source_entry,replace(s.entry,'rvvcore_spec.','') label,
      p.local_instance instance,p.local_result old_local_result,p.direct_result,
      p.local_check_s old_local_elapsed_s,p.direct_check_s direct_elapsed_s,p.local_raw old_local_verdict,
      'run-local' action,'pending' status,CAST(NULL AS TEXT) job_id,CAST(NULL AS TEXT) job_path,
      CAST(NULL AS TEXT) result_path,CAST(NULL AS TEXT) outcome,CAST(NULL AS TEXT) verdict,
      CAST(NULL AS REAL) elapsed_s,CAST(NULL AS REAL) outer_wall_s,CAST(NULL AS TEXT) reason
    FROM current.source_results s JOIN old.local_direct p ON p.design=s.design AND p.source_entry=s.entry
    WHERE s.design='coral-npu' AND s.arm='local-replay' AND s.status='unknown';
    CREATE UNIQUE INDEX case_identity ON cases(source_entry);
    CREATE TABLE metadata(key TEXT PRIMARY KEY,value TEXT);
    INSERT INTO metadata VALUES ('source_run',$(q "$run")),('current_conclusions',$(q "$current")),
      ('historical_recount',$(q "$base")),('image',$(q "$image")),
      ('execution_commit','fb656941d4568f92b3f5e0e31ade27cbd0ecd33d'),
      ('timeout_s','3600'),('job_memory_gib','192'),('container_memory_gib','192'),
      ('max_workers','8'),('reserve_gib','30'),('admission_gib','22'),
      ('policy','21 remaining local sources; every selected Job rerun; only budgets changed');
    CREATE TABLE pool(started TEXT,finished TEXT,peak_bytes INTEGER,status TEXT);" >/dev/null
  [[ $(sql 'SELECT count(*) FROM cases') == 21 ]] || { echo 'Expected 21 remaining sources.' >&2; exit 2; }
  while IFS=$'\t' read -r label prior; do
    [[ $label =~ ^[a-zA-Z0-9_]+$ ]] || exit 2
    saved=$(dirname -- "$prior")/request.json
    calculated=$(jq -cSj 'del(.job_id)' "$saved" | sha256sum); calculated=${calculated%% *}
    [[ $calculated == "$(jq -r .job_id "$saved")" ]] || { echo "Canonical form differs: $label" >&2; exit 2; }
    job=$study/jobs/$label.json
    jq '.engine.timeout_s=3600 | .engine.memory_gb=192 | del(.job_id)' "$saved" > "$job.body"
    identity=$(jq -cSj . "$job.body" | sha256sum); identity=${identity%% *}
    jq --arg id "$identity" '.job_id=$id' "$job.body" > "$job"; rm -- "$job.body"
    cmp <(jq -S 'del(.job_id,.engine.timeout_s,.engine.memory_gb)' "$saved") \
        <(jq -S 'del(.job_id,.engine.timeout_s,.engine.memory_gb)' "$job")
    sql "UPDATE cases SET job_id=$(q "$identity"),job_path=$(q "$job") WHERE label=$(q "$label");"
  done < <(sql "SELECT label,old_local_result FROM cases ORDER BY source_entry;" | tr '|' '\t')
  jq -r '.environment | to_entries[] | select(.key != "HOME" and .key != "USER" and .key != "LOGNAME" and .key != "TMPDIR" and .key != "CONSFLOW_RESULT_DB") | "export " + .key + "=" + (.value|@sh)' "$run/manifest.json" > "$study/engine.env"
  printf 'export TMPDIR=%q\nunset CONSFLOW_RESULT_DB CONSFLOW_RETAIN_DEBUG\n' "$study/tmp" >> "$study/engine.env"
  cat > "$study/engine.sh" <<'ENGINE'
#!/usr/bin/env bash
set -euo pipefail
study=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
source "$study/engine.env"
exec /usr/bin/python3 -B scripts/engine_adapter.py run --job "$1" --out "$2" --cleanup-margin 10
ENGINE
  export_table
  echo 'Prepared 21 saved local Jobs; only timeout, memory and derived Job identity changed.'
  exit 0
fi
if [[ $action == report ]]; then
  export_table
  sql "SELECT status,coalesce(verdict,''),count(*) FROM cases GROUP BY status,verdict;"
  exit 0
fi
[[ $action == run ]] || exit 2
exec 9>"$study/run.lock"; flock -n 9
run=$(cat "$study/campaign.txt")
container_engine podman
container= peak=0 failed=0
declare -A active=()
cleanup() {
  local rc=$?
  trap - EXIT INT TERM
  if [[ -n $container ]]; then
    "${engine[@]}" stop --time 20 "$container" >/dev/null 2>&1 || true
    "${engine[@]}" rm "$container" >/dev/null 2>&1 || true
  fi
  for pid in "${!active[@]}"; do wait "$pid" || true; done
  export_table
  printf '%s\n' "$rc" > "$study/exit-status.txt"
  exit "$rc"
}
trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM
bytes=$((192*1024*1024*1024)); estimate=$((22*1024*1024*1024)); reserve=$((30*1024*1024*1024))
reused=$(jq -er '.generation_reuse.run' "$run/manifest.json")
container=$("${engine[@]}" run -d --read-only --network=none --cgroupns=host --security-opt=label=disable \
  --pids-limit=-1 --userns=keep-id --user "$(id -u):$(id -g)" --memory "$bytes" --memory-swap "$bytes" \
  --tmpfs /tmp:rw,nosuid,nodev,size=64m,mode=1777 \
  --mount "type=bind,src=$run,dst=$run,rw" --mount "type=bind,src=$reused,dst=$reused,ro" \
  "$image" /usr/bin/sleep infinity)
printf '%s\n' "$container" > "$study/container.id"
pid=$("${engine[@]}" inspect --format '{{.State.Pid}}' "$container")
group=/sys/fs/cgroup$(awk -F:: '$1==0 {print $2}' "/proc/$pid/cgroup")
while [[ $(cat "$group/memory.max") == max && $group != /sys/fs/cgroup ]]; do group=$(dirname "$group"); done
[[ $(cat "$group/memory.max") == "$bytes" && $(cat "$group/memory.swap.max") == 0 ]] || { echo 'Container memory limit differs.' >&2; exit 2; }
printf '%s\n' "$group" > "$study/cgroup.txt"
cat "$group/memory.events" > "$study/memory-events-before.txt"
sql "INSERT INTO pool VALUES ($(q "$(date --iso-8601=seconds)"),NULL,0,'running');"

worker() {
  local label=$1 job=$2 directory=$study/work/$1 start finish rc result count
  trap - EXIT INT TERM
  mkdir -p "$directory"
  start=$(date +%s.%N)
  sql "UPDATE cases SET status='running' WHERE label=$(q "$label");"
  printf '[%s] START %s [3600 s; 192 GiB Job; shared 192 GiB pool]\n' "$(date +%T)" "$label"
  rc=0
  "${engine[@]}" exec "$container" /usr/bin/bash "$study/engine.sh" "$job" "$directory" \
    > "$directory/launch.log" 2>&1 || rc=$?
  finish=$(date +%s.%N)
  wall=$(awk -v a="$start" -v b="$finish" 'BEGIN {printf "%.6f",b-a}')
  shopt -s nullglob; results=("$directory"/attempts/*/result.json)
  if (( rc != 0 || ${#results[@]} != 1 )); then
    sql "UPDATE cases SET status='infrastructure-failed',outer_wall_s=$wall,reason='adapter exit $rc; ${#results[@]} saved Results' WHERE label=$(q "$label");"
    echo "FAILED $label; see $directory/launch.log" >&2; return 2
  fi
  result=${results[0]}
  jq -e --arg id "$(jq -r .job_id "$job")" '.identity.job_id==$id' "$result" >/dev/null
  sql "CREATE TEMP TABLE answer AS SELECT json(readfile($(q "$result"))) j;
    UPDATE cases SET status='completed',result_path=$(q "$result"),
      outcome=(SELECT json_extract(j,'$.outcome') FROM answer),
      verdict=(SELECT json_extract(j,'$.verdict') FROM answer),
      elapsed_s=(SELECT json_extract(j,'$.timing.elapsed_s') FROM answer),outer_wall_s=$wall,
      reason=(SELECT coalesce(json_extract(j,'$.verdict_reason'),json_extract(j,'$.reason.text')) FROM answer)
    WHERE label=$(q "$label");"
  printf '[%s] DONE %s %s\n' "$(date +%T)" "$label" "$(jq -r '[.outcome,.verdict,(.timing.elapsed_s|tostring)]|join(" ")' "$result")"
}
mapfile -t pending < <(sql "SELECT label||char(9)||job_path FROM cases WHERE status='pending' ORDER BY old_local_elapsed_s,source_entry;")
next=0
printf 'Running %s pending Jobs, up to 8 workers, no campaign deadline.\n' "${#pending[@]}"
while (( next < ${#pending[@]} || ${#active[@]} )); do
  for pid in "${!active[@]}"; do
    if ! kill -0 "$pid" 2>/dev/null; then
      if wait "$pid"; then :; else failed=1; fi
      unset 'active[$pid]'
    fi
  done
  used=$(cat "$group/memory.current"); (( used <= peak )) || peak=$used
  available=$(awk '$1=="MemAvailable:" {printf "%.0f",$2*1024}' /proc/meminfo)
  charge=$((estimate * ${#active[@]})); (( charge >= used )) || charge=$used
  needed=$((charge-used+estimate))
  if (( !failed && next < ${#pending[@]} && ${#active[@]} < 8 && charge+estimate <= bytes && available-reserve >= needed )) && [[ ! -e $study/PAUSE ]]; then
    IFS=$'\t' read -r label job <<< "${pending[$next]}"
    worker "$label" "$job" & active[$!]=$label
    next=$((next+1))
  fi
  if (( ${#active[@]} == 0 )) && { (( failed )) || [[ -e $study/PAUSE ]]; }; then break; fi
  sleep 0.5
done
cat "$group/memory.events" > "$study/memory-events-after.txt"
status=finished; (( !failed )) || status=failed; [[ ! -e $study/PAUSE ]] || status=paused
sql "UPDATE pool SET finished=$(q "$(date --iso-8601=seconds)"),peak_bytes=$peak,status=$(q "$status") WHERE finished IS NULL;"
export_table
sql "SELECT status,coalesce(verdict,''),count(*) FROM cases GROUP BY status,verdict;"
echo "Coral supplement $status. Original results retained; PLENA was not launched."
(( !failed ))
