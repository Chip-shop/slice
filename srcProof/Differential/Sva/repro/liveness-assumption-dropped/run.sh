#!/bin/bash
# Reproduces: an assumption whose negated automaton is not co-safety is
# spliced as `invar: !error' (src/artifacts/MonitorProof.cpp, assumption loop)
# although its error line is `false'; the liveness half is dropped silently
# while the report lists the assumption as in force.
# Expected: never_c not refuted (the finite counterexample c=1 at cycle 0
#           has no extension satisfying env_live and env_stop), or the
#           assumption refused as unsupported.
# Observed: never_c refuted, "assumptions in force: top.env_live; ...".
set -u
ROOT=$(cd "$(dirname "$0")/../../../../.." && pwd)
VEVAL=${VEVAL:-$ROOT/build/veval}
cd "$(dirname "$0")"
ulimit -v 16000000
timeout 300 "$VEVAL" evaluate --top top live_assume.sv --bound 3 | grep -E '^\[[0-9]+/|in force'
timeout 300 "$VEVAL" automaton --top top live_assume.sv | grep -A4 '^top.env_live' | grep -E 'kind|error|env_live'
