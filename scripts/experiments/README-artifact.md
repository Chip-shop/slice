# ConsFlow experiment runner

The Oct 14 output audit is recorded in
`docs/report/REPORT-experiment-output-audit.md`. The production direction is
shared inputs, SQLite measurements and temporary solver work directories;
full-design self-audits, repeated file hashes and redundant archives are to be
removed from the routine paper experiment path. The legacy commands below still
implement those mechanisms; the SQLite pilot is not a completed migration.
Use one source checkout and keep all generated data under `experiment/`.

One entry point for new experiments and artifact reproduction:

```bash
python3 scripts/run_evaluation.py --help
```

This runner uses the current checkout's public transport, Job generator, engine
adapter, fold and replay interfaces. It does not execute files in `docs/`, import
historical experiment results, rebuild the tool, or resume the paused experiment
campaign. All heavy commands run serially in the foreground. Keep the terminal
open or use your own `tmux` session.

## Before running

Use Linux with `/proc` and cgroup v2, Python 3, built `build/veval`,
`build/consflow_qualify`, and `build/consflow_replay` executables, Spot's
`ltl2tgba`, cvc5, and OSS CAD Suite (`sby`, `yosys`, `yosys-smtbmc`, `boolector`).
EBMC can be selected in the config if the vendored binary is built. Install/build
dependencies and generate netlists separately using the repository's build
instructions. The runner refuses missing inputs; it never synthesizes a subtree
with a different top or substitutes another netlist.

Completed-result qualification uses SQLite and runs entirely in C++. Build
with the SQLite development library installed (`sqlite3.h` and `libsqlite3`).
Each new lowering invocation writes `log/consflow.sqlite` directly from its
in-memory graph, premises, routes and original port bindings, in one transaction.
Regeneration can replace a database containing only static lowering data.
Once attempts or qualification results have been recorded, use a fresh log
directory; the generator refuses before rewriting its outputs.
The existing JSON logs remain compatibility exports for other consumers.
The checker queries indexed tables and reads saved Results,
checks the target and actual environment, resolves proof dependencies, and
writes the ledger. It does not run a property solver or recalculate/validate
hashes. Generated records and saved solver answers are trusted inputs; hashes
already present in them remain provenance only. New databases contain original
port bindings, so qualification can reuse them without elaboration. A necessary
legacy RTL read is cached per frontend configuration, including failed reads;
successful bindings persist in SQLite. The legacy
`python3 scripts/consflow_lift.py fold ...` command now immediately executes
the same native binary. The experiment runner's existing release manifest is
separate from this semantic checker; do not silently substitute this binary
into an old release's manifest.

For qualification-only work on saved Results, without the experiment runner:

```bash
# Once, only for an old run that did not write a database:
build/consflow_qualify import --log /path/to/transport/log \
  --inputs /path/to/inputs.json --arm local --database /new/path/consflow.sqlite

# Subsequent checks use the indexed database; no giant log scans:
build/consflow_qualify --database /new/path/consflow.sqlite --arm local \
  --qualification-budget-s 1800 --qualification-read-cap-s 180 --memory-gb 128

sqlite3 /new/path/consflow.sqlite \
  'SELECT run_id,status,count(*) FROM source_status GROUP BY run_id,status;'
```

`inputs.json` is a list of Result paths (old `{path, sha256}` references also
work; hashes are ignored). Each check appends a qualification run atomically.
An optional `--out /new/path/lift.json` exports the legacy ledger and audit;
existing exports are never overwritten. To add new Results, pass `--inputs` to
the qualification command; omitting it selects the arm's recorded attempts.
Full typed field certificates retain their existing encoding in a separate
evidence table and are decoded only when used. Results/Jobs and product SV
remain original evidence files; this change does not rewrite the engine adapter.
Budgets are configurable; the example's 180-second frontend cap does not
change the protocol recorded by a previous experiment.

The native independent ancestor coordinator is `build/consflow_replay`.
For a separately recorded continuation of an existing experiment, pass
`--database DB --jobs JOB_DIR --work NEW_WORK --arm local
--initial-ledger LIFT --runtime FROZEN_REPO --manifest EXPERIMENT_MANIFEST
--qualifier /absolute/path/consflow_qualify
--process-helper /absolute/path/scripts/experiments/replay_process.py`.
Prepare the ancestor Jobs with the public generator's `--whole-design-policy
keep` and the manifest's replay budgets/engine settings. A work directory is
one persistent replay session. Repeating the command reuses its saved results;
it does not discard failed process-ownership records or silently restart them.
The report's `complete` field distinguishes finished chains from infrastructure
interruption. `--reuse-only true` supports saved-evidence acceptance without
launching new solver attempts. The artifact runner uses this native entry for
replay. The older Python replay CLI remains available for legacy work, but it
repeats qualification and JSON loading and is not the runner path.

The default [evaluation-isca.json](../../config/evaluation-isca.json) names Tiny-TPU, Coral NPU and
PLENA_full, preserving ordered package/design sources and includes. Paths in
configs are relative to the repository root, even when the config itself is
elsewhere. Absolute input paths are also accepted. The benchmarks' downloaded
RTL/netlists must be supplied with the artifact or acquired using their original
licenses and documented revisions; this script does not download them.

Repository, run, RTL and include paths must use ASCII without spaces or shell
metacharacters. Some existing native/backend command writers do not quote such
paths; the entry point rejects them before launching a long experiment.

Edit a **copy** of the config before `init` to change budgets, engine or designs.
The defaults are an experiment protocol, not a restriction in the tool: local
60 s / 32 GiB; one optional 600 s / 128 GiB retry after an actual attempt budget
timeout; direct 3600 s / 190 GiB; replay **600 s / 128 GiB per ancestor attempt**.
Set `budgets.retry` to `null` to disable retry. Coral generation has a 1200 s /
32 GiB cap. Preparation has a 2400 s cap; qualification has an 1800 s / 128 GiB
budget and 180 s read cap. Replay has no whole-batch deadline: its native
coordinator resumes a persistent SQLite session, and each ancestor solver keeps
its 600 s / 128 GiB attempt budget. The outer runner still enforces memory
availability and owned-process cleanup. Host loss or incomplete cleanup needs
inspection before resuming.
The 30 GiB host reserve is also explicit and editable. Memory limits are
per-process `RLIMIT_AS`, **not** a hard sum over the process tree. The runner
records sampled descendant RSS and stops when available memory falls below the
reserve; shared pages can be double-counted and sampling can miss short peaks.

The default proof ladder is **`prove_d5` → `prove_d10` → `prove_d20`**, using
SBY `smtbmc boolector` in every arm, including replay. All three rungs share
the **single attempt budget**, including setup; a rung does not restart the
60/600/3600 s clock. An inconclusive rung proceeds to the next depth after
cleanup. A rung reporting PASS, FAIL or ERROR stops the ladder; FAIL is
published as a refutation only after the premise audit passes. Stage caps
are `null`: an earlier rung may use all remaining time, in which case
later rungs are explicitly not started. Exhausting the configured depths
without a decision is not itself a timeout and does not trigger a retry.
PDR is not part of this protocol; testing it requires a separate method Job.

## Start a new run

From the repository root:

```bash
python3 scripts/run_evaluation.py init \
  --out /path/to/veval/experiment/experiment-01 \
  --config config/evaluation-isca.json \
  --oss-cad-bin /absolute/path/to/oss-cad-suite/bin \
  --tool-dir /absolute/path/to/pinned-cvc5/bin
```

`init` only inventories inputs and tools. It does not start formal work. Select
one design with `--design tiny-tpu`; repeat `--design` for several. Omit it for
all configured designs. The output directory must be new. Tool directories are
explicit so that, for example, OSS CAD Suite's cvc5 wrapper cannot silently
replace the cvc5 used for generation.

Release **`isca-eval-20261011-v1`** includes the protocol above, native SQLite
qualification and replay, and the runtime correctness fixes. Start a fresh run
with newly generated products, Jobs and ledgers on local XFS. Build from the
tag using the single source checkout; keep separate build output under `experiment/`.
It also fixes temporary output names at the filesystem filename-length limit;
`isca-eval-20261009-v1` could fail when a valid long destination name was extended.
The historical `isca-eval-20261004-v1` includes the original runner but lacks
the native qualification/database producer and current runtime fixes.
The older `isca-eval-20261003-v1` tag predates the runner. On the development
host, use both explicit directories:

```bash
python3 scripts/run_evaluation.py init \
  --out /path/to/veval/experiment/experiment-01 \
  --config config/evaluation-isca.json \
  --oss-cad-bin /home/magna/.local/oss-cad-suite/bin \
  --tool-dir /usr/local/bin
```

This selects generation cvc5 **1.2.0**, SBY **v0.53-1-gb47d282**, Yosys
**0.53+81 (c21cd300a)** and Boolector **3.2.4**. T17's frozen
`checkpoint2-freeze-v3/external-tool-identities.json` records `/usr/local/bin/cvc5`
(SHA-256 `fae0038f9cbd1be5f5b32ff74a016b202fb6a2253374fc2e84451f9aa1af6261`).
The OSS cvc5 **1.0.1-dev.2.77d0bec48** was used in the later evaluation
readiness runs, not that T17 freeze. This new release uses the T17 cvc5 identity;
historical measurements using the other version are not interchangeable.
On another host, substitute the installation directories of those same tools;
inspect the recorded `manifest.json` paths, versions and hashes before `prepare`.

Accepted runtime limits: a cleanup system error conservatively makes a cell
`adapterFailed`, even if cleanup later succeeds; this is not a refutation. A
retained process leader can add up to about 100 ms of cleanup retry to later
cells. Interrupted atomic writes can leave `.veval.tmp.XXXXXX` files; `seal`
excludes them from its checksum manifest. Published output paths must name
ordinary files, and directory fsync must work (the release host uses local XFS).

A formal artifact run should use a clean, committed checkout and a release tag.
`--allow-dirty` is available for development and marks that fact in the manifest;
it is not equivalent to a released artifact. No commit, tag or push is automatic.
The lock records actual code/binary/input hashes, tool resolution paths, the
host, CPU affinity and configuration. Use `--dependency-dir` to additionally
hash a tool installation or package directory. Preserve a container/image or
installation recipe with the artifact: hashes alone do not install shared
libraries or prove that two hosts have identical performance.

## Run one stage at a time

Use the same `--run` path in each command:

```bash
# E1: ports-only, full, isolation; products, all original sources and fixed queues.
python3 scripts/run_evaluation.py prepare --run /absolute/path/to/runs/experiment-01

# E2 local: deepest complete assertion, then at most one eligible retry.
python3 scripts/run_evaluation.py run --run /absolute/path/to/runs/experiment-01 --arm local

# E3: empty-Am arm, only for nonempty-Am targets which pass the pair audit.
python3 scripts/run_evaluation.py run --run /absolute/path/to/runs/experiment-01 --arm ablation

# Source qualification is an explicit, separately costed operation.
python3 scripts/run_evaluation.py qualify --run /absolute/path/to/runs/experiment-01 --arm local

# E4: independent ancestor checks for raw local refutations.
python3 scripts/run_evaluation.py replay --run /absolute/path/to/runs/experiment-01 --arm local

# E2 depth sweep: one complete placement per source per actual parent-link depth.
python3 scripts/run_evaluation.py run --run /absolute/path/to/runs/experiment-01 --arm all-depth

# Direct checks are explicitly requested; they are never started by the local arm.
python3 scripts/run_evaluation.py run --run /absolute/path/to/runs/experiment-01 --arm direct
python3 scripts/run_evaluation.py qualify --run /absolute/path/to/runs/experiment-01 --arm direct

# Read saved results; no solvers or semantic re-checking.
python3 scripts/run_evaluation.py report --run /absolute/path/to/runs/experiment-01
python3 scripts/run_evaluation.py status --run /absolute/path/to/runs/experiment-01
```

`run --max-jobs 3` executes at most three new adapter attempts (a retry counts as
an attempt), then stops cleanly. The remaining population is still `not-run`.
Run the same command later to continue. Placement is chosen before checking Job
availability: a refused deepest placement is retained as unavailable, without
silently substituting a shallower/easier Job. The all-depth arm is an independent
measurement; its duplicated targets are not free reuse of local-arm results.

An adapter returning `error`/`unsupported` is a measured result, not a runner
crash or a proof. It is retained without automatic retry. A bounded clean result
is never promoted to `proved`. The retry rule uses the adapter's actual timeout
classification (`adapter-timeout` or `budget-exhausted`), including a
`bounded-clean` result with explicit total-budget exhaustion. A generic helper
`timeout` without that evidence is not enough: it may only mean individual rung
caps expired. An arbitrary outer command deadline is not a solver timeout.
Changing budgets after initialization requires a new run and produces new
Job identities.

## Interrupt and resume

Press **Ctrl-C once**, and allow bounded cleanup to finish. The runner sends
cancellation to the adapter first, then cleans remaining owned descendants. Each
command has PID/birth-token evidence and a cleanup receipt; detached descendants
are adopted by the runner's Linux subreaper. Cancellation is not labelled a
solver timeout.

Repeat the same command to skip completed, hash-verified outputs. A failed or
interrupted command is not silently retried: inspect its logs, then explicitly
add `--retry-failed` to start a fresh execution in a new `try-NNN` directory.
Earlier files and measured costs are retained. The flag never restarts a command
whose ownership/cleanup is unknown. After `kill -9`, machine loss or an incomplete
cleanup receipt, investigate the remaining processes and start a new run; do not
edit a `running` state to `success`.

Infrastructure recovery is labelled separately and all previous command costs
remain in the summary. A run with recovery is not a pristine single-attempt
timing sample. If a failed wrapper left a finalized Result, the raw report lists
it under `present_unadopted_results` and a duplicate solve is refused. Use
`reconcile --run /path/to/run` to validate and adopt that existing Result without
executing an engine. Job/request/config identity and both cleanup receipts must
check out. A rejected Result remains unadopted with a reason.

Qualification and replay are explicit snapshots over the current Results.
After new attempts, run them again. A new replay snapshot or an explicitly
restarted interrupted replay batch may repeat ancestor checks; the prior batch
and its costs remain recorded. This is not credited as free reuse.

Only one command may hold a run directory's lock. Changing a recorded input,
tool, code file, include inventory or manifest makes execution refuse. Resume
requires the same checkout/output paths. On a second machine, use the same
release/config/inputs to **initialize a new run** with newly recorded paths and
host identity. Copying old absolute-path Jobs and relabelling their Results is
not reproduction. Archived results can still be inspected as files.

## Evidence and interpretation

* `manifest.json`: effective config, input/tool/runtime hashes and host identity.
* `state.json`: command histories, successful output hashes and queue bindings.
* `commands/DESIGN/SIDE/...`: E1 products, logs, source census and placements.
* `commands/DESIGN/queue/try-NNN/queue/index.json`: frozen population, actual parent-link depths,
  unavailable targets, E3 exclusions and pair audit references.
* `commands/.../try-NNN/`: actual argv, stdout/stderr, resource samples, cleanup,
  adapter snapshots/Results or qualification/replay artifacts.
* `summary/`: raw and source-qualified JSON/CSV, E1 inventories, E3 first-attempt
  pairs, source qualification and replay indexes, a status
  summary and `audit-queue.json` for E5. Keep your manual root-cause annotations
  in a separate file: regenerating the summary is intentionally reproducible.

Raw verdicts refer to the generated local context. A separate fold determines
what they imply about the original source property. A replay is an independent
ancestor check; it does not assume a local counterexample is reachable at the
root. Qualification and replay artifacts list their exact input Results, so an
earlier snapshot cannot masquerade as covering later attempts. E5's defect
classification remains a human evidence audit.

This entry point makes experiments repeatable; it does not assert that the
current engine/frontend supports every benchmark target or fixes its existing
errors. It also does not produce a matched-budget speedup claim automatically:
compare explicit configurations on the same host/budget subset, preserving
errors and unavailable members in their own categories. The stock direct and
local budgets differ. There is no fixed random subset or historical population
hidden in this script.

When ready to archive, run `seal --run /path/to/run`. It refreshes the summary
and writes relative `SHA256SUMS` for all saved files, including raw engine
evidence. Verify inside the archived run with `sha256sum -c SHA256SUMS`.
Further execution or report regeneration requires sealing again. A partial run
can be sealed; its missing/not-run members remain explicit.

## Runner validation

```bash
python3 test/tools/artifact_runner_check.py
python3 test/tools/artifact_runner_check.py --integration
```

The second command uses the repository's provenance-bearing `discharge_unit`
corpus, extracted by the existing unit helper. It runs real engines in a fresh
temporary directory, tests resume and hash rejection, and does not run any chip
benchmark. Missing tools fail the check rather than being reported as a pass.
The integration check explicitly selects `OSS_CAD_BIN` (default
`~/.local/oss-cad-suite/bin`) and `CONSFLOW_CVC5_BIN` (default `/usr/local/bin`),
matching the release tools above on the development host. These environment
variables accept installation directories for reproduction on another host.

## SQLite and retention pilot

`pilot` runs the sourced `discharge_unit` through generation, local checks,
nonempty-premise ablation, qualification, replay, all-depth, direct and reports.
It does not start a benchmark campaign. All output belongs under `experiment/`.
Build `consflow_experiment_store` with CMake, then supply that executable and the
directory containing the recorded native ConsFlow tools explicitly. For the
Oct 14 development environment:

```bash
python3 -B scripts/run_evaluation.py pilot \
  --out experiment/pilot-new \
  --native-bin experiment/builds/20261011/build \
  --store-bin experiment/sqlite-pilot-20261014/cmake/consflow_experiment_store \
  --oss-cad-bin ~/.local/oss-cad-suite/bin --tool-dir /usr/local/bin \
  --compact
```

The archived native tools above were built for the Oct 11 release. This pilot
is development evidence and uses `--allow-dirty` internally; it is not a new
frozen paper run. `--stop-after local` finishes that phase and returns. Repeating
the command continues completed phases from the SQLite stage records.
`workflow.txt` records invoked commands; `phase-work/` holds process receipts.

The C++ store writes normalized tables in `results.sqlite`, with separate raw
verdicts, source qualification and replay observations. Python only orchestrates
commands. CSV/TXT reports are database exports. Import preserves recorded hashes
as provenance without fresh file-hash sweeps. The legacy runner still performs
its existing identity checks while the pipeline is unfinished.

`--compact` runs only after all phases and import finish. It removes registered
Result exchange files, the old runner state, known observation intermediates,
and generated SBY model files. Inputs, Jobs, generated SV, traces and logs remain.
After completion, report/restart uses the database even if the case directory
has moved. Missing database/state during an unfinished run is an error.

This is a result-summary and retention pilot, not a complete Result archive:
the original Result cannot be reconstructed from the database projection, and
existing native qualification/replay still consume scratch files during work.
Mid-run relocation is not supported. Do not apply the pilot cleanup to an old
or unfinished campaign. Do not use legacy `report` or `seal` on compacted scratch.

Independent checks, using retained evidence and no new solver runs:

```bash
python3 -B test/tools/experiment_store_check.py \
  --store /path/to/consflow_experiment_store \
  --run experiment/retained-run --out experiment/new-store-check
python3 -B test/tools/experiment_assessment_check.py \
  --db experiment/pilot/results.sqlite --run experiment/pilot/scratch \
  --out experiment/assessment-check.json
```

The first check needs retained raw Result/state files; the second only needs
the saved native qualification/replay views and the database.
Measured results and production limits are in
`docs/report/REPORT-sqlite-retention-pilot.md`.
