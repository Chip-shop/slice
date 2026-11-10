#!/usr/bin/env bash
# Read-only campaign health checks. Does not run solvers or publish paper data.
set -Eeuo pipefail
root=${CONSFLOW_ROOT:-$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../.." && pwd)}
action=${1:-help}; shift || true
if [[ $action == help || $action == --help ]]; then
  echo 'watch_campaign.sh check|watch|notify|baseline RUN'
  echo 'watch checks every 30 minutes; touch RUN/operator/health/STOP to stop it.'
  exit 0
fi
[[ $action == check || $action == watch || $action == notify || $action == baseline ]] || exit 2
run=$(realpath -m -- "${1:?campaign directory}")
[[ $run == "$root/experiment/"* && -f $run/matrix/results.sqlite && -f $run/cases.sqlite ]] || exit 2
sql() { sqlite3 -readonly -cmd '.timeout 5000' "$run/matrix/results.sqlite" "$1"; }
inspect() {
  local selected= pid= paused=false remaining errors bad_limits unfinished finish_errors
  alive=false
  alerts=
  alert_keys=
  local mode
  mode=$(sql "SELECT coalesce((SELECT value FROM metadata WHERE key='measurement_scope'),'all');") || return 2
  [[ $mode != primary ]] ||
    selected=" AND job_id IN (SELECT job_id FROM members WHERE arm IN ('local','all-depth','direct'))"
  remaining=$(sql "SELECT count(*) FROM jobs WHERE status IN ('pending','running') $selected;") || return 2
  errors=$(sql "SELECT count(*) FROM jobs WHERE status='infrastructure-failed' OR (status='completed' AND outcome='error');") || return 2
  bad_limits=$(sql 'SELECT count(*) FROM job_resources WHERE job_memory_bytes IS NOT 120000000000 OR wall_limit_s IS NOT 3600;') || return 2
  unfinished=$(sqlite3 -readonly -cmd '.timeout 5000' "$run/cases.sqlite" "SELECT count(*) FROM cases WHERE phase NOT IN ('finished','main-finished');") || return 2
  finish_errors=$(sqlite3 -readonly -cmd '.timeout 5000' "$run/cases.sqlite" "SELECT count(*) FROM cases WHERE phase='finish-failed';") || return 2
  [[ ! -e $run/PAUSE && ! -e $run/matrix/PAUSE ]] || paused=true
  if [[ -f $run/runner.pid ]]; then
    read -r pid < "$run/runner.pid"
    if [[ $pid =~ ^[1-9][0-9]*$ ]] && kill -0 "$pid" 2>/dev/null &&
      { tr '\0' '\n' < "/proc/$pid/cmdline" | grep -qxF -- "$run"; } 2>/dev/null; then alive=true; fi
  fi
  (( errors==0 )) || alerts+="Recorded runtime failures: $errors. "
  (( bad_limits==0 )) || alerts+="Unexpected per-Job resource limits: $bad_limits. "
  (( finish_errors==0 )) || alerts+="Entry finalization failures: $finish_errors. "
  alert_keys=$(sql "SELECT 'runtime:'||case_id||':'||attempt FROM jobs
    WHERE status='infrastructure-failed' OR (status='completed' AND outcome='error');
    SELECT 'limits:'||case_id||':'||attempt FROM job_resources
    WHERE job_memory_bytes IS NOT 120000000000 OR wall_limit_s IS NOT 3600;") || return 2
  local finish_keys
  finish_keys=$(sqlite3 -readonly -cmd '.timeout 5000' "$run/cases.sqlite" \
    "SELECT 'finish:'||id||':'||coalesce(error,'') FROM cases WHERE phase='finish-failed';") || return 2
  [[ -z $finish_keys ]] || alert_keys+=$'\n'"$finish_keys"
  if [[ $alive == false && $paused == false ]] && (( remaining || unfinished )); then
    alerts+='Runner is not active while selected work remains. '
    alert_keys+=$'\n'"stopped:${pid:-missing}"
  fi
  printf '[%s] runner=%s intentional-drain=%s remaining-main=%s entries-unfinished=%s errors=%s\n' \
    "$(date --iso-8601=seconds)" "$alive" "$paused" "$remaining" "$unfinished" "$errors"
  sql "SELECT priority,status,coalesce(verdict,outcome,''),count(*) FROM jobs GROUP BY priority,status,verdict,outcome;" || return 2
  complete=false
  if (( remaining==0 && unfinished==0 )) && [[ -z $alerts ]]; then complete=true; fi
  [[ -z $alerts ]] || { printf 'CHECK: %s\n' "$alerts"; return 1; }
}
if [[ $action == check ]]; then inspect; exit $?; fi
health="$run/operator/health"
mkdir -p "$health"
exec 9>"$health/watch.lock"
flock -n 9 || { echo 'A health watcher is already running.' >&2; exit 2; }
printf '%s\n' "$$" > "$health/watch.pid"
poll() {
  local new_keys title body bark_command code=0
  alerts= alert_keys= complete=false
  inspect || code=$?
  if (( code > 1 )); then
    alerts+='Could not read campaign state; inspect the health log.'
    alert_keys+=$'\ninspection-failed'
  fi
  printf '%s\n' "$alert_keys" | sed '/^$/d' | LC_ALL=C sort -u > "$health/current-alert-keys.txt"
  [[ -e $health/last-alert-keys.txt ]] || : > "$health/last-alert-keys.txt"
  new_keys=$(LC_ALL=C comm -13 "$health/last-alert-keys.txt" "$health/current-alert-keys.txt")
  # Track incident identities, not the combined text: recovery must not report
  # the same old failed Jobs as new merely because the runner is alive again.
  cp "$health/current-alert-keys.txt" "$health/last-alert-keys.txt"
  [[ $action != baseline && -n $new_keys ]] || return 0
  title='Astra / ConsFlow：实验发现新错误'
  body="新增异常：$new_keys。实验进程运行中=$alive。详见 $health/watch.log"
  if [[ $new_keys == *stopped:* ]]; then
    title='Astra / ConsFlow：实验已停止，需要处理'
    body="实验进程已退出，仍有工作未完成。$alerts 详见 $health/watch.log"
  fi
  bark_command=${CONSFLOW_BARK_COMMAND:-/home/magna/.local/bin/bark}
  if "$bark_command" "$title" "$body" --group ConsFlow --level timeSensitive --timeout 15; then
    printf '[%s] Notification accepted for new events: %s\n' "$(date --iso-8601=seconds)" "$new_keys"
  else
    printf '[%s] ERROR: notification failed; no automatic resend: %s\n' "$(date --iso-8601=seconds)" "$new_keys" >&2
  fi
}
if [[ $action == notify || $action == baseline ]]; then poll; exit; fi
while [[ ! -e $health/STOP ]]; do
  poll
  [[ $complete != true ]] || { echo 'Main comparisons and exports complete; watcher stopped. Ablation stays deferred.'; break; }
  for ((minute=0;minute<30;minute++)); do
    [[ ! -e $health/STOP ]] || exit 0
    sleep 60
  done
done
