# Review repair completion contract — 2026-10-22

Leiqi's active goal is to complete the reviewed repair list: M1–M6, H4/H5,
and engineering closeout. On 2026-10-22 Leiqi explicitly excluded the later
SBY maturity/research stages from this goal. Source reviews are
`docs/review/REVIEW-codex-refactor-20261022.md` and the H4/H5 entries in
`docs/review/REVIEW-codebase-20261021.md`; the confirmed conversation resolves
their ambiguities below. This file is the current completion contract, not a
reopening of every historical review finding.

## Requirements and acceptance

1. **M1/M2 — failure metadata.** Refusal preserves whether a qualification was
   resolved. Pending tiers are null in JSON and SQLite. Unchecked history is
   `not-evaluated`; a completed empty lookup is `no-history`. Completed tier and
   history information survives overall failure while eligibility and root
   confirmation are revoked. Test before, during and after evaluation, mixed
   completion, and normal success. Already implemented in `b6cd219`; retain
   its evidence and include it in the final regression.
2. **M6 — single-path placement.** Derived Partial reader assumptions cannot
   bypass the rule that already removes Full reader copies. Reach records
   remain visible, with placement and stopping reasons. Only Full landings
   select the path. Authored assumptions, reset contracts, other legitimate
   partial constraints and explicit split placement keep their existing roles.
   Verify sibling sharing, a sole producer, a sole partial reader, and exemptions.
3. **M4 — evaluate targets.** Use the shared Obligation admission, and separately
   exclude the source property itself from the premise loop. Assumption-only
   rows are never attempted as targets or counted as held, including authored
   assumptions at the source boundary. Initial-state contracts remain separate.
   Verify real CLI results and both JSON and text reporting under split and
   single-path placement.
4. **M3 — shared premise semantics.** Reuse the existing admission policy and
   its four uses. Authored assumes remain explicit conditions even when they
   mention a driven signal; disclose this as prove does, and never call that
   assumption proved. The monolithic baseline explicitly receives the source
   assumptions; changing local admission alone does not establish parity.
   Preserve the separate entailment-study question and report its premises.
5. **H5 — ranged always.** Correct F/G printing for non-singleton always ranges,
   record vendored patch 0031 and provenance, and check a sourced known answer
   that separates always from eventually. Single-point ranges are equivalent;
   there is no claim that current benchmark specs triggered this defect.
6. **H4 — assumption monitors.** The in-process engine must exclude every
   violating monitor run, not merely let the solver choose a nonviolating NFA
   path. Implement deterministic safety assumption monitoring, using the
   existing SBY subset construction as a reference. Test a multi-cycle
   assumption that currently yields a spurious refutation, overlapping
   obligations, abort behaviour and existing deterministic assumptions.
   Refusing all multi-cycle assumptions is not completion of this requirement.
7. **M5 — test dependency.** A missing SBY runtime makes
   `fast_refute_task_contracts` explicitly skipped. An available but failing
   runtime/test must still fail. Document the dependency and verify both paths;
   splitting the suite is optional and is not required for completion.
8. **Engineering closeout.** Ignore local `benchmark/*-copy/` copies without
   deleting them. Version the current repair spec and task book selectively;
   keep generated evidence and historical/private docs excluded. Document a
   working root configure/build/test sequence. Review and commit logical
   changes, without pushing. Run the full unit regression at the final state,
   preserve evidence and identify every remaining scope limitation accurately.

## Constraints

- No Python development, invented RTL corpus, or changes to existing property
  statements. Protocol metadata controls may vary roles and receipts explicitly.
- New FM checks use sourced unit cases, at most 64 GB and 20 minutes per run.
  Leave the user's running experiment, its image/binaries, historical results,
  the paper and remeasurement untouched.
- Landing selection, SMT/RTLIL comparison experiments, isolation study, SBY
  maturity milestones and separately deferred wave2 hardening are outside this
  goal. The unresolved larger historical review is not silently marked done.
- Completion requires an item-by-item evidence audit, not just a green suite.

## Completion

Completed on 2026-10-22. The measured acceptance, local commits, retained
negative controls and scope limits are in
[the completion report](../report/REPORT-review-repairs-20261022.md).
The active execution book was versioned in d497f92/ed81617 and archived into
that report after the final regression and resource audit.
