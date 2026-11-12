#!/usr/bin/env bash
# No baseline/PDR queue, lowering, rebuilding, network action, or push.
set -Eeuo pipefail
kit=$(cd "$(dirname "$0")" && pwd)
if (( $# == 1 )); then
  bundle=$(cd "$1" && pwd)
  requests=""
  for candidate in "$bundle/work/manual-local-gala2" "$bundle/manual-local-gala2"; do
    if [[ -d "$candidate" ]]; then requests=$candidate; break; fi
  done
  [[ -n "$requests" ]] || { echo 'manual-local-gala2 not found under BUNDLE[/work]; use explicit arguments' >&2; exit 1; }
  set -- "$bundle/work" "$requests" "${CONSFLOW_BUILD_DIR:-$bundle/tools/veval}/consflow_sby" "$bundle/work/true-local-gala" "${OSS_CAD_SUITE:-$HOME/.local/oss-cad-suite}/bin/yosys"
fi
if (( $# < 4 )); then
  echo "usage: bash run_all.sh BUNDLE; or run_all.sh NETLIST_ROOT ORIGINAL_REQUEST_DIR_OR_PATTERN CONSFLOW_SBY OUTPUT_DIR [YOSYS [FROZEN_RELATIONS_SO]]" >&2
  exit 2
fi
netlists=$1
requests=$2
engine=$3
output=$4
yosys=${5:-yosys}
relations=${6:-$(dirname "$engine")/consflow_relations.so}
[[ -f "$relations" ]] || { echo "missing frozen relations plugin: $relations" >&2; exit 1; }
mkdir -p "$output"
exec 9>"$output/true-local.lock"
flock -n 9 || { echo 'another true-local sweep holds the lock' >&2; exit 1; }
python3 "$kit/run_checks.py" --netlist-root "$netlists" --requests "$requests" --consflow-sby "$engine" --out "$output"
python3 "$kit/run_gates.py" --netlist-root "$netlists" --out "$output" --yosys "$yosys" --relations-plugin "$relations"
