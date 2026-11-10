#!/usr/bin/env bash
# Rebind only existing OP_BUNDLE field selections, using Yosys/slang layouts.
set -Eeuo pipefail
root=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../.." && pwd)
study=$(realpath -- "${1:?prepared directory under experiment/}")
[[ $study == "$root/experiment/"* ]]
yosys=$HOME/.local/oss-cad-suite/bin/yosys
plugin=${CONSFLOW_SLANG_PLUGIN:-slang}
bash "$root/scripts/experiments/check_slang_struct.sh" "$plugin"
mkdir -p "$study/spec/old-headers"
cp -- "$root/experiment/isca-20261014-01/inputs/PLENA_full/rtl/src/include/"* "$study/spec/old-headers/"
fields=(m_op v_ele_op v_reduct_op s_fp_op c_op h_op m_transposed_read v_broadcast_en
        fps1 fps2 fpd gp_reg1 gp_reg2 gp_rstride gp_rd addr_1 addr_2 update_m_waddr update_v_waddr)
{
  printf '\140include "operation.svh"\nmodule layout_probe(input OP_BUNDLE bundle'
  for field in "${fields[@]}"; do printf ',\n output wire [$bits(bundle.%s)-1:0] %s' "$field" "$field"; done
  printf ');\n'
  for field in "${fields[@]}"; do printf 'assign %s = bundle.%s;\n' "$field" "$field"; done
  printf 'endmodule\n'
} > "$study/spec/layout-probe.sv"
for side in old new; do
  includes="-I$study/spec/old-headers"
  [[ $side != new ]] || includes="-I$study/rtl/compat -I$study/rtl/src/definitions"
  "$yosys" -Q -T -m "$plugin" -p "read_slang --single-unit $includes --top layout_probe $study/spec/layout-probe.sv; write_json $study/spec/$side-layout.json" \
    > "$study/spec/$side-layout.log" 2>&1
  jq -er '.modules.layout_probe.ports as $p | $p.bundle.bits as $b |
    $p | to_entries[] | select(.key!="bundle") |
    [.value.bits[] as $bit | $b | index($bit)] as $indices |
    if all($indices[]; .!=null) and $indices==[range($indices[0];$indices[-1]+1)]
    then [.key,$indices[-1],$indices[0],($indices|length)] | @tsv
    else error("Field is not a contiguous slice of the original bundle") end' \
    "$study/spec/$side-layout.json" | LC_ALL=C sort > "$study/spec/$side-layout.tsv"
done
{
  printf 'field\told_msb\told_lsb\tnew_msb\tnew_lsb\twidth\n'
  join -t $'\t' "$study/spec/old-layout.tsv" "$study/spec/new-layout.tsv" |
    awk -F '\t' 'BEGIN {OFS="\t"} $4!=$7 {print "Field width changed: "$1 > "/dev/stderr"; exit 2}
      {print $1,$2,$3,$5,$6,$4; n++} END {if(n!=19) exit 2}'
} > "$study/spec/bindings.tsv.tmp"
mv -- "$study/spec/bindings.tsv.tmp" "$study/spec/bindings.tsv"
awk -F '\t' '
  NR==FNR {if(FNR>1) {
    old=$2== $3 ? $2 : $2 ":" $3; new=$4== $5 ? $4 : $4 ":" $5; binding[old]=new
  } next}
  FNR==1 {print "// New RTL copy: only named OP_BUNDLE field bindings are updated; see bindings.tsv."}
  {
    rest=$0; line=""
    while(match(rest,/(exe_stage_op|decode_stage_op)[[:space:]]*\[([[:space:]]*[0-9]+[[:space:]]*(:[[:space:]]*[0-9]+[[:space:]]*)?)\]/,a)) {
      old=a[2]; gsub(/[[:space:]]/,"",old)
      if(!(old in binding)) {print "Unmapped source slice: "a[0] > "/dev/stderr"; exit 2}
      line=line substr(rest,1,RSTART-1) a[1] "["binding[old]"]"
      rest=substr(rest,RSTART+RLENGTH); changes++
    }
    print line rest
  }
  END {print "OP_BUNDLE selections rebound (including retained comments): "changes > "/dev/stderr"; if(changes==0) exit 2}
' "$study/spec/bindings.tsv" "$study/spec/original.sv" > "$study/spec/plena_spec.sv.tmp"
mv -- "$study/spec/plena_spec.sv.tmp" "$study/spec/plena_spec.sv"
diff -u "$study/spec/original.sv" "$study/spec/plena_spec.sv" > "$study/spec/bindings.diff" || [[ $? == 1 ]]
cp -- "$study/rtl/src/memory/HBM/TileLink_Lib/tl_pkg.svh" "$study/netlist/tl_pkg.sv"
printf 'Rebound 19 existing fields; property operators, constants and time relations are unchanged.\n'
