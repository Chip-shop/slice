#!/bin/bash
# Reproducer: a verdict decided on one RTL version is replayed onto another.
# The replay key is (property text fingerprint, environment fingerprint);
# nothing about the module's own logic is in it.
here=$(cd "$(dirname "$0")" && pwd)
veval=${VEVAL:-$here/../../../../build/veval}
work=${WORK:-$(mktemp -d)}
ulimit -v 16000000
echo "== 1. v1 with --prove"
timeout 300 "$veval" transport "$here/design_v1.sv" "$here/spec.sv" --top stale_unit \
    --log "$work/log" --prove --prove-memory 14 --out "$work/out" 2>&1 | grep -E '^prove '
echo "== 2. v2 (RTL edited), product regenerated with the same --log"
timeout 300 "$veval" transport "$here/design_v2.sv" "$here/spec.sv" --top stale_unit \
    --log "$work/log" --out "$work/out" 2>&1 | grep -E 'previous verdict'
grep -h "  // proof:" "$work/out/leaf_spec.sv"
echo "== 3. v2 actually decided (fresh log)"
timeout 300 "$veval" transport "$here/design_v2.sv" "$here/spec.sv" --top stale_unit \
    --log "$work/log2" --prove --prove-memory 14 --out "$work/out2" 2>&1 | grep -E '^prove ' | cut -c1-160
