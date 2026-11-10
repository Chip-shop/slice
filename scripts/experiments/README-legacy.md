> Historical Python runtime. Use the sibling README for current native commands.

# ConsFlow experiments

Use one source checkout. All generated inputs, builds, runs and temporary files
belong under `veval/experiment/`. Starting or continuing a campaign is explicit.

The normal path now keeps paper measurements rather than full-design audits:

- One shared input snapshot per run, containing only the configured spec,
  netlist and include files. It uses independent read-only files, so editing
  `benchmark/` cannot change an ongoing run. Attempts reference this set and
  generated products; they do not copy/hash a new store for each property. Job identities still record
  the target, assumptions, engine and budget.
- Native `consflow_observation.so` routes selected read-only outputs directly
  in Yosys, including static array elements. It checks actual paths, instance
  parameters and types, and maps only selected memories. Production emits no
  whole-netlist before/routed/after JSON/IL or global bit-bijection audit.
- The backend reads the raw counterexample for premise and liveness checks.
  Once processes are reaped, compact retention deletes VCD and other waveform
  exports, compiler scratch, and `observation-design.v`. Full `trace.json`
  normalization is skipped. Logs keep at most their final 8 KiB plus a notice;
  small Results, Jobs, harnesses and audit receipts remain. A checked refutation
  carries `trace.status=audited-not-retained`, with no saved or liftable trace.
  Ancestor replay independently checks the property; it does not consume waveform
  values. `CONSFLOW_RETAIN_DEBUG=1` explicitly enables the full debug export.
- Resource sampling still enforces the reserve and measures the peak, but no
  10 Hz JSONL history is saved. Commands retain final wall time and peak memory.
- Each finished phase imports measurements into `results.sqlite` through the
  C++ `consflow_experiment_store`. SQL exports appear in `summary/sql/` after
  `report`. There is no repeated hash sweep of tools, logs or input files.
- Qualification and replay share one writable database snapshot per design
  and generation configuration under `context-databases/`. SQLite backup
  preserves committed transactions; the original generation database and log
  remain read-only. Snapshot preparation is recorded once in runner state and
  reported separately as `database_copy_wall_s`, outside solver measurements.

This removes the large snapshots; it is **not** a complete migration of every
consumer to SQL. Small Job/Result JSON files, runner state and the native
qualification/replay exchange remain while those stages need them. The database
stores normalized measurement columns, not copies of whole JSON documents.
Inputs, actual premise dependencies, bounded versus unbounded proof status,
and local versus source refutation still have their original meanings.

## Concurrent direct checks

`run --arm direct --workers N` uses independent command-owner processes and
one coordinator for the campaign ledger. It accepts only direct queues without
short-trial retries. `--design` selects frozen queue entries without changing
their Jobs; the same filter is available on `qualify`. Completed tasks are reused.

Run the pool inside a container with a hard aggregate memory limit. For example:

```bash
python3 -B scripts/containers/run_runtime.py --image "$image" \
  --run "$eval_run" --memory-gb 192 -- \
  /usr/bin/python3 -B scripts/run_evaluation.py run --run "$eval_run" \
  --arm direct --design coral-npu --workers 8 \
  --pool-memory-gb 192 --admission-gb 22
```

The launcher sets the container RAM ceiling and disables swap. The coordinator
requires that ceiling, preserves the host reserve, and reserves the requested
startup estimate (22 GiB in this example) for each
worker until its observed RSS reaches that estimate. This is an admission
estimate, not a per-task limit or a guaranteed memory allocation. At most one
new worker starts every half second. Existing tasks can grow after admission;
the kernel's shared limit remains authoritative. An OOM/error is retained as
such and is never converted into a proof or a solver timeout. Infrastructure
failures stop admission while existing workers finish.

Saved operation histories identify parallel execution, shared limit, worker
count and observed concurrency. Pool summaries include sampled aggregate peak
and cgroup events; CSV rows include `execution_modes`. Parallel and serial wall
times are different scheduling conditions and must be reported separately.
Native tools, per-Job budgets, premise checks and Result validation are unchanged.
The 2026-10-25 continuation selects Coral only; PLENA needs a separate resource
decision and is not launched automatically after it.
The latest operator setting is eight slots and a 22 GiB startup estimate;
the earlier 16-slot / 24 GiB session drains its current workers before handoff.

## Build and initialize

Linux, Python 3, SQLite development files, Spot (`ltl2tgba`), cvc5 and OSS CAD
Suite (`yosys`, development headers, `sby`, `boolector`) are required. Build
`veval`, `consflow_qualify`, `consflow_replay`, `consflow_experiment_store`, the
observation plugin and the other native helpers with the repository's CMake
configuration. Keep the build directory under `experiment/`, for example
`experiment/build/`; set `CONSFLOW_BUILD_DIR` to it. The plugin must be built
against the Yosys installation used to run it.

```bash
export CONSFLOW_BUILD_DIR="$PWD/experiment/build"
mkdir -p "$PWD/experiment/tmp"
export TMPDIR="$PWD/experiment/tmp"
export PYTHONDONTWRITEBYTECODE=1

python3 scripts/run_evaluation.py init \
  --out "$PWD/experiment/run-01" \
  --config config/evaluation-isca.json \
  --oss-cad-bin "$HOME/.local/oss-cad-suite/bin" \
  --tool-dir /usr/local/bin
```

The manifest records the commit, tools/versions, machine, configuration, shared
input snapshot and actual executable/script hashes once, outside measured work.
Use a clean committed release for paper measurements; `--allow-dirty`
is for development. Inspect tool selection before starting. For example the
system and OSS distributions of cvc5 can differ. Never pool measurements from
different code, tools, machines or budgets without identifying the difference.
A changed configuration or source checkout requires a new run. No commit, tag,
checkout or push is automatic.

## Run stages explicitly

```bash
run="$PWD/experiment/run-01"
python3 scripts/run_evaluation.py prepare --run "$run"
python3 scripts/run_evaluation.py run --run "$run" --arm local
python3 scripts/run_evaluation.py run --run "$run" --arm ablation
python3 scripts/run_evaluation.py qualify --run "$run" --arm local
python3 scripts/run_evaluation.py replay --run "$run" --arm local
python3 scripts/run_evaluation.py run --run "$run" --arm all-depth
python3 scripts/run_evaluation.py qualify --run "$run" --arm all-depth
python3 scripts/run_evaluation.py replay --run "$run" --arm all-depth
# Whole-design checks are last and are only started by this explicit command.
python3 scripts/run_evaluation.py run --run "$run" --arm direct
python3 scripts/run_evaluation.py qualify --run "$run" --arm direct
python3 scripts/run_evaluation.py report --run "$run"
```

`prepare` runs ports-only, full and isolation generation and records the original
source-property denominator. `local` selects the deepest complete placement;
`all-depth` selects one placement per actual hierarchy depth. `ablation` only
pairs targets whose normal local environment has nonempty assumptions.
Qualification determines what a local proof says about the source property;
replay checks refutations in ancestor contexts. Neither local refutation nor a
bounded clean result is automatically a source-level proof or bug.

`run --max-jobs 3` stops after three new attempts. Repeating a command skips
completed work. Ctrl-C requests cancellation and bounded child-process cleanup.
After a finalized infrastructure failure, inspect its log and use
`--retry-failed`; a solver timeout/error is retained as its own measurement.
`reconcile` adopts a completed Result left by a failed outer wrapper without
solving it again. A run with unconfirmed live processes cannot start more work.
Only one command owns a run at a time. There is no whole-campaign time cap.

If a Result records incomplete inner cleanup but its final outer command receipt
confirms no survivors, `reconcile` can finalize a stale `running` checkpoint as
failed. It still refuses to adopt that Result. After inspecting the receipt,
`run --arm ARM --retry-failed` creates a fresh attempt for that Job; the old
Result, request, receipt and elapsed cost remain in history. An explicit
`--retry-failed` also permits `unknown` with reason `cancelled` when the matching
outer command failed or was interrupted and both cleanup records are complete.
This covers host-memory-reserve cancellation without counting it as an exhausted
solve budget. Other valid Results must instead be reconciled; proved, refuted,
bounded-clean and ordinary budget-unknown answers are not retried by this rule.
Mismatched or malformed Results remain errors. Recovery never signals process
IDs read from historical receipts.

The configured `cleanup_s` is passed to the adapter as its cleanup margin as
well as used by the outer supervisor. The Job's solve deadline is unchanged;
this allowance is only for stopping/reaping processes and writing the Result.

Keep the run's shared snapshot, generated products and selected build unchanged
during a run; the live benchmark checkout can be edited. Execution does not scan every file
for tampering. On another machine initialize a new run from the same inputs
and configuration. Performance comparisons use matching budgets and report
errors separately from timeout or memory exhaustion.

## Continue after moving an idle campaign

`adapt` updates control metadata and unexecuted Jobs once. Saved Results,
requests and products stay unchanged. An explicit prefix map lets the native
qualifier read their relocated dependencies, including the original cached
source bindings. No compatibility directories or extra source checkout are
needed. Inputs, properties, budgets and queue selection remain the same.

```bash
python3 -B scripts/run_evaluation.py adapt \
  --run experiment/isca-20261011-01 --build "$CONSFLOW_BUILD_DIR" \
  --map-path "$HOME/experiments/eval/isca-20261011-01=$PWD/experiment/isca-20261011-01"
bash scripts/experiments/continue_evaluation.sh experiment/isca-20261011-01 --check
# Explicitly resume only when ready:
bash scripts/experiments/continue_evaluation.sh experiment/isca-20261011-01
```

Commit the runtime changes before adaptation. `check` reads the queue and saved
Results without starting an engine. Completed solves, qualification and replay
are reused; future retries still depend on first-attempt outcomes. The workflow
keeps the original order with direct last and no overall time cap. Its terminal
transcript is `operator/continuation/workflow.txt`.

`operator/before-continuation/` holds the small original manifest/state and any
previous measurement database. The active database imports the original results
without copying engine files. `execution_commit` in SQL attempts/operations and
`execution_commits` in the ordinary CSV separate measurements made by different
runtime versions; the manifest also records `generation_commit`. Do not pool
their timing or decision-rate measurements as one uniform-version experiment.

## Remeasure after changing the runtime

For a uniform-runtime timing/decision-rate comparison after observation
preprocessing, adapters or resource handling change, start an empty measurement
ledger. Merely labelling the old and new versions does not
make their timing or within-budget decision rates comparable. `remeasure`
reuses generation and the preselected queue, including eligibility and budgets;
it imports no solver Results, qualifications or replay outcomes. Every local,
ablation, all-depth and direct task is measured again. Retries remain conditional.

```bash
python3 -B scripts/run_evaluation.py remeasure \
  --run experiment/isca-20261011-01 --out experiment/isca-20261014-01 \
  --build experiment/lean-20261014/build
bash scripts/experiments/continue_evaluation.sh experiment/isca-20261014-01 --check
# This separate, explicit invocation starts the new measurements:
bash scripts/experiments/continue_evaluation.sh experiment/isca-20261014-01
```

Setup copies just one spec/netlist/include snapshot and small Job descriptors.
Generation products/logs remain shared with the original campaign; retain those
directories while this run uses them. Their original generation times and commit
appear as `generation_measurement` in `summary/generation.json`. They do not enter
the new SQLite operations or the new `measured_command_wall_s` total. E1 is a
separate reused measurement, not a fresh end-to-end measurement of the new runtime.
`generation.json` is an index of the original E1 inventory files and measured
costs; it does not serialize their large contents into another copy.
Both input comparison against generation provenance and binary hashing happen
once during setup, with no recurring hash sweep. Old pause files and ledgers
are left untouched. An unrelated untracked benchmark copy is not part of the
configured input set and need not block the experiment.

Use `execution_commit` to select the new cohort. Budget differences still matter:
remeasurement preserves the protocol's existing local/retry/direct budgets; it
does not turn differently budgeted arms into equal-budget comparisons.

To retain completed work while deploying a runtime fix, stop between attempts,
commit the fix, rebuild the affected executables, then use:

```bash
python3 -B scripts/run_evaluation.py upgrade-runtime --run experiment/RUN
python3 -B scripts/run_evaluation.py compact --run experiment/RUN
# Optional: schedule only refusals matching a diagnosed, fixed cause.
python3 -B scripts/run_evaluation.py retry-unsupported --run experiment/RUN --reason 'exact known reason'
```

`upgrade-runtime` records the installed binaries/scripts once in
`operator/runtime.json`; the original manifest, generation, budgets and Results
keep their identities. Subsequent operations record the new `execution_commit`.
`compact` changes only retention metadata in Results and removes their redundant
files, preserving verdicts, timing, memory and audit receipts. Do not combine
these runtime cohorts into one timing or decision-rate comparison. A matched
timing experiment, if needed for the paper, is separate from this continuation.
The resumed workflow skips completed work and runs requested unsupported retries
before continuing remaining work. No completed local/direct proof is scheduled again.

The sourced full-flow check is:

```bash
python3 -B test/tools/evaluation_remeasure_check.py \
  --out experiment/remeasure-check --build "$CONSFLOW_BUILD_DIR"
```

## Retained data

`results.sqlite` contains jobs, individual attempts, measured operations,
qualification/replay assessments and file references. `summary/sql/` is
regenerable CSV/TXT. `summary/` also retains the current E1/E3 and source-level
exports needed by the paper. `manifest.json` records how the run was configured.
`commands/` contains generated SV, small exchange records, logs and traces.

The existing multi-terabyte campaigns are unchanged. Automatic scratch deletion
applies to new completed attempts only. Historical results can be indexed with
`consflow_experiment_store import-run` without re-running solvers; select useful
cases before separately removing their large historical work directories.

## Small full-flow check

`pilot` uses the sourced `discharge_unit`, including nonempty-assumption ablation,
real proofs/refutations, source qualification, replay, all-depth and direct.
It never launches a chip benchmark.

```bash
python3 -B scripts/run_evaluation.py pilot \
  --out experiment/pilot-new \
  --native-bin "$CONSFLOW_BUILD_DIR" \
  --store-bin "$CONSFLOW_BUILD_DIR/consflow_experiment_store" \
  --oss-cad-bin "$HOME/.local/oss-cad-suite/bin" --tool-dir /usr/local/bin \
  --compact
```

`--stop-after local` allows a phase-boundary restart. `--compact` removes legacy
Result/state exchange files only after every phase and SQL import has finished.
Completed restart/report then uses SQLite, including after moving the completed
case. Do not run legacy stage commands on compacted scratch. The small database
is a measurement projection, not enough to reconstruct the complete Result API.

Development checks (all output stays under `experiment/`):

```bash
python3 -B test/tools/artifact_runner_check.py
python3 -B test/tools/observation_runtime_check.py \
  --build "$CONSFLOW_BUILD_DIR" --out experiment/observation-check
```

The observation check includes sourced scalar, nested, signed-range, escaped-cell
and array cases. Full-netlist readback comparisons run **inside this test**,
not inside every paper experiment. Detailed measurements are recorded in
`docs/archive/closed-20261103/report/REPORT-lean-experiment-runtime.md`.
