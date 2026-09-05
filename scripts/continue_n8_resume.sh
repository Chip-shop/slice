#!/usr/bin/env bash
# Resume only unfinished N8 cases after an outer-watch interruption.
set -euo pipefail

run_id=$1
resume_id=$2
root=$(cd "$(dirname "$0")/.." && pwd)
cd "$root"

python3 artifact/oneclick/resource_watch.py \
    --limit-gib 128 \
    --samples "log/runs/$run_id/resource-resume-$resume_id-samples.tsv" \
    --summary "log/runs/$run_id/resource-resume-$resume_id-summary.json" \
    -- python3 scripts/run_n8_replay.py --run-id "$run_id" --resume
