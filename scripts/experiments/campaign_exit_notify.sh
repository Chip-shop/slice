#!/usr/bin/env bash
# Called after the campaign owns its run lock. Never changes measurement data.
set -euo pipefail
run=${1:?campaign directory}
status=${2:?campaign exit status}
[[ $status =~ ^[0-9]+$ && -d $run ]] || exit 2
health=$run/operator/health
mkdir -p "$health"
[[ ! -e $run/PAUSE && ! -e $run/matrix/PAUSE ]] || {
  printf '[%s] Intentional pause; exit=%s; no stop alert.\n' "$(date --iso-8601=seconds)" "$status" >> "$health/notifications.log"
  exit 0
}
counts=$(sqlite3 -readonly -cmd '.timeout 5000' "$run/matrix/results.sqlite" "
  SELECT count(*),coalesce(sum(status='completed'),0),
         coalesce(sum(status IN ('pending','running')),0),
         coalesce(sum(outcome='error' OR status='infrastructure-failed'),0)
  FROM jobs WHERE
    coalesce((SELECT value FROM metadata WHERE key='measurement_scope'),'all')!='primary'
    OR job_id IN (SELECT job_id FROM members WHERE arm IN ('local','all-depth','direct'));" 2>> "$health/notifications.log") || counts='?|?|?|?'
IFS='|' read -r total completed remaining failures <<< "$counts"
unfinished=$(sqlite3 -readonly -cmd '.timeout 5000' "$run/cases.sqlite" \
  "SELECT count(*) FROM cases WHERE phase NOT IN ('finished','main-finished');" 2>> "$health/notifications.log") || unfinished='?'
if [[ $status == 0 && $remaining == 0 && $unfinished == 0 ]]; then
  # Per-Job failures are separately reported by the health watcher. A fully
  # drained queue must not produce an unsolicited completion notification.
  printf '[%s] Campaign queue finished; failures=%s; no completion alert.\n' "$(date --iso-8601=seconds)" "$failures" >> "$health/notifications.log"
  exit 0
fi
title='Astra / ConsFlow：实验已停止，需要处理'
body="实验调度已退出（exit=$status）。已结束 $completed/$total 项；仍待执行 $remaining 项；错误 $failures 项。请检查 $run/workflow.txt。"
printf '[%s] STOP: %s\n' "$(date --iso-8601=seconds)" "$body" >> "$health/notifications.log"
bark_command=${CONSFLOW_BARK_COMMAND:-/home/magna/.local/bin/bark}
if "$bark_command" "$title" "$body" \
    --group ConsFlow --level timeSensitive --timeout 15 >> "$health/notifications.log" 2>&1; then
  printf '[%s] Stop notification accepted by Bark service.\n' "$(date --iso-8601=seconds)" >> "$health/notifications.log"
else
  printf '[%s] ERROR: stop notification failed; no automatic resend.\n' "$(date --iso-8601=seconds)" | tee -a "$health/notifications.log" >&2
  exit 1
fi
