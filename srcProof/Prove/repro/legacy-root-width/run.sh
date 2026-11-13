#!/usr/bin/env bash
# legacyRoot (src/result_validation/LegacySourceMatch.cpp) reads every un-indexed name as ONE bit
# (:102) and turns `~' on a one-bit operand into `not' (:77). With an 8-bit
# `x', it accepts a root target `~x |-> y' as checking the source
# `!x |-> y', and `x |-> y' as checking `x[0] |-> y'. In both pairs a
# counterexample of the target is NOT a counterexample of the source
# (x=5,y=0 and x=2,y=0), so a root refutation would be "confirmed" for a
# source property that holds.
# Usage: run.sh WORKDIR
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd); repo=$(cd "$here/../../../.." && pwd); B=$repo/build
w=${1:?workdir}; mkdir -p "$w"; cd "$w"
L=$(sed 's/.*test_qualification //' $B/CMakeFiles/test_qualification.dir/link.txt | sed "s#libveval_#$B/libveval_#g")
c++ -O1 -std=gnu++17 -DHAVE_MINISAT2 '-DLOCAL_IREP_IDS=<hw_cbmc_irep_ids.h>' -I$repo/src \
    -I$repo/third_party/hw-cbmc/src -I$repo/third_party/hw-cbmc/lib/cbmc/src "$here/probe.cpp" -o probe $L
spec(){ printf 'module top(input clk, input [7:0] x, output y);\n  chain u_dut(.clk(clk), .x(x), .y(y));\n  p: assert property (@(posedge clk) %s);\nendmodule\n' "$2" > "$1"; }
prod(){ printf '// module: chain\n// instance: top.u_dut\n// boundary: top (%s)\nmodule chain_wrapper(\n  input clk, input [7:0] x, input y);\n  // from: top.p\n  p_0: assert property (@(posedge clk)\n      %s);\nendmodule\n' "$PWD/$2" "$3" > "$1"; }
for pair in '!x |-> y;~x |-> y' 'x[0] |-> y;x |-> y' '~x |-> y;~x |-> y' 'x[0] |-> y;x[1] |-> y'; do
  s=${pair%%;*}; t=${pair#*;}; spec s.sv "$s"; prod p.sv s.sv "$t"
  printf 'source [%s] ' "$s"; ./probe s.sv p.sv top.p
done
# Expected: only the third pair (identical text) accepted.
