# Qualify — findings

## Repair status (2026-10-27)

- Hazard 1 **fixed** (`Qualification.cpp` `worst`): a tier spelling outside the four
  known ones makes the result `conditional-undecided` (not usable) instead of falling
  through to `unconditional`. Coq: `worst_fixed_unknown_not_usable`,
  `worst_fixed_agrees_on_known` (`Tiers.v`). The review found it unreachable today;
  the change makes it fail closed if a new tier is ever added in one place only.
- Hazards 2-5 unchanged (safe for every current caller; see below).

Models `src/result_validation/ProofDependencies.cpp`, `ReplayRules.cpp`, `Ledger.cpp` and the
tier/owner logic of `Qualification.cpp`. All files build with no
`Admitted`/`Axiom`; `Print Assumptions` on the main theorems reports
"Closed under the global context".

## Proved

- `ProofGraph.resolve_correct` — after `resolve()` a node is eligible **iff**
  it is locally good (`n.local`, every support reference resolved) and every
  support is eligible, recursively. It is the least such set, whatever order
  the queue pops in, and duplicated support references change nothing.
  This covers the whole `while` loop, including its inner loop over
  `reverse[i]` (`flat_fold`) and termination within `n` pops (`run_terminates`).
- `ProofGraph.cycle_never_eligible`, `depends_on_cycle_never_eligible` — circular
  assume-guarantee use is refused: a proof on a support cycle, or resting on
  one, is never eligible.
- `ProofGraph.eligible_support_closed` — an eligible proof and everything it
  transitively rests on passed its own local checks.
- `ProofGraph.popped_not_self_dependent` — justifies reading `ok[i]` once: when
  `i` is popped it is never in `reverse[i]`.
- `Tiers.worst_perm`, `worst_upper`, `worst_usable_known` — the combined tier
  does not depend on premise order, is the most severe premise tier, and is
  usable exactly when every premise tier is.
- `ReplayRules.replay_order_independent`, `replay_duplicate_harmless` — the
  source state after replay does not depend on the order chains run in, or on
  a chain being run twice (resume safety). Proved through a closed form
  (`fold_effects_closed`): the result depends only on the start state and
  which effects occurred.
- `ReplayRules.fold_verified_no_refuted` — "verified" survives replay only
  if no chain produced a root-confirmed counterexample.
- `ReplayRules.effect_verified_needs_qualified_proof`,
  `chain_verified_needs_excluding_rung` — a chain says verified only because
  an ancestor returned a completed, qualified proof; `bounded_ancestor_never_verifies`
  — a bounded-clean ancestor never does (docs/agent.md rule 7).
- `ReplayRules.chain_refuted_needs_root_refutation` — a chain says refuted
  only if the root's own answer is a continuing (audited, unguarded)
  refutation and the root context is confirmed; a missing root Job cannot
  lead there.
- `LedgerStatus.verified_needs_eligible`, `refuted_needs_root_confirmation`,
  `ledger_order_independent` — the ledger cascade says what it claims.

## Bugs

None found in this area. The proof graph, replay rules and ledger cascade
meet the properties their comments and rule 7 claim.

## Hazards

1. **Unknown tier spelling counts as unconditional** —
   `Qualification.cpp:25-31` (`worst`). Any string outside the four known
   tiers falls through to `"unconditional"`, the most permissive answer
   (`Tiers.worst_unknown_is_permissive`). Today every input comes from
   `tier()` or an earlier `worst()`, so the set is closed; nothing enforces
   that. A new tier name added in one place and not here would make
   proofs usable silently. Safer: throw on an unknown spelling, or return
   `conditional-undecided`.
2. **`mergeReplayState` is commutative only on decided states** —
   `ReplayRules.cpp:62-71`. On two undecided spellings it returns the second
   (`merge_not_comm_on_undecided`), and `""` is an identity only on the
   right. All three callers (`Replay.cpp:271,561`, `Refresh.cpp:90`,
   `check/Report.cpp:69`) only ever merge a non-empty replay effect, so the
   order-independence theorem applies to every actual use.
3. **`owner()` takes the first proved attempt, not an eligible one** —
   `Qualification.cpp:135-144`. With two proved attempts at one owner
   target, if the first is ineligible the consumer is refused although an
   eligible owner proof exists (`OwnerChoice.owner_may_pick_ineligible_proof`).
   Conservative, so not a soundness problem, but it can lose a proof.
   Prefer an eligible proved attempt (the graph would need to resolve
   owners after eligibility, or keep all proved candidates as alternatives).
4. **A proved attempt hides a refuted one at the same owner target** —
   same lines (`OwnerChoice.proved_attempt_hides_refutation`). This is fine
   when the proof used more premises than the counterexample (a guarded proof
   beside a plain counterexample). It goes against the "a refutation wins"
   rule in `src/lowering/AssumptionDependencies.h:52-56` if two attempts with the same
   premises disagree. Worth an explicit check that disagreeing attempts
   have different premise sets.
5. **"no-landing-at" is not final** — `Replay.cpp:445-458` records the stop
   and then `continue`s; a later refuting ancestor clears it
   (`no_job_rung_is_not_final`). Correct as coded (the root refutation stands
   on its own), but `stop_reason` in a saved chain can name a rung that was
   later overridden; readers of `replay.json` should not treat a
   mid-ladder "no-landing-at" as where the chain stopped.

## Optimizations

1. **Whole-map scan per premise** — `Qualification.cpp:311-316` loops over
   all of `stat.ownership` for every field premise of every node, to find
   the rows whose property is `entry`. `ownership` is a `std::map` keyed by
   `(property, instance)`, so `lower_bound({entry, ""})` visits only that
   property's rows. This is the nested-loop shape Agent.md rule 9 warns
   about (nodes × premises × all ownership rows).
2. `worst()`'s last check (`"unconditional"` present → `"unconditional"`)
   returns the same value as its fallback and can be dropped.
3. `resolve()` looks up every support identity twice (`ids.find` at
   `ProofGraph.cpp:102` and again at `:138`); keeping the resolved index
   from the first pass is enough. Minor.
