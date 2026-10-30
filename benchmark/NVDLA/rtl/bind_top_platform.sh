#!/usr/bin/env bash
# Restore the declared platform wiring at the complete chip boundary.
set -Eeuo pipefail
spec=${1:?source specification}
product=${2:?generated top product}
grep -qF '.dla_core_clk(clk)' "$spec"
grep -qF '.dla_csb_clk(clk)' "$spec"
[[ $(grep -cF '.dla_csb_clk(dla_csb_clk)' "$product") == 1 ]]
sed -i 's/\.dla_csb_clk(dla_csb_clk)/.dla_csb_clk(dla_core_clk)/' "$product"
count=0
while read -r port value; do
  [[ $(grep -cF ".$port($port)" "$product") == 1 ]]
  sed -i "s/\\.$port($port)/.$port($value)/" "$product"
  ((count+=1))
done < <(awk '
  /NV_nvdla u_dut\(/ {dut=1; next}
  dut && /^[[:space:]]*\);/ {exit}
  dut && /\([0-9]+\047b[01]+\)/ {
    line=$0; sub(/^[[:space:]]*\./,"",line)
    split(line,fields,/[()]/); print fields[1],fields[2]
  }' "$spec")
[[ $count == 10 ]]
printf '%s\n' 'Source platform: core and CSB share one clock; ten constant DUT input connections retained.' \
  'Only DUT connections change; all source property and assumption bodies are unchanged.'
