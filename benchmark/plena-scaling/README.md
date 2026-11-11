# PLENA scaling kit

Generate a reusable lowering bundle once per size, then check its properties with k-induction or PDR. Checking an existing bundle never runs lowering.

This workflow requires the optimization branch's `veval lower` and `consflow_check`; the paper's frozen v8 executables do not have these commands. Existing paper results and running campaigns are not migrated or restarted by these scripts.

## Setup

Build `veval`, `consflow_check`, and the normal native helpers/plugins in a separate build directory. Set `VEVAL_BUILD` to that directory. Keep the OSS CAD Suite used for the experiment; `OSS_CAD_SUITE` defaults to `$HOME/.local/oss-cad-suite`. Spot's `ltl2tgba` must be on PATH for generation. The scripts include `$HOME/.local/bin`.

Netlist generation also needs the pinned yosys-slang plugin (`SLANG_PLUGIN`). Both generation and checking use a systemd user session. Checks enforce their own process-tree memory limit through cgroup v2, including descendants, with swap disabled.

Paths are in `scripts/env.sh`. `PLENA_WORKSPACE` can move `work/` and the collected CSV files outside the kit; the default is this directory. No script deletes an existing run to retry it.

## Step 1: lower once

Run from this directory:

```bash
export VEVAL_BUILD=/path/to/optimization-build
scripts/gen_netlist.sh 8
scripts/lower_once.sh 8
```

Repeat these two commands for each desired size. `lower_once.sh` merges the six chip wrappers into `plena_scaling_spec`, checks that their ports and DUT bindings agree, and preserves every assertion and named-property body. Same-named, byte-identical assumptions are retained once; conflicts stop generation. The merged input contains **123 assertions and 9 assumptions**. The usual chip selection contains 117 of these assertions; six additional matrix read-base rules remain in the source inventory even where generation cannot encode them.

The merged specification declares the union of the six files' assumptions. This is one common checking context, rather than six independent assumption sets. Record that context when comparing with old separate-wrapper experiments; old proof results are not imported.

A completed bundle contains:

```text
work/size8/lowered/
  inputs/             shared, preprocessed source files
  lowering.sqlite     local specifications, Job templates, propagation records
  manifest.json       input/tool identities, generation wall time and stages
  README.txt
  lock
```

There is no file or directory per property/instance, and no pre-generated `.sby`. Running `lower_once.sh` again validates the input identity and reuses the bundle. Changed inputs or placement require a new bundle directory; an incomplete generation is retained for diagnosis. Updating a tool does not invalidate existing lowering: its original generator hashes stay in the manifest. To deliberately regenerate with a new generator, choose a new bundle directory.

## Step 2: check the bundle

```bash
# Same property, two methods, no repeated lowering.
ENGINE=kind scripts/run_one.sh 8 plena_isa_chip_matrix m_mm__read_orientation deepest 3600
ENGINE=pdr  scripts/run_one.sh 8 plena_isa_chip_matrix m_mm__read_orientation deepest 3600
ENGINE=pdr  scripts/run_one.sh 8 plena_isa_chip_matrix m_mm__read_orientation top 3600

# All properties in a chosen CSV; prepare each size first.
SIZES="8 16" JOBS=2 LIMIT=3600 ENGINE=pdr PROPS=properties-chip-all.csv scripts/run_all.sh
python3 scripts/collect.py
```

`run_one.sh` validates the original wrapper/label for convenience, then selects the unchanged label in the merged bundle. `run_all.sh` only schedules checks; it does not generate netlists or lower anything. Each size/method/selection batch shares one result database and at most `JOBS` active work directories. Finished results are reused in their own output directory. An independent failed check does not prevent the other properties from running. Changing a method, budget, or runtime requires a separate result directory.

Defaults are **3600 seconds and 120,000,000,000 bytes per check** (`MEMORY_GIB=111.758708953857421875`), not one shared command budget. Queue waiting does not consume that allowance. K-induction uses depths 5, 10 and 20 under one shared per-check deadline. PDR uses `abc pdr`. An outer cgroup allows five additional seconds for adapter cleanup. `JOBS` limits concurrent checks; it is independent of each check's resource allowance. Set it according to available machine memory; no aggregate pool limit is invented.

For arbitrary subsets, parallelism, or all below-top landings, use the native command directly:

```bash
"$VEVAL_BUILD/consflow_check" --bundle work/size8/lowered --list --select deepest
"$VEVAL_BUILD/consflow_check" --bundle work/size8/lowered --out work/size8/custom \
  --property m_mm__read_orientation --property m_tmm__read_orientation \
  --select all-depth --method kind --depths 5,10,20 \
  --timeout 3600 --memory 111.758708953857421875 --workers 2
```

`deepest` selects one deepest below-top instance per source (ties: instance path, then label); `all-depth` selects all below-top landings; `top` selects the starting DUT. `all` includes both. Empty/non-encodable selections produce an explanation, not a successful proof.

The command materializes one selected Job and its local specification when a worker starts. The native adapter creates the corresponding `.sby`, monitor and solver inputs. Default cleanup leaves `results.sqlite` and `results.csv`, with raw engine status, verdict, time, cgroup peak memory, budget, Job and bundle identities. The database also keeps the Result and raw method receipt. `--keep-work` retains generated `.sby` files, logs and input paths under `work/` for inspection or direct SymbiYosys use. Otherwise paths inside archived receipts describe removed scratch files.

Touch `RUN/PAUSE` to finish active checks and stop admission; remove it and repeat the command to resume. There is no campaign-wide timeout.

## Result meanings

These are **engine answers at the selected module**, under the bundle's premises. A local counterexample is not automatically a source counterexample. A failed induction step is unknown, not refuted. The separate `veval check DESIGN.sby` entry still performs its original qualification and replay, and now reuses an automatic sibling lowering cache; `--lowering DIR` selects an explicit matching bundle.

`collect.py` reads both legacy `work/size*/runs/` outputs and the new `work/size*/checks/` CSV files. New rows carry `bundle_key` and `result_scope`; do not silently pool them with old contexts or runtime versions. New check rows have zero repeated lowering cost. The one-time generation cost is in each bundle's manifest and is reported separately.

The RTL template remains upstream `0cb63778` with the existing compatibility edits. Changing `MLEN` and `VLEN` changes the netlist, so each size has its own bundle. This update does not authorize any new large run or change the RTL/specification bodies. The former experiment plans and timing records remain available in Git history and the preserved experiment directories.
