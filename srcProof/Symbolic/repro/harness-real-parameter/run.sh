#!/usr/bin/env bash
# Usage: run.sh REPO
# design_false.sv: p_val (en |-> o == 1) is FALSE in the design (R = 3.5, o = 7).
# Wrong: `veval evaluate` says monolithic refuted, transported-to-u PROVED;
#        `veval prove` says proved. The harness dropped .R(3.5) (not an
#        integer) and elaborationMismatch saw identical name/type sets.
# Right: the landing must be refused as unsupported (or proved on R = 3.5,
#        where it is refuted).
# design_true.sv is the mirror image: a TRUE property reported refuted.
set -u
repo=${1:-/home/magna/Projects/research/veval}; here=$(cd "$(dirname "$0")" && pwd)
for f in design_false.sv design_true.sv; do
  echo "== $f"
  "$repo/build/veval" evaluate --top top "$here/$f" --engine k-induction 2>&1 | grep -E "monolithic +(proved|refuted)|-> top.u"
done
