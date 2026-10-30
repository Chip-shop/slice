#!/bin/bash
# Reproduces: the legacy SBY encoder guards every assertion that uses $past
# (or whose disable-iff condition uses $past) with `veval_started', so cycle
# 0 is never checked, while veval's monitor path and the native SBY compiler
# check cycle 0 with $past = 0. Same property, same trace, two answers.
# Expected (tool's own convention): refuted at cycle 0 on both paths.
# Observed: veval evaluate -> refuted; consflow_sby (legacy) -> bounded-clean.
set -u
ROOT=$(cd "$(dirname "$0")/../../../../.." && pwd)
VEVAL=${VEVAL:-$ROOT/build/veval}
SBY=${SBY:-$ROOT/build/consflow_sby}
OSS=${OSS:-$HOME/.local/oss-cad-suite/bin}
HERE=$(cd "$(dirname "$0")" && pwd)
W=$(mktemp -d)
ulimit -v 16000000
echo "== monitor path"
timeout 300 "$VEVAL" evaluate --top top "$HERE/source.sv" --bound 4 | grep -E '^\[1/'
timeout 300 "$VEVAL" transport --top top "$HERE/source.sv" --out "$W/prod" > /dev/null 2>&1
grep -A1 "pp: assert" "$W/prod/child_spec.sv"
awk -v f="$HERE/force.inc" '/^  \/\/ ---- (assumptions|properties)/ && !d {while ((getline l < f) > 0) print l; d=1} {print}' \
    "$W/prod/child_spec.sv" > "$W/product.sv"
cat > "$W/req.json" <<JSON
{"work_dir": "$W/w", "product": "$W/product.sv", "label": "pp", "prepare_only": false,
 "design_files": ["$HERE/design.v"], "systemverilog": true, "include_paths": [], "defines": [],
 "oss_cad_bin": "$OSS", "engines": "smtbmc boolector", "stages": [["bmc", "bmc", 8]], "module": "child", "job": null}
JSON
echo "== SBY path"
timeout 300 "$SBY" cell --request "$W/req.json" | grep sby_verdict
grep -A1 "// pp (assert)" "$W/w/top.v" | tail -1
echo "work dir: $W"
