#!/usr/bin/env bash
# Run from the repository root. Writes only below $OUT (default: a fresh mktemp dir).
set -u
OUT=${OUT:-$(mktemp -d)}
ulimit -v 16000000
# Ruling 8: an `assert' carrying the reserved reset_contract prefix is a hard
# error. `prove' stops (exit 2); `evaluate' runs, exits 0, and GRANTS the
# mislabelled assertion as an initial-state premise to the other attempts.
timeout 300 build/veval prove --top reset_contract_granted_unit test/tools/reset_contract_unit.sv >/dev/null 2>"$OUT/prove.err"
echo "prove rc=$?   (expected 2)"; grep -c "reserved label" "$OUT/prove.err"
timeout 300 build/veval evaluate --top reset_contract_granted_unit test/tools/reset_contract_unit.sv >"$OUT/eval.out" 2>"$OUT/eval.err"
echo "evaluate rc=$?   (expected 2, observed 0)"
grep -o "environment in force: [^]]*reset_contractual_quiet_request[^]]*" "$OUT/eval.out" | head -1
grep "reset_contractual_quiet_request  monolithic" "$OUT/eval.err"
