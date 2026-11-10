#!/usr/bin/env bash
set -Eeuo pipefail
root=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../.." && pwd)
oss=${OSS_CAD_BIN:-$HOME/.local/oss-cad-suite/bin}
out="$root/experiment/coral-assumptions-20261103/mac-witness"
mkdir -p "$out"
"$oss/iverilog" -g2012 -s mac_environment_witness -o "$out/test.vvp" \
  "$root/benchmark/coral-npu/netlist/design.v" \
  "$root/test/fixtures/coral/mac_environment_witness.sv" > "$out/compile.log" 2>&1
"$oss/vvp" "$out/test.vvp" | tee "$out/result.txt"
