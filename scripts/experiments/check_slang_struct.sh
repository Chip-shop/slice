#!/usr/bin/env bash
# Refuse netlist generation if named unpacked fields change their values.
set -Eeuo pipefail
root=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../.." && pwd)
plugin=${1:-${CONSFLOW_SLANG_PLUGIN:-slang}}
yosys=${YOSYS:-$HOME/.local/oss-cad-suite/bin/yosys}
if ! "$yosys" -Q -T -q -m "$plugin" -p "read_slang --top assignment_probe $root/test/corpora/unpacked-struct/assignment.sv; prep -top assignment_probe; sat -verify -prove correct 1"; then
  printf '%s\n' 'The selected Slang frontend does not preserve unpacked-struct fields.' \
    'Build the pinned fix with scripts/experiments/build_slang_fix.sh, then set CONSFLOW_SLANG_PLUGIN to its slang.so.' >&2
  exit 2
fi
