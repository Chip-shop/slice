#!/usr/bin/env bash
# Build and pin the N7 audit fields after the queued N9 measurement ends.
set -euo pipefail

unit=$1
run_id=${2:-N7-20260830}
root=$(cd "$(dirname "$0")/.." && pwd)
cd "$root"

while systemctl --user is-active --quiet "$unit"; do
    sleep 30
done

cmake --build build --target veval test_monitor_proof
ctest --test-dir build --output-on-failure -R '^monitor_proof$'
mkdir -p "log/runs/$run_id"
printf '%s preflight passed\n' "$(date -Is)" > "log/runs/$run_id/preflight.ok"
