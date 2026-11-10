#!/usr/bin/env bash
# Run one property with one strategy at one size.
# usage: scripts/run_one.sh N SPEC_TOP LABEL deepest|top [TIMEOUT_S]
#   N         size (MLEN = VLEN)
#   SPEC_TOP  e.g. plena_isa_chip_matrix (file specs/SPEC_TOP.sv)
#   LABEL     assertion label, e.g. m_mm__read_orientation
# Output: work/sizeN/runs/SPEC_TOP.LABEL.STRATEGY/  (check.json, commands/, run.log, DONE)
set -Eeuo pipefail
source "$(dirname "$0")/env.sh"
n=$1; top=$2; label=$3; strategy=$4; timeout=${5:-3600}
d=$BUNDLE/work/size$n; out=$d/runs/$top.$label.$strategy
[[ -s $d/netlist/design.v ]] || { echo "missing netlist for size $n; run gen_netlist.sh $n"; exit 1; }
if [[ -e $out/DONE ]]; then echo "skip $out (done)"; exit 0; fi
rm -rf "$out"; mkdir -p "$out"; cd "$out"
cat > task.sby <<SBY
[tasks]
$strategy

[options]
mode prove
depth 20
timeout $timeout
veval_strategy $strategy
veval_reuse off
veval_ladder 5 10 20

[engines]
smtbmc boolector

[script]
read_verilog -formal -sv $top.sv
read_verilog -sv design.v
prep -top $top

[files]
$top.sv $BUNDLE/specs/$top.sv
design.v $d/netlist/design.v
SBY
start=$(date +%s.%N)
set +e
"$VEVAL" check task.sby "$strategy" --out result --property "$label" > run.log 2>&1
rc=$?
set -e
end=$(date +%s.%N)
printf '%s\n' "$rc" > exit_code
awk -v a="$start" -v b="$end" 'BEGIN{printf "%.1f\n", b-a}' > total_wall_s
grep -E "\.$label +" run.log | tail -1 || true
touch DONE
