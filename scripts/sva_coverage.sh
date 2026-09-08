#!/bin/sh
# Which SVA constructs become automata?
#
# A thin entry: it points at the real corpus and calls the table, which is
# where the work is now.  Stage 2 of `scripts/sva_support_table.py' is this
# question, and the table also records the four other stages a construct has
# to survive before it is any use.
#
# The corpus is test/tools/sva -- nine families.  It used to say
# benchmark/sva, which has never existed in this tree, so the script could
# only ever report an empty run.
#
# Needs Spot's ltl2tgba on PATH.  Without it the table records
# `dependency-missing(ltl2tgba)' for stage 2 and `not-checked(upstream ...)'
# for what depends on it, which is a different statement from "nothing
# converted".

set -eu

root=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
corpus=$root/test/tools/sva
out=${OUT:-$root/docs/report/evidence/generation-baseline/coverage}

if [ ! -d "$corpus" ]; then
    echo "no corpus at $corpus" >&2
    exit 1
fi

exec python3 "$root/scripts/sva_support_table.py" --out "$out" \
     --only families "$@"
