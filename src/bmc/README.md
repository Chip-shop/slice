# Optional incremental SMT checking backend

| Files | Responsibility |
|---|---|
| [BoundedSearch.cpp](BoundedSearch.cpp) / [BoundedSearch.h](BoundedSearch.h) | Bounded search with counterexample completion and context refinement. |
| [CMakeLists.txt](CMakeLists.txt) | Build the backend and its dedicated regression tests. |
| [ModuleContext.cpp](ModuleContext.cpp) / [ModuleContext.h](ModuleContext.h) | Construct and validate a relaxed module context. |
| [RunTask.cpp](RunTask.cpp) / [RunTask.h](RunTask.h) | Execute a task using the selected backend. |
| [SbyConfig.cpp](SbyConfig.cpp) / [SbyConfig.h](SbyConfig.h) | Read SBY settings used by task execution. |
| [SmtDesignModel.cpp](SmtDesignModel.cpp) / [SmtDesignModel.h](SmtDesignModel.h) | Read the Yosys SMT model and its hierarchy metadata. |
| [SmtExpression.cpp](SmtExpression.cpp) / [SmtExpression.h](SmtExpression.h) | Parse and inspect SMT-LIB expressions. |
| [SolverSession.cpp](SolverSession.cpp) / [SolverSession.h](SolverSession.h) | Manage incremental external SMT solver sessions. |
| [TaskBackend.cpp](TaskBackend.cpp) / [TaskBackend.h](TaskBackend.h) | Prepare/select the SBY or incremental backend. |
| [TaskContext.cpp](TaskContext.cpp) / [TaskContext.h](TaskContext.h) | Select and prepare module contexts. |
| [TaskIO.cpp](TaskIO.cpp) / [TaskIO.h](TaskIO.h) | Handle task files and immutable input records. |
| [TaskProcess.cpp](TaskProcess.cpp) / [TaskProcess.h](TaskProcess.h) | Launch task subprocesses and record their status. |
| [TaskReport.cpp](TaskReport.cpp) / [TaskReport.h](TaskReport.h) | Write the task outcome and measurements. |
| [TaskSpec.cpp](TaskSpec.cpp) / [TaskSpec.h](TaskSpec.h) | Read the task's properties and observation set. |
| [TaskSupervisor.cpp](TaskSupervisor.cpp) | Supervise task workers and their resources. |
| [TaskWorker.cpp](TaskWorker.cpp) | Run individual checks inside an owned worker. |
| [VerificationTask.cpp](VerificationTask.cpp) / [VerificationTask.h](VerificationTask.h) | Define task options, ownership and dispatch. |
| [main.cpp](main.cpp) | Entry point for the standalone veval-fast-refute helper. |

# Native checker and module-context driver

This is the C++17 bounded kernel and task driver in `src/bmc/`.
It searches a relaxed module context, completes candidate counterexamples under
the original model and assertion, and restores omitted context when completion
is infeasible. New implementation and tests are C++; the installed SBY/Yosys
tools still provide model preparation and differential checks.

The current path is:

```text
RTL + one property
  -> SBY preparation using Yosys, with hierarchy retained
  -> Yosys SMT2 model
  -> veval-fast-refute: bounded search, completion and refinement
  -> incremental Z3 or cvc5 sessions
  -> fresh-session original-model witness check for a refutation
```

EBMC is not linked or called by this kernel. The C++ task commands below accept
SBY input and route `[engines] fast_refute` to this executable, or `smtbmc` to
stock SBY checking and induction. Running `scripts/sby_dev.sh` directly with
`fast_refute` still selects the older Python prototype. Use the C++ entry for
the native engine. The standalone helper remains optional; `veval lower` does not run it.

The module-landing study below also checks **actual isolated ConsFlow products**.
Those experiments use `--seed . --strategy direct` on each product's complete
module model; they do not equate a manual partial-SMT seed with a transported
property landing.

## Method and checking algorithms

The project's module-level method is independent of BMC, k-induction and PDR.
It chooses a tractable legal module problem, transports the property and its
environment, and determines how a local result relates to the original task.
A checking backend solves the resulting obligation. Fast refutation and fast
proof describe desired outcomes of applying the method with a backend; they
do not designate two mutually exclusive methods or require a new proof algorithm.

The intended flow is: original model/property -> module-level obligation ->
selected checking backend -> result attribution, confirmation or refinement.
The method must remain active with both bounded and unbounded backends.
Requests to a backend must describe the model, assertion, initialization and
assumptions, rather than requiring every backend to consume partial SMT text.
The current SMT implementation is one realization of the method; it does not
rule out preparing an AIG for a PDR backend.

| Backend | Local evidence | Method-level handling |
| --- | --- | --- |
| BMC | A reachable counterexample or bounded-clean result at a stated depth | Confirm a candidate against the original task; preserve the depth of a bounded conclusion. |
| k-induction | An unbounded proof, a basecase counterexample, or an inconclusive induction attempt | Transfer a proof only through a justified property/environment correspondence; an induction-step failure alone is not a reachable counterexample. |
| PDR | An unbounded proof or a reachable counterexample, when the run completes | Apply the same proof-transfer or counterexample-confirmation obligations; accept evidence through the PDR backend's own result contract. |

A local proof can close the original task when its transport/abstraction
relation justifies that implication. Module-contract reuse is one possible
extension, not a prerequisite for all proof acceleration. Timeout or unknown
from any backend remains inconclusive. Each result must retain its scope,
assumptions, bounds where relevant and evidence before the method interprets it.

In SBY, `mode` specifies the checking objective and `[engines]` selects the
backend: `mode prove` supports both SMTBMC induction and `abc pdr`
([SBY reference](https://yosyshq.readthedocs.io/projects/sby/en/latest/reference.html#engines-section)).
The module method belongs around those selections; `prove` must not mean
bypassing the method to run a full-model baseline.

**Current implementation boundary:** `--context INSTANCE` activates module
context construction, backend execution and result attribution with an ordinary
`smtbmc` engine in either `mode bmc` or `mode prove`. Omitting that option runs
the supplied SMTBMC task directly, providing a baseline. `[engines] fast_refute`
still names the older combined native bounded-search/refinement prototype.
The new adapter demonstrates proof transfer for checked SMT relaxations; it is
not automatic ConsFlow transport or landing selection. Its proof receipts are
specific to SMTBMC induction. PDR is not connected to this runner.

## The ConsFlow scheme in the .sby task (2026-10-21)

ConsFlow is not an engine. It is the scheme that decides which cut of the
design the property is checked on and what a result on that cut means for the
original task. It is therefore written in `[options]`, beside `mode`, and the
`[engines]` line stays the user's backend choice:

```ini
[options]
mode prove                 ; or bmc, with SBY's meaning
consflow on
consflow_context dut/u_pe  ; the kept module, as an instance path; `.' keeps everything
depth 8

[engines]
smtbmc z3                  ; or abc pdr (mode prove) / abc bmc3 (mode bmc)
```

The driver reads the `consflow*` keys itself and hands stock SBY a copy of the
task without them; the task file is otherwise an ordinary `.sby`. Task and tag
prefixes on these keys are expanded by SBY itself (`sby --dumpcfg TASK`), so
they mean what they mean to SBY; later lines override earlier ones.
`consflow off` runs the stock task. Running with `--context` at the same time
is refused. Engine arguments that add constraints or change what is checked
(`--smtc`, `--assume-skipped`, extra abc arguments) are refused, because the
original-model confirmation would not see them; `-- --noincr` is the only
extra smtbmc argument accepted.

The cut is made at the RTLIL level by the Yosys pass `consflow_context`
(`src/yosys/ModuleContextPass.cpp`, built as `build/consflow_context.so`; override
the location with `consflow_plugin FILE` or `CONSFLOW_CONTEXT_PLUGIN`). The
driver appends `plugin -i` and `consflow_context -keep PATH -report FILE` to
the resolved `[script]`, after the user's `prep -top` and before SBY's own
model generation, so smt2, btor and aig backends all consume the cut design.
The pass:

- walks the instance path from the top; every component must be a cell whose
  type is a module of the design, so the kept module has its elaborated
  parameters, never standalone defaults;
- keeps the named module whole, and requires every module above it to be used
  exactly once in the design;
- requires exactly one assertion instance in the whole hierarchy, counted per
  instance path so that a module used twice asserts twice, above or inside the
  kept instance; an assertion in an instance the cut would remove, and cover,
  live or fair anywhere, are refused (the cut would otherwise delete properties
  the stock task checks);
- keeps the property's input cone (A, EN, TRG, ARGS back through drivers) up to
  the path cell, so monitor registers such as `$past` stay; a kept memory read
  port keeps the memory's write and init ports, since unpacked write ports have
  no output wires and dropping them would freeze the memory, a restriction
  rather than a relaxation;
- keeps each assumption whose cone crosses no instance off the path, together
  with that cone; drops the others and says why;
- hands every other cell above the kept instance to Yosys `cutpoint`: the cell
  is removed and its outputs are driven by `$anyseq`. Instances off the path are
  freed the same way;
- deletes modules no longer reachable from the top and writes a JSON report of
  every decision (`<workdir>/model/consflow-context.json`).

Every step only frees inputs or drops assumptions, so each behaviour of the
original design remains a behaviour of the cut design. Consequently:

- SBY `PASS` in `mode prove` is `proved` for the original SBY task (smtbmc
  needs both the basecase and induction receipts; an `abc pdr` PASS is a
  completed unbounded proof). No inclusion query is needed.
- SBY `PASS` in `mode bmc` is `bounded-clean` at the requested depth.
- SBY `FAIL` is a candidate. The driver prepares the untouched original model
  once (SBY `mode prep`, `smt2_nomem`) and runs the native bounded check on it
  with a fresh-session witness check, at least as deep as the candidate trace;
  only a confirmed witness is `refuted`, and that trace describes the original.
  SBY's own trace files from the cut design remain in the round directory and
  describe the cut design, not the original. A failure found at `.` by the
  stock engine goes through the same check: `original_witness_checked` is true
  only when the native check confirmed it, and `refutation_evidence` says
  `original-model-native-witness` or `stock-engine-trace`.
- Otherwise the context grows to the enclosing module and the round repeats;
  at `.` the stock task runs. `method.json` records every round, its cut
  report, SBY status, verdict and original-model validation; `method` is
  `module-context-rtlil` and `abstraction` is `cut-by-construction`.

Every run ends with `report.txt` in its output directory, a plain-text
account of the result: the verdict and its reason, the task, mode and engine,
the property by instance path, the method with every round (kept module, SBY
status, verdict, original-model check), whether the proof transferred and
whether an independent witness check ran, resources, and the evidence paths.
`show DIRECTORY` prints the same text. `result.json` keeps the same facts for
programs and the report is derived from it, so the two cannot disagree.

Which module to start from, and how to grow, are deliberately not decided
here: the start is the `consflow_context` value and the growth is one parent
per round. Automatic selection from veval transport landings and the policy
study belong to later work.

Measured on the sourced accumulator corpus (`test/bmc/tasks/consflow.sby`,
single runs, 64-core host): `prove_pe` smtbmc proved at `dut/u_pe` in 1.54 s;
`prove_pe_pdr` abc pdr proved at `dut/u_pe` in 1.29 s; `bmc_pe` bounded-clean;
`refute_pe` and `refute_pe_pdr` refuted with confirmed original witnesses in
1.74 s and 2.42 s; `prove_sink` started at `dut/u_sink`, where the freed `u_pe`
gave a spurious failure that original BMC classified bounded-clean, then proved
at `dut` in 2.69 s; `prove_root` (`.`) ran the stock task. The pass has its own
known-answer check, `test/tools/module_context_check.sh` (CTest `module_context`,
34 checks), and the opt-in `fast_refute_task` test covers the driver cases.
Evidence: `experiment/consflow-sby-context-20261021/`. No chip-scale run.

The 2026-10-21 review (`experiment/consflow-review-20261021/summary.json`)
reproduced five defects in the first version, all fixed and now covered by
`test/bmc/tasks/consflow_review.sby` and the pass check: cut memory
write ports proved a refuted property; an assertion inside an instance off the
path was deleted silently; `--smtc` constraints were not carried into the
original-model confirmation; a tag-prefixed `consflow on` was ignored; and a
refutation at `.` claimed a witness check that never ran. The second review
(`experiment/consflow-review2-20261021/summary.json`) found that assertions were
counted per module definition, so one of two instances of the same monitor
could be cut and the task proved; they are now counted per instance path
(`test/tools/fast_refute_shared_monitor.sv`). The third review found that
`selection.json` named the property's module type as `property_instance`; it
now carries the instance path, the module type sits in `property_module`, and
each round checks that the pass report describes the requested cut (same
`keep`, property above or inside it by instance path).

## SBY task interface (2026-10-21)

Use a normal `.sby` file as the input. There is no separate JSON task format.
The current runner exposes the combined native bounded prototype as
`fast_refute`, and SBY's original engine and options as `smtbmc`, including
induction in `mode prove`. The independent `--context` option applies the
module-context method through SMTBMC in both modes. Further backend adapters
and automatic module-obligation selection remain unfinished.

From the repository root, after building:

```bash
fr_tool="$PWD/experiment/fast-refute/build/veval-fast-refute"

"$fr_tool" tasks test/bmc/tasks/accumulator.sby
"$fr_tool" check test/bmc/tasks/accumulator.sby refute
"$fr_tool" run test/bmc/tasks/accumulator.sby refute \
  -d experiment/accumulator-refute
"$fr_tool" run test/bmc/tasks/accumulator.sby prove \
  -d experiment/accumulator-proof
"$fr_tool" run test/bmc/tasks/accumulator.sby prove \
  --context dut/u_pe -d experiment/accumulator-context-proof
"$fr_tool" show experiment/accumulator-proof
```

The checked-in example uses the unchanged PLENA accumulator unit harness. Its
`refute` task selects the existing false stream property, `bounded` selects
the clear-priority property for BMC, and `prove` uses induction on that same
clear-priority property. `stock_refute` runs the stream case with stock SMTBMC.
All design and property selection stays in ordinary SBY tasks and scripts:

```ini
[options]
mode bmc
depth 8

[engines]
fast_refute --seed dut/u_pe --strategy core z3
```

For induction, use `mode prove` and `smtbmc z3`. Existing SMTBMC flags, including
`--nomem` and solver arguments after `--`, remain SBY's responsibility. The
interface currently accepts the `fast_refute` and `smtbmc` engines and the
`bmc`/`prove` modes. It does not implement cover/live or arbitrary engine
portfolios. A native engine must be the only engine and use `mode bmc`.

### Module contexts in both checking modes

Keep the same `.sby` engine and property; add `--context INSTANCE` to `run`.
This is an explicit starting context in the elaborated instance hierarchy,
not a request to find the smallest module. The current expansion policy
restores the enclosing module context after an inconclusive local result.
At `.` all constraint groups are restored. `check --context ...` validates
configuration support; existence of the instance is checked after elaboration
during `run`.

The C++ adapter changes only the top `_i`, `_u`, `_t`, `_h` predicate bodies
of SBY's hierarchical SMT export. It retains selected positive conjuncts,
mandatory constraints and the original property. Other definitions, state
sorts, metadata and instance parameters are preserved. Before invoking
SMTBMC, Z3 checks full-partition reconstruction and original-to-context
inclusion for each of the four predicates: eight UNSAT queries. References
to those top aggregates from other definitions are rejected, so replacing
them cannot silently change a retained assertion or accessor.

- A passed basecase and successful unbounded induction, together with the
  checked inclusion, establish `proved` for the original **SBY task**.
- A successful bounded check establishes only `bounded-clean` at its depth.
- An abstract basecase failure triggers independent BMC of the untouched
  original SMT model, using the native checker and a fresh witness check.
  Only that confirmed witness establishes `refuted`. This can find a different
  witness; it is not exact replay of the abstract candidate.
- An unconfirmed candidate or inconclusive induction attempt enlarges the
  context. Inconclusive checking at the root remains `unknown`. Neither an
  induction-only run nor a basecase-only run can establish `proved`.

`method.json` and `result.json`'s `method_evidence` retain the contexts and
rounds. Each round keeps SBY logs, abstract traces and separate basecase/
induction relation checks under `context/`. An intermediate SBY `FAIL` is a
local candidate, not the final task verdict. `original-result.json`, when
present, carries original-model validation and its checked witness. The final
method verdict determines the outer `expect` exit status.

This first adapter requires one assertion, one SMTBMC engine, explicit `z3`
or `cvc5`, and the native importer's Boolean/bit-vector single-clock encoding.
Z3 is also required for inclusion and original-model validation. `--noincr`
is supported after the engine's `--`; unsupported extra options, external
SMTC assumptions, nonzero `skip`/`append`, arrays and alternate state encodings
are refused. Abstract traces currently require `vcd on` (the default),
`vcd_sim off` and `fst off`; SBY's RTL simulation converter would otherwise
interpret an abstract candidate against the unrelaxed RTL too early.
`SMTBMC`, if set, names one executable for this adapter.

Every round and confirmation shares the original task's total resource budget.
The current implementation prepares each round through SBY and starts fresh
SMTBMC processes. It does not yet share proof solver state or avoid repeated
preparation, and a smaller active constraint set is not a speedup claim.

SBY itself expands tasks, tags and configuration code and stages `[files]` and
`[file]` contents through `--setup`. **Relative `[files]` paths follow the
caller's current directory, just as in SBY**, not the configuration file's
parent. Normal exported environment variables remain available. Filename
renaming, task-specific macros and the Yosys script retain their SBY semantics.
The driver reads SBY's resolved configuration and engine metadata; it does not
implement another source-config parser. The stock engine's resolved config is
run unchanged. For the native engine only, the staged config is changed to
SBY preparation mode, exporting `smt2_nomem`; the original resolved config is
retained separately. Memory mapping does not substitute a separately
synthesized child for the elaborated design.

One invocation checks one task. An omitted task selects the only default task,
or the unnamed task when no `[tasks]` section exists. When several defaults
exist, select one explicitly; `tasks` lists names. `check` validates SBY setup,
source staging and the interface's supported configuration without launching
Yosys or a solver. RTL/property elaboration and stock engine argument checking
happen during `run`. No automatic transport or landing selection is hidden in
this entry: a generated ConsFlow formal harness can be referenced from the
usual `[files]` and `[script]` sections. The earlier JSON transport interface
has been removed; the existing transport and wrapper tools remain available.

`--out` is an alias for `-d`. Omitting it allocates a new directory under
`experiment/sby-interface/`; existing directories are never overwritten.
The terminal shows phases, native search/refinement/witness queries or SBY
proof progress, plus time and memory every five seconds. `show` reads the
saved result or current phase. JSON is used only for generated receipts.

All SBY setup, Yosys and solver processes share a systemd cgroup. Defaults and
maximums are 64,000,000,000 aggregate bytes, no swap and 1190 seconds, plus a
5-second cleanup grace. Use `--memory-limit BYTES` and `--time-limit SECONDS`
for smaller limits; the `.sby` `timeout` additionally caps the task from worker
startup. The shared experiment lock serializes runs with the existing bounded
FM helpers. Ctrl-C stops the cgroup and confirms descendant cleanup. This also
covers children that detach into another process session.

Results describe the model/assertions prepared by **this SBY task**, under its
assumptions. They are not automatically a chip-level result for an original
ConsFlow property. Native refutations require fresh-session checking against
the complete original SMT model. Native bounded success is `bounded-clean`;
assumption consistency remains unchecked. Stock SMTBMC refutations retain the
original-model BMC log and Yosys witness; the direct stock path does not add a second
independent replay of stock traces. For the current SMTBMC adapter, `proved`
requires both passed basecase and successful induction receipts. A
basecase-only or induction-only SBY `PASS`
is reported as `unknown`, with the original SBY status retained.

SBY's `expect` controls completed-run exit codes independently of the verdict:
`expect fail` permits exit 0 for a refuted property, but never turns it into a
proof. An unexpected PASS/FAIL/UNKNOWN returns SBY's 1/2/4 respectively.
Execution errors return 1, timeouts 124, and cancellation 128 plus the signal;
these have no property verdict. Results include `backend`, `sby_status`,
`exit_code`, the selected task and aggregate resource receipts.

The native kernel still requires one safety assertion and its supported
Boolean/bit-vector model encoding. It rejects unsupported options such as
SMTC constraints, nonzero `skip`/`append`, multiclock and FST rather than
ignoring them. Native traces remain `native-result.json`; explicit `vcd on`
is unsupported (omit it or set `vcd off`). The stock engine retains its normal
VCD/Yosys-witness outputs. Native engine flags mirror the prepared-SMT CLI;
`--dumpsmt2` writes the query log. With no seed/solver options, the native engine
uses the full root context (`.`) and Z3. Explicit seeds select search context;
they do not stand for a transported ConsFlow landing.

Each output retains `input.sby`, `resolved.sby`, the SBY work directory, logs,
progress, the effective task, result and resources. `inputs.sha256` checks the
original `.sby` and staged source files before/after verification. Arbitrary
external files opened by the Yosys script are not recursively inventoried.
SBY runs from a fixed relative workdir after an argv-level directory change,
so an output directory containing spaces does not corrupt its shell commands.

Dependencies: Linux with a systemd user manager, `jq`, GNU coreutils and the
existing OSS CAD Suite (`OSS_CAD_BIN` defaults to
`$HOME/.local/oss-cad-suite/bin`). This entry no longer needs a ConsFlow build
for an already prepared SBY task. No Python sources were changed.

The sourced interface regression is `fast_refute_task`, opt-in with
`-DFAST_REFUTE_TASK_TESTS=ON`. It checks both engines, proof/result separation,
tasks/tags, renamed/embedded files, environment expansion, paths with spaces,
resource limits and timeout/cancellation cleanup. Run it separately from other
FM tests: `ctest --test-dir <build> -R '^fast_refute_task$' --output-on-failure`.
The prepared-SMT CLI remains available and compatible.

The earlier SBY-input acceptance passed 29 interface checks, including 25 supervised tasks;
the original 75 native CLI fault paths also pass. Final task peak memory is
78,757,888 bytes; the longest task, including timeout cleanup, takes 6.275 s.
Every final task cgroup is empty or gone and the shared lock is free. Evidence:
`experiment/sby-interface-20261021/acceptance-final-4038457/`,
`resource-audit.json` and `legacy-cli/`. Only existing unit hardware/properties
were used; no chip-scale run or Python edit was made.

With the module-context proof path, **46 interface checks pass across 42
supervised tasks**, including a proof before restoring full context, refinement
to proof, confirmed refutations in both modes, partial-proof UNKNOWN,
Z3/cvc5/`--noincr`, invalid-input refusal and adapter timeout/cancellation.
Peak aggregate memory across these tasks is 83,750,912 bytes; the longest task
including timeout cleanup takes 7.442 s. Every cgroup is empty or gone.
The three native regression targets also pass: 23 syntax/session checks,
308 bounded runs over the existing 11 sourced tasks, and 75 CLI fault checks.
For each of those 11 models, the serialized context independently satisfies
all four inclusion checks and preserves retained definitions/metadata.

The existing clamped-capacity property proves at context `dut` with 28/35
constraint groups in 1.661 s; its direct SMTBMC baseline takes 1.311 s.
The clear-priority property needs three contexts (`dut/u_pe`, `dut`, `.`),
rejects two abstract failures through original-model bounded checks, and
proves in 3.365 s. These are single-run unit measurements: the proof path
works, while this small comparison shows overhead rather than acceleration.
Evidence: `experiment/context-proof-20261021/summary.json`,
`interface-final-4053121/` and `native-regression/`. Automatic ConsFlow
landing selection, PDR and scaling remain unimplemented or unmeasured.

## Code boundaries

The `fast_refute_tasks` C++ library owns the `.sby` workflow. It links the native
core and remains buildable without EBMC. Its internal headers live in the
`veval::fast_refute::task` namespace; `Task.h` is the executable's entry point.

| Component | Responsibility |
| --- | --- |
| `Task.cpp`, `TaskSpec` | CLI request, output ownership and internal request receipt |
| `SbyConfig` | Inspect SBY's resolved configuration; extract scheme options and prepare derived scripts |
| `TaskWorker` | Ask SBY to expand/stage the task, fingerprint inputs, select a workflow and publish its outcome |
| `TaskBackend` | Native execution and stock backend receipt interpretation; `expect` exit status |
| `TaskContext` | Construct successive contexts, check proof transfer, confirm failures on the original model |
| `TaskRun`, `TaskProcess` | One shared deadline for stages, argv execution, cancellation and progress |
| `TaskSupervisor` | Aggregate cgroup limits, descendant cleanup and resource receipts |
| `TaskReport` | Combine completed receipts and render the saved result |

SBY remains the authority for task/tag expansion and source staging. A backend
answer concerns the model it checked; the context method decides whether that
evidence transfers to the original task. Resource failure or unconfirmed cleanup
withholds the property verdict. The report reads the finalized receipts and
does not decide proof eligibility. Existing `.sby` syntax, engine selection,
result schemas and the direct prepared-SMT interface are preserved.

`fast_refute_task_contracts` checks configuration preservation, backend evidence
requirements and the shared deadline on the sourced accumulator input and
controlled receipt faults. `fast_refute_task` remains opt-in because it needs
the OSS CAD Suite and a systemd user manager; it exercises complete native,
stock, RTLIL-context and SMT-context runs, including resource failure paths.

## Build and run

From the repository root, with a C++17 compiler, CMake 3.16+, GNU/Linux and the
existing OSS CAD Suite available:

```bash
cmake -S src/bmc -B experiment/fast-refute/build -DCMAKE_BUILD_TYPE=Release
cmake --build experiment/fast-refute/build -j4
export PATH="$HOME/.local/oss-cad-suite/bin:$PATH"
ctest --test-dir experiment/fast-refute/build --output-on-failure
```

The standalone build does not require the EBMC archives. The root CMake build
also includes these targets. Tests use `bash scripts/sby_dev.sh`, Yosys,
`yosys-smtbmc`, Z3, cvc5 and GNU `timeout`. Test hardware comes from existing
sourced unit corpora; generated copies, models and logs go under `experiment/`.

`fast_refute_task_contracts` expands configurations with SBY and therefore
requires its runtime: `$SBY_DEV_PYTHON`, or `tabbypy3` in `$OSS_CAD_BIN`
(default `~/.local/oss-cad-suite/bin`). Without that executable CTest reports
an explicit skip. A present runtime lacking `click`, or a failing SBY query,
still fails the test; it is not treated as a missing optional dependency.

Prepare the sourced accumulator example, then run the C++ checker:

```bash
bash scripts/sby_dev.sh -d experiment/fast-refute/example-stream \
  test/bmc/accumulator.sby prepare_stream
experiment/fast-refute/build/veval-fast-refute \
  experiment/fast-refute/example-stream/model/design_smt2.smt2 \
  --seed dut/u_pe --depth 8 --solver z3 \
  --output experiment/fast-refute/example-stream/native-result.json
```

Use a fresh SBY output directory. The `prepare_clear` task prepares the existing
bounded-clean property; `stock_clear` and `stock_stream` run stock SBY BMC for
comparison. Here `stream` is the accumulator property name. Incremental solver
communication is used for both properties.

`--seed` is an instance path separated by `/`; `.` selects the root. It selects
search context, not a separately elaborated module. Parameters and instance
identity come from the original whole-model export.

| Option | Meaning |
| --- | --- |
| `--depth N` | Check frames 0 through N-1. Default 20. |
| `--solver z3` / `cvc5` | Keep an interactive solver process for the search. Default Z3. |
| `--strategy core` | Restore missing constraint groups from an infeasible completion's unsat core. Default. |
| `--strategy ancestor` | Expand to an ancestor's context after infeasibility. |
| `--strategy direct` | Enable the complete partition from the start. |
| `--activation scoped` / `assumptions` | Assert context guards inside the query scope, or supply them via `check-sat-assuming`. Default scoped. |
| `--validation-session shared` / `separate` | Share the local search session with full completion, or lazily create a second persistent session for completion. Default shared; separate avoids loading inactive full-model constraints into local search. |
| `--full-query incremental` / `qfufbv` | Use ordinary checks, or run Z3's `qfufbv` tactic on each full-context query. Partial queries stay incremental. Default incremental; qfufbv requires scoped Z3. |
| `--encoding lazy` / `eager` | Load definitions on demand or at startup. Default lazy. |
| `--projection boundary` / `active` | Fix seed ports/registers, or additionally root/property/active-module signals. Default boundary. |
| `--query-timeout MS` | Solver query limit and host communication deadline per operation. Default 10000; not a whole-task budget. |
| `--dump-smt2 FILE` | Record local search commands. With separate validation, its commands go to `FILE.validation`. Fresh witness checking is not included. |

The CLI flushes progress at model import, search setup, query start/completion,
trace extraction and fresh witness verification. These distinguish frontend or
model-loading delays from a pending solver query. Import/setup/snapshot/witness
durations appear in the log; JSON retains completed query durations and the
complete native elapsed time. A timed-out query may have only a start log entry.

## Depth and context increments

The shared solver contains declarations, time frames and constraints of the
form `group_guard => original_constraint`. Search can extend the time bound or
activate additional module/port-binding groups at the same bound. A newly
restored group is materialized for all existing frames; the next time frame
extends each active group. All definitions remain outside query scopes.

`--activation scoped` asserts positive/negative guards in a temporary scope.
`--activation assumptions` sends the same choices with `check-sat-assuming`.
Both still isolate the current violation and candidate projection with
`push/pop`. Completion temporarily enables the full context. If it is UNSAT,
only original context groups are restored; the candidate projection is removed
before searching again. UNKNOWN never justifies refinement.

With `--validation-session separate`, only groups activated by local search
enter its solver. Full completion owns a second persistent solver, created on
the first candidate. It catches up to the candidate's frame and receives the
same projected values and original failure. Definitions, emitted frame ranges,
query scopes and core labels belong to each session independently. Only the
restored original groups return to the local context. Both sessions are closed
on success, timeout, cancellation or error; original-predicate confirmation and
fresh-session witness checking are unchanged. Direct search needs no second
session. JSON records `validation_session`, the local `loaded_definitions`,
and `validation_loaded_definitions` for the second session (zero if unused).
Per-query definition counts refer to the session serving that query.

`--full-query qfufbv` applies `check-sat-using qfufbv` to full completion,
original confirmation, and local/direct queries once all groups are enabled.
It keeps the solver process, submitted definitions and query scopes, while
running the tactic on each complete current query. Partial local searches
still use ordinary incremental checks. This choice is recorded as `full_query`.
cvc5 and assumptions activation are explicitly refused with this option;
they retain their normal supported incremental modes. Core extraction,
UNKNOWN handling and fresh original-model witness checking are unchanged.

In assumptions mode, Z3 returns the conflicting guards via `get-unsat-core`.
For cvc5 the adapter enables `produce-unsat-assumptions` and calls
`get-unsat-assumptions`: its SMT-LIB named core alone does not report those
guards. Only the required core option is enabled. An empty assumption list
uses ordinary `check-sat` for compatibility.
Real-solver session tests switch positive/negative guards and remove temporary
constraints to check that choices do not leak into later queries.

To try this on the prepared example, add `--activation assumptions` to the
native invocation. JSON records the selected mode as `context_activation`.
The default remains scoped while both choices are measured; incrementality
alone does not establish a speedup.

## Model and result contract

The supported starting scope is single-clock safety with Boolean/bit-vector
signals, Yosys's default uninterpreted state sorts and exactly one elaborated
assertion. The assertion may be below the root. The adapter checks module and
signal metadata, unique identities, predicate signatures and positive child
conjuncts before partitioning. Initial states and environment assumptions come
from the exported model; the checker does not reinterpret source SVA.

Arrays, quantified models, alternative state encodings and solver-option
metadata are rejected. Multiple declared top-level clocks are rejected; this
metadata check does not infer all clock semantics from arbitrary SMT input.
Names that make instance paths ambiguous are rejected. Scalar values currently
support Boolean, binary and hexadecimal solver responses; decimal indexed
bit-vector responses are rejected. There is no memory witness support, liveness
checking or unbounded proof. The corpus below defines the tested semantics;
general signed arithmetic and parameter-width coverage still need expansion.

Abstraction only drops original conjuncts. Each bounded full-model behavior
therefore remains possible in the abstract query. A local SAT result is a
candidate, not a source refutation. Completion requires the original failure
and candidate projection together under the full partition; original aggregate
predicates are then asserted before extracting a source trace.

A refutation must also pass a fresh solver session using the original aggregate
predicates and all recorded port/register values, without partition guards or
the lazy dependency graph. This check shares the model parser and expression
helpers with the search. Development tests additionally replay source-interface
traces through unmodified `yosys-smtbmc`; both paths use the same Yosys frontend.
They do not constitute an independent RTL elaboration.

| JSON `verdict` | Meaning |
| --- | --- |
| `refuted` | A full-model trace violates the original assertion and passed fresh-session checking. |
| `bounded-clean` | No violation was found at any checked frame, under the original assumptions. This is not `proved`. |
| `unknown` | Solver UNKNOWN, timeout or cancellation prevented completion. No candidate trace is published. |
| `error` | Unsupported/malformed input, protocol failure, abnormal exit or unconfirmed cleanup. This is an execution diagnostic, not a property verdict. |

`bounded_clean_frames` counts completed clean frames, including progress retained
on an inconclusive query. `last_frame` is zero-based and is not a count of
completed checks. `trace` is a frame array mapping `instance:signal` to bit
strings, or null. There is no VCD/Yosys witness exporter in the native driver yet.
`witness_checked` and `cleanup_confirmed` describe completed checks.
`assumption_consistency` is explicitly `unchecked`; contradictory assumptions
can make bounded cleanliness vacuous.

The CLI writes JSON atomically. Exit status is 0 for refuted, bounded-clean or
unknown, 1 for errors, and 128+signal on cancellation. Consumers must read the
JSON verdict. `FR` lines report query/refinement progress. CLI `elapsed_ms`
includes native import, search, cleanup and witness checking; it excludes
SBY/Yosys preparation and final JSON publication. Library search timing starts
later, and per-query `solver_ms` covers only that query. Do not compare these
different timing boundaries as if they were equivalent.

## Solver ownership

`SolverSession` owns one Linux process session, uses nonblocking stdin/stdout
transport and drains stderr separately. Host deadlines bound startup, writes
and responses; cancellation is checked while waiting. Normal completion requires
a protocol handshake and exit status 0. Cleanup signals the private session,
escalates to SIGKILL, checks for active descendants and reaps the leader. A
descendant that deliberately creates a different session is outside this
ownership contract. Unconfirmed cleanup is reported as an error.

The session library installs no process-global signal handlers. The CLI installs
its own cancellation handlers. Z3 uses `-smt2 -in`; cvc5 uses `--incremental
--lang smt2`. Depth expansion, completion and refinement reuse this process.
Model definitions are emitted outside temporary query scopes. Query labels are
unique; these rules avoid the Z3 label-redefinition and cvc5 guard-overloading
failures found during multi-round refinement tests.

## Measured M1 evidence

Debug and Release builds pass all three native CTest targets. These are small
unit tests, not a scaling or end-to-end speedup result.

| Check | Measured coverage |
| --- | --- |
| Syntax and solver sessions | 22 checks, including real startup/exit faults, blocked I/O, cancellation, a stubborn descendant that changes process group, and query isolation on both Z3/cvc5. |
| Native/stock outcomes | 132 runs: 11 tasks under six configurations and two activation modes, with Z3/cvc5, core/ancestor/direct, lazy/eager and boundary/active comparisons. Five tasks are bounded-clean; six are refuted. |
| Partition reconstruction | Initial and transition equivalence for all 11 models. |
| Witnesses | 12 source-interface SMTBMC replays (six per activation mode); 24 malformed or infeasible witnesses rejected. |
| State and assumption semantics | 15 checks covering initialization, unconstrained registers, reset, hold behavior, `$past` alignment and SBY `assume_early` on/off. |
| Import boundaries | 13 invalid/unsupported imports rejected, plus cancellation during model import. |
| BMC bounds | Three stream depth boundaries in both activation modes agree with stock SMTBMC (six native checks). |
| CLI faults | 24 paths (12 per mode), including UNKNOWN/stall during local search, completion and confirmation; protocol/exit faults, SIGTERM, missing solver and invalid seed. No live or retained solver children remain. |

The 11 tasks extend nine existing cases with an assumption-timing variant and a
nested-property variant. They are not 11 unrelated hardware designs. Existing
RTL and source properties were not edited. The corpus copies from
`derived_premise_unit.sv`, `sby_unit_design.v` and `sby_paths_design.v`; its
monitor encodings correspond to the existing sourced properties.

Release evidence from 2026-10-19 is retained in
`experiment/fast-refute-native-corpus-1946896/` and
`experiment/fast-refute-native-cli-1950877/`, with the CTest transcripts in
`experiment/fast-refute-incremental/release-tests.log` and `debug-tests.log`.
An AddressSanitizer configuration could not link because this environment lacks
the GCC ASan runtime; no sanitizer pass is claimed.

The explicit unit timing experiment is separate from CTest:

```bash
experiment/fast-refute/build/compare_fast_refute "$PWD" \
  experiment/fast-refute-native-corpus-1946896/models.tsv \
  experiment/fast-refute-incremental/comparison
```

Use the `models.tsv` from a completed native corpus run in your environment.
The harness selects `clamped`, `tied`, `loose` and `stream`, runs depths 8/32
with both solvers, and compares direct/core search under both activation modes.
Each configuration has one warmup and five measured runs; the four
strategy/activation combinations rotate order each round. `native_ms` includes
model import, solver startup, search, cleanup and fresh-session witness checks.
It excludes frontend preparation, input file reading and result publication.
The comparison's direct mode is this kernel with all groups enabled, not a
timing measurement of stock SMTBMC. Early refutations stop before reaching the
configured depth. Raw rows, per-run JSON and median/min/max summaries are kept
in the printed output directory; memory use is not measured.

The tested solver versions are Z3 4.15.1 and OSS CAD Suite's cvc5
1.0.1-dev.2.77d0bec48. These measurements and protocol observations refer to
those installed builds, not a claim about every solver release.

The final comparison at
`experiment/fast-refute-incremental/comparison-1951383/` completed 320 measured
runs and 64 warmups with the expected result and confirmed cleanup on every
run. Every reported refutation passed witness checking. Z3 median native time
at maximum depth 32, in milliseconds:

| Task | Direct, scoped | Core, scoped | Core, assumptions |
| --- | ---: | ---: | ---: |
| clamped | 46.109 | 31.501 | 29.775 |
| tied | 35.115 | 29.042 | 27.339 |
| loose | 28.327 | 29.329 | 29.394 |
| stream | 27.723 | 29.348 | 29.141 |

`clamped` and `tied` reach the full bound after one and two context refinements.
`loose` and `stream` refute early, so the maximum depth is not reached. Their
completion/refinement overhead offsets the benefit of a small initial query.
For cvc5 at depth 32, core/scoped versus core/assumptions takes 254.056 versus
274.181 ms on `clamped`, and 225.277 versus 251.011 ms on `tied`. The final
minimal core-option configuration did not remove that tradeoff. The earlier
cohort with both cvc5 core options is retained at `comparison-1943856/`.

These results support keeping both activation modes for investigation while
retaining the scoped default. They do not establish that assumptions are always
faster or that hierarchical search improves every task. All times include the
same native phases; raw rows and ranges are in the comparison directory.

This establishes a native M1 baseline. Broader semantic coverage and review are
still needed before closing M1. Automatic property/seed selection, full task
integration, performance policies and unbounded proof remain in the later
[development stages](../../third_party/sby/DEVELOPMENT.md).

## Authorized PLENA scale pilot (2026-10-19)

The user requested PLENA after the millisecond-scale unit measurements. This
pilot is separate from CTest and the frozen experiment campaign. Evidence,
configs, input hashes, monitor wrappers, logs and results are retained in
`experiment/fast-refute-plena-20261019/`. No RTL or source property was edited.

First attempted `PLENA_full`'s `plena_spec.rst_instr_c` with its archived monitor and all 24
source environment assumptions. The current chip netlist/package match the
archived input hashes. There are 3941 source module definitions; Yosys coarse
preparation reports 159455 cells and 1149741 wire bits. Base generation took
about 190 s. The 300 s SBY budget expired in the following hierarchical
`FORMALFF` pass, before SMT export or any solver query (external wall 302.80 s,
maximum single-process RSS 6099804 KiB). This is a frontend timeout, not a BMC
timeout. The initial default-memory-map probe is feasibility evidence only.
The historical 602.51 s root replay also timed out in frontend processing, so
neither timeout is a solver-speed baseline.

The user then extended the full-root frontend budget. Replaying the saved base
RTLIL with an additional 1800 s limit terminated after **110.50 s** with SIGABRT
in `formalff -setundef -clk2ff -ff2anyinit -hierarchy`:
`std::out_of_range: dict::at()`. Peak single-process RSS was 4624156 KiB.
This time excludes the original approximately 190 s base generation. A separate
canonical SBY `make_model smt2_nomem` control, with no early `memory_map`, also
failed in the preparation-stage FORMALFF pass: **164.79 s** from the original
inputs, 4847264 KiB peak RSS, SBY exit 16 / Yosys SIGABRT. Its 1500 s budget was
not exhausted, and it had not reached `memory_map -formal`. Both runs retain
the same property, wrapper and all 24 source assumptions. Neither emitted SMT
or started a solver. Evidence is in `full-extended/` and `full-formal-map/`
under the pilot directory.

The retained base RTLIL files quantify the expansion before the failing pass:

| Stored RTLIL contents | Before explicit memory mapping | After early default memory mapping |
| --- | ---: | ---: |
| File bytes | 55283546 (52.7 MiB) | 768720378 (733.1 MiB) |
| Module definitions | 3909 | 3909 |
| Cells, including hierarchy instances | 163363 | 2102472 |
| Wire bits | 1149741 | 6474499 |
| `$mem_v2` cells | 38 | 0 |

These are sums over stored module definitions, not recursively expanded
hierarchy totals; the earlier 159455-cell Yosys statistic excludes the 3908
hierarchy instance cells. After mapping, 1079255 cells are `$and` and 921690
are `$mux`. The matrix SRAM's 32 `subsram` modules account for 1800288 cells,
85.6% of the stored total. This explains the representation expansion without
establishing the cause of the frontend exception. An isolated C++ exception
trace over the smaller checkpoint reproduces the exception in
`PropagateWorker::PropagateWorker`, during hierarchical clock propagation
(38.29 s, 437412 KiB peak RSS); it is diagnostic evidence, not a model export
or solver result. Installed Yosys remains 0.53+81, commit `c21cd300a`.

A separate diagnostic plugin built from that exact FORMALFF source adds only
a missing-port check and a distinct pass name. It stops at the `fp_casting`
instance below
`plena.vector_machine_init.element_unit.parallel_vec_alu[0].vec_alu_inst.scalar_fp_reciprocal_init.fp_cp_reciprocal_inst`:
the propagated `clk` port is absent. The unchanged chip netlist at
`benchmark/PLENA_full/netlist/design.v:667252` connects only `data_in` and
`data_out`; the child declared at line 677490 contains clocked registers.
The matching omission survives into the base RTLIL. This identifies the
trigger of the exception without selecting semantics for the missing clock.
The plugin stops with an explicit error; it does not bypass the check, produce
a model, or modify installed Yosys. Its source, exact diff and measured trace
(37.60 s) are in `full-formal-map/diagnostic/`. Before measuring full-root SMT
or solver costs, the frontend needs a defined handling of this existing input.

The completed comparison uses `PLENA_mcu`'s existing `mcu_spec.mcu_result_held`
boundary property and all six source assumptions. Every one of its 1450 module bodies
and port lists matches the elaborated full-chip netlist; only the extracted
root name differs. The unchanged existing adapter/native monitor compiler
prepares the property; SBY preserves hierarchy and uses `make_model smt2_nomem`
for formal memory mapping. Seed `u_dut/result_buffer` is an existing transport
landing. The entire MCU remains available for completion and witness checks.

Preparation: **32.72 s**, 968432 KiB maximum single-process RSS. The SMT file is
90824559 bytes (86.6 MiB), with 1451 modules/instances including the wrapper,
101747 declarations and 7561 constraint groups. All comparisons below use this
same file, Z3 4.15.1 and depth 5, with the time limits described below.
Native runs use the 30 s limit per query/I/O operation. The installed SMTBMC
maps its `--timeout 30` to Z3's process-wide `-T:30`, not a per-query limit;
that distinct cap was not reached by the completed stock runs. All four use
the same 180 s outer budget. These are **one run per configuration**, not
medians or a general speedup claim.

| Search | Native/driver process wall, excluding shared preparation | Result |
| --- | ---: | --- |
| Stock `yosys-smtbmc -s z3 --noprogress --timeout 30 -t 5` | 25.97 s | refuted at frame 0 |
| Native core, scoped | 24.80 s | refuted; full original-model witness checked |
| Native core, assumptions | 32.58 s | refuted; full original-model witness checked |
| Native direct, scoped | 32.52 s | unknown: first query exceeded communication deadline |

Native wall includes reading/importing the model, solver startup, completion,
confirmation, trace extraction, fresh witness verification, cleanup and JSON
publication. Stock wall includes normal assertion-failure reporting, without
VCD export or a separate witness-check session. Native direct enables all
partition guards; it is a diagnostic control, not a replacement for the stock
baseline. All native runs confirm solver cleanup. GNU time's maximum RSS is
not the sum over the simultaneously running process tree.

Core/scoped imports in 476 ms and starts with 8/7561 groups. Its local SAT query
takes 7.65 ms; full completion takes 8.65 s, original-predicate confirmation
9.30 s, complete visible-trace extraction 0.52 s, and fresh witness verification
3.50 s. The 7.65 ms excludes import, setup, model submission and trace extraction;
it is not end-to-end candidate latency. Assumptions mode's local query takes
12.11 ms but full completion takes 17.35 s. Thus small local queries do not yet
translate into a material complete-result advantage here. The native direct
control also exposes costs associated with the guarded encoding.

Both native witnesses pass the fresh checker over all 8755 visible nets. An
additional unmodified SMTBMC run with the core/scoped root-port/register trace
projection pinned reproduces the same failed assertion (25.94 s). This is a
separate checking path over the same Yosys model, not independent RTL semantics.
The original MCU specification has **no initial-reset assumption**; the failure
is at frame 0, with no context refinements. This pilot therefore exercises large
model handling and completion, not deep temporal incrementality or refinement.

The measurements point to reusable frontend artifacts and completion/checking
costs as the next performance work. Scoped activation remains the default.
M1 remains active; the complete PLENA root has not reached native search.
After adding progress logs, all three Release CTest suites pass in 15.13 s;
the transcript is `experiment/fast-refute-plena-20261019/regression.log`.

## Authorized Coral NPU pilot (2026-10-19)

After the PLENA frontend exception, the user requested Coral NPU. This pilot
uses the existing complete `RvvCore` integer/VLEN128 netlist and the existing
`rvvcore_published_vill_zeroes_vtype` assertion, all 49 ordinary environment
assumptions and the initial-only active-low reset contract. Source RTL/specs
are unchanged. Evidence and reproducible commands are in
`experiment/fast-refute-coral-20261019/`; this is separate from the frozen
campaign. The seed is `u_dut/frontend`, which drives the property's
`config_state` and `config_state_valid` outputs.

The unchanged product adapter requires two-space property-label indentation.
A generated source copy adapts only those label lines and routes the source's
initial-only reset through the existing `premise:` channel. Ordinary property
statements compare byte for byte after label-indent normalization, and the
compiled wrapper's 49 assumption labels match the source. Reset is encoded as
`veval_started || !rstn`, with `veval_started` initially false and true after
the first edge. The direct source-layout refusal is retained under `wrapper/`;
the successful preparation is under `wrapper-normalized/`. No Python source
was changed or added.

Canonical SBY `smt2_nomem` preparation succeeds in **105.66 s**, with
3103652 KiB maximum single-process RSS. It emits **75522710 bytes (72.0 MiB)**
of SMT: 1303 modules/instances including the wrapper, 141615 declarations,
8294 native constraint groups. Final Yosys hierarchy statistics are 69426
cells and 1538132 wire bits. Input and model SHA-256 checks pass.

One sample per search, same SMT/Z3 4.15.1/depth 5, 60 s solver query limits and
300 s outer budgets; native additionally applies a 60 s host I/O deadline:

| Search | Process wall, excluding shared preparation | Result |
| --- | ---: | --- |
| Stock SMTBMC, `--smt2-option :timeout=60000` | 99.94 s | solver returns unknown at frame 1 |
| Native direct, scoped (all 8294 groups from the start) | 87.47 s | unknown at frame 1, no refinement |
| Native core, scoped | 88.10 s | unknown at frame 1 after one refinement |
| Native core, assumptions | 86.99 s | unknown at frame 1 after one refinement |

These are times to an inconclusive result, not a speedup or a depth-5
bounded-clean result. All three native runs establish only frame 0 as bounded
clean, publish no trace, and confirm solver cleanup. No fresh witness check
or stock witness replay is claimed. The completed runs are sequential;
there are no repetition statistics.

The direct control enables all 8294 groups before its first query, with no
candidate projection pinned. Frame 0 is UNSAT in 13.45 ms; the frame-1 query
hits the 60 s host I/O deadline. Peak single-process RSS is 1855092 KiB.
This uses the native guarded encoding, not stock SMTBMC's encoding. Its
failure to complete shows that the timeout also occurs without refinement;
it does not isolate the cause of the difficult query.

Scoped search starts with 49/8294 groups. Frame 0 is UNSAT (5.20 ms), frame 1
has a local SAT candidate (40.65 ms), and full-context completion rejects it
(77.36 ms). Completion pins that candidate's boundary projection: UNSAT
rejects only that candidate, not every counterexample at frame 1. It is a
different query from unconstrained full-model BMC. The core restores four
groups, bringing the active set to 53; the next local frame-1 query hits the
host deadline. Assumptions mode follows
the same refinement pattern: 22.51 ms, 60.66 ms and 2564.78 ms for those three
completed checks. These query timings exclude earlier model submission and
projection extraction. The loaded declaration count grows from 6535 at the
first candidate to 98919 after completion. This exercises depth and context
growth on a large model, while identifying context submission and the query
after refinement as costs to investigate; it does not establish their cause.

The initial stock `--timeout 60` probe hit Z3's process-wide limit in 60.09 s
and is retained as `stock.*`, outside the table. An option-format probe lacking
the leading colon produced a solver syntax error and is retained separately
under `stock-invalid-option/`. The table uses the corrected
`run-stock-query.sh`; its leading colon is required by this installed driver.
`summary.json` links the measured results and exclusions. Scoped activation
remains the default and M1 remains active.

## Coral query diagnosis and separate validation (2026-10-19)

Further investigation retains the actual four-query SMT transcript under
`experiment/fast-refute-coral-20261019/query-study/`. The four restored groups
connect root/frontend reset and two backend `uop_index_remain` inputs. The
final local query has 53 enabled groups but 24887 live assertions: full
completion left 16482 guarded constraints for disabled groups in the session.

A C++ transcript reader reconstructs the final live assertion stack. All
environment constraints and guard choices remain unchanged. Fresh Z3 replay
still returns unknown after 60 s. Removing only implications whose guards are
fixed false gives an equivalent query; dependency pruning then removes only
unreferenced declarations/definitions. One sequential solver sample each:

| Isolated final-query replay | Load through acknowledgement | Check result/time |
| --- | ---: | --- |
| All original live assertions, fresh solver | 26.502 s | unknown / 60.000 s |
| Disabled implications removed; all definitions retained | 21.046 s | SAT / 23.35 ms |
| Same pruning plus unused definitions removed | 140.70 ms | SAT / 27.23 ms |
| All original assertions, fresh one-shot query without `push` | 23.574 s | SAT / 12.831 s |

The host allows 15 s beyond the solver's 60 s limit for these replays, so the
first run records the solver's `canceled` reason rather than a communication
deadline. These measurements isolate inactive-context cost on this formula,
not a specific solver-internal cause. Brief transcript inspection overlaps
the first run; the four solver replays themselves are sequential. Local SAT
is still only a candidate, and these are not complete-refutation speedups.

The fourth control changes only the query scope: it preserves every assertion
and definition but omits the single `push`. It reports 8294 `solve-eqs`
eliminations, versus none in the timed-out scoped replay. Query organization
therefore affects preprocessing on this sample as well as retained-model size.
This is consistent with the distinctions described in the
[Z3 internals discussion of incrementality](https://z3prover.github.io/papers/z3internals.html);
it is not evidence that incremental solving is generally inferior.

The corresponding full-model stock control, adding only `--noincr` to the
original depth-5 Z3 command, **refutes the assertion at frame 1 in 93.82 s**
(1329436 KiB peak single-process RSS). This is a conclusive result under the
same 60 s solver-query and 300 s outer budgets; its normal exit status is 1
for BMC failure. The earlier full-model unknown results apply to their
incremental configurations, not to every way of querying this model.

The native `--validation-session separate` option keeps local constraints out
of the full completion session's history and vice versa. On the same Coral
model, Z3, depth 5, 60 s query/I/O and 300 s outer limits, it returns unknown
in **88.28 s**, with 1847072 KiB maximum single-process RSS. The formerly stuck
53-group local query now returns SAT in **15.34 ms**; a second refinement grows
the context to 64 groups and the next local query takes **13.42 ms**. Local
definitions stay at 6584 while validation loads 98919. Two completed validation
queries are UNSAT (75.42/321.26 ms); the third full completion times out at
frame 1. No trace is published and both sessions confirm cleanup. This removes
the observed local bottleneck but does not resolve the property or improve
the time to a conclusive result. Shared mode remains the default control.

A Coral-only experimental copy under `property-projection/` pins only the
existing property's `config_state` and `config_state_valid` outputs instead
of all 39 visible seed signals. Its first refinement restores only the two
reset connections (49 -> 51 groups), with a 15.17 ms next local query, but its
second full completion also times out: unknown at frame 1 in 87.98 s. This
supports investigating projection breadth, without establishing an end-to-end
benefit. The narrow projection is not a new production option; complete trace
extraction, original-predicate confirmation and witness checking are unchanged.

The same separate-session search with installed cvc5 1.0.1-dev.2.77d0bec48
also returns unknown (71.33 s, 1008608 KiB peak single-process RSS). Its local
frame-1 query is SAT in 1174.76 ms, but it hits the host communication deadline
while preparing/submitting the first full validation, before a validation
`query-start` entry. This is not a measured validation-solving timeout. Cleanup
is confirmed; switching this backend alone does not resolve the case.

Release's three CTest suites pass in 25.72 s: 264 native configuration runs
over the existing 11 sourced tasks, 24 stock SMTBMC witness replays, 48 rejected
bad witnesses and the existing semantic/import/depth checks. Expanded CLI
fault tests pass separately in 8.96 s: 50 paths, including timeout/UNKNOWN in
the second session and cancellation while both sessions are live; no surviving
or retained solver children. Counts overlap and do not expand the RTL corpus.
M1 remains active; staged completion and property-directed projection remain
research directions, not delivered performance claims.

## Confirmed Coral refutation with mixed query modes

The measured fix combines separate local/completion sessions with fresh
full-query preprocessing. The production CLI now accepts:

```bash
experiment/fast-refute-m1/release-build/veval-fast-refute \
  experiment/fast-refute-coral-20261019/prep/model/design_smt2_nomem.smt2 \
  --seed u_dut/frontend --depth 5 --solver z3 --activation scoped \
  --validation-session separate --full-query qfufbv --query-timeout 60000 \
  --output experiment/fast-refute-coral-20261019/query-study/hybrid-scoped.json
```

This acceptance run returns **refuted at frame 1 in 126.07 s**, including
complete trace extraction and **53.62 s** for fresh-session original-model
witness checking. Peak single-process RSS is 2454092 KiB. Local context grows
49 -> 51 -> 60 -> 62 of 8294 groups, with 6579 definitions; its last three SAT
checks take 15.07/13.03/13.09 ms. Full completion rejects three candidates,
then accepts one (1.20/1.19/3.28/19.36 s); original-predicate confirmation is
SAT in 17.63 s. The two-frame witness covers all **10365 visible signals**,
and solver cleanup is confirmed. The experimental precursor reached the same
checked result in 128.10 s; these are development/acceptance samples, not a
statistical performance estimate.

In the native witness, `rstn` changes from 0 to 1, with
`config_state_valid=1` and `config_state=0x20000003` at frame 1. Thus `vill` is
set while the low three bits required to be zero are `011`. The stock
non-incremental witness instead uses `0x20000004`; both violate the existing
assertion after reset release. Stock VCD/SMTC/Yosys-witness export finishes
in 103.04 s, and a fresh `--yw` replay reproduces its failure in 93.85 s.
Witness collection/replay overlap short unit/build work and are validation
receipts, not timing comparisons. All checks share the original Yosys model;
they do not independently establish RTL elaboration or a specification bug.
Input, monitor and model hashes still match.

The stock 93.82 s search excludes the native extra original confirmation and
fresh full-trace verification, so no speedup ratio is claimed. The practical
result is a checked counterexample where the initial incremental configurations
returned unknown. Full completion, confirmation and witness checking remain
the main measured costs. Defaults remain shared/incremental; the two options
above select the measured combination explicitly.

Expanded Release regression passes all three suites in **33.19 s**: 308
configuration runs on the existing 11 tasks, 36 stock witness replays, 72
rejected malformed/infeasible witnesses, 75 CLI fault paths and three explicit
unsupported-query-mode refusals, plus existing semantic/import/depth checks.
Both scoped and assumptions activation remain covered; qfufbv is tested with
scoped Z3 in direct and refined search. Separate SMT transcript files also
replay with unmodified Z3. Exact results and traces are in
`experiment/fast-refute-coral-20261019/query-study/summary.json`. M1 remains active.

## Actual ConsFlow module landings (2026-10-20)

This exploratory Coral study uses the archived full-profile ConsFlow products
and their job identities from `isca-20261011-01`, copied read-only into
`experiment/module-boundary-coral-20261020/inputs/`. Original RTL and source
properties are unchanged; SHA256 checks bind each landing to its archived job.
The elaborated module types come from the original chip netlist. Descendants
are implementation inside that module, not additional invented landing choices.

`rvvcore_published_vill_zeroes_vtype` has two certified product landings:
`RvvCore` and `frontend`. `rvvcore_decode_lcmd_needs_inst` has five: `RvvCore`,
`backend`, `u_decode_de1`, `DECODE_UNIT[0].u_decode_unit`, and `u_ari_decode`.
The study measures these existing choices. It neither requires the smallest
landing nor adds an intermediate full-completion level.

New orchestration is shell/jq. The existing Python SBY adapter runs unchanged
to prepare the selected monitor; the checker remains C++. Each command runs
sequentially through `scripts/experiments/run_bounded_fm.sh`, in a dedicated
systemd user cgroup with **64,000,000,000 bytes aggregate memory**, no swap,
1190 seconds runtime and 5 seconds termination grace. Memory accounting covers
descendants and page cache, not just a solver's RSS. Receipts retain actual
limits, aggregate peak, process status, elapsed time and confirmed cleanup.
This helper requires the local systemd user manager and cgroup memory controller.
Its global experiment lock prevents these FM jobs from overlapping.

The complete local-module check is reproducible as:

```bash
# Use a fresh case directory and the archived job/product recorded in its receipt.
bash scripts/experiments/run_bounded_fm.sh "$case/resource" \
  bash scripts/experiments/module_landing_case.sh "$job" "$products" "$case" 5
```

The case driver checks input hashes, prepares exactly one assertion with all
transported assumptions and derived premises, retains hierarchy in SBY's
`smt2_nomem` export, and runs native direct/scoped Z3 with `qfufbv` and a
120-second per-query limit. Preparation and search share the outer case budget.
Paths to the existing local compiler/plugin builds are explicit in this
Coral-specific experimental driver; it is not a general installed workflow.

For a local counterexample, `project_landing_trace.sh` exports either all module
interface ports or an explicitly selected property-signal projection into SMTC.
It checks that the native local witness was verified and that every requested
port has concrete values of the declared width. The current exporter accepts
simple instance/port names; it is not a general hierarchy-mapping implementation.
Original-model completion uses the cached, unchanged source-property model from
the preceding Coral pilot, including all 49 source assumptions and initial-only
reset. A fresh SMTBMC `--check-witness` run checks the completed Yosys witness.
This uses the original full model directly, without another module landing.

The checked `frontend` result has 29 groups, 1849 SMT definitions and a
460,694-byte SMT file. Its 48 ordinary assumptions are exactly the root's set
minus the unrelated LSU writeback-disjoint assumption; initial reset and the
certified `queue_capacity_i <= 8` premise are also retained. Native search,
confirmation and fresh local witness checking take **0.231 s**, failing at
frame 1. This is a local verdict until original-model completion succeeds.

Both actual product landings use the same native options:

| Landing for `vill_zeroes_vtype` | SMT groups | Wrapper + Yosys preparation | Native search + local witness checks | Total case time | Aggregate peak |
| --- | ---: | ---: | ---: | ---: | ---: |
| `RvvCore` | 8292 | 224.08 s | 172.834 s | 397.16 s | 4.631 GB |
| `frontend` | 29 | 17.20 s | 0.231 s | 17.54 s | 3.213 GB |

Both refute at frame 1. The root has 156933 SMT definitions and a
79,022,933-byte SMT file. Root preparation includes an avoidable 32.18-second
observation pass: the unchanged adapter produces **zero** selected observation
mappings but still processes and rewrites the design. The subsequent Yosys
preparation takes 191.81 s. This overhead must not be attributed to solver
difficulty or module size alone.

Two projections of that same locally checked trace give different outcomes:

| Projection into the original model | Outcome | Wall time | Aggregate peak |
| --- | --- | ---: | ---: |
| All 23 interface ports, both frames | Infeasible at frame 0 (`PREUNSAT`) | 36.62 s | 0.746 GB |
| `rstn`, `config_state_valid`, `config_state`, both frames | Original assertion refuted at frame 1; full VCD/YW exported | 223.92 s | 1.626 GB |
| Fresh original-model YW replay with `--check-witness` | Witness valid (`PASSED`) | 100.37 s | 1.511 GB |

The completed source trace has reset 0 -> 1, valid=1 and
`config_state=0x20000004` at frame 1. The smaller projection guides a newly
completed global trace; it does **not** realize the rejected 23-port assignment.
No original constraint is relaxed. `PREUNSAT` rejects that assignment, not the
property; witness-check `PASSED` validates a counterexample, not the assertion.
The completion timings include assumption checks at both frames and repeated
model loading under stock `--noincr`, so they are not native completion timings.

The second property, `lcmd_needs_inst`, gives a useful comparison of larger and
smaller legal module landings:

| Landing | SMT groups | Wrapper + Yosys preparation | Native depth-5 check | Total case time | Aggregate peak |
| --- | ---: | ---: | ---: | ---: | ---: |
| `RvvCore` | 8302 | 237.53 s | 48.506 s | 286.21 s | 7.452 GB |
| `backend` | 8221 | 261.91 s | 78.701 s | 340.80 s | 5.269 GB |
| `u_decode_de1` | 34 | 35.26 s | 0.447 s | 35.81 s | 3.932 GB |
| `DECODE_UNIT[0].u_decode_unit` | 16 | 32.02 s | 0.240 s | 32.36 s | 3.932 GB |
| `u_ari_decode` | 4 | 23.08 s | 0.121 s | 23.30 s | 3.213 GB |

All listed checks are bounded-clean at frames 0 through 4. Root retains 49
ordinary premises and initial reset; backend retains three ordinary premises
and initial reset; the three smaller landings have no
assumptions, reset contract or derived premises. The large observed cost drop
occurs at backend -> decode. Decode already finishes its native check in less
than half a second; further descent saves fractions of a second in the checker
and several seconds in preparation. This supports investigating a stopping
budget for a tractable landing, while accounting for preparation and full
counterexample validation. It does not establish a universal stopping threshold
or show that the smallest module has no value.

In this single-run comparison root is faster than backend despite being larger.
The environments and encodings differ by legal landing, and timing variation
has not been measured. Do not infer a monotone cost curve or attribute that
difference to a particular solver mechanism.

Stock SMTBMC with `--noincr --presat -t 5` independently checks all five frames
of the three small models, including assumption satisfiability at each frame.
All three return PASSED (bounded-clean), in 3.13/1.32/0.73 s respectively.
The resource guard's descendant-timeout probe returns 124 in about 2 s and
confirms cleanup; argv with solver-style options is retained correctly.
The projection helper rejects an unknown port before writing a constraint file.
Shell syntax checks, input/model hashes and diff checks pass. The unchanged
native kernel regression was not rerun for these orchestration-only changes.

All **13 FM invocations** (seven landing checks, two original-model projection
checks, one witness replay and three stock cross-checks) finished and confirmed
cleanup. Maximum wall time is **397.163201 s** and maximum aggregate memory is
**7,451,717,632 bytes**. Setup-only failed attempts and resource guard probes are
retained separately and excluded from those counts. Detailed results are in
`landing-results.json`, `vill-summary.json`, `vill-environment-audit.json` and
`resource-audit.json` under the study directory, alongside each exact command.

These are single-run, depth-5 exploratory measurements. Bounded-clean results
cover only frames 0 through 4; they are not unbounded proofs. Local speed alone
does not establish an end-to-end speedup, and a counterexample to this
model/property pair does not by itself establish an RTL or specification bug.
The resource guard and experiment helpers are new; the native kernel, source
RTL/properties, active campaign and Python sources are unchanged. M1 and M2
remain incomplete.

## Unbounded proof at actual module landings (2026-10-20)

The follow-up study asks whether `rvvcore_decode_lcmd_needs_inst` can be
completed at decode instead of requiring the smallest legal landing. It uses
the same archived jobs and unchanged original RTL/products as the preceding
study. All three regenerated wrappers and SMT models are byte-identical to
their preceding BMC versions. Evidence is under
`experiment/module-proof-coral-20261020/`.

`module_landing_case.sh` now accepts an optional fifth argument, `prove`.
The default remains the existing native BMC workflow. The proof experiment
uses stock SBY `mode prove`, depth 2, and this engine for every landing:

```text
smtbmc --nomem z3 -- --noincr --smt2-option :timeout=120000
```

SBY runs the basecase and induction obligations concurrently within one
resource cgroup. The basecase checks frames 0 and 1, including assumption
satisfiability; induction succeeds at step 2. Both obligations must pass before
the helper records `proved`. Depth 2 is the induction budget, not a time bound
on the proved property. An unsuccessful induction attempt alone does not
establish a reachable counterexample.

```bash
bash scripts/experiments/run_bounded_fm.sh "$case/resource" \
  bash scripts/experiments/module_landing_case.sh \
  "$job" "$products" "$case" 2 prove

# Reuse the exact exported SMT file, with fresh solver processes.
bash scripts/experiments/run_bounded_fm.sh "$case/cached/resource" \
  bash scripts/experiments/check_cached_landing_proof.sh "$case" "$case/cached"
```

The fresh runs include the unchanged adapter, observation routing where needed,
Yosys preparation and both proof obligations. They are fresh model construction,
not a claim of cold operating-system caches:

| Landing | Verdict | Wrapper preparation | Yosys model preparation, approximate | Whole case | Aggregate peak |
| --- | --- | ---: | ---: | ---: | ---: |
| `RvvCore` | proved | 25.50 s | 119 s | 389.385 s | 4.636 GB |
| `u_decode_de1` | proved | 18.35 s | 6 s | 25.701 s | 3.932 GB |
| `u_ari_decode` | proved | 0.04 s | 16 s | 16.609 s | 3.215 GB |

Yosys stage times come from SBY timestamps rounded to seconds. Whole-case
times use the cgroup's monotonic process timestamps. Root's basecase and
induction take approximately 245 and 48 seconds respectively and overlap.
Preparation costs include different observation paths, so they are not an
isolated measurement of module size.

The cached checks hash-verify the exact model, start fresh solver processes and
run the same two obligations concurrently. These are complete cached checks,
including model loading and assumption checks, not just `check-sat` timings:

| Landing | Cached verdict | Whole cached check | Basecase | Induction |
| --- | --- | ---: | ---: | ---: |
| `RvvCore` | proved | 248.299 s | 248.18 s | 47.82 s |
| `u_decode_de1` | proved | 0.836 s | 0.79 s | 0.15 s |
| `u_ari_decode` | proved | 0.285 s | 0.24 s | 0.08 s |

All six FM invocations satisfy the unchanged aggregate 64 GB memory cap,
zero swap and 1190-second runtime plus 5-second termination grace.
Maximum whole-task wall time is 389.384617 s and maximum reported aggregate
memory peak is 4,635,672,576 bytes. Every guard confirms cleanup. The six
resource receipts, input/model integrity checks and exact commands are retained;
`results.json`, `resource-audit.json` and `summary.json` consolidate them.
Shell syntax and diff checks pass. The native kernel is unchanged, so its
previous regression was not repeated for this shell orchestration change.

`decode-attribution.json` records the existing Tier-1 whole, round-trip-checked
binding route. The decode and root observation mappings resolve to exactly the
same two original leaf symbols, widths and elaborated module identity.
Decode and ari_decode have no assumptions, reset contract or derived premises
to discharge. Their local proofs therefore support the boundary property
through the existing ConsFlow transport/observation contract. The independent
RvvCore proof also succeeds under its original 49 ordinary assumptions and
initial-only reset. This does not certify unrelated properties of decode.

The result establishes that this property can finish at decode; descending
further is a performance choice. Cached decode already gives a final result
in under one second; ari_decode still saves about nine seconds in fresh
preparation plus checking and about half a second in a cached check. It is a
combinational property, so this
single-run comparison does not establish a stopping budget for difficult
sequential properties. These proofs use the existing SBY backend. The C++
kernel remains a bounded checker, and M1/M2 are not completed by this study.

## Using the decode proof as a RvvCore lemma (2026-10-20)

This experiment retains the original RvvCore assertion, all 49 ordinary
environment assumptions and initial reset, and supplies the independently
proved decode property as one additional assumption. Evidence is under
`experiment/decode-lemma-coral-20261020/`.

`decode_lemma_case.sh` is deliberately specific to this Coral property. Before
using the lemma it checks the local basecase/induction proof receipts, absence
of local assumptions and external proof constraints, source/model/wrapper
hashes, the two observation bindings and the unchanged assertion expression.
The mapped local and root properties are the same proposition in this case.
The local proof is independent of the new conditional root check.

The added SMTC file is:

```text
always
assume (or (not [veval_observe_1]) [veval_observe_0])
```

Here the two observations are the original `lcmd_valid` and `inst_valid`
signals. SMTBMC applies an `always` constraint in both basecase and induction.
No assertion is converted to an assumption or removed. Supplying this file
externally permits comparison on an identical SMT model. The fresh experiment
also regenerates the wrapper and model and requires byte identity before
composing proof results.

```bash
bash scripts/experiments/run_bounded_fm.sh "$case/resource" \
  bash scripts/experiments/decode_lemma_case.sh \
  "$decode_proof_case" "$root_proof_case" "$case" cached

# Use another fresh case directory for the full preparation + proof experiment.
bash scripts/experiments/run_bounded_fm.sh "$fresh_case/resource" \
  bash scripts/experiments/decode_lemma_case.sh \
  "$decode_proof_case" "$root_proof_case" "$fresh_case" fresh
```

The existing experiment helpers accept an optional external SMTC file.
With one present, their experimental result is `conditional-proved` only
when both unbounded proof obligations pass. The property-specific driver
records `root_verdict: conditional-proved` and a composed `verdict: proved`,
with a dependency on the independent decode proof and its checked bindings.
This is receipt validation and composition for this case, not a general
proof-term checker or a new native C++ proof algorithm.

Both lemma-assisted root checks pass basecase and induction, with induction
succeeding at step 2. Configuration remains Z3 `--noincr`, depth 2, presat and
120-second per-query timeout. The comparison reuses the preceding no-lemma
controls; each entry is a single run:

| Root workflow | Without lemma | With lemma | Lemma-run aggregate peak |
| --- | ---: | ---: | ---: |
| Cached identical SMT model, fresh solver processes | 248.299 s | 246.719 s | 1.489 GB |
| Full wrapper/model preparation and proof | 389.385 s | 391.446 s | 4.636 GB |

The independent decode proof is reused, so its cost is not included in these
root checks. Its preceding fresh/cached times were 25.701/0.836 seconds.

In the cached lemma check, basecase takes 246.46 s and induction 48.46 s,
running concurrently. The basecase log attributes approximately 71/76 seconds
to the two assumption-consistency phases and 49/50 seconds to the two
assertion-check phases. The fresh experiment takes 25.41 s for its wrapper,
approximately 116 s for Yosys model preparation, and approximately 248/45 s
for the overlapping basecase/induction obligations. The fresh wrapper and
SMT model are byte-identical to the original root control. These are whole
phase durations, including solver/model handling, not isolated solver search
times.

The installed SMT interface's `--noincr` path reopens the solver and resends
the cached SMT statements at every query. The unchanged full model and
environment checks remain part of this experiment even though the root
assertion follows immediately from the added lemma. Neither single-run
comparison shows a substantial reduction; this does not establish a universal
claim about the usefulness of proven lemmas in other configurations.

A small compatibility check reruns the unchanged decode model with no extra
SMTC file: both obligations pass in 0.819415 s and retain the ordinary
`proved` result with an empty constraint hash. All three invocations use the
aggregate 64 GB cap, zero swap, 1190-second runtime and 5-second stop grace.
The maximum whole-task duration is 391.446261 s; maximum aggregate peak is
4,636,188,672 bytes. Every cgroup is gone and the experiment lock is free.
Shell syntax, source/dependency/model hashes, byte-identity and diff checks
pass. `results.json`, `resource-audit.json`, `summary.json` and
`validation.txt` consolidate the evidence. `source-revisions.json` records
the added fresh-model identity guard between the two runs; solver helpers,
options and the lemma are unchanged across them.

For this exact mapped property, the independent local proof and checked
transport contract already justify the boundary result. A useful next
scheduling experiment would reuse that evidence directly and omit the full
root proof. This study implements the conditional-root experiment, not that
scheduler. A different root property would still require its own proof under
the valid lemma and original environment. The C++ kernel remains bounded;
M1/M2 remain incomplete.
