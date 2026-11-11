#!/usr/bin/env bash
# One complete lowering per size. No solver is run.
set -Eeuo pipefail
source "$(dirname "$0")/env.sh"
n=${1:?usage: lower_once.sh SIZE}
[[ $n =~ ^[0-9]+$ ]] || { echo 'SIZE must be an integer' >&2; exit 2; }
d=$BUNDLE/work/size$n
[[ -s $d/netlist/design.v ]] || { echo "missing netlist: run scripts/gen_netlist.sh $n" >&2; exit 1; }
for tool in ltl2tgba sby yosys; do command -v "$tool" >/dev/null; done
mkdir -p "$d/lowering-input"
# Atomic publication avoids changing the input of a concurrent reader.
tmp=$(mktemp "$d/lowering-input/merged.XXXXXX")
trap 'rm -f "$tmp"' EXIT
awk -f "$KIT/scripts/merge_specs.awk" "$KIT"/specs/plena_isa_chip_*.sv > "$tmp"
if ! cmp -s "$tmp" "$d/lowering-input/merged.sv"; then mv "$tmp" "$d/lowering-input/merged.sv"; fi
cat > "$d/lowering-input/task.sby" <<SBY
[options]
mode prove
depth 20
veval_ladder 5 10 20
veval_reuse off
[engines]
smtbmc boolector
[script]
read_verilog -formal -sv merged.sv
read_verilog -sv design.v
prep -top plena_scaling_spec
[files]
merged.sv $d/lowering-input/merged.sv
design.v $d/netlist/design.v
SBY
"$VEVAL" lower "$d/lowering-input/task.sby" --out "$d/lowered"
