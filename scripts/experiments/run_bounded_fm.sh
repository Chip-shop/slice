#!/usr/bin/env bash
# Run one experiment command in a cgroup with a hard aggregate memory limit.
set -euo pipefail
if (( $# < 2 )); then
    echo "usage: run_bounded_fm.sh OUTPUT_DIRECTORY COMMAND [ARG...]" >&2
    exit 2
fi
root=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../.." && pwd)
out=$(realpath -m -- "$1")
shift
case "$out/" in
    "$root/experiment/"*) ;;
    *) echo "output must be inside $root/experiment" >&2; exit 2 ;;
esac
runtime=${FM_RUNTIME_SECONDS:-1190}
if [[ ! "$runtime" =~ ^[0-9]+$ ]] || (( runtime < 1 || runtime > 1190 )); then
    echo "FM_RUNTIME_SECONDS must be in [1,1190]" >&2
    exit 2
fi
mkdir -p -- "$out"
if [[ -e "$out/command.json" ]]; then
    echo "refusing to overwrite an existing attempt: $out" >&2
    exit 2
fi
exec 9>"$root/experiment/.fast-refute-fm.lock"
flock -n 9 || { echo "another bounded FM experiment is running" >&2; exit 2; }
unit="veval-fr-fm-$(date +%Y%m%d%H%M%S)-$$.service"
jq -n --arg cwd "$PWD" --arg unit "$unit" --argjson runtime "$runtime" \
    --args '{cwd:$cwd,unit:$unit,argv:$ARGS.positional,
      memory_max_bytes:64000000000,swap_max_bytes:0,
      runtime_max_s:$runtime,kill_grace_s:5}' -- "$@" > "$out/command.json"
date -Is > "$out/started"
cleanup() { systemctl --user stop "$unit" >/dev/null 2>&1 || true; }
trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM
systemd-run --user --unit="$unit" \
    --property=Type=exec --property=RemainAfterExit=yes \
    --property=MemoryMax=64000000000 --property=MemorySwapMax=0 \
    --property="RuntimeMaxSec=${runtime}s" --property=TimeoutStopSec=5s \
    --property=KillMode=control-group --property=OOMPolicy=kill \
    --property=LimitCORE=0 --property="WorkingDirectory=$PWD" \
    --property="StandardOutput=append:$out/task.log" \
    --property="StandardError=append:$out/task.log" \
    --setenv="PATH=/home/magna/.local/oss-cad-suite/bin:$PATH" \
    --setenv="CONSFLOW_SVA_MONITOR=$root/experiment/builds/20261011/build/consflow_sva_monitor" \
    /usr/bin/time -v -o "$out/time.txt" "$@" > "$out/launcher.log" 2>&1
systemctl --user show "$unit" -p ControlGroup -p MemoryMax -p MemorySwapMax \
    -p RuntimeMaxUSec -p TimeoutStopUSec > "$out/resource-start.txt"
initial_group=$(sed -n 's/^ControlGroup=//p' "$out/resource-start.txt")
while :; do
    state=$(systemctl --user show "$unit" --property=SubState --value)
    case "$state" in
        running|start|start-pre|start-post|stop|stop-sigterm|stop-sigkill|stop-post)
            sleep 0.5 ;;
        *) break ;;
    esac
done
systemctl --user show "$unit" \
    -p Result -p ExecMainCode -p ExecMainStatus -p ActiveState -p SubState \
    -p ExecMainStartTimestampMonotonic -p ExecMainExitTimestampMonotonic \
    -p MemoryPeak -p MemoryMax -p MemorySwapMax -p RuntimeMaxUSec \
    -p TimeoutStopUSec -p ControlGroup > "$out/resource-receipt.txt"
group=$(sed -n 's/^ControlGroup=//p' "$out/resource-receipt.txt")
group=${group:-$initial_group}
if [[ -n "$group" && -d "/sys/fs/cgroup$group" ]]; then
    for counter in memory.max memory.peak memory.events memory.swap.max cgroup.events; do
        cat "/sys/fs/cgroup$group/$counter" > "$out/$counter"
    done
fi
cleanup
if [[ -n "$group" && -e "/sys/fs/cgroup$group/cgroup.events" ]] &&
    ! rg -q '^populated 0$' "/sys/fs/cgroup$group/cgroup.events"; then
    echo "cleanup unconfirmed" > "$out/cleanup.txt"
    exit 125
fi
echo "confirmed" > "$out/cleanup.txt"
date -Is > "$out/finished"
result=$(sed -n 's/^Result=//p' "$out/resource-receipt.txt")
status=$(sed -n 's/^ExecMainStatus=//p' "$out/resource-receipt.txt")
code=$(sed -n 's/^ExecMainCode=//p' "$out/resource-receipt.txt")
if [[ "$result" == timeout ]]; then status=124
elif [[ "$result" == oom-kill ]]; then status=137
elif [[ "$code" != 1 ]]; then status=$((128 + ${status:-0}))
fi
printf '%s\n' "${status:-125}" > "$out/status"
printf '%s: %s (exit %s)\n' "$out" "$result" "${status:-125}"
exit "${status:-125}"
