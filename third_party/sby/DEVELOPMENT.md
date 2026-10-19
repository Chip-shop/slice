# From prototype to a dependable fast-refute tool

The objective is a maintainable SBY-based model checker built around hierarchical
fast refutation. Commit `8fea26d` is a mechanism prototype, not a mature release.
Fast feedback means short implementation/review/measurement cycles; it does not
lower the completion criteria.

The prototype's 162 runs are nine small cases under six configurations and three
repetitions. They establish useful baseline behavior, not broad semantic
coverage, scaling, or production reliability. Preserve this baseline for
comparison while building the stages below.

## Initial product scope

Start with a dependable single-clock safety checker. A task identifies the
original elaborated model, source property and environment assumptions. The
tool should choose a useful starting boundary, perform bounded search and
context refinement, and return a source counterexample or an accurately scoped
inconclusive/bounded result. Property identity and assumptions must survive
every transformation. The existing veval transport information should supply
boundary correspondence rather than requiring hand-written per-module specs.

Maturity within this scope does not require implementing every hardware formal
feature. Additional clocks, liveness and further solver theories become supported
only after their semantics and validation exist. Unbounded safety proof is a
later integration stage, initially using the existing induction machinery.

## Stages and completion evidence

| Stage | Work | Evidence needed before completion |
| --- | --- | --- |
| M1: trustworthy bounded kernel | Checked model import and partitioning, explicit assumptions/initialization, consistent results, solver lifecycle/error handling, independent witness interpretation. | Structural checks enforce the supported decomposition; sourced cases cover initialization/reset, temporal alignment, instance identity and the declared data types. Differential results and independently checked witnesses agree. Real timeout/cancellation/solver-exit tests leave no process running and never emit a false verdict. |
| M2: usable model/property workflow | Stable input and result contracts; property selection; veval boundary correspondence and automatic seed selection; actionable unsupported-input diagnostics. | A supported task runs from its existing model/spec without a hand-written experimental monitor or manually chosen seed. Selecting one property does not change its assumptions or imply results for other assertions. Source and local outcomes remain distinct. |
| M3: controlled search and performance | Boundary selection, context growth, trace projection and direct-search fallback policies; consistent budgets; separate preparation, querying and witness costs. | Compare against direct BMC across different sourced shapes, depths and module sizes, including cases where abstraction loses. Report validated counterexample latency, total elapsed time, memory and refinement overhead. Keep or reject policies based on evidence; a smaller active formula alone is not a performance result. |
| M4: unbounded safety integration | Connect induction with the same property/environment semantics and define ownership of proof results. | Bounded-clean, proved, refuted and unknown remain distinct; initial states, assumptions and monitor timing agree between the bounded and unbounded paths. Independently check proof obligations and counterexamples on the supported corpus. |
| M5: release and sustained use | Reproducible dependencies/install, version compatibility policy, CLI/docs, regression automation and representative end-to-end usage. | A fresh supported environment reproduces the tests and examples. A second user can run a supported task and understand every result. Previously found bugs remain regressions. Real usage produces a documented supported scope and remaining limitations. |

These stages are an engineering sequence, not time estimates. None beyond the
prototype has been declared complete. Stage boundaries can change with measured
evidence; changes to the source property/assumption semantics require an explicit
decision, not a heuristic workaround.

## Immediate M1 review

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
- **Solver ownership is still borrowed from a process-oriented script helper.**
  `smtio` installs global signal/exception handlers. Construction failures,
  broken pipes, cancellation and abnormal solver exit need dedicated execution
  tests and clear ownership. The three existing UNKNOWN controls inject a
  status; they do not test real process failure or cleanup.
- **Runtime validation shares machinery with the search.** The current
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

This does not close M1 or establish an end-to-end speedup. Next work starts with
solver ownership and semantic coverage, with model/import contracts extended
when those cases require it.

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
