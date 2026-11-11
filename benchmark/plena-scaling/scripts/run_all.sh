#!/usr/bin/env bash
# Second step only; prepare netlists + lower_once.sh for every size first.
# SIZES="8 16 32 64" JOBS=2 LIMIT=3600 ENGINE=pdr scripts/run_all.sh
set -Eeuo pipefail
source "$(dirname "$0")/env.sh"
SIZES=${SIZES:-"8 16 32 64"}; JOBS=${JOBS:-2}; LIMIT=${LIMIT:-3600}
export ENGINE=${ENGINE:-kind} MEMORY_GIB=${MEMORY_GIB:-111.758708953857421875}
PROPS=${PROPS:-properties.csv}
[[ $JOBS =~ ^[1-9][0-9]*$ ]] || exit 2
props_file=$PROPS
[[ $props_file == /* ]] || props_file=$KIT/$props_file
selected=()
while IFS=, read -r group top label note; do
  [[ $group == group ]] && continue
  [[ $top =~ ^[A-Za-z0-9_]+$ && $label =~ ^[A-Za-z0-9_]+$ ]] || exit 2
  grep -Eq "^[[:space:]]*$label: assert property" "$KIT/specs/$top.sv" || exit 2
  selected+=(--property "$label")
done < "$props_file"
[[ ${#selected[@]} -gt 0 ]] || exit 2
batch=$(basename "$props_file" .csv)
failed=0
for n in $SIZES; do
  [[ -s $BUNDLE/work/size$n/lowered/manifest.json ]] || { echo "missing lowering for $n" >&2; failed=1; continue; }
  for strategy in deepest top; do
    # One database per batch; the native command continues independent Jobs
    # after an engine failure and limits active scratch directories to JOBS.
    out=$BUNDLE/work/size$n/checks/batch-$batch.$strategy.$ENGINE
    mkdir -p "$out"
    if "$VEVAL_BUILD/consflow_check" --bundle "$BUNDLE/work/size$n/lowered" --out "$out" \
      "${selected[@]}" --select "$strategy" --method "$ENGINE" --timeout "$LIMIT" \
      --memory "$MEMORY_GIB" --workers "$JOBS" > "$out/run.log" 2>&1; then rc=0; else rc=$?; failed=1; fi
    printf '%s\n' "$rc" > "$out/exit_code"
  done
done
python3 "$KIT/scripts/collect.py"
exit "$failed"
