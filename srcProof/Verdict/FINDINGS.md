# Verdict: findings

## Repair status (2026-10-26)

- B1 **fixed** (`SbyEngine.cpp`): the plain-refutation branch now requires
  `!untrustedRefutation`, so the liveness lasso check is live again.
- B2 **fixed** (`Sby.cpp`, `SvaMonitor.cpp`): an unreadable trace, a missing
  plugin, or a helper killed by a signal / out of memory (new exit code 4 from
  the SVA compiler) is an `error` (undecided), not `unsupported`.
- B3 **fixed** (`SbyEngine.cpp`): a liveness row the translator refuses keeps
  `unsupported` (rule 7; the branch's own comment says a refusal reaches no solver and
  is not an undecided result). Coq: `fixed_refused_liveness_stays_unsupported`,
  `fixed_refusal_keeps_word`.
- B4 **fixed** (`Redemption.cpp`): `unsupported` only for the liveness refusal
  detail; other `Unsupported` answers become `unknown`, as in ProductProof.
- B5 **fixed** (`SbyEngine.cpp`): a row whose detail starts with `error:` is never
  an escalation candidate.

Scope: how an engine or backend status becomes a verdict word, and how the
words are summarised. The reference is docs/agent.md rule 7, plus the
claims the code makes about itself in comments.

Files (build in this order, `cd srcProof && coqc -R . VevalProof Verdict/<f>.v`):
`Words.v` (shared word type and counters), `SbyCell.v` (native SBY cell,
`src/verification/SbyRunner.cpp`), `SbyEscalation.v` (`--escalate sby`,
`src/artifacts/SbyEngine.cpp`), `Adapter.v` (`consflow_engine`,
`src/verification/RunJob.cpp`), `InProcess.v` (`MonitorProof`/`ProductProof`/
`Redemption` classifiers, `GroupResultLine.h`), `FastRefute.v`
(`src/bmc/TaskBackend.cpp`, `TaskContext.cpp`), `Summary.v`
(`src/artifacts/VerdictReport.cpp`).

What the models leave out: strings become enumerations with a catch-all
"other" constructor. Log regexes and VCD read-back become booleans. File
system steps become booleans. SBY's and EBMC's own behaviour is taken as
input, not modelled, except where a hazard depends on it (cited to
`third_party/hw-cbmc` or SBY's `sby_engine_smtbmc.py`).

Hazards (2026-10-27): H3 **fixed** (`ResultWriter.cpp`: an unexpected status lands in an `unclassified` bucket; Coq `total_fixed_counts_every_row`). H7 **fixed** (every adapter failure leaves `unknown` on a liveness row; Coq `fixed_adapter_failed_one_word`). H8 **fixed** (a `blocked` cell is counted as an adapter failure). H1, H2 (unreachable), H4, H5 (rule-7 readings), H6 (guarded by the earlier refusal) unchanged.

## Bug

**B1. The liveness lasso check in the escalation driver never runs.**
`src/artifacts/SbyEngine.cpp:514` (`verdict == "refuted" && auditCertifies`) is
tested before `untrustedRefutation` (`:489-494`, `:523`). So the clause
`!isSafetyOnly() && livenessAudit != "checked"` can never change the result.
Two comments claim the driver enforces this check itself: SbyEngine.h:36-41
(rule 4) and SbyEngine.cpp:477-487 ("the adapter does not get to certify its
own refutation"). The test `test/tools/sby_check.py:636-639` only greps for
the source text.
Concrete input: the row's status is `unsupported` and its detail begins with
the liveness refusal sentence. The monitor is not safety-only. The adapter
prints `sby_verdict refuted` and `audit all-premises-hold`, with no
`liveness_audit` line. The row becomes `refuted`.
Coq: `bug_liveness_refuted_without_lasso`, `liveness_clause_is_dead`.
The shipped `consflow_sby` does not trigger this. It prints `refuted` only
when its own lasso check passed (Sby.cpp:252). Any other adapter allowed by
`VEVAL_SBY_ADAPTER` or a `.py` test double can trigger it.

**B2. A runtime failure inside the SBY cell is reported as `unsupported`.**
`runSby` turns every `Unsupported` exception into `refused-by-translator`
(`src/verification/SbyRunner.cpp:266`). `sbyDecision` turns that into outcome
`unsupported` (`src/verification/RunJob.cpp:52`). The exceptions come from more
than the translator:
- `trace unreadable` after SBY said FAIL (Sby.cpp:160);
- a helper that exits non-zero, e.g. the yosys observation pass or the SVA
  compiler hitting the memory limit (Sby.cpp:36);
- a missing plugin (Sby.cpp:28, 31; reached inside the stage loop at :213).

Rule 7 keeps `unsupported` for a property no safety encoding can carry, and
never counts it as undecided. These runs leave the row out of the undecided
count. A FAIL with no trace at all is handled differently: it becomes
`refuted-unaudited`, which becomes `unknown`.
Concrete input: a bmc rung where SBY's status is FAIL and the basecase log
line is absent. One trace `engine_0/trace.vcd` is listed but cannot be
opened. The token is `refused-by-translator` and the result is
`{outcome: unsupported, verdict: null}`.
Coq: `bug_unreadable_counterexample_is_refusal`, `missing_trace_is_unaudited`,
`bug_unreadable_trace_job_unsupported`, `missing_trace_job_unknown`.

**B3. A liveness row that the translator refuses is turned from `unsupported`
into `unknown` (needs a ruling).**
`src/artifacts/SbyEngine.cpp:561`. The row came in as `unsupported` (the
non-co-safety refusal). It is offered to the native helper. The helper
refuses the shape (`refused-by-translator`). The tally files it as "refused
as liveness", which `SbyEngine.h:146-150` says is "kept apart from
undecided". But the row's status becomes `unknown`, so `ResultWriter` counts
it in the undecided bucket. Rule 7 says such a property is never counted as
undecided. Against this: the header says "an uncertain liveness attempt
becomes unknown". Leiqi should rule whether a translator refusal counts as
an "attempt".
Concrete input: status `unsupported` with the liveness prefix, the monitor
not safety-only, and `sby_verdict refused-by-translator`. The result is
tally `refusedLiveness` and status `unknown`.
Coq: `bug_refused_liveness_becomes_unknown`.

**B4. The two copies of `classify` give different words for the same engine
answer.**
`Verdict::Unsupported` becomes `unknown` in `src/artifacts/ProductProof.cpp:544-548`
(the final else). It becomes `unsupported` in `src/artifacts/Redemption.cpp:637-638`.
Neither looks at why the answer was Unsupported. MonitorProof returns it for
liveness (`MonitorProof.cpp:461-467`) and also for a binding failure: "this
design has no `x'" or a type mismatch (`:497-515`). So Redemption labels a
binding failure `unsupported`, a non-verdict, although it is undecided under
rule 7. ProductProof gets the liveness case right only because of an earlier
check (H6).
Concrete input: `isolated = {timedOut: false, verdict: Unsupported}` from a
missing property signal, with any engine. ProductProof gives `unknown` and
Redemption gives `unsupported`.
Coq: `bug_classify_copies_disagree`. On every other input the two copies
agree: `classify_copies_agree_elsewhere`.

**B5. A row whose attempt errored is escalated after all, when the BMC scout
then timed out.**
`src/artifacts/SbyEngine.cpp:129-131` says an errored row "is likewise left
alone". But `escalationReason` searches the whole detail for the substring
`timeout` (`:151`). After an errored first attempt, `ProductProof.cpp:599-600`
appends `; BMC scout also failed: timeout`. That makes the row a candidate.
Concrete input: the in-process detail is
`error: <engine text>; BMC scout also failed: timeout`. The reason becomes
`timeout`, so the row is escalated.
Coq: `bug_errored_row_escalated_via_scout_clause` (the intended behaviour is
`errored_row_not_escalated`).

## Hazard

- **H1. The escalation driver trusts the adapter's proof and bound words.**
  `SbyEngine.cpp:502-513` maps `proved-by-induction` to `proved`, and maps any
  `bounded-clean-to-K=<text>` to `bounded-clean`. It does not check the
  requested ladder or the value of K. This is correct only because the
  native adapter makes `proved-by-induction` only on a prove rung with a full
  receipt (proved: `bmc_cell_never_proved`, `composed_bmc_ladder_never_proved`).
  Nothing in the driver enforces it (`driver_believes_proof_token`).
- **H2. EBMC decisions do not look at the mode** (`Adapter.cpp:99-104`,
  `MonitorProof.cpp:93-112`). `toolsFor` accepts method bmc with a bmc
  ladder, yet a PROVED with an `N-induction` proof_via would still map to
  `proved`. A k-induction ladder that got "PROVED up to bound N" would map to
  `bounded-clean`. Today EBMC never produces either: `bmc.cpp:51` sets PROVED
  only for exists-path properties, and `k_induction.cpp:279-366` never leaves
  PROVED_WITH_BOUND. Coq: `hazard_ebmc_mode_blind`.
  **H2b.** `REFUTED up to bound N` maps to `refuted` (`Adapter.cpp:104`;
  in-process `MonitorProof.cpp:102`). For an exists-path property this
  status means "no path within N", which is a bounded non-result. This is
  safe only while every target is a universal assert. Coq:
  `hazard_refuted_up_to_bound_is_refuted`.
- **H3. `writeByVerdict` silently drops rows with an unexpected status.**
  `ResultWriter.cpp:322` skips any status outside the six words and
  `unattempted`. The row disappears from the buckets, the listing and the
  total. The status is read unvalidated (`ProductProof.cpp:818`). Coq:
  `hazard_unknown_status_dropped` (one row, total 0); `total_le_rows`.
- **H4. A whole-design (uncut) fast_refute round keeps `refuted` even when
  the independent original-model check disagrees** with `bounded-clean`
  (`TaskContext.cpp:124-127`). Rule 7 allows this because nothing was cut.
  The disagreement appears only in the reason text. Coq:
  `whole_design_keeps_refuted_on_disagreement`.
- **H5. The BMC scout answers a proof request with `bounded-clean`**
  (`ProductProof.cpp:590-593`). This is consistent with rule 7 only if
  `--scout-bound` is read as part of the question. Coq:
  `hazard_scout_answers_proof_request_bounded`. The scout can never add
  `proved`: `scout_never_proves`.
- **H6. ProductProof's `classify` would turn a liveness refusal into `unknown`.**
  This does not happen today only because `ProductProof.cpp:358-367` refuses
  non-safety monitors before any attempt. Coq:
  `hazard_pp_liveness_refusal_would_be_unknown`.
- **H7. The same tally `adapterFailed` leaves different words on a liveness
  row.** If the product could not be written (`SbyEngine.cpp:319-390`), the
  row stays `unsupported`. If the adapter failed or its caps were refused
  (`:294`, `:411`, `:449`), the row becomes `unknown`. Coq: `adapter_failed_two_words`.
- **H8. A `blocked` cell is counted as "still undecided".** `blocked` means
  SBY or Yosys reported ERROR, or cleanup was unconfirmed (Sby.cpp:241, 261).
  So does any other unexpected adapter word. These are not counted as
  adapter failures (`SbyEngine.cpp:566-573`). The word stays safe (never a
  decision), but the attribution is lost (rule 8). Coq:
  `unexpected_adapter_word_undecided`.

## Optimization

- B4 comes from copying `classify`, `unbounded` and `renderDetail` into
  `Redemption.cpp` (its own comment at `:37-40`). Sharing one classifier
  would remove the disagreement.
- B1 is fixed by testing `untrustedRefutation` first, or by adding
  `&& !untrustedRefutation` to `:514`. Once fixed, the dead clause carries
  real weight.
- `stockOutcome`'s engine loop (`TaskBackend.cpp:32-56`) equals "proved if
  any engine has a proof receipt, else refuted if any engine has a
  counterexample, else the initial word". It can be written as two
  `any_of` calls. Coq: `fold_closed`.
- The INDEX total equals the number of rows that have a bucket
  (`total_counts_rows_with_a_bucket`). Printing `rows - total` as a
  "dropped" line would close H3 at no cost.

## Proved

Rule 7 properties of the native cell (`SbyCell.v`):
- `stage_proved_inv`: a rung yields `proved-by-induction` only in prove mode,
  with SBY PASS and (abc pdr, or "induction successful" AND "basecase pass").
- `smtbmc_proved_needs_basecase_and_induction`.
- `bmc_ladder_never_proved`, `bmc_cell_never_proved`: a ladder with no prove
  rung never yields the proof token.
- `prove_ladder_never_bounded`: a ladder with no bmc rung never yields bounded-clean.
- `stage_refuted_inv`: `refuted` needs FAIL, a basecase that is FAIL or
  absent, at least one non-induction trace, and every such trace readable
  with its premises holding.
- `induction_only_traces_never_refuted`, `basecase_pass_never_refuted`: an
  induction-step failure alone never refutes.
- `unexpected_status_no_word`: an unexpected SBY status token gives no word.
- `run_cell_total`.

Escalation driver (`SbyEscalation.v`):
- `escalation_only_touches_unknown_or_unsupported`,
  `assume_only_never_escalated`, `bounded_clean_never_escalated`: nothing is
  ever downgraded.
- `escalated_proved_only_from_proof_token`, `composed_bmc_ladder_never_proved`.
- `map_answer_matches_untrusted`: the branch order is modelled faithfully.
- `tallies_sum_to_considered`: the eight outcomes always sum to
  `considered`. `tallies_order_independent`, `whole_design_subset`.
- `decided_is_proved_plus_refuted`, `non_decisions_not_decided`: the engine
  split's "decided" counts exactly the proved and refuted rows.
  bounded-clean, unsupported, assume-only and unknown never add to it.
- `proved_bucket_exact`, `bounded_clean_has_own_bucket`,
  `assume_only_in_no_bucket`, `split_order_independent`.

Adapter (`Adapter.v`):
- `sby_job_bmc_never_proved`, `sby_job_verdict_in_schema` (only the four
  schema words), `unsupported_has_no_verdict`, `no_decision_after_deadline`.
- `ebmc_inconclusive_never_refuted`: an EBMC induction-step failure leads to `unknown`.
- `ebmc_proved_needs_audited_method`.

In-process (`InProcess.v`):
- `bounded_engine_never_proved` (both classifiers).
- `proved_needs_unbounded_engine_and_proof`, `induction_step_failure_not_refuted`.
- `classify_never_assume_only`, `classify_copies_agree_elsewhere`,
  `scout_never_proves`.
- `receipt_whitelist`, `redemption_words_fit_wide_receipt`: group receipts
  never carry assume-only or unexpected strings. The narrow receipt carries
  only proved, refuted and unknown.

fast_refute (`FastRefute.v`):
- `stock_bmc_never_proved`, `stock_prove_never_bounded`,
  `stock_smt_proved_needs_both_receipts`, `stock_refuted_needs_fail_and_trace`,
  `induction_step_failure_never_refuted`, `unexpected_status_is_error`.
- `stock_order_independent`: the verdict does not depend on engine order.
- `cut_refuted_is_confirmed`: on a cut design, `refuted` only after
  original-model confirmation. `smt_round_refuted_confirmed`,
  `rounds_never_upgrade`.

Summary (`Summary.v`):
- `proved_bucket_exact`, `bounded_clean_not_in_proved`,
  `non_verdicts_not_unknown`, `counts_order_independent`,
  `total_counts_rows_with_a_bucket`, `total_le_rows`.
