(* consflow_engine: the campaign adapter's decision for one Job.

   models src/verification/RunJob.cpp:24-43 (toolsFor ladder checks),
          src/verification/RunJob.cpp:44-56 (sbyDecision),
          src/verification/RunJob.cpp:96-113 (EBMC status per rung),
          src/verification/RunJob.cpp:160-176 (deadline, cancel, cleanup).

   Abstractions:
   - Decision.outcome/verdict strings become [outcome] and [option word]
     (empty verdict = None).  The result schema (Schema.inc) admits exactly
     proved/refuted/bounded-clean/unknown as verdicts.
   - The SBY cell token is the [token] of SbyCell.v; a non-numeric K in
     "bounded-clean-to-K=" would make std::stoul throw (-> outcome error);
     runSby only ever prints std::to_string(depth), so K is a nat here.
   - EBMC's JSON status string becomes [estatus], its proof_via [via]; the
     regex "[0-9]+-induction|BDD" (:100) is [VInduction]/[VBDD]. *)

From Stdlib Require Import List Bool Arith Lia Permutation.
Import ListNotations.
From VevalProof Require Import Verdict.Words Verdict.SbyCell.

Inductive outcome := OCompleted | OUnsupported | OError | ONotRun.

Record decision_t := { d_outcome : outcome; d_verdict : option word }.

(* models src/verification/RunJob.cpp:44-56 *)
Definition sby_decision (t : token) (stages_empty : bool) : decision_t :=
  match t with
  | TProvedByInduction => {| d_outcome := OCompleted; d_verdict := Some WProved |}
  | TRefuted => {| d_outcome := OCompleted; d_verdict := Some WRefuted |}
  | TBoundedClean _ => {| d_outcome := OCompleted; d_verdict := Some WBoundedClean |}
  | TRefused => {| d_outcome := OUnsupported; d_verdict := None |}
  | TBlocked => {| d_outcome := OError; d_verdict := None |}
  | _ => if stages_empty then {| d_outcome := ONotRun; d_verdict := None |}
         else {| d_outcome := OCompleted; d_verdict := Some WUnknown |}
  end.

(* models src/verification/RunJob.cpp:160 (deadline demotion), :165-168 (cancel)
   and :176 (cleanup).  Applied in that order. *)
Definition finalize (after_deadline cancelled clean : bool) (d : decision_t) : decision_t :=
  let d1 := if after_deadline then
              match d_verdict d with
              | Some WProved | Some WRefuted | Some WBoundedClean =>
                  {| d_outcome := d_outcome d; d_verdict := Some WUnknown |}
              | _ => d end
            else d in
  let d2 := if cancelled then
              match d_outcome d1 with
              | OError => d1
              | _ => {| d_outcome := OCompleted; d_verdict := Some WUnknown |}  (* launched *)
              end
            else d1 in
  if clean then d2 else {| d_outcome := OError; d_verdict := None |}.

(* The SBY job: toolsFor admits ladders of prove/bmc rungs (abc pdr: prove
   only), then runSby, then sbyDecision, then finalize. *)
Definition sby_job (enc prep : bool) (eng : engines) (live : bool) (ss : list stage)
  (after_deadline cancelled clean : bool) : decision_t :=
  finalize after_deadline cancelled clean
    (sby_decision (run_cell enc prep eng live ss) (match ss with [] => true | _ => false end)).

Theorem sby_job_bmc_never_proved : forall enc prep eng live ss a c cl,
  (forall s, In s ss -> st_mode s <> MProve) ->
  d_verdict (sby_job enc prep eng live ss a c cl) <> Some WProved.
Proof.
  intros enc prep eng live ss a c cl Hm H.
  assert (Hn := bmc_cell_never_proved enc prep eng live ss Hm).
  unfold sby_job, finalize in H.
  destruct (run_cell enc prep eng live ss) eqn:R; simpl in H;
    try (destruct ss); destruct a, c, cl; simpl in H; try discriminate; congruence.
Qed.

(* Every verdict the adapter writes is one of the four admitted words. *)
Theorem sby_job_verdict_in_schema : forall enc prep eng live ss a c cl w,
  d_verdict (sby_job enc prep eng live ss a c cl) = Some w ->
  w = WProved \/ w = WRefuted \/ w = WBoundedClean \/ w = WUnknown.
Proof.
  intros enc prep eng live ss a c cl w H; unfold sby_job, finalize in H.
  destruct (run_cell enc prep eng live ss); simpl in H;
    try (destruct ss); destruct a, c, cl; simpl in H; inversion H; auto.
Qed.

(* A non-verdict outcome never carries a verdict word. *)
Theorem unsupported_has_no_verdict : forall enc prep eng live ss a c cl,
  d_outcome (sby_job enc prep eng live ss a c cl) = OUnsupported ->
  d_verdict (sby_job enc prep eng live ss a c cl) = None.
Proof.
  intros enc prep eng live ss a c cl; unfold sby_job, finalize.
  destruct (run_cell enc prep eng live ss); simpl;
    try (destruct ss); destruct a, c, cl; simpl; congruence.
Qed.

(* After the deadline, a decisive word is never published. *)
Theorem no_decision_after_deadline : forall c cl d,
  d_verdict (finalize true c cl d) <> Some WProved /\
  d_verdict (finalize true c cl d) <> Some WRefuted /\
  d_verdict (finalize true c cl d) <> Some WBoundedClean.
Proof.
  intros c cl [o v]; unfold finalize; simpl.
  destruct v as [w|]; [destruct w|]; destruct c, cl; simpl;
    try destruct o; repeat split; discriminate.
Qed.

(* BUG B2 (consequence at the job level): a base-case counterexample whose
   trace file cannot be opened becomes outcome `unsupported', a
   non-verdict, instead of an undecided `unknown'. *)
Theorem bug_unreadable_trace_job_unsupported :
  sby_job true false ESmtbmc false [fail_with_unreadable_trace] false false true
  = {| d_outcome := OUnsupported; d_verdict := None |}.
Proof. reflexivity. Qed.

Theorem missing_trace_job_unknown :
  sby_job true false ESmtbmc false [fail_without_trace] false false true
  = {| d_outcome := OCompleted; d_verdict := Some WUnknown |}.
Proof. reflexivity. Qed.

(* ------------------------------------------------------------------ *)
(* EBMC.                                                                *)

Inductive emethod := MKInduction | MBdd | MAig | MBmcMethod | MOtherMethod.

(* models src/verification/RunJob.cpp:35-37: the ladder mode must be bmc for
   methods bmc/aig and prove for k-induction/bdd. *)
Definition ebmc_ladder_ok (m : emethod) (md : mode) : bool :=
  match m, md with
  | (MBmcMethod | MAig), MBmc => true
  | (MKInduction | MBdd), MProve => true
  | _, _ => false
  end.

Inductive via := VInduction | VBDD | VOtherVia.

Inductive estatus :=
| EProved (v : via) | EProvedUpTo (n : nat) | ERefuted | ERefutedUpTo (n : nat)
| EAssumed | EFailure | EUnsupported | EDisabled | EOtherStatus.

(* One rung: Some decision stops the ladder; None continues.
   models src/verification/RunJob.cpp:99-111. [all_assumed] is the premise
   check at :105. Note: the rung's mode is NOT an input. *)
Definition ebmc_rung (s : estatus) (all_assumed : bool) : option decision_t :=
  match s with
  | EProved VInduction | EProved VBDD => Some {| d_outcome := OCompleted; d_verdict := Some WProved |}
  | EProved VOtherVia => Some {| d_outcome := OCompleted; d_verdict := Some WUnknown |}
  | EProvedUpTo _ => Some {| d_outcome := OCompleted; d_verdict := Some WBoundedClean |}
  | ERefuted | ERefutedUpTo _ =>
      Some {| d_outcome := OCompleted;
              d_verdict := Some (if all_assumed then WRefuted else WUnknown) |}
  | EAssumed | EFailure => Some {| d_outcome := OError; d_verdict := None |}
  | EUnsupported => Some {| d_outcome := OUnsupported; d_verdict := None |}
  | EDisabled => Some {| d_outcome := ONotRun; d_verdict := None |}
  | EOtherStatus => None
  end.

Fixpoint ebmc_ladder (rungs : list (estatus * bool)) : decision_t :=
  match rungs with
  | [] => {| d_outcome := OCompleted; d_verdict := Some WUnknown |}   (* Decision default *)
  | (s, a) :: rest => match ebmc_rung s a with Some d => d | None => ebmc_ladder rest end
  end.

(* EBMC's k-induction step failure is reported INCONCLUSIVE
   (third_party/hw-cbmc/src/ebmc/k_induction.cpp:342-346), which the
   adapter does not recognise and passes over: an induction-step failure
   alone is never refuted. *)
Theorem ebmc_inconclusive_never_refuted : forall rungs,
  Forall (fun r => fst r = EOtherStatus) rungs ->
  ebmc_ladder rungs = {| d_outcome := OCompleted; d_verdict := Some WUnknown |}.
Proof.
  intros rungs H; induction H as [|[s a] rest Hs _ IH]; [reflexivity|].
  simpl in *; subst s; exact IH.
Qed.

(* HAZARD H2: the EBMC decision does not consult the rung's mode.  A
   ladder accepted by toolsFor as a bounded question (method bmc, mode
   bmc) would be answered `proved' if EBMC ever printed PROVED with an
   induction proof_via, and a proof ladder (k-induction) would be answered
   bounded-clean on "PROVED up to bound N". Correct today only because
   EBMC's word-level BMC sets PROVED only for exists-path properties
   (hw-cbmc bmc.cpp:51) and k-induction never leaves PROVED_WITH_BOUND
   (k_induction.cpp:279-366). *)
Theorem hazard_ebmc_mode_blind :
  ebmc_ladder_ok MBmcMethod MBmc = true /\
  d_verdict (ebmc_ladder [(EProved VInduction, true)]) = Some WProved /\
  ebmc_ladder_ok MKInduction MProve = true /\
  d_verdict (ebmc_ladder [(EProvedUpTo 5, true)]) = Some WBoundedClean.
Proof. repeat split. Qed.

(* HAZARD H2b: "REFUTED up to bound N" -- EBMC's word for an exists-path
   property with NO witness path within N (bmc.cpp:68-74) -- is mapped to
   `refuted'.  Safe only while every target is a universal assert. *)
Theorem hazard_refuted_up_to_bound_is_refuted :
  d_verdict (ebmc_ladder [(ERefutedUpTo 7, true)]) = Some WRefuted.
Proof. reflexivity. Qed.

(* An EBMC `proved' always names an audited proof method. *)
Theorem ebmc_proved_needs_audited_method : forall rungs,
  d_verdict (ebmc_ladder rungs) = Some WProved ->
  exists r, In r rungs /\ (fst r = EProved VInduction \/ fst r = EProved VBDD).
Proof.
  induction rungs as [|[s a] rest IH]; simpl; intros H; [discriminate|].
  destruct s as [v| | | | | | | |].
  - exists (EProved v, a); split; [left; reflexivity|].
    destruct v; simpl in *; auto; discriminate.
  - discriminate.
  - destruct a; discriminate.
  - destruct a; discriminate.
  - discriminate.
  - discriminate.
  - discriminate.
  - discriminate.
  - destruct (IH H) as [r [I R]]; exists r; auto.
Qed.

(* ---- The repaired cell, at the job level (2026-10-26). ---- *)
Definition sby_job_fixed (enc prep : bool) (eng : engines) (live : bool) (ss : list stage)
  (after_deadline cancelled clean : bool) : decision_t :=
  finalize after_deadline cancelled clean
    (sby_decision (run_cell_fixed enc prep eng live ss) (match ss with [] => true | _ => false end)).

(* B2 is closed: the unreadable counterexample is an `error' (undecided),
   not the non-verdict `unsupported'. *)
Theorem fixed_unreadable_trace_job_error :
  sby_job_fixed true false ESmtbmc false [fail_with_unreadable_trace] false false true
  = {| d_outcome := OError; d_verdict := None |}.
Proof. reflexivity. Qed.

(* `unsupported' at the job level now means the translator could not encode
   the property. *)
Theorem fixed_job_unsupported_only_untranslatable : forall enc prep eng live ss a c cl,
  d_outcome (sby_job_fixed enc prep eng live ss a c cl) = OUnsupported -> enc = false.
Proof.
  intros enc prep eng live ss a c cl H. unfold sby_job_fixed, finalize in H.
  destruct (run_cell_fixed enc prep eng live ss) eqn:R;
    try (apply (fixed_refusal_only_untranslatable _ _ _ _ _ R));
    destruct a, c, cl, ss; simpl in H; try discriminate.
Qed.
