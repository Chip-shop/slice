#!/bin/bash
# Reproduces: the legacy SBY encoder (src/verification/SbyHarness.cpp encode())
# checks an `always [k:k] P' window from cycle 1 for every k: the guard is
# the one-cycle `veval_started' and the delay registers start at 0, so for
# k >= 2 cycles 1..k-1 are checked against attempts that do not exist.
# Source: `nexttime [2] b' and `!a or nexttime [2] b'. On the forced trace
# b is 1 at every cycle except cycle 1, a is always 0: both HOLD (b is only
# required from cycle 2 on).
# Expected: bounded-clean-to-K=8 for n2 and o2.
# Observed: refuted at step 1 for both ("counterexample honours every
# compiled premise").
set -u
ROOT=$(cd "$(dirname "$0")/../../../../.." && pwd)
VEVAL=${VEVAL:-$ROOT/build/veval}
SBY=${SBY:-$ROOT/build/consflow_sby}
OSS=${OSS:-$HOME/.local/oss-cad-suite/bin}
HERE=$(cd "$(dirname "$0")" && pwd)
W=$(mktemp -d)
ulimit -v 16000000
timeout 300 "$VEVAL" transport --top top "$HERE/source.sv" --out "$W/prod" > /dev/null 2>&1
grep -A1 "assert property" "$W/prod/child_spec.sv"
# insert the forcing block before the properties section
awk -v f="$HERE/force.inc" '/^  \/\/ ---- (assumptions|properties)/ && !d {while ((getline l < f) > 0) print l; d=1} {print}' \
    "$W/prod/child_spec.sv" > "$W/product.sv"
for k in n2 o2; do
  cat > "$W/req_$k.json" <<JSON
{"work_dir": "$W/w_$k", "product": "$W/product.sv", "label": "$k", "prepare_only": false,
 "design_files": ["$HERE/design.v"], "systemverilog": true, "include_paths": [], "defines": [],
 "oss_cad_bin": "$OSS", "engines": "smtbmc boolector", "stages": [["bmc", "bmc", 8]], "module": "child", "job": null}
JSON
  echo "== $k"
  timeout 300 "$SBY" cell --request "$W/req_$k.json" | grep sby_verdict
  grep -A1 "// $k (assert)" "$W/w_$k/top.v" | tail -1
  grep -h "Assert failed\|Checking assertions in step" "$W/w_$k"/bmc.work/engine_0/logfile.txt | tail -2
done
echo "work dir: $W"
echo "== contrast: veval's monitor path on the same trace"
timeout 300 "$VEVAL" evaluate --top top "$HERE/monitor_path.sv" --bound 8 | grep -E '^\[[0-9]+/'
