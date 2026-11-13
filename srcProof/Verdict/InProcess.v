(* The in-process engine: EBMC property status -> Verdict -> ProofLine
   status, in the two places that classify an isolated attempt, plus the
   BMC scout.

   models src/artifacts/MonitorProof.cpp:93-112 (verdictOf),
          src/artifacts/ProductProof.cpp:29-31 and src/artifacts/Redemption.cpp:42-45
            (unbounded),
          src/artifacts/ProductProof.cpp:482-552 (classify),
          src/artifacts/Redemption.cpp:605-656 (classify, second copy),
          src/artifacts/ProductProof.cpp:569-606 (the BMC scout).

   Abstractions: the --engine string becomes [engine] (EngBmc is the empty
   string, i.e. word-level BMC); IsolatedResult becomes [isolated] with the
   detail string reduced to "allocationFailure(detail)" ([i_alloc]). The
   witness audit inside MonitorProof (premise violated -> Inconclusive,
   MonitorProof.cpp:745-880) is folded into the Verdict input. *)

From Stdlib Require Import List Bool Arith Lia.
Import ListNotations.
From VevalProof Require Import Verdict.Words.

(* ebmc_propertiest::propertyt::statust (hw-cbmc ebmc_properties.h). *)
Inductive ebmc_status :=
| SPROVED | SPROVED_WITH_BOUND | SREFUTED | SREFUTED_WITH_BOUND
| SUNSUPPORTED | SINCONCLUSIVE | SUNKNOWN | SDROPPED
| SASSUMED | SDISABLED | SFAILURE.

Inductive pverdict := VProved | VProvedWithBound | VRefuted | VInconclusive
                    | VUnsupported | VTimeout | VError.

(* models src/artifacts/MonitorProof.cpp:93-112 *)
Definition verdict_of (s : ebmc_status) : pverdict :=
  match s with
  | SPROVED => VProved
  | SPROVED_WITH_BOUND => VProvedWithBound
  | SREFUTED | SREFUTED_WITH_BOUND => VRefuted
  | SUNSUPPORTED => VUnsupported
  | SINCONCLUSIVE | SUNKNOWN | SDROPPED => VInconclusive
  | _ => VError
  end.

Inductive engine := EngBmc | EngKInduction | EngBdd | EngIc3 | EngNewIc3 | EngAig | EngOther.

(* models src/artifacts/ProductProof.cpp:29-31 *)
Definition unbounded (e : engine) : bool :=
  match e with EngKInduction | EngBdd | EngIc3 | EngNewIc3 => true | _ => false end.

(* [i_liveness]: for a VUnsupported answer, whether MonitorProof refused
   because the monitor is not safety-only (MonitorProof.cpp:461-467) rather
   than because a property signal is missing or has another type here
   (MonitorProof.cpp:497-515).  Neither classifier reads it. *)
Record isolated := { i_timed_out : bool; i_verdict : pverdict; i_alloc : bool;
                     i_liveness : bool }.

(* models src/artifacts/ProductProof.cpp:482-552; [capped] is memoryKb > 0. *)
Definition classify_pp (capped : bool) (e : engine) (i : isolated) : word :=
  if i_timed_out i then WUnknown else
  match i_verdict i with
  | VError => WUnknown                   (* both the memory-cap and error branches *)
  | VProved => if unbounded e then WProved else WBoundedClean
  | VProvedWithBound => WBoundedClean
  | VRefuted => WRefuted
  | _ => WUnknown                         (* Inconclusive, Unsupported, Timeout *)
  end.

(* models src/artifacts/Redemption.cpp:605-656 *)
Definition classify_red (e : engine) (i : isolated) : word :=
  if i_timed_out i then WUnknown else
  match i_verdict i with
  | VError => WUnknown
  | VProved => if unbounded e then WProved else WBoundedClean
  | VProvedWithBound => WBoundedClean
  | VUnsupported => WUnsupported
  | VRefuted => WRefuted
  | _ => WUnknown
  end.

(* ---- Rule 7: a bounded question never answers `proved'. ---- *)
Theorem bounded_engine_never_proved : forall capped e i,
  unbounded e = false ->
  classify_pp capped e i <> WProved /\ classify_red e i <> WProved.
Proof.
  intros capped e i U; unfold classify_pp, classify_red; rewrite U.
  destruct (i_timed_out i); [split; discriminate|].
  destruct (i_verdict i); split; discriminate.
Qed.

Theorem proved_needs_unbounded_engine_and_proof : forall capped e i,
  classify_pp capped e i = WProved ->
  unbounded e = true /\ i_verdict i = VProved /\ i_timed_out i = false.
Proof.
  intros capped e i; unfold classify_pp.
  destruct (i_timed_out i); [discriminate|].
  destruct (i_verdict i); try discriminate; destruct (unbounded e); try discriminate; auto.
Qed.

(* EBMC's k-induction step failure is INCONCLUSIVE
   (hw-cbmc k_induction.cpp:342-346); it is never a refutation. *)
Theorem induction_step_failure_not_refuted : forall capped e t a,
  classify_pp capped e {| i_timed_out := t; i_verdict := verdict_of SINCONCLUSIVE; i_alloc := a; i_liveness := false |}
  = WUnknown.
Proof. intros; unfold classify_pp; destruct t; reflexivity. Qed.

(* The classifier never produces assume-only (that word is decided before
   any engine runs, ProductProof.cpp:311). *)
Theorem classify_never_assume_only : forall capped e i,
  classify_pp capped e i <> WAssumeOnly /\ classify_red e i <> WAssumeOnly.
Proof.
  intros; unfold classify_pp, classify_red; destruct (i_timed_out i); [split; discriminate|].
  destruct (i_verdict i); try destruct (unbounded e); split; discriminate.
Qed.

(* ---- BUG B4: the two copies of `classify' disagree. ----
   The same engine answer (Verdict::Unsupported) is `unknown' -- an
   undecided obligation -- from ProductProof.cpp:544-548, but the
   non-verdict `unsupported' from Redemption.cpp:637-638.  Neither reads
   WHY the monitor was refused.  Rule 7 reserves `unsupported' for a
   property no safety encoding can carry; Redemption also gives it to a
   binding failure ("this design has no `x'"), which is undecided. *)
Definition binding_failure : isolated :=
  {| i_timed_out := false; i_verdict := VUnsupported; i_alloc := false; i_liveness := false |}.

Theorem bug_classify_copies_disagree : forall capped e,
  classify_pp capped e binding_failure = WUnknown /\
  classify_red e binding_failure = WUnsupported.
Proof. intros; split; reflexivity. Qed.

(* And the mirror image: if a liveness refusal ever reached ProductProof's
   classify it would become `unknown'.  It does not today only because
   ProductProof.cpp:358-367 refuses non-safety monitors before any attempt
   (HAZARD H6: invariant held by that pre-check, not by classify). *)
Theorem hazard_pp_liveness_refusal_would_be_unknown : forall capped e,
  classify_pp capped e {| i_timed_out := false; i_verdict := VUnsupported;
                          i_alloc := false; i_liveness := true |} = WUnknown.
Proof. reflexivity. Qed.

(* Apart from that one input the copies agree. *)
Theorem classify_copies_agree_elsewhere : forall capped e i,
  i_verdict i <> VUnsupported \/ i_timed_out i = true ->
  classify_pp capped e i = classify_red e i.
Proof.
  intros capped e i H; unfold classify_pp, classify_red.
  destruct (i_timed_out i); [reflexivity|].
  destruct H as [H|H]; [|discriminate].
  destruct (i_verdict i); try reflexivity; contradiction.
Qed.

(* ---- The BMC scout, ProductProof.cpp:569-606 ---- *)
Definition with_scout (scout_bound_set : bool) (first : word) (scout : word) : word :=
  if weqb first WUnknown && scout_bound_set then
    (if weqb scout WRefuted || weqb scout WBoundedClean then scout else first)
  else first.

(* The scout runs with the empty engine (BMC), so it can never contribute
   `proved'. *)
Theorem scout_never_proves : forall capped sb e i si,
  with_scout sb (classify_pp capped e i) (classify_pp capped EngBmc si) = WProved ->
  classify_pp capped e i = WProved.
Proof.
  intros capped sb e i si H; unfold with_scout in H.
  destruct (weqb (classify_pp capped e i) WUnknown && sb); [|exact H].
  destruct (weqb (classify_pp capped EngBmc si) WRefuted
            || weqb (classify_pp capped EngBmc si) WBoundedClean) eqn:S; [|exact H].
  exfalso; exact (proj1 (bounded_engine_never_proved capped EngBmc si eq_refl) H).
Qed.

(* HAZARD H5: with --scout-bound, a proof request (k-induction) whose
   attempt was undecided is answered `bounded-clean'.  Rule 7 admits only
   proved/refuted/unknown for a proof request; this is correct only if the
   scout bound is read as part of the question (the detail says
   "by the BMC scout"). *)
Theorem hazard_scout_answers_proof_request_bounded :
  let first := classify_pp false EngKInduction {| i_timed_out := false; i_verdict := VInconclusive; i_alloc := false; i_liveness := false |} in
  let sc := classify_pp false EngBmc {| i_timed_out := false; i_verdict := VProvedWithBound; i_alloc := false; i_liveness := false |} in
  unbounded EngKInduction = true /\ with_scout true first sc = WBoundedClean.
Proof. split; reflexivity. Qed.

(* ---- Group receipts: which words may cross a context-group pipe. ----
   models src/artifacts/GroupResultLine.h:121-127 (the verdict whitelist of
   parseGroupResultLine).  [wide] is resultFields == 7; the word is the
   receipt's second field, with WOther for any other string. *)
Definition receipt_accepts (wide : bool) (w : word) : bool :=
  match w with
  | WProved | WRefuted | WUnknown => true
  | WBoundedClean | WUnsupported => wide
  | _ => false
  end.

(* assume-only, unattempted and unexpected strings never cross; the narrow
   (4-field) receipt cannot carry the two non-proof words at all, so a
   bounded answer there is a receipt failure, not a silent promotion. *)
Theorem receipt_whitelist : forall wide w,
  receipt_accepts wide w = true ->
  w = WProved \/ w = WRefuted \/ w = WUnknown \/
  (wide = true /\ (w = WBoundedClean \/ w = WUnsupported)).
Proof. intros wide w; destruct w; simpl; intros H; try discriminate; intuition. Qed.

(* Every word the Redemption classifier produces fits the wide receipt. *)
Theorem redemption_words_fit_wide_receipt : forall e i,
  receipt_accepts true (classify_red e i) = true.
Proof.
  intros e i; unfold classify_red; destruct (i_timed_out i); [reflexivity|].
  destruct (i_verdict i); try destruct (unbounded e); reflexivity.
Qed.

(* ---- The repaired Redemption classifier (2026-10-26). ----
   models src/artifacts/Redemption.cpp classify after the repair: `unsupported'
   only when the detail is livenessRefusalDetail(), i.e. the monitor was
   refused because no safety encoding carries it; every other Unsupported
   answer is `unknown', as in ProductProof. *)
Definition classify_red_fixed (e : engine) (i : isolated) : word :=
  if i_timed_out i then WUnknown else
  match i_verdict i with
  | VUnsupported => if i_liveness i then WUnsupported else WUnknown
  | _ => classify_red e i
  end.

(* B4 is closed: the binding failure is undecided in both copies. *)
Theorem fixed_binding_failure_unknown : forall capped e,
  classify_pp capped e binding_failure = WUnknown /\
  classify_red_fixed e binding_failure = WUnknown.
Proof. intros; split; reflexivity. Qed.

(* Rule 7: `unsupported' is said only for a property no safety encoding
   can carry. *)
Theorem fixed_unsupported_only_liveness : forall e i,
  classify_red_fixed e i = WUnsupported ->
  i_verdict i = VUnsupported /\ i_liveness i = true /\ i_timed_out i = false.
Proof.
  intros e i. unfold classify_red_fixed, classify_red.
  destruct (i_timed_out i) eqn:T; [discriminate|].
  destruct (i_verdict i), (unbounded e), (i_liveness i); intro H; try discriminate; auto.
Qed.

(* The two copies now agree on every non-liveness answer. *)
Theorem fixed_copies_agree : forall capped e i,
  i_liveness i = false -> classify_pp capped e i = classify_red_fixed e i.
Proof.
  intros capped e i L. unfold classify_pp, classify_red_fixed, classify_red.
  destruct (i_timed_out i); [reflexivity|]. destruct (i_verdict i); try reflexivity.
  rewrite L. reflexivity.
Qed.
