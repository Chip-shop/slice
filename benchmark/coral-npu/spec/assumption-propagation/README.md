# Coral: source A/P on the selected DUT's own interfaces

The source specification must not name a child module. All aliases, helpers,
functions and monitors follow the same restriction. The wrapper's `u_dut`
selects the experimental DUT: `u_dut.valid_ari` is a real shared wire owned by
that DUT; `u_dut.u_ari_decode.inst_valid` is prohibited. No new observation
wires or RTL modifications are used to hide a child reference.

| Case | Actual DUT | P | A |
| --- | --- | ---: | ---: |
| coral-decode-env | decode unit 0 | 538 | 8 |
| coral-mulmac-env | MULMAC | 30 | 2 |

These are subsystem cases, not whole-chip additions. The previous 802-P core
case has been withdrawn. The existing `coral-system` case stays at 64 P /50 A.
The old statements overlap with the component corpus: do not add these counts
to the previous 865 to claim distinct new requirements.

## Meaning and provenance

Decoder A constrain the existing shared dispatch wires `valid_ari/valid_lsu`:
vill=0, VL=1, vstart=0 and unit groups, only during the relevant valid dispatch.
P refer to the common instruction input and the DUT's own command-valid wires.
436 existing acceptance clauses have their common preconditions factored into
A; 102 new SEW instances extend 51 instruction/form templates. This is a
restricted workload, not all configurations or full architectural correctness.

MULMAC A express actual parent enable/dispatch guarantees (RTL-derived).
P use the parent's `mac_uop`, valid/enables and result buses. The 27 numerical
clauses retain their original opcode/form, timing, reset and output meaning;
three more requirements cover dispatch, bubble and stall. All packed bit
positions are checked against real RTL bindings. Pure numeric expressions use
these existing buses directly, without a hidden reference to a child signal.

Legal source scope does not mean every P can be lowered. Report actual Job
counts and any missing destinations from generation. Never reinstate child
references to make the propagation number larger.

## Reproduce

```sh
python3 benchmark/coral-npu/spec/assumption-propagation/author.py
bash scripts/experiments/propagation_suite.sh check --suite assumption
python3 test/tools/source_scope_check.py
python3 test/tools/coral_mac_reference_check.py
bash scripts/experiments/propagation_suite.sh list --suite assumption

# Fresh directory, small source sample; no solver until measure is requested.
bash scripts/experiments/propagation_suite.sh prepare --suite assumption \
  --case coral-decode-env --run experiment/my-coral-interfaces \
  --assertion coral_local_accept_vadd_0 --assertion coral_local_accept_vadd_0_e32
bash scripts/experiments/propagation_suite.sh image --suite assumption \
  --case coral-decode-env --run experiment/my-coral-interfaces
bash scripts/experiments/propagation_suite.sh matrix --suite assumption \
  --case coral-decode-env --run experiment/my-coral-interfaces
bash scripts/experiments/propagation_suite.sh measure --suite assumption \
  --case coral-decode-env --run experiment/my-coral-interfaces --workers 2
```

Each measured Job uses 3600 s /120,000,000,000 bytes /16 physical cores, no
swap, SBY/Boolector, prove k=5/10/20. Machine worker/pool limits are separate.
`author.py` and scope/numeric checks are development tools, not runtime logic.

Current evidence: `experiment/coral-source-scope-20261103/`. The former
`coral-assumptions-completion-20261103/` contains withdrawn child-authored
sources and their engineering measurements; none of those proofs are counted
as results of this source revision. New case IDs prevent old prepared runs
from being silently resumed through the current suite.

`coral_mac_encoding_check.py --jobs DIR --out DIR --instance INSTANCE` checks
all 27 numerical rules at a specified actual generated instance through the
native monitor and Yosys hierarchy. It performs no proof. The current default
is the parent MULMAC root: the numerical source currently stays there.
