#!/bin/bash
# Reproduces: the vendored parser drops the dist list (parser.y
# `expression TOK_DIST '{' dist_list '}'' has no action, so $$ = $1) and the
# assumption becomes `x' cast to a Boolean, i.e. x != 0.
# Expected: in_set clean/proved, never_zero refuted.
# Observed: in_set refuted; never_zero bounded-clean, and `proved' under
# k-induction -- a proof that rests on an assumption stronger than written.
set -u
ROOT=$(cd "$(dirname "$0")/../../../../.." && pwd)
VEVAL=${VEVAL:-$ROOT/build/veval}
cd "$(dirname "$0")"
ulimit -v 16000000
echo "== bounded, bound 3"
timeout 300 "$VEVAL" evaluate --top top dist.sv --bound 3 | grep -E '^\[[0-9]+/'
echo "== k-induction"
timeout 300 "$VEVAL" evaluate --top top dist.sv --engine k-induction --bound 2 | grep -E '^\[[0-9]+/'
echo "== what the assumption was compiled to"
timeout 300 "$VEVAL" automaton --top top dist.sv | grep -E '^top\.env'
