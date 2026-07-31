#!/bin/sh
# Re-emit PLENA through Yosys+slang, with the options this design needs.
#
# Recorded as a script rather than kept in a shell history because every
# number in the evaluation is measured against the file it produces, and a
# result nobody else can regenerate is not a result. It is also what the
# drift experiment needs: the same recipe run over a modified design, so that
# the only difference between the two netlists is the change under study.
#
# Two things here are abstractions and are named as such in the write-up:
#
#   the memories        `prim_generic_ram_1p' and `prim_generic_ram_2p' are
#                       blackboxed. Their interfaces survive and their bodies
#                       do not, so their outputs are free -- the sound
#                       direction, but a property that reaches inside one of
#                       them is a property about nothing. The vector SRAM is
#                       a genuine dual-WRITE-port RAM and our engine cannot
#                       say "different addresses of the same array", so this
#                       is not optional.
#
#   the design's own    `--ignore-assertions'. PLENA's 38 immediate assertions
#   assertions          are elaboration-time parameter checks; none is
#                       temporal, and the plugin cannot translate
#                       `assert (...) else $fatal("...")' at all.
#
# `-D SYNTHESIS' is what the memory primitives expect. prim_assert.sv picks
# its macro set from it: without SYNTHESIS it reaches for
# `prim_assert_standard_macros.svh', which this copy of the design does not
# ship, and every `ASSERT in the primitives is then an unknown directive. It
# also selects the synthesisable arm of the design's own conditionals, which
# is the right one for a netlist.
#
#   scripts/plena_netlist.sh benchmark/plena out.v

set -eu

src=${1:?usage: $0 PLENA_DIR OUT.v}
out=${2:?usage: $0 PLENA_DIR OUT.v}

# One compilation unit, sorted. `--single-unit' means a package declared in
# one file is visible in the next, which is what the design assumes.
#
# It also means the ORDER MATTERS, which is worth saying because it is not
# obvious and it bit this script. `include/global_define.vh' does an
# unconditional ``define SIMULATION', and in one compilation unit that define
# is live for every file processed after the one that included it. Modules
# whose port lists sit inside ``ifdef SIMULATION' -- matrix_machine has three
# debug outputs there -- therefore gain or lose ports depending on where they
# fall in the list. Sorting makes the run repeatable; it does not make the
# question go away, and a netlist compared against another must have been
# produced from the same order.
#
# Five files are left out. Every one of them is OUTSIDE the instantiation
# closure of `plena' -- none appears in the netlist under any name, and the
# modules that would have instantiated them (fixed_adder_tree,
# prim_fifo_sync_cnt, mxint_cast) are not in the closure either -- and every
# one of them fails to parse, so keeping them would stop the run over code
# the design does not use:
#
#   prim_count.sv            uses the `ASSERT macro family without including
#                            the header that defines it
#   skid_buffer.sv           enum with no base type
#   input_buffer.sv          the same
#   optimized_right_shift.sv implicit type name in a data-type position
#   ref/bf16_2_mxfp_ref.sv   a reference model that redefines
#                            `conv_bf16tomxfp', already defined by the
#                            synthesisable version
#
# This is an exclusion of dead code, not an abstraction: nothing that PLENA
# instantiates is missing from the result. If a later change brings any of
# them into the closure, this run will fail rather than silently drop it,
# because the module will then be instantiated and undefined.
files=$(find "$src/src" -name '*.sv' | sort | grep -v -E \
    '/(prim_count|skid_buffer|input_buffer|optimized_right_shift)\.sv$' | \
    grep -v '/ref/')

exec "$(dirname "$0")/yosys_reemit.sh" \
    -o "$out" \
    --top plena \
    --blackbox 'prim_generic_ram_1p*' \
    --blackbox 'prim_generic_ram_2p*' \
    -D SYNTHESIS \
    -I "$src/include" \
    -I "$src/src/definitions" \
    -I "$src/src/memory/HBM/TileLink_Lib" \
    -I "$src/src/memory/scalar_sram/rtl" \
    -I "$src/src/memory/vector_sram/rtl" \
    $files
