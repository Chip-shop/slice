#!/usr/bin/env bash
# Preserve a prepared RTL revision and re-emit it with a checked frontend.
set -Eeuo pipefail
root=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../.." && pwd)
source_study=$(realpath -- "${1:?existing PLENA study with rtl/ and netlist/read.ys}")
out=$(realpath -m -- "${2:?fresh output directory under experiment/}")
plugin=$(realpath -- "${3:?path to corrected slang.so}")
[[ $out == "$root/experiment/"* && ! -e $out ]]
[[ -d $source_study/rtl && -f $source_study/netlist/read.ys ]]
yosys=${YOSYS:-$HOME/.local/oss-cad-suite/bin/yosys}
bash "$root/scripts/experiments/check_slang_struct.sh" "$plugin"
mkdir -p "$out/netlist"
cp -a --reflink=auto "$source_study/rtl" "$out/rtl"
cp "$source_study/netlist/tl_pkg.sv" "$out/netlist/tl_pkg.sv"
recipe=$(<"$source_study/netlist/read.ys")
printf '%s\n' "${recipe//"$source_study"/"$out"}" > "$out/netlist/read.ys"
printf 'RTL copied unchanged from %s\nFrontend plugin: %s\n' "$source_study" "$plugin" > "$out/README.txt"
cd "$out"
/usr/bin/time -v -o netlist/resources.txt "$yosys" -Q -T -m "$plugin" -s netlist/read.ys > netlist/run.log 2>&1
cat netlist/stubs.v netlist/bodies.v > netlist/design.v
rm netlist/stubs.v netlist/bodies.v
printf 'Re-emitted unchanged RTL: %s/netlist/design.v\n' "$out"
