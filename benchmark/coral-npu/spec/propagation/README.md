# RvvCore as the source boundary

The current entry point is [cases.tsv](cases.tsv): 13 source cases, including
the system, eight subsystem cases and four leaves. The subsystem count
includes a MAC environment variant. The files contain 867 distinct assertion
labels; the 27 MAC assertions occur in both environments and are counted once
for source coverage. Every one of the old 802 internal rules has a recorded
destination. This does not mean 867 properties have executable lowerings.

`rvvcore_system_spec.sv` has 64 assertions and 50 assumptions, including the
ConsFlow initial reset contract. It retains the 63 top-boundary assertions and
all assumptions from the existing system specification, and adds one VCSR
VL/VLMAX requirement. Source expressions use this top's interfaces.

Check against the real saved netlist from the repository root:

```bash
python3 test/tools/coral_system_spec_check.py
python3 test/tools/coral_component_spec_check.py
```

The expanded arithmetic and LSU decoder cases have 416 and 235 assertions.
They are leaves. ALU, shift, mask, MAC and dividers retain actual child
hierarchies. `coral-mac-contract` adds two input relations justified by its
upstream wiring; all 27 target assertions are unchanged from `coral-mac`.
The older `../decode_ari_spec.sv` (204 assertions / 6 assumptions) remains a
historical independent environment and is not added to the new source count.

Input details and check records are in
`experiment/propagation-expansion-20261103/coral/README.md`.
These are new source inputs. Small pipeline checks are reported separately;
the complete new suite has not been measured. The previous system
specification and paper results remain unchanged. Use
`scripts/experiments/propagation_suite.sh` for explicit per-case operations.
