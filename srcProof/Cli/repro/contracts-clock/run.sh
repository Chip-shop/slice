#!/usr/bin/env bash
# Run from the repository root. Writes only below $OUT (default: a fresh mktemp dir).
set -u
OUT=${OUT:-$(mktemp -d)}
ulimit -v 16000000
D=$(dirname "$0")
# `veval contracts' hard-codes `posedge clk' and prints the port by its full
# hierarchical name, so the emitted assume does not compile in the module.
timeout 60 build/veval contracts --top tie_top "$D/tie.sv"
