# System, subsystem and component experiments

`propagation_suite.sh` selects the source inputs and calls the existing native
evaluation pipeline. It uses the small `cases.tsv` manifests in
`benchmark/{coral-npu,PLENA_full}/spec/propagation/`. Python is used only by
the development-time source checks; generation, verification, qualification
and replay use the existing native programs.

From the repository root:

```bash
bash scripts/experiments/propagation_suite.sh list
bash scripts/experiments/propagation_suite.sh check
```

Each case identifies its own root. System and subsystem cases compare
Deepest, All depth below that root, and Top, with an assumption ablation only
where a matched nonempty assumption set exists. Leaf components use only Top:
they have no child hierarchy and cannot provide a hierarchical speedup result.
All cases retain their source inventory, including properties that cannot be
lowered. The matched propagation comparison uses the below-top cohort; a
leaf's standalone Top matrix includes all generated source Jobs.

## Prepare and measure one case

The following are commands for a new run, not a statement that it has already
been measured. `--dry-run` prints the command without creating outputs. Use a
fresh run directory under `experiment/` for each case and changed input set.

```bash
bash scripts/experiments/propagation_suite.sh prepare \
  --case coral-alu --run experiment/coral-alu-new --dry-run

# Remove --dry-run when starting an authorized generation.
bash scripts/experiments/propagation_suite.sh prepare \
  --case coral-alu --run experiment/coral-alu-new
bash scripts/experiments/propagation_suite.sh image \
  --case coral-alu --run experiment/coral-alu-new
bash scripts/experiments/propagation_suite.sh matrix \
  --case coral-alu --run experiment/coral-alu-new
bash scripts/experiments/propagation_suite.sh measure \
  --case coral-alu --run experiment/coral-alu-new
```

For a small source sample, add `--assertion EXACT_LABEL` to the initial
`prepare`; every source assumption remains. For a resumed preparation, omit
that option: the input selection is already saved. The source files are
snapshotted by `evaluate.sh`. A selected subsystem can still have no usable
below-top checks; that is a generation result, not a reason to invent or move
its source properties.

For a leaf case such as `coral-lsu`, the same `matrix` command automatically
uses `hwmcc_matrix.sh --cohort all --arms direct`. This explicit option is new;
the default matrix cohort remains unchanged for the previous experiments.

After the matrix completes:

```bash
bash scripts/experiments/propagation_suite.sh qualify \
  --case coral-alu --run experiment/coral-alu-new --arm local
bash scripts/experiments/propagation_suite.sh qualify \
  --case coral-alu --run experiment/coral-alu-new --arm all-depth
bash scripts/experiments/propagation_suite.sh qualify \
  --case coral-alu --run experiment/coral-alu-new --arm direct
bash scripts/experiments/propagation_suite.sh replay \
  --case coral-alu --run experiment/coral-alu-new
bash scripts/experiments/propagation_suite.sh tables \
  --case coral-alu --run experiment/coral-alu-new
```

For a leaf, use only `qualify --arm direct` and `tables`. There is no local
counterexample chain to replay. For a subsystem, replay reads measured
ancestor Results and stops at that subsystem's root; it does not establish
the original chip's result.

## Resources and outputs

Each verification Job uses 3,600 seconds, 120,000,000,000 bytes for its process
tree, 16 physical cores and no swap. Boolector runs the existing prove ladder
5/10/20 inside the same Job deadline. The machine pool is separate: defaults
are four workers, 192 GiB aggregate memory, 22 GiB admission and 30 GiB host
reserve. Override those with `--workers`, `--pool-memory-gb`, `--admission-gb`
and `--reserve-gb` on `measure` or `resume`; individual Job limits do not change.

`pause` stops new admissions after active Jobs; `resume` explicitly releases
that run's pause. No action resumes another campaign, starts another case,
changes the previous paper figures, or installs a campaign-wide timeout.

The existing pipeline writes source snapshots, products and SQLite results
under the chosen run; `tables/` contains the CSV exports. It uses the existing
solver-scratch cleanup. Case definitions and requirements live with benchmark
sources or the source-audit records, not in a new result format. The saved
PLENA netlist/subtree paths in the manifest must remain available until inputs
have been prepared; they identify the actual specialized RTL, not a new
default-parameter synthesis.

Nested design views and re-expressed copies of the same source rule are
reported separately. They must not be added as independent architectural
requirements. RTL-derived arithmetic checks are labelled implementation
contracts, and local outcomes are distinct from source-confirmed results.

## Shared-interface environment cases

Use `--suite assumption` for `coral-decode-env` and `coral-mulmac-env`.
Both A and P refer to the selected DUT's own ports or existing shared wires;
no child paths are allowed, including in aliases, functions and monitors.
These are subsystem roots, not additional chip-level specifications.
The earlier `coral-assume-core/decode/mulmac` case IDs are withdrawn; use a new
run directory. Their proof counts do not validate the rewritten source.
See [the source README](../../benchmark/coral-npu/spec/assumption-propagation/README.md).
`assumptions --suite assumption --case ID --run DIR` exports the actual source
assumptions, arrival records and Job environments without starting a solver.

Run `python3 test/tools/source_scope_check.py` to audit all active source
entries against their real elaborated scopes, including hidden references.
