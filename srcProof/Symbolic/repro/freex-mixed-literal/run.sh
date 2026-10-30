#!/usr/bin/env bash
# Usage: run.sh REPO OUT
# Yosys writes the partly-defined default branch as the literal 8'h0x.
# Wrong: freex leaves 8'h0x alone (0 literals rewritten); hw-cbmc then reads the
#        x nibble as 0000 and PROVES s==3 |-> y[0]==0 on the "free" model.
# Right: the x nibble is free; rewriting it by hand to {4'h0, 4'hx} before
#        freex makes the same check REFUTED.
set -u
repo=${1:-/home/magna/Projects/research/veval}; out=${2:-$(mktemp -d)}; here=$(cd "$(dirname "$0")" && pwd)
mkdir -p "$out"; ebmc=$repo/third_party/hw-cbmc/src/ebmc/ebmc
~/.local/oss-cad-suite/bin/yosys -q -p "read_verilog $here/rtl.v; synth -top mixed -run begin:fine; opt -full; write_verilog -noattr $out/netlist.v"
grep -n "8'h0x" "$out/netlist.v"
"$repo/build/veval" freex "$out/netlist.v" --out "$out/freed.v"
"$ebmc" "$out/freed.v" "$here/check.sv" --top chk --k-induction | tail -1
sed "s/8'h0x/{4'h0, 4'hx}/" "$out/netlist.v" > "$out/hand.v"
"$repo/build/veval" freex "$out/hand.v" --out "$out/hand_freed.v"
"$ebmc" "$out/hand_freed.v" "$here/check.sv" --top chk --k-induction | tail -1
