#!/bin/sh
# Re-emit tiny-tpu through Yosys+slang.
#
# The simple case, and worth having precisely because it is simple: sixteen
# sources, one patch, no exclusions, no configuration macros, nothing
# blackboxed. When a measurement differs between the three designs, this is
# the one where the recipe cannot be the explanation.
#
#   scripts/tinytpu_netlist.sh TINY_TPU_REPO OUT.v
#
# TINY_TPU_REPO is the upstream checkout root with benchmark/tiny-tpu-fixes/
# applied (`patch -p1`).

set -eu

src=${1:?usage: $0 TINY_TPU_REPO OUT.v}
out=${2:?usage: $0 TINY_TPU_REPO OUT.v}

exec "$(dirname "$0")/yosys_reemit.sh" \
    -o "$out" \
    --top tpu \
    "$src"/src/*.sv
