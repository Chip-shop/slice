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
| `--encoding lazy` / `eager` | Load definitions on demand or at startup. Default lazy. |
| `--projection boundary` / `active` | Fix seed ports/registers, or additionally root/property/active-module signals. Default boundary. |
| `--query-timeout MS` | Solver query limit and host communication deadline per operation. Default 10000; not a whole-task budget. |
| `--dump-smt2 FILE` | Record the search session's SMT commands; the separate witness session is not included. |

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
| Syntax and solver sessions | 20 checks, including real startup/exit faults, blocked I/O, cancellation and a stubborn descendant that changes process group. |
| Native/stock outcomes | 66 runs: 11 tasks under six configurations, with Z3/cvc5, core/ancestor/direct, lazy/eager and boundary/active comparisons. Five tasks are bounded-clean; six are refuted. |
| Partition reconstruction | Initial and transition equivalence for all 11 models. |
| Witnesses | Six source-interface SMTBMC replays; 12 malformed or infeasible witnesses rejected. |
| State and assumption semantics | 15 checks covering initialization, unconstrained registers, reset, hold behavior, `$past` alignment and SBY `assume_early` on/off. |
| Import boundaries | 13 invalid/unsupported imports rejected, plus cancellation during model import. |
| BMC bounds | Three stream depth boundaries agree with stock SMTBMC. |
| CLI faults | 12 paths, including UNKNOWN/stall during local search, completion and confirmation; protocol/exit faults, SIGTERM, missing solver and invalid seed. No live or retained solver children remain. |

The 11 tasks extend nine existing cases with an assumption-timing variant and a
nested-property variant. They are not 11 unrelated hardware designs. Existing
RTL and source properties were not edited. The corpus copies from
`derived_premise_unit.sv`, `sby_unit_design.v` and `sby_paths_design.v`; its
monitor encodings correspond to the existing sourced properties.

Release evidence from 2026-10-19 is retained in
`experiment/fast-refute-native-corpus-1934489/` and
`experiment/fast-refute-native-cli-1935909/`, with the CTest transcript in
`experiment/fast-refute-m1/release-build/Testing/Temporary/LastTest.log`.
An AddressSanitizer configuration could not link because this environment lacks
the GCC ASan runtime; no sanitizer pass is claimed.

This establishes a native M1 baseline. Broader semantic coverage and review are
still needed before closing M1. Automatic property/seed selection, full task
integration, performance policies and unbounded proof remain in the later
[development stages](../../third_party/sby/DEVELOPMENT.md).
