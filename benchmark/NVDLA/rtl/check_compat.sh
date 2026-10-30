#!/usr/bin/env bash
# Exercise the compatibility patch against the original vendor implementation.
set -Eeuo pipefail
here=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
root=$(cd -- "$here/../../.." && pwd)
study=$(realpath -- "${1:-$root/experiment/nvdla-20261029}")
[[ $study == "$root/experiment/"* ]] || exit 2
bin=${OSS_CAD_BIN:-$HOME/.local/oss-cad-suite/bin}
out=$study/probes/lsd
mkdir -p "$out"
sed 's/module NV_DW_lsd (/module NV_DW_lsd_original (/' \
    "$study/upstream/vmod/vlibs/NV_DW_lsd.v" > "$out/original.v"
"$bin/iverilog" -g2012 -s lsd_test -o "$out/test.vvp" \
    "$out/original.v" "$study/compat/NV_DW_lsd.v" "$here/check_lsd.sv"
"$bin/vvp" "$out/test.vvp" | tee "$out/results.txt"
grep -qx PASS "$out/results.txt"
