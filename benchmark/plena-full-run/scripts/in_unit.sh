#!/usr/bin/env bash
# Runs inside a transient systemd user unit (started by lower.sh / run_checks.py). Executes the command and
# records into OUT: started, finished, run.exit, time.txt (/usr/bin/time -v) and the unit's cgroup counters
# (memory.peak = peak of the whole process tree, memory.events, cpu.stat, cpuset).
# usage: in_unit.sh OUT COMMAND [ARG...]
set -uo pipefail
out=$1; shift
mkdir -p "$out"
finish() {
  rc=$?
  cg=$(awk -F: '$1==0 {print $3}' /proc/self/cgroup)
  printf '%s\n' "$cg" >"$out/cgroup.txt"
  for c in memory.peak memory.max memory.events memory.swap.max cpu.stat cpuset.cpus.effective; do
    [[ -r /sys/fs/cgroup$cg/$c ]] && cat "/sys/fs/cgroup$cg/$c" >"$out/$c"
  done
  date -u +%FT%TZ >"$out/finished"
  printf '%s\n' "$rc" >"$out/run.exit"
}
trap finish EXIT
date -u +%FT%TZ >"$out/started"
/usr/bin/time -v -o "$out/time.txt" "$@"
