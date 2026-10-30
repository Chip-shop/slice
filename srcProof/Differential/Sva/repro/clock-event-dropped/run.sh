#!/bin/bash
# Reproduces: the clocking event of a property is discarded on veval's
# monitor path (automaton/evaluate/prove/transport) and the product writer
# prints every carried property as `@(posedge <clock port>)'.
# Expected: p_clk2 refused (or refuted); p_neg refused or carried with its
#           negedge; nothing "proved" for a clock the model does not have.
# Observed: p_clk2 and p_neg proved under k-induction; the child product
#           states p_neg as `@(posedge clk)'.
set -u
ROOT=$(cd "$(dirname "$0")/../../../../.." && pwd)
VEVAL=${VEVAL:-$ROOT/build/veval}
HERE=$(cd "$(dirname "$0")" && pwd)
W=$(mktemp -d)
ulimit -v 16000000
timeout 300 "$VEVAL" evaluate --top top "$HERE/clocks.sv" --engine k-induction --bound 2 | grep -E '^\[[0-9]+/'
timeout 300 "$VEVAL" transport --top top "$HERE/clocks.sv" --out "$W/prod" > /dev/null 2>&1
grep -h -B1 -A1 "assert property" "$W"/prod/*_spec.sv
echo "work dir: $W"
