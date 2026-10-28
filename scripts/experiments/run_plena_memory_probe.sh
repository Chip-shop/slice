#!/usr/bin/env bash
# Run one saved PLENA Job in the campaign image with the SBY observation repair.
set -Eeuo pipefail
root=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../.." && pwd)
study=$(realpath -- "${1:?usage: run_plena_memory_probe.sh experiment/STUDY}")
[[ $study == "$root/experiment/"* ]] || exit 2
cd "$root"
engine=(podman --root "$root/experiment/container-store" --runroot "$root/experiment/container-runroot")
image=sha256:94d4e3288b177c28fca6af93814132d7d2c878e711e65f79f0d6dcb30a3e786f
campaign=$root/experiment/isca-20261014-01
generation=$root/experiment/isca-20261011-01
container= sampler= group=
q() { local s=${1//\'/\'\'}; printf "'%s'" "$s"; }
sql() { sqlite3 -cmd '.timeout 30000' "$study/results.sqlite" "$1"; }
exec 9>"$study/run.lock"
flock -n 9
[[ $(sql 'SELECT status FROM run') == prepared ]] || { echo 'This probe has already been started; inspect its saved result.' >&2; exit 2; }
jq -e '.engine.timeout_s == null and .engine.memory_gb == null and
  all(.engine.ladder[]; .[3] == null)' "$study/job.json" >/dev/null
source_entry=$(jq -er '.target.source_entry' "$study/job.json")
exec > >(tee -a "$study/workflow.txt") 2>&1

sample() {
  local now elapsed mem anon file swap cpu oom
  now=$(awk '{print $1}' /proc/uptime)
  elapsed=$(awk -v a="$start_uptime" -v b="$now" 'BEGIN {printf "%.2f",b-a}')
  mem=$(cat "$group/memory.current")
  read -r anon file < <(awk '$1=="anon" {a=$2} $1=="file" {f=$2} END {printf "%.0f %.0f\n",a+0,f+0}' "$group/memory.stat")
  swap=$(cat "$group/memory.swap.current")
  cpu=$(awk '$1=="usage_usec" {print $2}' "$group/cpu.stat")
  oom=$(awk '$1=="oom_kill" {print $2}' "$group/memory.events")
  sql "INSERT INTO samples VALUES ($elapsed,$mem,$anon,$file,$swap,$cpu,$oom);"
}

finish() {
  local rc=$? peak=0 basis=sampled-cgroup-memory
  trap - EXIT INT TERM
  if [[ -n $sampler ]]; then kill "$sampler" 2>/dev/null || true; wait "$sampler" 2>/dev/null || true; fi
  if [[ -n $group && -r $group/memory.current ]]; then
    sample || true
    cat "$group/memory.events" > "$study/memory-events-final.txt"
    if [[ -r $group/memory.peak ]]; then
      peak=$(cat "$group/memory.peak"); basis=kernel-cgroup-memory-peak
    else
      peak=$(sql 'SELECT coalesce(max(memory_bytes),0) FROM samples;')
    fi
    sql "UPDATE run SET memory_peak_bytes=$peak,peak_basis=$(q "$basis"),
      anonymous_sample_peak_bytes=(SELECT max(anonymous_bytes) FROM samples),
      swap_sample_peak_bytes=(SELECT max(swap_bytes) FROM samples),
      cpu_s=(SELECT max(cpu_usec)/1000000.0 FROM samples),
      oom_kill=(SELECT max(oom_kill) FROM samples);" || true
  fi
  if [[ -n $container ]]; then
    "${engine[@]}" stop --time 15 "$container" >/dev/null 2>&1 || true
    "${engine[@]}" rm "$container" >/dev/null 2>&1 || true
  fi
  sql "UPDATE run SET finished=$(q "$(date --iso-8601=seconds)"),
    status=CASE WHEN status IN ('prepared','running') THEN 'interrupted-or-launch-error' ELSE status END;" || true
  sqlite3 -readonly -header -csv "$study/results.sqlite" 'SELECT * FROM run;' > "$study/result.csv"
  printf '%s\n' "$rc" > "$study/exit-status.txt"
  printf '[%s] Probe EXIT=%s. No next Job is scheduled.\n' "$(date --iso-8601=seconds)" "$rc"
  exit "$rc"
}
trap finish EXIT
trap 'exit 130' INT
trap 'exit 143' TERM
printf '[%s] PLENA direct: %s; one Job; no time, RAM, swap or CPU quota.\n' "$(date --iso-8601=seconds)" "$source_entry"
container=$("${engine[@]}" run -d --name "$(basename -- "$study")" \
  --read-only --network=none --cgroupns=host --security-opt=label=disable \
  --pids-limit=-1 --userns=keep-id --user "$(id -u):$(id -g)" \
  --memory=0 --memory-swap=-1 --cpus=0 --ulimit cpu=-1:-1 --ulimit core=0:0 \
  --tmpfs /tmp:rw,nosuid,nodev,size=64m,mode=1777 \
  --mount "type=bind,src=$campaign,dst=$campaign,ro" \
  --mount "type=bind,src=$generation,dst=$generation,ro" \
  --mount "type=bind,src=$study,dst=$study,rw" \
  --mount "type=bind,src=$study/sby_engine.py,dst=$root/scripts/sby_engine.py,ro" \
  --mount "type=bind,src=$study/retention.py,dst=$root/scripts/engines/retention.py,ro" \
  "$image" /usr/bin/sleep infinity)
printf '%s\n' "$container" > "$study/container.id"
pid=$("${engine[@]}" inspect --format '{{.State.Pid}}' "$container")
group=/sys/fs/cgroup$(awk -F:: '$1==0 {print $2}' "/proc/$pid/cgroup")
[[ -r $group/memory.current ]] || { echo 'Cannot read container memory counters.'; exit 2; }
printf '%s\n' "$group" > "$study/cgroup.txt"
{
  printf 'cgroup=%s\n' "$group"
  parent=$group
  while [[ $parent == /sys/fs/cgroup* ]]; do
    for field in memory.max memory.swap.max cpu.max pids.max; do
      if [[ -r $parent/$field ]]; then printf '%s: %s\n' "$parent/$field" "$(cat "$parent/$field")"; fi
    done
    [[ $parent != /sys/fs/cgroup ]] || break
    parent=$(dirname "$parent")
  done
} > "$study/cgroup-limits.txt"
[[ $(cat "$group/memory.max") == max && $(cat "$group/memory.swap.max") == max ]] || { echo 'Unexpected finite container memory/swap limit.'; exit 2; }
cat "$group/memory.events" > "$study/memory-events-before.txt"
start_uptime=$(awk '{print $1}' /proc/uptime)
sql "UPDATE run SET status='running',started=$(q "$(date --iso-8601=seconds)");"
sample
(
  trap - EXIT
  trap 'exit 0' TERM INT
  counter=0
  while sleep 5; do
    sample
    counter=$((counter+1))
    if (( counter % 12 == 0 )); then
      sql "SELECT printf('elapsed %.0f s | cgroup %.2f GiB | anon %.2f GiB | swap %.2f GiB',elapsed_s,memory_bytes/1073741824.0,anonymous_bytes/1073741824.0,swap_bytes/1073741824.0) FROM samples ORDER BY rowid DESC LIMIT 1;"
    fi
  done
) & sampler=$!
rc=0
"${engine[@]}" exec "$container" /usr/bin/bash "$study/engine.sh" > "$study/adapter.log" 2>&1 || rc=$?
shopt -s nullglob
results=("$study"/work/attempts/*/result.json)
if (( ${#results[@]} == 1 )); then
  result=${results[0]}
  sql "CREATE TEMP TABLE answer AS SELECT json(readfile($(q "$result"))) j;
    UPDATE run SET status='finished',adapter_exit=$rc,result_path=$(q "$result"),
      outcome=(SELECT json_extract(j,'$.outcome') FROM answer),
      verdict=(SELECT json_extract(j,'$.verdict') FROM answer),
      elapsed_s=(SELECT json_extract(j,'$.timing.elapsed_s') FROM answer),
      reason=(SELECT coalesce(json_extract(j,'$.verdict_reason'),json_extract(j,'$.reason.text')) FROM answer);"
  jq '{outcome,verdict,verdict_reason,timing:{elapsed_s:.timing.elapsed_s},limits,resources}' "$result"
  case $(jq -r .outcome "$result") in error|unsupported) rc=2 ;; esac
else
  sql "UPDATE run SET status='adapter-error',adapter_exit=$rc,reason='No unique Result was saved';"
  echo "Adapter exit $rc; ${#results[@]} Results. See adapter.log."
  rc=2
fi
exit "$rc"
