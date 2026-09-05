#!/usr/bin/env bash
# Start N8 only when N7 completed its profile and vacuity campaign cleanly.
set -euo pipefail

run_id=$1
n7_unit=$2
root=$(cd "$(dirname "$0")/.." && pwd)
cd "$root"

while systemctl --user is-active --quiet "$n7_unit"; do
    sleep 30
done

if [ ! -f "log/runs/N7-20260830/campaign.ok" ]; then
    echo "N7 did not complete; not starting N8" >&2
    exit 1
fi

echo "$(date -Is) N7 completed; starting N8 ancestor replays"
python3 artifact/oneclick/resource_watch.py \
    --limit-gib 128 \
    --samples "log/runs/$run_id/resource-samples.tsv" \
    --summary "log/runs/$run_id/resource-summary.json" \
    -- python3 scripts/run_n8_replay.py --run-id "$run_id"
