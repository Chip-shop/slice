#!/usr/bin/env bash
# Generate the N=8 PLENA design (MLEN = VLEN = 8) with the plena-scaling recipe, then check that it is
# the frozen design used on craftm: byte-identical, or the same netlist by scripts/design_fingerprint.py. Output: $WORKSPACE/design/.
# The recipe is ../plena-scaling/rtl-template (upstream 0cb63778 plus compatibility edits), Yosys from
# $OSS_CAD_SUITE and the yosys-slang plugin $SLANG_PLUGIN. A hash mismatch stops here: do not run checks
# on a different design.
set -Eeuo pipefail
source "$(dirname "$0")/env.sh"
d=$WORKSPACE/design
tpl=$REPO/benchmark/plena-scaling/rtl-template
if [[ -s $DESIGN && -s $TLPKG ]]; then check_design; exit; fi
[[ -f $SLANG_PLUGIN ]] || { echo "yosys-slang plugin not found: $SLANG_PLUGIN (set SLANG_PLUGIN)" >&2; exit 1; }
rm -rf "$d"; mkdir -p "$d/netlist"
cp -r "$tpl/rtl" "$d/rtl"
sed -i -E "s/(localparam\s+MLEN\s*=\s*)[0-9]+;/\18;/; s/(localparam\s+VLEN\s*=\s*)[0-9]+;/\18;/" \
  "$d/rtl/src/definitions/configuration.svh"
sed "s|@ROOT@|$d|g" "$tpl/read.ys.in" >"$d/netlist/read.ys"
cd "$d"
/usr/bin/time -f "%e %M" -o netlist/time.txt yosys -Q -T -m "$SLANG_PLUGIN" -s netlist/read.ys >netlist/run.log 2>&1 \
  || { grep -i -m5 error netlist/run.log; echo "design generation FAILED" >&2; exit 1; }
cat netlist/stubs.v netlist/bodies.v >"$DESIGN"
rm netlist/stubs.v netlist/bodies.v
cp "$tpl/tl_pkg.sv" "$TLPKG"
echo "yosys: $(cat netlist/time.txt) (seconds, peak KB)"
check_design || { echo "stop and report: do not run checks on a different design" >&2; exit 1; }
