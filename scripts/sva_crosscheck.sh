#!/bin/sh
# Do two independent implementations agree on a hand-checked answer?
#
# A thin entry: it points at the real corpus and calls the table.  Stage 5 of
# `scripts/sva_support_table.py' is this question, and it does the comparison
# properly:
#
#   * ebmc's status words are read with the grammar in
#     scripts/engines/verdict.py -- `PROVED up to bound N' is bounded-clean
#     at N, `REFUTED' is refuted;
#   * `veval prove' is read exactly: `bounded-clean (bound N)' (older logs:
#     `proved-with-bound (bound N)') is bounded-clean at N.
#
# The old script matched `.*proved.*', which folded `proved-with-bound' into
# "holds", and counted `none == none' as agreement -- so two runs that had
# produced nothing agreed.  Neither is done here.
#
# The corpus is test/tools/sva_crosscheck.  It used to say
# benchmark/sva_crosscheck, which has never existed in this tree.

set -eu

root=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
corpus=$root/test/tools/sva_crosscheck
out=${OUT:-$root/docs/report/evidence/generation-baseline/crosscheck}
bound=${BOUND:-6}

if [ ! -d "$corpus" ]; then
    echo "no corpus at $corpus" >&2
    exit 1
fi

exec python3 "$root/scripts/sva_support_table.py" --out "$out" \
     --only crosscheck --bound "$bound" "$@"
