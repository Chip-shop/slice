#!/usr/bin/env bash
# Run from the repository root. Writes only below $OUT (default: a fresh mktemp dir).
set -u
OUT=${OUT:-$(mktemp -d)}
ulimit -v 16000000
# Every attempt fails when --out contains a space: the generated check.sby
# lists the wrapper as an unquoted absolute path in [files]
# (src/verification/SbyRunner.cpp:226) and SBY rejects the line.
timeout 300 build/veval check test/workflow/sby.sby --out "$OUT/with space" >/dev/null 2>&1; echo "rc=$?  (control without space: 0)"
head -1 "$OUT/with space/check.txt"; tail -1 "$OUT/with space/check.txt"
grep -h "ERROR" "$OUT"/with\ space/attempts/attempts/*/engine/check.stdout | head -1 | sed 's/.*ERROR/ERROR/'
