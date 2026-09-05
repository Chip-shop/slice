#!/usr/bin/env bash
# Continue N6 after its detached coral baseline without overlapping proofs.
set -euo pipefail

run_id=$1
coral_unit=$2
root=$(cd "$(dirname "$0")/.." && pwd)
cd "$root"

while systemctl --user is-active --quiet "$coral_unit"; do
    sleep 30
done

echo "$(date -Is) coral service ended; starting PLENA_full baseline"
python3 artifact/oneclick/resource_watch.py \
    --limit-gib 128 \
    --samples "log/runs/$run_id/PLENA_full-baseline/resource-samples.tsv" \
    --summary "log/runs/$run_id/PLENA_full-baseline/resource-summary.json" \
    -- python3 scripts/consflow.py baseline --bench PLENA_full --run-id "$run_id" \
        --prove-timeout 60 --prove-memory 32

python3 scripts/consflow.py report --bench coral-npu --log log/coral-npu \
    --products Result/coral-npuSpec \
    --baseline-log "log/runs/$run_id/coral-npu-baseline" \
    --out-dir "log/runs/$run_id/coral-npu-report"
python3 scripts/consflow.py report --bench PLENA_full --log log/PLENA_full \
    --products Result/PLENA_fullSpec \
    --baseline-log "log/runs/$run_id/PLENA_full-baseline" \
    --out-dir "log/runs/$run_id/PLENA_full-report"
python3 artifact/oneclick/frozen_mtime.py check --root "$root" \
    --before "log/runs/$run_id/reference-input-mtimes-before.json" \
    --output "log/runs/$run_id/reference-input-mtimes-after.json"
