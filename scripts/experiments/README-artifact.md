# ConsFlow experiment runner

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

Use Linux with `/proc` and cgroup v2, Python 3, a built `build/veval`, Spot's
`ltl2tgba`, cvc5, and OSS CAD Suite (`sby`, `yosys`, `yosys-smtbmc`, `boolector`).
EBMC can be selected in the config if the vendored binary is built. Install/build
dependencies and generate netlists separately using the repository's build
instructions. The runner refuses missing inputs; it never synthesizes a subtree
with a different top or substitutes another netlist.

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
timeout; direct 3600 s / 190 GiB. Set `budgets.retry` to `null` to disable retry.
Generation, preparation, source qualification and replay have separate caps.
The 30 GiB host reserve is also explicit and editable. Memory limits are
per-process `RLIMIT_AS`, **not** a hard sum over the process tree. The runner
records sampled descendant RSS and stops when available memory falls below the
reserve; shared pages can be double-counted and sampling can miss short peaks.

## Start a new run

From the repository root:

```bash
python3 scripts/run_evaluation.py init \
  --out /absolute/path/to/runs/experiment-01 \
  --config config/evaluation-isca.json \
  --oss-cad-bin /absolute/path/to/oss-cad-suite/bin \
  --tool-dir /absolute/path/to/pinned-cvc5/bin
```

`init` only inventories inputs and tools. It does not start formal work. Select
one design with `--design tiny-tpu`; repeat `--design` for several. Omit it for
all configured designs. The output directory must be new. Tool directories are
explicit so that, for example, OSS CAD Suite's cvc5 wrapper cannot silently
replace the cvc5 used for generation.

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
classification, not an arbitrary outer command deadline. Changing budgets after
initialization requires a new run and produces new Job identities.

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
