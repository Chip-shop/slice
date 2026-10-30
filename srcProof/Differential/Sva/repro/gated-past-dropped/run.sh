#!/bin/bash
# Reproduces: the gating argument of $past is discarded on veval's monitor
# path (the native helper refuses it: SvaMonitor.cpp validateSampledCalls).
# Expected: p_gated bounded-clean (or refused, as the native helper does).
# Observed: veval evaluate refutes it at bound 1; veval automaton shows the
# atom as an ungated verilog_past(top.a, 1).
set -u
ROOT=$(cd "$(dirname "$0")/../../../../.." && pwd)
VEVAL=${VEVAL:-$ROOT/build/veval}
MON=${MON:-$ROOT/build/consflow_sva_monitor}
cd "$(dirname "$0")"
ulimit -v 16000000
timeout 300 "$VEVAL" evaluate --top top gated.sv --bound 3 | grep -E '^\[[0-9]+/'
timeout 300 "$VEVAL" automaton --top top gated.sv | grep -E '^top\.p_gated'
out=$(mktemp -d); echo "== native helper:"; timeout 300 "$MON" consflow_input.sv --top consflow_sva_input --prefix v --out "$out"; echo "exit $?"; rm -rf "$out"
