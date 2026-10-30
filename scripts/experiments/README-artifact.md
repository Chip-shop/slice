# Native experiment workflow

Make/Bash arrange phases. C++ generates Jobs, drives backends, audits answers,
qualifies/replays results and writes SQLite. SBY and yosys-smtbmc remain upstream
Python tools. The current entry points below invoke no own Python code.
All output belongs in `veval/experiment/`.

## Recount the retained paper campaign

```bash
make recount RUN=experiment/isca-20261014-01 \
  OUT=experiment/recount-20261026
```

This reads the saved Jobs/Results and the existing lowering database. It checks
property correspondence and premises again, then writes `results.sqlite` and
CSV tables in the new directory. It never launches a solver or modifies the
old campaign. Use a fresh `OUT` for each invocation. To process only Coral,
append `ARGS="--design coral-npu"`. Dependencies are the C++ build, Bash, jq and
the SQLite CLI; no project Python script is used.

The input is the historical campaign format with `summary/raw-results.json`,
`qualification-index.json`, `replay-index.json`, `context-databases/` and
`paths.tsv`. Referenced generation outputs, original inputs, Results and their
saved products must still exist. The latest qualification batch for each arm
is selected from the index. For local plus replay, all saved local and ancestor
Results are checked together; the old replay chains and their costs remain
untouched. No missing ancestor is run. This command reconstructs the historical
attempt cohort. Its cutoffs are experiment scheduling choices, not limits on
ConsFlow's capabilities. Include completed extensions with the command below
before reporting the current conclusions.

- `source-conclusions.csv`: one row per design and arm, counting original
  properties. PLENA direct is `not-run`, not an unknown solver answer.
- `source-results.csv`: individual conclusions and the corresponding check file.
- `qualification-changes.csv`: only conclusions that differ from the old table.
- `stage-results.csv`: raw work-item results, including ablation, unchanged.
- `local-direct.csv` and `timings.csv`: retained last-attempt timings, prior
  local trials separately listed, with budgets/runtime versions retained.
- `same-budget-depth.csv`: Coral root/deepest pairs, explicitly marking equal
  runtime version and 60 s / 32 GiB budgets; `ablation.csv` preserves the saved
  eligible assumption-ablation pairs and separates matching runtime versions.

These timing sums are sums of task wall times, not campaign elapsed time under
concurrency. They exclude generation, result checking and replay. They do not
make the different local/direct budgets or runtime versions equivalent.
`recheck-wall-s.txt` records this recount's separate cost in each arm directory.
The SQLite database contains the same tables and the records used to derive
them. Disposable copies of the large context databases are removed on success.

### Include completed Coral extensions

```bash
make recount-supplement \
  BASE=experiment/result-repair-20261026/recount \
  SUPPLEMENT=experiment/isca-20261014-01/supplements/coral-local-3600-20261026/results.sqlite \
  DESIGN=coral-npu OUT=experiment/current-conclusions
```

`BASE` is a completed recount directory; use your new recount path when rebuilding
both views. `OUT` must be new. This reads the eight completed supplement cases
and rechecks their saved Results together with the previous local/replay Results.
Five cases reuse identical root Jobs. The other three contain new backend runs
and explicitly reuse their existing direct Results for root confirmation. No
solver is launched, and reused evidence is not counted as a new execution.

The new `results.sqlite` and `source-conclusions.csv` report current local/replay
and direct conclusions. `changes.csv` identifies the eight updated sources;
`supplement-results.csv` records local and root references, actual timings and
which executions were reused. This is not a new all-depth run. The historical
timing tables remain historical: a standalone workflow would still have to pay
for required root confirmations, so reuse does not imply zero verification cost.
No new end-to-end timing aggregate is inferred from this result merge.

## Small complete example

```bash
make build
export OSS_CAD_BIN="$HOME/.local/oss-cad-suite/bin"
export PATH="$OSS_CAD_BIN:$PATH"
run=experiment/native-example
bash scripts/experiments/evaluate.sh prepare --run "$run" \
  --spec test/tools/sby_unit.sv --top sby_unit \
  --design test/tools/sby_unit_design.v --timeout 30 --memory 4
make eval RUN="$run" PHASE=run ARM=local
make eval RUN="$run" PHASE=qualify ARM=local
make eval RUN="$run" PHASE=replay
make eval RUN="$run" PHASE=report
```

These are unit-example budgets, not defaults. `prepare` requires timeout and
memory. Each Job receives one attempt budget including preparation; there is no
short trial/restart policy or whole-campaign deadline. Replay uses the same
budget per ancestor; qualification has no private time cap.

`prepare` copies the inputs once, then generates ports-only, full and isolation
products. Repeat `--design` / `--include` as needed; use `--prelude` for packages
that must precede the specification. To resume interrupted preparation, pass
only `prepare --run "$run"`. Changed inputs or budgets require a new directory.

## Arms and accounting

- `local`: deepest available landing per source entry, including root fallbacks.
- `ablation`: same selected landing, separately generated isolation product.
  Only pairs with nonempty transported assumptions and matching other premises,
  bindings and frontend settings are eligible; others are `ineligible`.
- `all-depth`: one deterministic landing per source entry and depth, not every
  instance at a given depth.
- `direct`: root landing; runs only on explicit request.

Run an arm with `make eval RUN="$run" PHASE=run ARM=...`; qualify local,
all-depth or direct with `PHASE=qualify`. Replay consumes qualified local
refutations and independently checks ancestors, without lifting waveform values.
Raw local `refuted` is not a source conclusion. Bounded-clean, proved, refuted,
unknown, unsupported and execution errors remain separate.

The new queue uses source entries in generated Jobs. It does not silently apply
the historical paper campaign's original-source alias/cohort selection. Define
any new paper cohort explicitly before comparing counts. Existing measurements
and frozen images are unchanged; do not pool their timing with this runtime.
[README-legacy.md](README-legacy.md) preserves that historical protocol.

## Pause, resume and concurrency

```bash
make eval RUN="$run" PHASE=pause
# Active attempts finish; no new attempt is admitted.
make eval RUN="$run" PHASE=resume ARM=local
```

Ctrl-C cancels active work and retains finished Results. Resume retries only
cancelled/unfinished work; ordinary timeout/unknown is a completed answer.
Finished Results survive a coordinator crash without re-solving. A run lock
prevents duplicate coordinators. Runtime fingerprints are recorded once and
checked on resume; changed binaries require a separate measurement directory.

Serial is the default. Parallel execution requires an existing aggregate cgroup
memory ceiling, normally supplied by the container:

```bash
make eval RUN="$run" PHASE=run ARM=direct \
  ARGS='--workers 8 --pool-memory-gb 192 --admission-gb 22 --reserve-gb 30'
```

The scheduler admits workers according to available host/pool memory; the kernel
enforces the ceiling. Per-Job RLIMIT_AS is per process, not aggregate memory.
Concurrency and measured pool peak are saved per execution epoch.

## Retained output

- `verification/results.sqlite`: queue, attempts, timings and execution epochs.
- `verification/attempts.csv`, `summary.txt`: small raw-answer exports.
- `qualification/<arm>/results.sqlite`, `lift.json`: source qualifications.
- `replay/work/replay.json`: ancestor chains.

One input copy, generated products, Jobs, wrappers and compact receipts remain.
Solver work directories, observation design copies and VCD are removed after
auditing. `consflow_engine --keep-work` retains one attempt's debugging files.
`make native-runtime-check` runs sourced unit migration checks; Python tests
may use the old implementations as independent reference oracles.
