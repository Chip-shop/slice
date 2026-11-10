#!/usr/bin/env bash
# Generate the PLENA netlist for one size: MLEN = VLEN = N.
# usage: scripts/gen_netlist.sh N        -> work/sizeN/netlist/design.v
set -Eeuo pipefail
source "$(dirname "$0")/env.sh"
n=$1; d=$BUNDLE/work/size$n
if [[ -s $d/netlist/design.v ]]; then echo "size $n: netlist exists"; exit 0; fi
rm -rf "$d"; mkdir -p "$d/netlist"
cp -r "$BUNDLE/rtl-template/rtl" "$d/rtl"
sed -i -E "s/(localparam\s+MLEN\s*=\s*)[0-9]+;/\1$n;/; s/(localparam\s+VLEN\s*=\s*)[0-9]+;/\1$n;/" \
  "$d/rtl/src/definitions/configuration.svh"
grep -E 'localparam\s+(MLEN|VLEN)\s*=' "$d/rtl/src/definitions/configuration.svh"
sed "s|@ROOT@|$d|g" "$BUNDLE/rtl-template/read.ys.in" > "$d/netlist/read.ys"
cp "$BUNDLE/rtl-template/tl_pkg.sv" "$d/netlist/"
cd "$d"
/usr/bin/time -f "%e %M" -o netlist/time.txt \
  yosys -Q -T -m "$SLANG_PLUGIN" -s netlist/read.ys > netlist/run.log 2>&1 \
  || { grep -i -m5 'error' netlist/run.log; echo "size $n: netlist generation FAILED"; exit 1; }
cat netlist/stubs.v netlist/bodies.v > netlist/design.v
rm netlist/stubs.v netlist/bodies.v
read -r secs kb < netlist/time.txt
printf 'size,yosys_s,yosys_peak_kb,lines,bytes,modules\n%s,%s,%s,%s,%s,%s\n' "$n" "$secs" "$kb" \
  "$(wc -l < netlist/design.v)" "$(stat -c %s netlist/design.v)" "$(grep -c '^module ' netlist/design.v)" \
  > netlist/stats.csv
cat netlist/stats.csv
