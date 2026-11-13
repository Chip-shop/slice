#!/usr/bin/env bash
# Run from the repository root. Writes only below $OUT (default: a fresh mktemp dir).
set -u
OUT=${OUT:-$(mktemp -d)}
ulimit -v 16000000
D=$(dirname "$0")
# TaskRun::stage passes max(0, budget - elapsed) to command(); 0 means "no
# deadline" there, so a stage started after the budget ran out is unbounded.
g++ -std=c++17 -Isrc -DFAST_REFUTE_ROOT="\"$PWD\"" "$D/main.cpp" src/bmc/RunTask.cpp \
  src/bmc/TaskProcess.cpp src/bmc/TaskIO.cpp -o "$OUT/late" && timeout 60 "$OUT/late" "$OUT/run"
