#!/bin/sh
# Re-emit tiny-tpu through Yosys+slang.
#
# The simple case, and worth having precisely because it is simple: sixteen
# sources, one patch, no exclusions, no configuration macros, nothing
# blackboxed. When a measurement differs between the three designs, this is
# the one where the recipe cannot be the explanation.

set -eu

# One command, no arguments:
#
#     benchmark/tiny-tpu/rtl/netlist.sh
#
# writes ../netlist/design.v with top `tpu'. Needs yosys with the slang
# plugin on PATH. Both paths may still be overridden as $1 and $2.
HERE="$(cd "$(dirname "$0")" && pwd)"
SRC="${1:-$HERE/src}"
OUT="${2:-$HERE/../netlist/design.v}"

if [ ! -d "$SRC" ]; then
    echo "no RTL at $SRC" >&2
    echo "tiny-tpu is a public project (\"a minimal tensor processing unit," >&2
    echo "reinvented from Google's TPU V2 and V1\") and is not redistributed" >&2
    echo "with this repository. Put a checkout (its src/ subtree suffices," >&2
    echo "under the same relative path) there, or pass the checkout root as" >&2
    echo "\$1, then apply the patch beside this script with \`patch -p1'" >&2
    echo "from the checkout root." >&2
    exit 2
fi
mkdir -p "$(dirname "$OUT")"

exec "$HERE/yosys_reemit.sh" \
    -o "$OUT" \
    --top tpu \
    "$SRC"/src/*.sv
