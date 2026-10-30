#!/usr/bin/env bash
# Run from the repository root. Writes only below $OUT (default: a fresh mktemp dir).
set -u
OUT=${OUT:-$(mktemp -d)}
ulimit -v 16000000
F=test/tools/prove_verdicts_unit.sv; T="--top prove_verdicts_unit"
# Each line: option, what the tool did. All exit 0 unless noted.
for a in "--timeout -1" "--timeout nan" "--timeout 5x" "--memory -2" "--memory nan" "--bound 3abc" "--min-depth -1" "--bound 0"; do
  printf '%-16s ' "$a"; timeout 300 build/veval evaluate $T $a $F 2>/dev/null | grep -E "^(monolithic|transported) " | tr '\n' '|' | cut -c1-230; echo
done
echo "--bound -1: runs with bound 18446744073709551615 (not run here; it grows past 15 GB in two minutes)"
printf 'symeval = true\nsymeval_timeout = nan\n' > "$OUT/c.toml"
timeout 300 build/veval transport $T --config "$OUT/c.toml" --out "$OUT/o" --log "$OUT/l" $F 2>&1 >/dev/null | tail -1; echo "config nan rc (expected: refused at parse)"
grep -o '"symeval_timeout": [^,]*' "$OUT/l/effective_config.json"
