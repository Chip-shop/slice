#!/usr/bin/env bash
# Run from the repository root. Writes only below $OUT (default: a fresh mktemp dir).
set -u
OUT=${OUT:-$(mktemp -d)}
ulimit -v 16000000
D=$(dirname "$0")
# A landing whose standalone harness is not the instance (type parameter) is
# never attempted, yet it is counted in the non-verdict bucket `unsupported'
# (rule 7 reserves that word for properties no safety encoding can carry),
# so the undecided obligation is missing from `unknown'.
timeout 300 build/veval prove --top mm_top "$D/m.sv" 2>/dev/null | tail -1
timeout 300 build/veval evaluate --top mm_top "$D/m.sv" 2>/dev/null | grep -E "^transported"
