#!/usr/bin/env bash
# Run from the repository root. Writes only below $OUT (default: a fresh mktemp dir).
set -u
OUT=${OUT:-$(mktemp -d)}
ulimit -v 16000000
# `sby --dumpfiles' prints its file set in Python hash order, which changes
# per process. verifyTask compares it byte-for-byte with the saved copy, so
# --resume of an unchanged task is refused at random.
timeout 300 build/veval check test/workflow/sby.sby --out "$OUT/c" >/dev/null 2>&1; echo "first run rc=$?"
for i in 1 2 3 4 5 6; do
  timeout 300 build/veval check test/workflow/sby.sby --out "$OUT/c" --resume >"$OUT/r$i" 2>&1
  echo "resume $i rc=$? $(tail -1 "$OUT/r$i" | cut -c1-80)"
done
for i in 1 2 3 4 5; do "${OSS_CAD_BIN:-$HOME/.local/oss-cad-suite/bin}/sby" --dumpfiles test/workflow/sby.sby | tr '\n' ' '; echo; done
