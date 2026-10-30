#!/usr/bin/env bash
# Run from the repository root. Writes only below $OUT (default: a fresh mktemp dir).
set -u
OUT=${OUT:-$(mktemp -d)}
ulimit -v 16000000
# --cover-antecedent is documented for `transport --redeem'. Without --redeem
# it is accepted, the PROPERTIES are proved with k-induction (--cover-bound is
# ignored), and the property verdicts are written to cover.json as
# "antecedent-cover result(s)" -- where refuted is read as "antecedent
# reached". verdicts.json is not written at all. Exit 0.
timeout 300 build/veval transport --top prove_verdicts_unit --prove --cover-antecedent --cover-bound 3 \
  --prove-memory 0 --out "$OUT/out" --log "$OUT/log" test/tools/prove_verdicts_unit.sv >/dev/null 2>"$OUT/err"
echo "rc=$?"; grep -E "k-induction|antecedent-cover" "$OUT/err" | cut -c1-160
ls "$OUT/log" | tr '\n' ' '; echo
