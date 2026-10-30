#!/usr/bin/env bash
# Run from the repository root. Writes only below $OUT (default: a fresh mktemp dir).
set -u
OUT=${OUT:-$(mktemp -d)}
ulimit -v 16000000
# --engine accepts any name; an unknown one silently runs the bounded engine
# and the summary labels bounded-clean answers with the unknown engine name
# and no depth.
for e in foo k_induction; do
  timeout 300 build/veval prove --top prove_verdicts_unit --engine $e test/tools/prove_verdicts_unit.sv 2>/dev/null | tail -1
done
# expected: "veval: unknown engine" and exit 1
