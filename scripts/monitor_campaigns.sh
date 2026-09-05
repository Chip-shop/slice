#!/usr/bin/env bash
# Persist a low-overhead 20-minute progress record for the N6--N9 chain.
set -euo pipefail

root=$(cd "$(dirname "$0")/.." && pwd)
cd "$root"

run_root="log/runs/campaign-monitor-20260830"
mkdir -p "$run_root"
status="$run_root/status-n6-n9-n7-n8.tsv"
header=$'timestamp\tunit\tstate\tmemory_current_bytes\tmemory_peak_bytes\tmemory_max_bytes\tn6_coral_done\tn6_plena_done\tn9_tiny_done\tn7_cases_done\tn8_replays_done'
if [ ! -e "$status" ]; then
    printf '%s\n' "$header" > "$status"
fi

count_rows() {
    local path=$1
    if [ -f "$path" ]; then wc -l < "$path"; else printf '0'; fi
}

target_count() {
    local path=$1
    if [ -f "$path" ]; then
        local rows
        rows=$(wc -l < "$path")
        printf '%s' "$((rows > 0 ? rows - 1 : 0))"
    else
        printf '0'
    fi
}

json_list_count() {
    local path=$1
    if [ ! -f "$path" ]; then
        printf '0'
        return
    fi
    python3 -c 'import json, sys; print(len(json.load(open(sys.argv[1]))))' "$path" \
        2>/dev/null || printf '0'
}

n8_count() {
    local path=$1
    if [ ! -f "$path" ]; then
        printf '0'
        return
    fi
    python3 -c 'import json, sys; data=json.load(open(sys.argv[1])); print(sum(len(bench["results"]) for bench in data["benches"].values()))' "$path" \
        2>/dev/null || printf '0'
}

n7_candidate_count() {
    python3 - <<'PY' 2>/dev/null || printf '37'
import json
import re
from pathlib import Path

total = 0
for bench in ("coral-npu", "PLENA_full", "tiny-tpu"):
    rows = json.load((Path("log") / bench / "verdicts.json").open())["verdicts"]
    total += sum(
        row.get("status") == "proved" and
        (match := re.search(r"assuming (\d+) environment constraint", row.get("detail", ""))) and
        int(match.group(1)) != 0
        for row in rows)
print(total)
PY
}

population_count() {
    local path=$1 fallback=$2 kind=$3
    if [ ! -f "$path" ]; then
        printf '%s' "$fallback"
        return
    fi
    if [ "$kind" = n7 ]; then
        python3 -c 'import json, sys; print(sum(len(v) for v in json.load(open(sys.argv[1])).values()))' "$path" \
            2>/dev/null || printf '%s' "$fallback"
    else
        python3 -c 'import json, sys; print(sum(len(v["population"]) for v in json.load(open(sys.argv[1]))["benches"].values()))' "$path" \
            2>/dev/null || printf '%s' "$fallback"
    fi
}

snapshot() {
    local stamp unit state current peak maximum n6_coral n6_plena n9 n7 n8
    local n6_coral_total n6_plena_total n9_total n7_total n8_total
    local -a units
    local -a failed=()
    stamp=$(date -Is)
    n6_coral=$(count_rows log/runs/N6-20260830/coral-npu-baseline/redemption.jsonl)
    n6_plena=$(count_rows log/runs/N6-20260830/PLENA_full-baseline/redemption.jsonl)
    n9=$(count_rows log/runs/N9-20260830/tiny-tpu-baseline/redemption.jsonl)
    n7=$(json_list_count log/runs/N7-20260830/n7-summary.json)
    n8=$(n8_count log/runs/N8-20260830/n8-summary.json)
    n6_coral_total=$(target_count log/runs/N6-20260830/coral-npu-baseline/targets.tsv)
    n6_plena_total=$(target_count log/runs/N6-20260830/PLENA_full-baseline/targets.tsv)
    n9_total=$(target_count log/runs/N9-20260830/tiny-tpu-baseline/targets.tsv)
    n7_total=$(n7_candidate_count)
    n8_total=$(population_count log/runs/N8-20260830/n8-summary.json 82 n8)
    if [ "$n9_total" -eq 0 ]; then n9_total=21; fi
    mapfile -t units < <(systemctl --user list-units --all --plain --no-legend \
        'consflow-N*.service' 2>/dev/null | awk '{print $1}')
    for unit in "${units[@]}"; do
        state=$(systemctl --user show "$unit" -p ActiveState --value 2>/dev/null || printf 'inactive')
        current=$(systemctl --user show "$unit" -p MemoryCurrent --value 2>/dev/null || printf '0')
        peak=$(systemctl --user show "$unit" -p MemoryPeak --value 2>/dev/null || printf '0')
        maximum=$(systemctl --user show "$unit" -p MemoryMax --value 2>/dev/null || printf '0')
        if [ "$state" = failed ]; then failed+=("$unit"); fi
        printf '%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\n' \
            "$stamp" "$unit" "$state" "$current" "$peak" "$maximum" \
            "$n6_coral" "$n6_plena" "$n9" "$n7" "$n8" >> "$status"
    done
    printf '%s N6 coral %s/%s; PLENA %s/%s; N9 tiny %s/%s; N7 cases %s/%s; N8 replays %s/%s\n' \
        "$stamp" "$n6_coral" "$n6_coral_total" "$n6_plena" \
        "$n6_plena_total" "$n9" "$n9_total" "$n7" "$n7_total" "$n8" "$n8_total"
    if [ "${#failed[@]}" -ne 0 ]; then
        printf '%s ALERT failed campaign unit(s): %s\n' "$stamp" "${failed[*]}"
    fi
}

while true; do
    snapshot
    active=$(systemctl --user list-units --all --plain --no-legend \
        'consflow-N*.service' 2>/dev/null | awk '$3 == "active" { found=1 } END { print found ? 1 : 0 }')
    [ "$active" -eq 1 ] || exit 0
    sleep 1200
done
