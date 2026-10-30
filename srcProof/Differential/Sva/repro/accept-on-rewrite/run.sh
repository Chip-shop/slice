#!/bin/bash
# Reproduces: accept_on/sync_accept_on compiled as `r || P' (r read only at
# the attempt's first cycle). Expected: both properties bounded-clean.
# Observed: both refuted at bound 1.
set -u
ROOT=$(cd "$(dirname "$0")/../../../../.." && pwd)
VEVAL=${VEVAL:-$ROOT/build/veval}
MON=${MON:-$ROOT/build/consflow_sva_monitor}
cd "$(dirname "$0")"
ulimit -v 16000000
echo "== veval evaluate (BuechiMonitor path), bound 4"
timeout 300 "$VEVAL" evaluate --top top accept_on.sv --bound 4 | grep -E '^\[[0-9]+/'
echo "== veval automaton: what was compiled"
timeout 300 "$VEVAL" automaton --top top accept_on.sv | grep -E '^top\.p_accept|^  error' | head -2
echo "== consflow_sva_monitor: Spot formula of the native SBY encoding"
out=$(mktemp -d)
timeout 300 "$MON" consflow_input.sv --top consflow_sva_input --prefix v --out "$out" && cat "$out/formula.txt"
rm -rf "$out"
