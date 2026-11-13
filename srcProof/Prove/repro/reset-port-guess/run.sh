#!/usr/bin/env bash
# SBY wrapper guesses the reset port by NAME (src/verification/SbyHarness.cpp:229-238)
# instead of using the reset contract's predicate. rst_unit.sv states the
# contract on active-high `rst'; the module also has an active-low `rst_n',
# which comes first in the guess list, so the wrapper assumes `!rst_n' at
# t0. p_q_low is false (gt.sby: FAIL at step 1) but veval check reports it
# verified, tier=unconditional.
# Usage: run.sh WORKDIR
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd); repo=$(cd "$here/../../../.." && pwd)
w=${1:?workdir}; mkdir -p "$w"; cp "$here"/{rst_unit.sv,r.sby,gt.sv,gt.sby,holdreg.v} "$w/"; cd "$w"
export PATH=$HOME/.local/oss-cad-suite/bin:$PATH; ulimit -v 16000000
timeout 300 "$repo/build/veval" check r.sby --out out --reuse off > check.log 2>&1
echo "== veval check"; cat out/check.txt
echo "== wrapper reset assumption"; grep -h 'veval_started || ' $(find out -name top.v) | sort -u
echo "== ground truth (contract as written: rst at t0)"; timeout 300 sby -f gt.sby > gt.log 2>&1 || true; tail -2 gt.log
