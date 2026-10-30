#!/usr/bin/env bash
# Run from the repository root. Writes only below $OUT (default: a fresh mktemp dir).
set -u
OUT=${OUT:-$(mktemp -d)}
ulimit -v 16000000
# Under an inherited hard RLIMIT_AS lower than the requested cap, setrlimit
# fails and every attempt becomes `error'/`unknown' instead of running under
# the stricter inherited limit. evaluate --memory 20 and transport --prove's
# default --prove-memory 32 both hit it under ulimit -v 16000000.
timeout 300 build/veval evaluate --top prove_verdicts_unit --memory 20 test/tools/prove_verdicts_unit.sv 2>/dev/null | grep -E "^(monolithic|transported) "
timeout 300 build/veval transport --top prove_verdicts_unit --prove --out "$OUT/o" --log "$OUT/l" test/tools/prove_verdicts_unit.sv 2>&1 | grep -m1 RLIMIT | cut -c1-200
