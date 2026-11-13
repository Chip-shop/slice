# veval — a SystemVerilog property evaluator

An elaborator-backed tool for **transporting formal properties across a
SystemVerilog module hierarchy**.

Given a property stated at one module's boundary, `veval` elaborates the design,
reads the real port bindings of each instantiation, and rewrites the property
into the child's namespace — as a renamed automaton, not as rewritten text. The
result is a property the child can be proved against **in isolation**, without
composing the parent.

This is a standalone project. It is not tied to any particular design,
methodology, or downstream consumer.

## Why an elaborator

Doing this at the level of source text does not work on real RTL. Connections
hide behind macros, parameters, generate loops, package types and interface
ports; a text-level analysis has to classify a large fraction of them as
"opaque" and give up.

After elaboration none of that survives. Every port binding is a typed
word-level expression over resolved symbols, and the whole connection map falls
out of the transition system directly:

```
input_regstore_inst.clk            == parent.clk                       # bare wire
input_regstore_inst.data_in_valid  == parent.v_in_valid                # bare wire
input_regstore_inst.data_in        == { v_in[8], …, v_in[0] }[72:0]    # concat + slice
parent.p1_v_in_valid               == input_regstore_inst.data_out_valid   # output, reversed
```

Bare wires transport whole; slices and concatenations transport partially and
can say exactly which bits; signals generated locally in the parent do not
transport at all. Each case is decidable and recorded — there is no "opaque"
bucket.

## Why an automaton

A property is transported as a **Büchi monitor** whose atomic propositions are
word-level expressions over the module's signals. Moving it across an edge
renames those atomic propositions and leaves the automaton structure untouched,
so the transported property accepts the corresponding language by construction
rather than by argument.

Native safety monitors retain every reachable violating run before they can
be used as assumptions. Already deterministic monitors keep their compact
encoding; others use a bitmap subset construction, capped at 4096 source
states. This covers assertions that become assumptions after transport as
well as authored assumptions. `disable iff` resets the entire active set.
Liveness monitors retain their existing encoding and refusal policy.

## Status

Early. What works today:

- vendored EBMC/CBMC builds, with three local SystemVerilog frontend patches
  (CRLF macro continuations, nested-macro argument substitution, `.name`
  implicit port connections) that raise acceptance on the development benchmark
  from 78% to 94% of files
- the connection map is extracted from the elaborated transition system
- bounded proof of the SVA fragment, and unbounded engines (k-induction, BDD,
  IC3) via the underlying engine

Known gap: **the parser is well ahead of the elaborator.** On the development
benchmark 94% of files parse but only about half of the modules elaborate
end-to-end. The failures are catalogued and mostly systematic — unsized types
such as `integer`, wildcard `.*` port connections, and header re-inclusion
across a compilation unit. Two responses, in order: fix the frontend where the
gap is real and bounded; where it is not, elaborate a hand-written **abstract
Verilog** stand-in that keeps the interface and the behaviour the property
depends on, and record plainly that the proof was against an abstraction.

## Verification boundaries

[`transport/Landing.h`](src/transport/Landing.h) owns admission of transported
obligations and assumptions. `prove`, `evaluate`, and the product proof path
use this check before constructing a child monitor. `Full` describes signal
coverage; admission also requires a built monitor, placement at that instance,
and a round trip through the complete route to the original property.
Initial-state contracts are never admitted as always-assumptions. A certified
partial arrival can supply a weaker constraint, but cannot prove the full
source assertion. Unplaced copies supply neither obligations nor assumptions.
`--placement single-path|split` selects the same policy in `transport`,
`prove`, and `evaluate`. The `transport` settings file can also select it.

SVA export adds its printability checks to the same admission rule. Native
monitor proofs can therefore use an exact monitor even when it has no
printable SVA form. The `evaluate` report records refused attempts separately
as `round_trip_failed` or `incomplete_landings`.
Assumptions are excluded from evaluation targets and reported separately as
`assume_only` source entries or `assume_only_landings`; they never contribute
to the proved count. Single-path placement also excludes derived Partial
reader assumptions while retaining their reach records and stopping reasons.

`evaluate` uses the same assumption admission as `prove`, including explicit
authored assumes over driven signals with the same warning. Its monolithic
baseline receives the selected source assumes; local attempts receive the
admitted transported assumptions and generated environment. Reset contracts
remain initial-state conditions. Each attempt lists `assumptions_requested`
and `environment_requested` (also shown in text). The latter contains only
conditions that survive re-rooting, tagged `initial:` or `always:`;
`environment_rejected` lists out-of-scope candidates. Backend receipts report
`assumptions_in_force`, `assumptions_dropped`, `environment_in_force` and
`environment_dropped` separately. These four fields are null when
`premises_reported` is false: an interrupted or unstarted attempt has no
installation receipt, even though its requested conditions remain visible.
`--entailment` retains its separate `SelfAssumption` policy and excludes the
target's own source property; its monolithic comparison still uses authored
source assumptions, so the two columns can ask different conditional questions.
As in `prove`, `--property` filters the source set, including assumptions.
`--environment-profile full|isolation|allowlist` filters the admitted
assumptions in both evaluation columns, including `--entailment`. An allowlist
matches exact `instance<TAB>property` pairs: the top boundary's instance names
its source premises, while each child has its own entries. It does not remove
derived reset/tie-off/clamp conditions, matching `prove`. The settings-file
option `--config` remains specific to `transport`.

Evaluation classifies known liveness refusals before worker resource admission,
so even a very small `--memory` preserves `unsupported`. Other attempts still
require the inherited parent address space to fit that cap, including local
attempts. A cap below the inherited mappings refuses work explicitly.

Native safety monitors keep compact deterministic encodings. Nondeterministic
monitors use a subset encoding with a 4096-state input limit; this limit does
not reject already deterministic monitors. Subset encoding preserves reachable
trace semantics, but arbitrary unreachable subsets can weaken induction.
An induction failure remains `unknown`; it is not a counterexample. Encoding
changes intended to improve induction require separate measurements.

Qualification applies source-history checks before resolving proof dependencies
in [`qualify/ProofGraph.cpp`](src/qualify/ProofGraph.cpp). The final node state
is the source of every eligibility decision; [`qualify/Ledger.cpp`](src/qualify/Ledger.cpp)
only renders that state. Run failures revoke eligibility and root confirmation
before rendering. The proof list, property summaries and database records
therefore consume the same decisions. An unfinished qualification has a null
tier; history that was not checked is `not-evaluated`, distinct from a completed
lookup with `no-history`. A later run failure preserves completed tier and
history judgements while revoking eligibility.

The C++ `landing_admission` CTest exercises these public verification entries
on sourced unit corpora, including a rejected narrowing and a valid multi-cycle
assumption. The `qualification` CTest checks dependency refusal, repeatable
rendering, failure handling and database consistency. Both use the build's
actual executable paths; `landing_admission` requires Spot's `ltl2tgba`.

## Command and task structure

`src/main.cpp` initializes the process and dispatches commands. The
[`cli/`](src/cli/) library separates argument/configuration handling from the
command workflows. Parsing retains values and provenance without changing
runtime policy; validation and policy application happen before dispatch.
`TransportCommand` orders transport, checking and discharge. `TransportOutput`
renders the final records and shares product options with SBY escalation, so
engine staging and exported products use the same environment and provenance.

`transport --log DIR` retains both SQLite and the legacy JSON reports by default.
Use `--log-format sqlite` to omit `transport.json`, `reach.json`, `graph.json`,
and `discharge.json` when the consumer reads `consflow.sqlite`. Products and
database rows are unchanged; configuration and other diagnostic records remain.
This mode refuses a directory containing older copies of those four reports.
`veval lower` uses this mode automatically: bundles store the database and never
consume the duplicate reports. Legacy JSON reporting scripts still need the
default `both` mode.

The SBY task runner is a separate C++ library, `fast_refute_tasks`, without an
EBMC dependency. Its configuration, backend receipts, context method, resource
supervision and reports have separate owners; see its
[code boundaries](src/fast_refute/README.md#code-boundaries).
The `cli_invocation` and `fast_refute_task_contracts` tests exercise these
boundaries. The opt-in `fast_refute_task` suite also runs the complete supervised
SBY workflows, including cancellation and timeout cleanup.

## Checking an SBY task

```sh
build/veval check test/check/discharge.sby prove --out experiment/my-check
build/veval check test/check/discharge.sby prove --out experiment/my-check --resume
build/veval check test/check/discharge.sby prove --reuse compare --out experiment/my-comparison
```

`--reuse on` is the default. When a direct child already has an eligible
unbounded proof, check can carry its property through typed whole-port signal
bindings and compile it as an additional assumption in a parent Job. It checks
the actual clock, reset, initial state and compiled premises before doing so.
Parent-local wire aliases may use an exposed port when the original elaboration
states same-type bare-signal equalities; the alias is retained in the record.
Only one hierarchy hop is supported; generate scopes do not count as modules.
A proof that used a guarantee cannot itself be lifted again. Truncations,
casts, internal child signals, qualified/member expressions, unresolved contexts
and circular support are refused with reasons in the report.

A qualifying guarded proof can settle the source and skip its plain Job.
A guarded refutation, unknown or execution failure schedules the plain fallback;
guarded refutations are never source counterexamples or replay candidates.
`--reuse off` retains the original queue. `--reuse compare` runs both sides of
every established pair even when the first side settles the source. It is a
same-run diagnostic with shared supporting proofs, not an independent experiment
or a claim of speedup. Reports give each side's verdict, solver and wall time,
construction cost and the uniquely counted support attempts.
Interrupted command costs stay visible; incomplete timings do not form a complete
comparison. Generation recovery marks uncertain time explicitly.

The chosen guarantee set, records, variants and pair identities are frozen before
the engine starts. Resume completes interrupted generation without choosing a
new set, verifies saved evidence and reuses completed attempts. Changing reuse
mode requires a new output directory. Pair details live under each property's
`reuse.pairs` in `check.json`; evidence is under `reuse/` and in `check.sqlite`.
The native record retains the existing content-hash and variant-block format,
and adds typed bindings and source/target context audit fields to its hash.

`check` runs transport, generates backend Jobs, executes them in hierarchy
order, qualifies each result and audits ancestor replay. It publishes source
conclusions in `check.txt` and `check.json`, with evidence in `check.sqlite`,
the original Job/Result files and `manifest.json`.
The first qualified decision freezes its time, status, landing, tier, attempt
and qualification reference in `first_decision`; subsequent evidence can update
`used_landing`. Text output pairs `decided=... by ...` with that first evidence
and adds `now by ...` when the current landing or tier differs.

A completed Job is reused on resume only in the same directory with the same
input and configuration.
Changed inputs, task settings, binaries or recorded evidence require a new
output directory. Resume rechecks SBY's expanded configuration and file list;
it does not repeat completed lowering or backend Jobs. Interrupted diagnostics
are retained. If the total budget expires before resume validation finishes,
previously published answers remain visible and are labelled as a previous,
not revalidated snapshot. Once a source has an eligible conclusion, remaining
Jobs for it are marked `skipped-decided`; they do not start another backend.
Undecided sources continue up the hierarchy and can obtain missing owner evidence.
Unsupported and failed attempts are retained as terminal outcomes for that
fixed Job; resume retries interrupted work, not every unsuccessful outcome.
An adapter error does not stop independent Jobs. A completed queue with adapter
errors is `finished-with-errors` (exit 2). The total task/wall budget produces
`capped`; unfinished work remains pending and published answers are retained.

SBY expands task/tag prefixes and stages `[files]` mappings and `[file]` bodies.
The current source bridge accepts explicit `read_verilog` commands with `-sv`,
`-formal`, `-I` and `-D`, followed by `prep -top TOP`. Source properties are
labelled concurrent assertions/assumptions in the boundary wrapper, interpreted
by veval's native frontend, including its existing initial reset-contract
convention. The wrapper must contain one design instance; properties require
`read_verilog -formal`. Design modules may share that file or be supplied separately.
Formal statements below the boundary, packages and arbitrary Yosys transforms
are rejected before proving. This is a supported SBY input subset, not an
interpreter for arbitrary Yosys scripts. Includes must remain in the staged
input tree; external memory data files and builtin-macro overrides are refused.
Macros follow Yosys's rules: a `` `define `` or `` `undef `` in one file stays
in effect for every later file of the task, across `read_verilog` commands,
while a command's `-D` options and its implicit `FORMAL`/`SYNTHESIS`/`YOSYS`
apply to that command's files only, and a persisted source-text macro wins over
a later `-D` of the same name.

Resume identities include the sibling tools used during qualification, including
`consflow_root_readback`; changing a helper requires a new output directory.

Supported options are `mode prove|bmc`, `depth`, `timeout` and `multiclock`;
one engine is required: `smtbmc` with z3, boolector, cvc5 or yices, or
`abc pdr` in prove mode. Unimplemented options and engine arguments are
diagnosed. BMC results retain their depth and never become `proved` or source
`verified`.

### Strategies and task options

The task may also choose how it is checked. These keys are read from SBY's
own expansion of the selected task (so task/tag prefixes apply) and are
removed from the copy SBY stages; a command-line value wins over the task,
and the task over the default. The values in force and their origin are in
`check.json` (`configuration`), `manifest.json` and `check_runs.effective_config`.

| Key | Values | Default |
|---|---|---|
| `veval_strategy` / `--strategy` | `auto`, `deepest`, `all-depth`, `top` | `auto` |
| `veval_placement` / `--placement` | `single-path`, `split` | `single-path` |
| `veval_reuse` / `--reuse` | `on`, `off`, `compare` | `on`; `off` for the three experiment strategies |
| `veval_ladder` | increasing depths, e.g. `5 10 20` | one rung at `depth` |

`auto` is the daily flow described above. The experiment strategies fix the
landing set from the Job index before any solver runs: `deepest` takes one
deepest below-top landing per source (ties: the first instance path),
`all-depth` every below-top landing, `top` the design-under-study root. They
never stop a source early, never add a proved guarantee to another Job, and
report a source with no selected landing as `not-selected` with its reason.
Reuse `on`/`compare` with an experiment strategy is a configuration error.
A ladder's last rung is the task's depth; a stated `depth` must agree.
The `consflow on`/`consflow_context` keys belong to the fast_refute task
driver and are refused here, as are misspellings of the `veval_` keys.

`multiclock on` checks every clock event (`smtbmc-multiclock`, SBY's
`clk2fflogic`). Its products sample on the instance port the source's
`@(posedge X)` reaches through whole bindings; other names of that clock and the
design's constant inputs are tied in the product's own connections. A landing
whose clock is gated or derived is refused, not checked on other edges. Depth
then counts global steps, not clock cycles.

```sh
cd test/check
../../build/veval check handshake_pair.sby deepest       # veval_strategy in the task
../../build/veval check handshake_pair.sby auto --strategy all-depth
../../build/veval check clock_events.sby events          # NVIDIA RTL, multiclock on
```

For experiment matrices, `scripts/experiments/evaluate.sh` records the same
choices (`--placement`, `--mode`, `--ladder`, `--multiclock`, `--symeval`,
`--assertion`) in its protocol. HWMCC measurements use `--memory cgroup` and
then `image`, `matrix` and `measure`: each Job runs in its own container with
3600 s, 120,000,000,000 bytes for its whole process tree and 16 physical cores,
inside one machine pool (`scripts/experiments/hwmcc_matrix.sh`, which drives the
existing container runner). `evaluate.sh run` and NVDLA's `run.sh solve` apply
only the Job deadline and a per-process address-space limit and are diagnostic.
`evaluate.sh replay` on such a run starts no solver: every ancestor of a
Deepest landing is an All depth or Top member of the matrix, and replay reads
the Result measured for that Job (`replay.json` lists them as `measured_jobs`).
`evaluate.sh tables --run DIR` exports the propagation, per-source and All depth
cost tables from that run's own data, including entries refused before transport;
landing counts come from every generated Job, so preparing a matrix does not
change them.

Transport's in-process proof round is off by default. `--inprocess-prove`
enables the legacy comparison round; its cost stays in the feedback clock.
Its historical tiers are also checked by qualification, so an inconsistent
history can conservatively leave a source unknown despite a new local proof.
There are no internal stage, attempt or memory limits. The selected task's
`timeout` and `--wall-cap` bound cumulative active execution across resumes,
using the tighter limit. With neither option, execution has no deadline. Stopped time
between clean invocations is excluded. After an unclean exit, the uncertain
gap is conservatively charged and the clock is marked incomplete; a reboot uses
the saved wall-clock checkpoint when available. Recovery charges that gap only
up to the new invocation's start; startup and integrity checks are charged once.
Each stage has an owned systemd cgroup and a resource receipt, including measured
MemoryPeak. Stages inherit the caller's slice and existing address-space/data
ulimits. Use a limited slice for an aggregate memory cap: a limit on the launching
service alone does not constrain sibling stage services, and ulimits apply per
process. The experiment wrapper supplies the shared slice and experiment budgets.
A stage also watches the `veval check` process that launched it: if that process is killed hard and cannot
stop its stages itself, the watchdog requests shutdown within about a second;
the next `--resume` still reconciles its receipt. The five-second termination
grace is for cleanup, not an execution allowance.
A nonterminating Job holds the queue until the whole-task deadline or manual
interruption. Deep/small-first scheduling is a heuristic; it cannot guarantee
that a Job is quick. After Ctrl-C, resume retries unfinished work, including
that same Job. An exhausted cumulative task budget makes resume immediately
`capped`. Linux with a user systemd manager,
the OSS CAD Suite and SBY's bundled interpreter is required.
`ctest --test-dir build -R '^veval_check$' --output-on-failure` exercises the
sourced unit corpora and recovery; missing core SBY/systemd tools are reported
as a skip. The full suite still needs the documented runtime dependencies.
See `veval check --help` for options.

An existing qualification limitation affects **all five assertions** in
`relabel_unit`: every Job includes the authored copy `a_gnt_holds_copy`. Lowering
pairs that copy with an assert by sentence, but the qualifier looks for owner
Results under the copy's own source name. All five source answers therefore
remain unknown despite local proofs. The proofs and authored-grant records are
preserved; `check` does not bypass that unresolved identity/qualification rule.

## Building

Needs a C++17 compiler, CMake 3.16+, SQLite3 and OpenSSL development headers, flex,
bison, GNU make, curl and patch. From the repository root:

```sh
make -C third_party/hw-cbmc/lib/cbmc/src minisat2-download
make -C third_party/hw-cbmc/src -j2
cmake -S . -B build -DCMAKE_BUILD_TYPE=Release
cmake --build build -j2
# binaries: build/veval and third_party/hw-cbmc/src/ebmc/ebmc
```

For large elaborated designs, install `libjemalloc-dev` and add
`-DVEVAL_USE_JEMALLOC=ON` to the CMake configure command. This optional allocator
reduces allocation overhead in `veval`; it does not change the RTL, properties,
proof engines, or the allocator used by external tools. The default build has
no jemalloc dependency. Record this build option when reporting performance.

For the full unit regression, install Spot (`ltl2tgba`) and the OSS CAD Suite
tools, then run `make test` from this directory. The existing CLI regression
scripts require Python 3; task configuration expansion additionally needs
SBY's Python runtime with `click`. `make test` runs CTest and those CLI suites.
It adds `${OSS_CAD_BIN:-$HOME/.local/oss-cad-suite/bin}` to `PATH`; set
`OSS_CAD_BIN` if the suite is installed elsewhere. The complete SBY interface
suite is optional: configure with `-DFAST_REFUTE_TASK_TESTS=ON` when a systemd
user manager is available. Use a conservative build job count while other
experiments run. After editing vendored source, rebuild the affected archive
and EBMC before the root CMake build; CMake rejects stale archives.

Optional: install [Spot](https://spot.lre.epita.fr) for `ltl2tgba`, required by
the automaton path (`--buechi`) and the engines built on it. Spot is GPL-3 and
is invoked as a separate program; it is not part of this repository and nothing
here links against it.

The native adapter resolves compilation-unit enum constants (`$unit::name`)
with `consflow_constants`, using the vendored SystemVerilog frontend and the
recorded source/include context. `pyslang` remains a development crosscheck;
current production verification does not import it.

Current own runtime code is C++. `make check` runs the native task driver;
`make eval` and Bash arrange explicit experiment phases, and `make table`
uses `consflow_table`. Batch state and measurements are held in SQLite.
Small Job/Result JSON receipts remain at the existing qualification interface.
Python tests, reference implementations used by those tests, and upstream
SBY remain. Archived Python campaign scripts describe historical measurements;
they are not called by the new entry points and must not resume a run using
new binaries. See [native experiment usage](scripts/experiments/README-artifact.md)
and [container usage](scripts/containers/README.md).

An editable SBY development copy is vendored under `third_party/sby`. Run
`bash scripts/sby_dev.sh --version` to use it with the existing OSS CAD Suite;
edits take effect directly, without installation. Its pinned upstream version,
development commands and initial checks are in
[`third_party/sby/PROVENANCE.md`](third_party/sby/PROVENANCE.md).
The new [C++ fast-refute kernel](src/fast_refute/README.md) implements
single-property hierarchical BMC, candidate completion, context refinement and
fresh-session witness checking. It builds independently of EBMC and consumes
the hierarchical SMT model prepared by SBY/Yosys. Native examples are in
`test/fast_refute/accumulator.sby`. The older
[`fast_refute` SBY engine](third_party/sby/FAST_REFUTE.md) remains the Python
mechanism prototype; that engine name does not invoke the C++ executable.
M1 is active. The path to a dependable tool and its completion criteria are
tracked in [`DEVELOPMENT.md`](third_party/sby/DEVELOPMENT.md).

## Licence and attribution

This project builds on **hw-cbmc/EBMC** and **CBMC** by Daniel Kroening and
contributors, both under the BSD 3-clause licence. They are vendored verbatim
under `third_party/hw-cbmc/`, with the original licence texts and per-file
copyright headers intact. Pinned upstream commits, the exact local patches, and
their measured effect are recorded in
[`third_party/hw-cbmc/PROVENANCE.md`](third_party/hw-cbmc/PROVENANCE.md).

The vendored **SymbiYosys (SBY)** source is under the ISC licence, with its
original notices retained in [`third_party/sby/COPYING`](third_party/sby/COPYING).

Original work in this repository is under the BSD 3-clause licence — see
[`LICENSE`](LICENSE). Vendored components retain their respective licences.
