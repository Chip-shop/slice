# What the tool needs to run this benchmark. Read by the top-level Makefile.
#
# TWO BOUNDARIES, ONE NETLIST. `netlist/design.v' is elaborated with `RvvCore'
# as its root, so both of coral-npu's boundaries live in this one file and are
# selected by the variables below -- the same mechanism the four PLENA
# benchmarks use, except that PLENA needed four folders because its subtrees
# are extracted netlists while coral's decode unit is still inside this one.
# The variable NAMES are the Makefile's contract and do not change.
#
#   default (chip top, primary):
#       make run BENCH=coral-npu
#
#   nested decode boundary:
#       make run BENCH=coral-npu \
#           SPEC=benchmark/coral-npu/spec/decode_ari_spec.sv \
#           TOP=decode_ari_spec
#
# A command-line assignment wins over the assignment here, which is why the
# override needs nothing else. Note that `--out Result/<BENCH>Spec' and
# `--log log/<BENCH>' are keyed on BENCH and not on TOP, so the two boundaries
# write to the SAME product and log directories: archive the first before
# running the second, or the second overwrites it.
#
# The two boundaries are NESTED VIEWS OF ONE DESIGN. Their tables sit side by
# side and are NEVER added -- the rule that already governs the four PLENA
# benchmarks.

SPEC     := benchmark/coral-npu/spec/rvvcore_spec.sv
TOP      := rvvcore_spec
INCLUDES :=
PRELUDE  :=
