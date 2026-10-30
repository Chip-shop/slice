#!/usr/bin/env bash
# Usage: run.sh REPO OUT
# Wrong: veval symeval reports status=full, obligation=proved, mapping
#        x[7:0] -> y[7:0] for both modules.
# Right: y == x is refuted by ebmc and by yosys sat (x = 8'hF0 gives y = 0).
set -u
repo=${1:-/home/magna/Projects/research/veval}; out=${2:-$(mktemp -d)}; here=$(cd "$(dirname "$0")" && pwd)
mkdir -p "$out"
for top in nested_cast unsigned_of_signed; do
  "$repo/build/veval" symeval --top $top "$here/decoder.sv" --constraints "$here/identity.constraints" --out "$out/$top.json"
  jq -c '.[]|{status, obligation: .obligation.status, mapping: [.mapping[]|select(.kind=="forward")]}' "$out/$top.json"
done
grep -h "assert (= y" "$out"/symeval-obligations/*.smt2
"$repo/third_party/hw-cbmc/src/ebmc/ebmc" "$here/decoder.sv" "$here/oracle.sv" --top oracle_top --bound 1 | tail -1
~/.local/oss-cad-suite/bin/yosys -p "read_verilog -sv $here/decoder.sv; hierarchy -top nested_cast; proc; sat -prove y x" 2>&1 | grep -o "SAT proof finished.*"
