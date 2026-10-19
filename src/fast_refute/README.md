# Native fast-refute kernel

This is the C++17 implementation of the M1 bounded kernel on `sby-fast-refute`.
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
  -> incremental Z3 or cvc5 session
  -> fresh-session original-model witness check for a refutation
```

EBMC is not linked or called by this kernel. The older `[engines] fast_refute`
entry still invokes the Python mechanism prototype; it does not select this
executable. Use the two commands below for the native path. Integration into a
complete model/property task workflow belongs to M2.

## Build and run

From the repository root, with a C++17 compiler, CMake 3.16+, GNU/Linux and the
existing OSS CAD Suite available:

```bash
cmake -S src/fast_refute -B experiment/fast-refute/build -DCMAKE_BUILD_TYPE=Release
cmake --build experiment/fast-refute/build -j4
export PATH="$HOME/.local/oss-cad-suite/bin:$PATH"
ctest --test-dir experiment/fast-refute/build --output-on-failure
```

The standalone build does not require the EBMC archives. The root CMake build
also includes these targets. Tests use `bash scripts/sby_dev.sh`, Yosys,
`yosys-smtbmc`, Z3, cvc5 and GNU `timeout`. Test hardware comes from existing
sourced unit corpora; generated copies, models and logs go under `experiment/`.

Prepare the sourced accumulator example, then run the C++ checker:

```bash
bash scripts/sby_dev.sh -d experiment/fast-refute/example-stream \
  test/fast_refute/accumulator.sby prepare_stream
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
| `--activation scoped` / `assumptions` | Assert context guards inside the query scope, or supply them via `check-sat-assuming`. Default scoped. Both modes reuse one search session. |
| `--encoding lazy` / `eager` | Load definitions on demand or at startup. Default lazy. |
| `--projection boundary` / `active` | Fix seed ports/registers, or additionally root/property/active-module signals. Default boundary. |
| `--query-timeout MS` | Solver query limit and host communication deadline per operation. Default 10000; not a whole-task budget. |
| `--dump-smt2 FILE` | Record the search session's SMT commands; the separate witness session is not included. |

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
