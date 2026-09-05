#!/usr/bin/env bash
# Start N7 only after N9 has released the old binary and the profile preflight
# has built and tested the replacement.
set -euo pipefail

run_id=$1
preflight_unit=$2
root=$(cd "$(dirname "$0")/.." && pwd)
cd "$root"

while systemctl --user is-active --quiet "$preflight_unit"; do
    sleep 30
done

if [ ! -f "log/runs/$run_id/preflight.ok" ]; then
    echo "N7 preflight did not complete; not starting the experiment" >&2
    exit 1
fi

echo "$(date -Is) N7 preflight passed; starting profile-isolation runs"
python3 artifact/oneclick/resource_watch.py \
    --limit-gib 128 \
    --samples "log/runs/$run_id/resource-samples.tsv" \
    --summary "log/runs/$run_id/resource-summary.json" \
    -- python3 scripts/run_n7_isolation.py --run-id "$run_id"
