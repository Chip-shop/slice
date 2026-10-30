#!/bin/bash
# Reproduces: reject_on/sync_reject_on compiled as `!r && P' (r read only at
# the attempt's first cycle). Expected: both refuted (at bound 1).
# Observed: both bounded-clean at bound 6 (a missed counterexample; as an
# assumption the environment is left weaker than written).
set -u
ROOT=$(cd "$(dirname "$0")/../../../../.." && pwd)
VEVAL=${VEVAL:-$ROOT/build/veval}
cd "$(dirname "$0")"
ulimit -v 16000000
timeout 300 "$VEVAL" evaluate --top top reject_on.sv --bound 6 | grep -E '^\[[0-9]+/'
timeout 300 "$VEVAL" automaton --top top reject_on.sv | grep -E '^top\.p_reject'
