#!/bin/sh
# Re-emit coral-npu's RVV backend, integer subset, through Yosys+slang.
#
# Companion to the PLENA recipes. The same three things are load-bearing there
# and here -- keep the hierarchy or sigma is empty, name every exclusion, and
# state the configuration -- so only what differs is commented.
#
# What differs is that coral-npu's configuration IS the scoping decision. The
# design gates its vector length through `VLEN_128/256/512` and defines
# nothing without one, so a build with no VLEN macro does not elaborate at
# all; and it gates the whole floating-point instruction family behind
# `ZVE32F_ON`, which we leave off. With it off the `EXE_UNIT_e` enumeration
# has no FMA/FCVT/FCMP/FDIV members, so those are not encodings this build
# rejects -- they are encodings this build does not have. That is exactly the
# distinction PLENA's `isa_v_ele_op_available` had to be added for, and here
# it comes from the design's own configuration rather than from us.
#
# No --top is passed: slang picks `RvvCore` itself, and naming a top that is
# not the elaboration root is rejected. RvvCore is the root of the netlist;
# `rvv_backend` is its child and appears as `rvv_backend$RvvCore.backend`.

set -eu

# One command, no arguments:
#
#     benchmark/coral-npu/rtl/netlist.sh
#
# writes ../netlist/design.v with top `RvvCore'. Needs yosys with the slang
# plugin on PATH. Both paths may still be overridden as $1 and $2.
HERE="$(cd "$(dirname "$0")" && pwd)"
SRC="${1:-$HERE/src}"
OUT="${2:-$HERE/../netlist/design.v}"

if [ ! -d "$SRC" ]; then
    echo "no RTL at $SRC" >&2
    echo "coral-npu is public (Google Research, Apache-2.0):" >&2
    echo "    https://github.com/google-coral/coralnpu" >&2
    echo "but it is not tracked in this repository. Put a checkout (or just" >&2
    echo "its hdl/verilog/rvv subtree, under the same relative path) there," >&2
    echo "or pass the checkout root as \$1, then apply the patches beside" >&2
    echo "this script with \`patch -p1' from the checkout root." >&2
    exit 2
fi
mkdir -p "$(dirname "$OUT")"

rvv=$SRC/hdl/verilog/rvv

# Excluded, and every one is named in README.md beside this script:
#
#   *fma* *fdiv* *freduction* *sqrt7*  the float units. They instantiate
#                                      fpnew_pkg from the vendored CVFPU
#                                      tree, a separate design. Excluding
#                                      them is what makes this the INTEGER
#                                      SUBSET, and the subset is what the
#                                      paper declares.
#   openFifo* fifo_flopped*            parameter-as-type and an `edff' port
#                                      mismatch. Outside the instantiation
#                                      closure of RvvCore -- none appears in
#                                      the netlist under any name. Dead code.
#   *_tb.sv                            testbenches.
files=$(find "$rvv/design" "$rvv/common" -name '*.sv' \
    ! -name '*_tb.sv' \
    ! -name 'openFifo*' ! -name 'fifo_flopped*' \
    ! -name '*fma*' ! -name '*fdiv*' \
    ! -name '*freduction*' ! -name '*sqrt7*' | sort)

exec "$HERE/yosys_reemit.sh" \
    -o "$OUT" \
    -D VLEN_128 \
    -I "$rvv/inc" \
    $files
