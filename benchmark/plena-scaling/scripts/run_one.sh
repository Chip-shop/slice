#!/usr/bin/env bash
# Check an existing bundle. This command never launches lowering.
# usage: run_one.sh SIZE ORIGINAL_SPEC_TOP LABEL deepest|top [TIMEOUT_S]
set -Eeuo pipefail
source "$(dirname "$0")/env.sh"
n=${1:?}; top=${2:?}; label=${3:?}; strategy=${4:?}; limit=${5:-3600}
ENGINE=${ENGINE:-kind}; MEMORY_GIB=${MEMORY_GIB:-111.758708953857421875}
[[ $n =~ ^[0-9]+$ && $top =~ ^[A-Za-z0-9_]+$ && $label =~ ^[A-Za-z0-9_]+$ ]] || exit 2
d=$BUNDLE/work/size$n
[[ -s $d/lowered/manifest.json ]] || { echo "run scripts/lower_once.sh $n first" >&2; exit 1; }
# Validate the requested origin; the merged wrapper retains unique labels.
grep -Eq "^[[:space:]]*$label: assert property" "$KIT/specs/$top.sv" || { echo "label does not belong to $top" >&2; exit 2; }
out=$d/checks/$top.$label.$strategy.$ENGINE
mkdir -p "$out"
set +e
"$VEVAL_BUILD/consflow_check" --bundle "$d/lowered" --out "$out" --property "$label" \
  --select "$strategy" --method "$ENGINE" --timeout "$limit" --memory "$MEMORY_GIB" --workers 1 > "$out/run.log" 2>&1
rc=$?
set -e
printf '%s\n' "$rc" > "$out/exit_code"
exit "$rc"
