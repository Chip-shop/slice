#!/usr/bin/env bash
# Transport hazard 3 (evidence for UNREACHABLE): the internal `assign k = 1'b0'
# of `leaf' enters fixed_bindings (GraphExport.cpp:122-125), so the
# qualify whitelist (qualify/Product.cpp:262) would accept `k == 1'b0'; but the
# only product writer filters on is_input (ModuleSpec.cpp:1343), so the
# product states only `en == 1'b1'.
# Usage: run.sh WORKDIR
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd); repo=$(cd "$here/../../../.." && pwd)
w=${1:?workdir}; mkdir -p "$w"; cp "$here"/{fx_unit.sv,f.sby} "$w/"; cd "$w"
export PATH=$HOME/.local/oss-cad-suite/bin:$PATH; ulimit -v 16000000
timeout 300 "$repo/build/veval" check f.sby --out out --reuse off > check.log 2>&1
echo "== fixed_bindings (lowering whitelist)"
sqlite3 out/check.sqlite 'select instance, ordinal, typed_ir from fixed_bindings' | grep -oE '^[^|]*\|[0-9]+|Verilog::\$root\.[A-Za-z_.]+' | paste - -
echo "== product tie-offs"; grep -A1 'sigma_tie' out/transport/products/leaf_spec.sv
echo "== verdict"; cat out/check.txt
