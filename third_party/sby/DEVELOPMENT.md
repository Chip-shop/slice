# From prototype to a dependable SBY verification tool

The objective is a maintainable SBY-based model checker built around module-level
problem selection and property transport, with fast refutation and fast proof
as outcomes. The method composes with BMC, k-induction and PDR; these checking
algorithms are backend choices. Commit `8fea26d` is a bounded mechanism
prototype, not a mature release or a restriction on the method's backends.
Fast feedback means short implementation/review/measurement cycles; it does not
lower the completion criteria.

The prototype's 162 runs are nine small cases under six configurations and three
repetitions. They establish useful baseline behavior, not broad semantic
coverage, scaling, or production reliability. Preserve this baseline for
comparison while building the stages below.

The user authorized M1 and then required that new development not use Python.
The [native C++17 kernel](../../src/fast_refute/README.md) now implements the
bounded loop and its tests. SBY/Yosys remain the model-preparation tools. The
older Python engine is retained for comparison, without new Python development.

## Method/backend boundary (2026-10-21 correction)

The user clarified that our method is orthogonal to BMC, k-induction and PDR.
The earlier native loop combined module-context refinement with BMC, while
the task runner routed stock induction separately. The C++ task driver now
accepts `--context INSTANCE` with ordinary `smtbmc` engines in both `mode bmc`
and `mode prove`. It constructs a checked SMT relaxation, runs the selected
backend, transfers complete induction proofs through checked inclusion, and
confirms abstract counterexamples against the original model. Omitting
`--context` retains a direct SMTBMC baseline. No new native proof algorithm
was required for this integration.

Continue separating these responsibilities beyond the initial SMT adapter:

1. Construct a legal module obligation from the original elaborated design,
   property and environment, preserving parameters, initialization and the
   correspondence needed to interpret the result. Choose a tractable landing;
   do not assume it must be the smallest module or introduce invented subtrees.
2. Run that obligation through a checking backend. Preserve `.sby` engine
   selection and its options. The common request describes a verification
   problem, with engine-specific SMT/AIG preparation behind the adapter.
3. Interpret scoped evidence: confirm reachable counterexamples against the
   original task, transfer proofs only when justified by the correspondence,
   and use inconclusive results to choose further work. An induction-step
   counterexample alone is not an original reachable witness. A PDR proof
   requires its backend's evidence contract, not SMTBMC basecase/induction logs.

Module-contract reuse and shared solver state are possible optimizations, not
prerequisites for composing this method with a proof backend. Compare the
method with direct checking under the same backend, property and budget;
changing both the method and algorithm does not isolate the method's benefit.
The current C++ runner still accepts only the legacy native bounded engine
and SMTBMC. Manual partial-SMT contexts are not automatically transported
ConsFlow module obligations. This increment does not claim PDR integration or
a speed advantage; it adds checked proof transfer without loosening proof
admission. Each context round currently reruns SBY preparation and the backend.

## Scheme, not engine (2026-10-21)

Leiqi's rulings for the SBY integration: ConsFlow is a scheme at the flow
level, not an engine, so it is selected in `[options]` (`consflow on`,
`consflow_context PATH`) beside `mode`, and `[engines]` keeps naming the
backend. The entry does not need to be `sby`: our C++ driver consumes the
`.sby` and calls stock SBY and Yosys underneath, as AVR calls Yosys. The
property is never rewritten; the design is cut at the RTLIL level around the
kept module by the `consflow_context` Yosys pass, before SBY's model generation,
so smtbmc, abc pdr and the btor/aig backends consume the same cut design. The
cut only frees inputs and drops assumptions, so proofs and bounded-clean results
transfer by construction; counterexamples are confirmed on the untouched
original model. Where the property lands comes from veval transport; the start
module and the growth policy are an isolation study, not fixed here. The word
for what is checked is the property, not an obligation. See
[`src/fast_refute/README.md`](../../src/fast_refute/README.md), "The ConsFlow
scheme in the .sby task", and `docs/spec/SPEC-consflow-sby-context.md`.

## Initial product scope

Start with a dependable single-clock safety checker. A task identifies the
original elaborated model, source property and environment assumptions. The
first implementation should choose a useful starting boundary, use the bounded
backend for search and context refinement, and return a source counterexample
or an accurately scoped inconclusive/bounded result. Property identity and
assumptions must survive every transformation. The existing veval transport information should supply
boundary correspondence rather than requiring hand-written per-module specs.

Maturity within this scope does not require implementing every hardware formal
feature. Additional clocks, liveness and further solver theories become supported
only after their semantics and validation exist. The first unbounded adapter
uses existing SMTBMC induction. Further proof backends, including PDR, require
their own preparation and evidence contracts.

## Stages and completion evidence

| Stage | Work | Evidence needed before completion |
| --- | --- | --- |
| M1: trustworthy bounded kernel | Checked model import and partitioning, explicit assumptions/initialization, consistent results, solver lifecycle/error handling, independent witness interpretation. | Structural checks enforce the supported decomposition; sourced cases cover initialization/reset, temporal alignment, instance identity and the declared data types. Differential results and independently checked witnesses agree. Real timeout/cancellation/solver-exit tests leave no process running and never emit a false verdict. |
| M2: usable model/property workflow | Stable input and backend-independent obligation/result contracts; property selection; veval boundary correspondence and automatic seed selection; actionable unsupported-input diagnostics. | A supported task runs from its existing model/spec without a hand-written experimental monitor or manually chosen seed. Selecting one property does not change its assumptions or imply results for other assertions. Source and local outcomes remain distinct; method decisions are separated from backend execution. |
| M3: controlled search and performance | Boundary selection, context growth, trace projection and direct-search fallback policies; consistent budgets; separate preparation, querying and witness costs. | Compare against direct BMC across different sourced shapes, depths and module sizes, including cases where abstraction loses. Report validated counterexample latency, total elapsed time, memory and refinement overhead. Keep or reject policies based on evidence; a smaller active formula alone is not a performance result. |
| M4: unbounded safety integration | Apply the same module method through induction and PDR adapters with preserved property/environment semantics and explicit proof attribution. | Bounded-clean, proved, refuted and unknown remain distinct; initial states, assumptions and monitor timing agree between backends. Backend-specific proof evidence and local-to-source transfer are validated on the supported corpus. The method remains active in prove mode. |
| M5: release and sustained use | Reproducible dependencies/install, version compatibility policy, CLI/docs, regression automation and representative end-to-end usage. | A fresh supported environment reproduces the tests and examples. A second user can run a supported task and understand every result. Previously found bugs remain regressions. Real usage produces a documented supported scope and remaining limitations. |

These stages are an engineering sequence, not time estimates. None beyond the
prototype has been declared complete. Stage boundaries can change with measured
evidence; changes to the source property/assumption semantics require an explicit
decision, not a heuristic workaround.

## Initial M1 review of the Python prototype

The first review found concrete reasons not to call the prototype mature:

- **Dependency lookup scanned the complete symbol dictionary per definition.**
  On the existing clamp export, 116 definitions caused 13,456 dictionary-key
  visits. Looking up only the 950 referenced tokens computes identical
  dependencies. This affects both initial construction and lazy lookup.
- **The importer assumed positive hierarchical conjunctions without checking
  them.** Omitting or negating a child predicate in generated import specimens
  was accepted for each of `_i`, `_u`, `_t`, `_h`. Adding a child's local
  constraints unconditionally in such a format is not a justified partition.
  Unsupported structures must be rejected before querying.
- **Solver ownership was borrowed from a process-oriented script helper.**
  `smtio` installs global signal/exception handlers. Construction failures,
  broken pipes, cancellation and abnormal solver exit need dedicated execution
  tests and clear ownership. The three existing UNKNOWN controls inject a
  status; they do not test real process failure or cleanup.
- **Runtime validation shared machinery with the search.** The prototype's
  independent SMTBMC checks are development checks of four source-interface
  witnesses, not a general witness-verification subsystem. Memory state and
  alternate clock semantics are not covered by those checks.
- **The performance comparison is narrow.** Driver-loop timings exclude import
  work. Whole-model validation materializes additional constraints in the same
  session, which may consume the savings of a small first query. This requires
  measurement before choosing a production strategy.

The first two items now have focused fixes and passing regression checks. The
M1 review reran all nine sourced cases under six configurations once (54 driver
runs), including the existing differential, witness, UNKNOWN and depth checks.
All eight unsupported hierarchy specimens are rejected. Dependency extraction
returns the same symbols using 950 token lookups and zero dictionary-key scans
on the 116-definition export. Evidence is under
`experiment/fast-refute-20261019/maturity-review/checked/`.

This review did not close M1 or establish an end-to-end speedup. Its next work
items were solver ownership and semantic coverage.

## Native M1 baseline (`70aed4e`)

The C++ implementation separates checked SMT import, partition construction,
solver sessions, search and witness/result handling. It accepts a single
elaborated Boolean/bit-vector safety assertion in a hierarchical Yosys export.
An owned incremental Z3/cvc5 process serves the search; candidate completion
and context restoration preserve the original assertion and environment.
Unsupported import structures fail before search. The source property and
existing RTL remain unchanged.

Real subprocess tests now cover startup failures, broken/blocked pipes,
malformed responses, UNKNOWN, cancellation, abnormal exit and cleanup of a
stubborn descendant in a different process group. Host deadlines also apply to
protocol I/O. A source refutation requires a fresh-session witness check using
the original aggregate predicates, without partition guards or lazy loading.
It still shares the native model parser; development replays through stock
SMTBMC add an independent checking path over the same Yosys model, not a second
RTL frontend. EBMC is not part of the native chain yet.

Measured on sourced unit corpora in Debug and Release:

- 20 syntax/process-session checks and 12 CLI fault paths pass, with no live or
  retained solver children after those fault tests.
- 11 tasks under six configurations give 66 native runs agreeing with stock
  SBY, including both solvers and multi-round refinement. Initial/transition
  partition equivalence holds for all 11 models.
- Six source-interface witnesses replay in stock SMTBMC; 12 malformed or
  contradictory witnesses are rejected by native witness checking.
- 15 state/assumption checks cover initialization, unconstrained registers,
  reset, hold and SBY `assume_early` timing. Three BMC depth boundaries agree.
- 13 malformed/unsupported imports are rejected; cancellation during import
  is exercised. One task checks a property below the root.

The task set extends nine small cases with assumption-timing and nested-monitor
variants. Counts of configurations are not counts of different hardware shapes.
The [native guide](../../src/fast_refute/README.md) records build/run commands,
result semantics, evidence locations and limits.

Multi-round tests exposed Z3 named-label reuse and cvc5 guard overloading with
global declarations. The corrected implementation loads definitions outside
query scopes, uses scoped declarations and assigns unique labels to each query.
An assumption-timing test also exposed an incorrect test expectation: SBY
defaults to `assume_early on`. The test now checks that behavior and a separate
`off` task, without changing the property. Both findings are retained as
regressions. Sanitizer validation remains unavailable in this environment
because the GCC ASan runtime is missing.

M1 remains active. Its next work is broader sourced semantic coverage,
particularly signed/width-dependent expressions and parameterized instances,
plus review of the declared import/witness contract. Arrays, additional clock
semantics and liveness remain outside the initial supported scope. Full `.sby`
task integration, property selection and automatic boundary selection are M2;
the old engine entry must not be mistaken for the new native driver. No mature
release or end-to-end performance improvement is claimed.

## Incremental context experiment

The user asked to try the combined depth/context structure. The native driver
now offers two context activation modes in the same persistent solver session:
the existing scoped guard assertions and `check-sat-assuming`. Both retain
declarations/guarded model constraints, append frames as needed, and remove
candidate/violation constraints after each query. Refinement restores original
module or port-binding groups at the current depth. It does not retain the
candidate projection as a source assumption.

The adapter handles an observed solver difference: Z3 supplies conflicting
assumption guards through `get-unsat-core`, while cvc5's SMT-LIB interface uses
`get-unsat-assumptions`. Only the necessary core option is enabled for each
mode. The installed cvc5 also rejects an empty assuming list; ordinary
`check-sat` has the required empty-assumption semantics. The session regression
now tests opposite activation choices, temporary constraint removal and clearing
all assumptions on both real solvers.

Both activation modes are checked against the full sourced corpus, with stock
SMTBMC replays and real CLI faults. A separate C++ comparison harness measures
native import through checked result on four existing tasks, two depths, both
solvers, and direct/core search. One warmup and five measured repetitions per
configuration rotate the strategy/activation order. Frontend preparation, input
file I/O and result publication are excluded; this is not a whole-tool or
chip-scale performance comparison. See the native guide for commands and
measured results. The original scoped mode remains the default until broader
evidence supports a change.

Measured: Debug and Release pass 22 session checks, 132 native configuration
runs over the same 11 tasks, 12 stock witness replays, 24 negative witnesses and
24 CLI fault paths, alongside the existing semantic/import controls. The final
timing cohort completed 320 measured runs plus 64 warmups. At depth 32, Z3
`clamped` takes 46.109 ms direct/scoped, 31.501 ms core/scoped and 29.775 ms
core/assumptions (five-run medians including native import and witness work).
Early-refuting tasks show no comparable benefit. cvc5 core/assumptions is slower
than core/scoped on the two depth-32 bounded-clean tasks, even after removing
unneeded named-core collection. This is evidence for an optional activation
mode and further search-policy work, not a universal performance claim.
Evidence: `experiment/fast-refute-incremental/comparison-1951383/`, with both
builds' regression transcripts alongside it. M1 is still active.

## Architecture to establish during implementation

Keep the existing Yosys and SMT solver dependencies. Separate responsibilities
as the M1/M2 work requires, without creating a general plugin framework:

- The model adapter owns supported export formats, instance/property identity,
  initialization, environment assumptions and an explicit transition model.
- Partition construction owns which original constraints each group contains
  and why the full partition reconstructs the source model.
- A solver session owns protocol responses, scopes, model/core extraction,
  deadlines and process cleanup.
- Search policies choose depth, boundary and restored groups. They cannot edit
  properties, invent assumptions or decide the meaning of a solver response.
- Witness/result handling owns source correspondence and the public verdict.

For a fixed time bound, the core obligation is `Full => Abstract`. A source
refutation requires `Full AND Match(candidate projection) AND Bad(property)`.
Refinement must preserve all source behaviors; UNKNOWN supplies no justification
for excluding a candidate. Tests should challenge these obligations, including
unsupported inputs and difficult initialization/reset cases, rather than merely
exercise the successful path.

Do not add a full-netlist equality audit to every production run. Structural
contracts belong in the importer; heavier equivalence/differential checks belong
in development tests. Use the existing SBY supervision where possible.

## Working cadence

Each iteration records a hypothesis, a concrete change, a measured result and
remaining uncertainty. A feature is accepted against its stage's criteria;
passing a demonstration is not the end of the project. Preserve unsuccessful
experiments when they explain a decision, without building another audit system.

Continue on `sby-fast-refute`. Generated data stays under `experiment/`.
Existing properties remain unchanged, tests use sourced unit corpora, and the
active experiment runtime stays separate. Chip-scale campaigns require a named
scope from the user under the repository rules; that does not block unit-scale
implementation and review.
