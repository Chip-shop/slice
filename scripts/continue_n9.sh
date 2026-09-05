#!/usr/bin/env bash
# Start N9 only after the detached N6 chain has finished.
set -euo pipefail

run_id=$1
n6_unit=$2
root=$(cd "$(dirname "$0")/.." && pwd)
cd "$root"

while systemctl --user is-active --quiet "$n6_unit"; do
    sleep 30
done

mkdir -p "log/runs/$run_id"
python3 artifact/oneclick/frozen_mtime.py snapshot --root "$root" \
    --output "log/runs/$run_id/reference-input-mtimes-before.json"
echo "$(date -Is) N6 ended; starting tiny-tpu top baseline"
python3 artifact/oneclick/resource_watch.py \
    --limit-gib 128 \
    --samples "log/runs/$run_id/tiny-tpu-baseline/resource-samples.tsv" \
    --summary "log/runs/$run_id/tiny-tpu-baseline/resource-summary.json" \
    -- python3 scripts/consflow.py baseline --bench tiny-tpu --run-id "$run_id" \
        --prove-timeout 1800 --prove-memory 32 --cores 1
python3 artifact/oneclick/frozen_mtime.py check --root "$root" \
    --before "log/runs/$run_id/reference-input-mtimes-before.json" \
    --output "log/runs/$run_id/reference-input-mtimes-after.json" \
    --allow-changes
