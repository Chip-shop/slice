#!/usr/bin/env bash
# Wrap the saved runner; only its live machine worker ceiling is adjusted.
set -Eeuo pipefail
study=$(realpath -- "${1:?matrix directory}"); shift
runner=$study/runner-source.sh
controller=$study/tools/adaptive-pool
entry= initial=4
args=("$@")
primary=()
while (($#)); do
  case $1 in
    --entry) entry=${2:?}; shift 2;;
    --workers) initial=${2:?}; shift 2;;
    --main-only) primary=(--main-only); shift;;
    *) shift;;
  esac
done
# An explicit operator override retains fixed concurrency, including tests.
if [[ -n ${WORKERS:-} || ${ADAPTIVE_POOL:-1} == 0 ]]; then
  [[ -z ${WORKERS:-} ]] || args+=(--workers "$WORKERS")
  exec bash "$runner" run "$study" "${args[@]}"
fi
[[ -x $controller && $initial =~ ^[1-9][0-9]?$ ]] || {
  echo 'Prepare the adaptive controller before running this matrix.' >&2; exit 2;
}
exec 8>"$study/adaptive.lock"
flock -w 30 8 || { echo 'An adaptive controller already owns this matrix.' >&2; exit 2; }
runner_pid= controller_pid=
cleanup() {
  local status=$?
  trap - EXIT INT TERM
  if [[ -n $controller_pid ]]; then kill "$controller_pid" 2>/dev/null || true; wait "$controller_pid" || true; fi
  # Normal completion has already reaped the runner. An interrupted wrapper
  # forwards the signal to the runner's existing owned-container cleanup.
  if [[ -n $runner_pid ]]; then kill -TERM "$runner_pid" 2>/dev/null || true; wait "$runner_pid" || true; fi
  exit "$status"
}
trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM
bash "$runner" run "$study" "${args[@]}" & runner_pid=$!
"$controller" --study "$study" --parent "$runner_pid" --entry "$entry" --initial "$initial" \
  --maximum "${ADAPTIVE_MAX_WORKERS:-24}" --cpu-target "${ADAPTIVE_CPU_TARGET:-24}" \
  "${primary[@]}" >> "$study/adaptive.log" 2>&1 & controller_pid=$!
status=0
wait "$runner_pid" || status=$?
runner_pid=
exit "$status"
