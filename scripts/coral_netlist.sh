#!/bin/sh
# Re-emit coral-npu's RVV backend, integer subset, through Yosys+slang.
#
# Companion to plena_netlist.sh. The same three things are load-bearing there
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
#   scripts/coral_netlist.sh CORAL_REPO OUT.v
#
# CORAL_REPO is the upstream checkout root, with benchmark/coral-fixes/
# applied (`patch -p1`).

set -eu

src=${1:?usage: $0 CORAL_REPO OUT.v}
out=${2:?usage: $0 CORAL_REPO OUT.v}

rvv=$src/hdl/verilog/rvv

# Excluded, and every one is named in benchmark/coral-fixes/README.md:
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

# No --top: slang picks RvvCore itself, and naming a top that is not the
# elaboration root is rejected. RvvCore is the root; rvv_backend is its child
# and appears in the netlist as `rvv_backend$RvvCore.backend'.
exec "$(dirname "$0")/yosys_reemit.sh" \
    -o "$out" \
    -D VLEN_128 \
    -I "$rvv/inc" \
    $files
