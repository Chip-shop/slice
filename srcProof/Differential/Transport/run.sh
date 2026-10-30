#!/bin/bash
# Replay every reproducer under repro/<name>/ (one <unit>.sv with top <unit>):
#  check    `veval check <unit>.sby --reuse off': the verdict veval publishes.
#  evaluate `veval evaluate --engine k-induction': monolithic and transported
#           verdicts as veval's own (hw-cbmc) front end reads the design.
#  product  `veval transport --out': every printed product property decided by
#           the vendored EBMC re-reading the printed text (bounded, depth 4).
#  oracle   repro/<name>/oracle.sv read by yosys-slang, one sby run per
#           assertion (PASS = holds, FAIL = refuted). It does not use the
#           hw-cbmc front end, so it also arbitrates the front-end bugs.
# A Bug shows as `verified'/`proved'/`PROVED' where the oracle says FAIL (or the
# reverse for the completeness-only ones). Expected answers: README in each dir.
#   VEVAL=/path/to/veval  (default: build/veval of this checkout)
#   OUT=/scratch/dir      (default: a fresh mktemp directory)
#   ONLY=<name>           (replay one reproducer)
# Every solver run is under `ulimit -v 16000000' and `timeout 300'.
set -u
HERE=$(cd "$(dirname "$0")" && pwd)
ROOT=$(cd "$HERE/../../.." && pwd)
VEVAL=${VEVAL:-$ROOT/build/veval}
EBMC=${EBMC:-$ROOT/third_party/hw-cbmc/src/ebmc/ebmc}
OUT=${OUT:-$(mktemp -d)}
export PATH=$HOME/.local/oss-cad-suite/bin:$PATH
ulimit -v 16000000
verdicts() { grep -E '^\[' | sed -E 's/^\[([^]]*)\].*: ([A-Z ]+[A-Z])( .*)?$/\1 \2/'; }
for dir in "$HERE"/repro/*/; do
  name=$(basename "$dir")
  [ -n "${ONLY:-}" ] && [ "$ONLY" != "$name" ] && continue
  work="$OUT/$name"; rm -rf "$work"; mkdir -p "$work"
  cp "$dir"* "$work/" 2>/dev/null
  unit=$(ls "$work"/*.sby | grep -v '/oracle.sby$' | head -n 1); unit=$(basename "$unit" .sby)
  echo "== $name"
  (cd "$work" && timeout 300 "$VEVAL" check "$unit.sby" --out out --reuse off > check.log 2>&1)
  if [ -f "$work/out/check.txt" ]; then
    grep -E '^[A-Za-z_][A-Za-z_0-9]*\.[A-Za-z_0-9]+  ' "$work/out/check.txt" | awk '{print "  check    " $1, $2}'
  else
    tail -n 1 "$work/check.log" | sed 's/^/  check    /'
  fi
  (cd "$work" && timeout 300 "$VEVAL" evaluate --top "$unit" "$unit.sv" --engine k-induction --bound 4 > evaluate.log 2>&1)
  awk '/^[A-Za-z_][A-Za-z_0-9]*\.[A-Za-z_0-9]+$/ {p=$1} /^  monolithic/ {print "  evaluate " p " monolithic " $2} /^  -> / {print "  evaluate " p " at " $2 " " $6}' "$work/evaluate.log"
  (cd "$work" && timeout 300 "$VEVAL" transport --top "$unit" "$unit.sv" --out prod > transport.log 2>&1)
  grep -vE '^\s*[a-zA-Z_0-9]+:\s+(assert|assume) property' "$work/$unit.sv" > "$work/design_only.sv"
  for f in "$work"/prod/*_spec.sv; do
    [ -f "$f" ] || continue
    timeout 300 "$EBMC" "$work/design_only.sv" "$f" --top "$(basename "$f" .sv)" --bound 4 2>&1 | verdicts | sed 's/^/  product  /'
  done
  if [ -f "$work/oracle.sv" ]; then
    top=$(sed -nE 's/^read_slang oracle.sv --top (\S+).*/\1/p' "$work/oracle.sby")
    for label in $(sed -nE 's/^\s*always @\*.* ([A-Za-z_0-9]+): assert\(.*/\1/p' "$work/oracle.sv"); do
      o="$work/oracle_$label"; mkdir -p "$o"
      # keep this assertion, drop the others
      awk -v keep="$label" '/always @\*.* [A-Za-z_0-9]+: assert\(/ { if ($0 !~ (" " keep ": assert\\(")) next } { print }' \
        "$work/oracle.sv" > "$o/oracle.sv"
      cp "$work/oracle.sby" "$o/"
      (cd "$o" && timeout 300 sby -f oracle.sby > sby.log 2>&1)
      echo "  oracle   $top.$label $(grep -oE 'DONE \([A-Z]+' "$o/sby.log" | sed 's/DONE (//')"
    done
  fi
done
echo "work directory: $OUT"
