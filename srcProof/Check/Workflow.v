(* Model of the scheduling and adoption decisions in src/workflow/VerificationWorkflow.cpp.

   Abstractions: SQLite rows are records of the columns the decisions read;
   Result/2 JSON is reduced to (bound job, outcome, verdict, cancelled,
   carries a lifted guarantee); file paths and ids are naturals; the solver,
   the adapter and the qualifier are inputs.  The dynamic queue (push_back
   during iteration, Workflow.cpp:314) is modelled by the sequence of ids the
   loop visits. *)

From Stdlib Require Import List Bool Arith Lia.
Import ListNotations.

Inductive outcome := OCompleted | OUnsupported | ONotRun | OError.
Inductive verdict := VProved | VRefuted | VOther.

Inductive pstatus :=
| Pending | Running | Solved | Reused | SkippedDecided | AdapterFailed
| Unsupported | NotRun | Deferred | RefutedUnderGuarantee.

Definition is_completed (o : outcome) : bool :=
  match o with OCompleted => true | _ => false end.

(* models src/workflow/VerificationWorkflow.cpp:40-48 (resultStatus) *)
Definition result_status (has_guarantee : bool) (o : outcome) (v : verdict) (reused : bool) : pstatus :=
  if has_guarantee && is_completed o && (match v with VRefuted => true | _ => false end)
  then RefutedUnderGuarantee
  else match o with
       | OCompleted => if reused then Reused else Solved
       | OUnsupported => Unsupported
       | ONotRun => NotRun
       | OError => AdapterFailed
       end.

(* A guarded counterexample is never filed as an ordinary solved/reused
   answer, whether fresh or adopted on resume (SPEC-veval-check-reuse §3 4c). *)
Theorem guarded_refutation_labelled : forall reused,
  result_status true OCompleted VRefuted reused = RefutedUnderGuarantee.
Proof. reflexivity. Qed.

Theorem plain_never_refuted_under_guarantee : forall o v r,
  result_status false o v r <> RefutedUnderGuarantee.
Proof. intros [] [] []; simpl; discriminate. Qed.

(* ------------------------------------------------------------------ *)
(* One step of the attempt loop (Workflow.cpp:301-322).                *)

Inductive mode := Off | On | Compare.

Definition mode_eqb (a b : mode) : bool :=
  match a, b with Off, Off | On, On | Compare, Compare => true | _, _ => false end.

Record row := {
  r_has_result : bool;        (* result_path IS NOT NULL *)
  r_adapter_failed : bool;    (* status = 'adapter-failed' *)
  r_paired : bool;            (* pair_id IS NOT NULL *)
  r_guarded : bool            (* plain_job_id IS NOT NULL *)
}.

Inductive action := AContinue | ASkipDecided | ARun.

(* models src/workflow/VerificationWorkflow.cpp:318-322 *)
Definition step_action (m : mode) (r : row) (decided : bool) : action :=
  if r_has_result r || r_adapter_failed r then AContinue
  else if negb (mode_eqb m Compare && r_paired r) && decided then ASkipDecided
  else ARun.

(* A Job that already has a Result (fresh or adopted) is never launched
   again: no second solver invocation for the same Job. *)
Theorem answered_never_rerun : forall m r d,
  r_has_result r = true -> step_action m r d = AContinue.
Proof. intros m r d H. unfold step_action. rewrite H. reflexivity. Qed.

(* Early stop: once the source is decided, no unpaired Job is launched. *)
Theorem decided_not_launched : forall m r,
  negb (mode_eqb m Compare && r_paired r) = true -> step_action m r true <> ARun.
Proof.
  intros m r H. unfold step_action. rewrite H.
  destruct (r_has_result r || r_adapter_failed r); discriminate.
Qed.

(* Compare mode: early stop never skips either side of an established pair
   (SPEC-veval-check-reuse §2). *)
Theorem compare_pair_not_skipped : forall r d,
  r_paired r = true -> step_action Compare r d <> ASkipDecided.
Proof.
  intros r d H. unfold step_action. rewrite H. simpl.
  destruct (r_has_result r || r_adapter_failed r); discriminate.
Qed.

(* models src/workflow/VerificationWorkflow.cpp:305-307 (when to build or reload a pair) *)
Definition prepare_guard (m : mode) (r : row) (scheduled decided : bool) : bool :=
  negb (mode_eqb m Off) && negb (r_guarded r) && negb scheduled &&
  ((mode_eqb m Compare && r_paired r) ||
   (negb (r_has_result r) && negb (r_adapter_failed r) && negb decided)).

Theorem off_never_prepares : forall r s d, prepare_guard Off r s d = false.
Proof. reflexivity. Qed.

Theorem on_prepares_only_undecided : forall r s d,
  prepare_guard On r s d = true -> d = false /\ r_has_result r = false /\ r_guarded r = false.
Proof.
  intros r s d H. unfold prepare_guard in H. simpl in H.
  destruct (r_guarded r), s, (r_has_result r), (r_adapter_failed r), d; simpl in H;
    try discriminate; auto.
Qed.

(* Each Job is prepared at most once per invocation, however often it is
   re-queued: the `scheduled' set (Workflow.cpp:300, :305, :308). *)
(* models src/workflow/VerificationWorkflow.cpp:300-308 (the scheduled set guarding reuse.prepare) *)
Fixpoint walk (want : nat -> bool) (q sched : list nat) : list nat :=
  match q with
  | [] => []
  | id :: r =>
      if want id && negb (existsb (Nat.eqb id) sched)
      then id :: walk want r (id :: sched)
      else walk want r sched
  end.

Lemma walk_not_sched : forall want q sched x,
  In x (walk want q sched) -> ~ In x sched.
Proof.
  induction q as [|id r IH]; intros sched x H; simpl in H; [contradiction|].
  destruct (want id && negb (existsb (Nat.eqb id) sched)) eqn:W.
  - destruct H as [H|H].
    + subst. apply andb_true_iff in W as [_ N]. apply negb_true_iff in N.
      intro I. assert (existsb (Nat.eqb x) sched = true) by
        (apply existsb_exists; exists x; split; auto; apply Nat.eqb_refl). congruence.
    + intro I. apply (IH (id :: sched) x H). right. exact I.
  - exact (IH sched x H).
Qed.

Theorem prepared_at_most_once : forall want q, NoDup (walk want q []).
Proof.
  intros want q. generalize (@nil nat) as sched.
  induction q as [|id r IH]; intro sched; simpl; [constructor|].
  destruct (want id && negb (existsb (Nat.eqb id) sched)); auto.
  constructor; auto. intro I. apply (walk_not_sched want r (id :: sched) id I). left. reflexivity.
Qed.

(* ------------------------------------------------------------------ *)
(* Plain Job status after its guarded partner, on mode                 *)
(* (Workflow.cpp:347-352; SPEC-veval-check-reuse §2 table).            *)

(* models src/workflow/VerificationWorkflow.cpp:347-352 *)
Definition plain_after_guarded (decided : bool) (guarded_verdict : option verdict) : pstatus :=
  if decided then SkippedDecided
  else match guarded_verdict with Some VProved => Deferred | _ => Pending end.

Theorem plain_transition_table :
  plain_after_guarded true (Some VProved) = SkippedDecided /\
  plain_after_guarded false (Some VRefuted) = Pending /\
  plain_after_guarded false (Some VOther) = Pending /\
  plain_after_guarded false None = Pending /\
  plain_after_guarded false (Some VProved) = Deferred.
Proof. repeat split. Qed.

(* A deferred or pending plain Job is not skipped at the end of the queue
   unless the source is decided: step_action treats both alike. *)
Theorem deferred_plain_runs_when_undecided : forall m r,
  r_has_result r = false -> r_adapter_failed r = false ->
  step_action m r false = ARun.
Proof.
  intros m r H A. unfold step_action. rewrite H, A. simpl.
  destruct (negb (mode_eqb m Compare && r_paired r)); reflexivity.
Qed.

(* ------------------------------------------------------------------ *)
(* Adopting saved Results (Workflow.cpp:230-280).                      *)

Section Adopt.
  Variable R : Type.
  Variable completed : R -> bool.

  Inductive sel := NoSel | Pick (r : R) | Err.

  (* models src/workflow/VerificationWorkflow.cpp:258-263 for one Job id *)
  Definition adopt_step (s : sel) (r : R) : sel :=
    match s with
    | Err => Err
    | Pick p => if completed p then (if completed r then Err else Pick p) else Pick r
    | NoSel => Pick r
    end.

  Definition adopt (rs : list R) : sel := fold_left adopt_step rs NoSel.

  Lemma adopt_err_stays : forall rs, fold_left adopt_step rs Err = Err.
  Proof. induction rs; simpl; auto. Qed.

  Lemma adopt_keep_completed : forall rs p,
    completed p = true -> filter completed rs = [] -> fold_left adopt_step rs (Pick p) = Pick p.
  Proof.
    induction rs as [|r rs IH]; intros p C F; simpl; auto.
    simpl in F. destruct (completed r) eqn:Cr; [discriminate|].
    rewrite C. apply IH; auto.
  Qed.

  Lemma adopt_unique_from : forall rs s r0,
    (s = NoSel \/ exists p, s = Pick p /\ completed p = false) ->
    filter completed rs = [r0] -> fold_left adopt_step rs s = Pick r0.
  Proof.
    induction rs as [|r rs IH]; intros s r0 S F; simpl in F; [discriminate|].
    simpl. destruct (completed r) eqn:Cr.
    - inversion F; subst.
      assert (adopt_step s r0 = Pick r0) as ->.
      { destruct S as [->|[p [-> Cp]]]; simpl; [reflexivity|]. rewrite Cp. reflexivity. }
      apply adopt_keep_completed; auto.
    - apply IH; auto. right. exists r. split; auto.
      destruct S as [->|[p [-> Cp]]]; simpl; [reflexivity|]. rewrite Cp. reflexivity.
  Qed.

  (* With exactly one completed attempt for a Job, that attempt is adopted,
     whatever order the files are read in (non-completed receipts never
     displace it). *)
  Theorem adopt_unique_completed : forall rs r0,
    filter completed rs = [r0] -> adopt rs = Pick r0.
  Proof. intros. apply adopt_unique_from; auto. Qed.

  Definition cnt (s : sel) : nat :=
    match s with Pick p => if completed p then 1 else 0 | _ => 0 end.

  Lemma adopt_two_from : forall rs s,
    s <> Err -> cnt s + length (filter completed rs) >= 2 -> fold_left adopt_step rs s = Err.
  Proof.
    induction rs as [|r rs IH]; intros s NE H; simpl in *.
    - destruct s as [|p|]; simpl in H; [lia| |congruence]. destruct (completed p); lia.
    - destruct (completed r) eqn:Cr; simpl in H.
      + destruct s as [|p|]; simpl in *.
        * apply IH; [discriminate|]. simpl. rewrite Cr. lia.
        * destruct (completed p) eqn:Cp.
          -- rewrite Cr. apply adopt_err_stays.
          -- apply IH; [discriminate|]. simpl. rewrite Cr. lia.
        * congruence.
      + destruct s as [|p|]; simpl in *.
        * apply IH; [discriminate|]. simpl. rewrite Cr. lia.
        * destruct (completed p) eqn:Cp.
          -- rewrite Cr. apply IH; [discriminate|]. simpl. rewrite Cp. lia.
          -- apply IH; [discriminate|]. simpl. rewrite Cr. lia.
        * congruence.
  Qed.

  (* Two completed attempts for one Job are refused in every order
     ("duplicate completed attempts for one Job"). *)
  Theorem adopt_two_completed_refused : forall rs,
    length (filter completed rs) >= 2 -> adopt rs = Err.
  Proof. intros rs H. apply adopt_two_from; [discriminate|]. simpl. lia. Qed.

  (* Without a completed attempt, the LAST receipt in read order wins: the
     choice among non-completed receipts depends on the order, which is
     fixed only because filesUnder sorts paths (Journal.cpp:14). *)
  Lemma adopt_noncompleted_inv : forall rs s,
    filter completed rs = [] ->
    (s = NoSel \/ exists q, s = Pick q /\ completed q = false) ->
    (fold_left adopt_step rs s = NoSel \/
     exists q, fold_left adopt_step rs s = Pick q /\ completed q = false).
  Proof.
    induction rs as [|x rs IH]; intros s F S; simpl in *; auto.
    destruct (completed x) eqn:Cx; [discriminate|]. apply IH; auto.
    right. exists x. split; auto.
    destruct S as [->|[q [-> Q]]]; simpl; [reflexivity|]. rewrite Q. reflexivity.
  Qed.

  Lemma adopt_last_noncompleted : forall rs r,
    filter completed (rs ++ [r]) = [] -> adopt (rs ++ [r]) = Pick r.
  Proof.
    intros rs r F. unfold adopt. rewrite fold_left_app. simpl.
    rewrite filter_app in F. apply app_eq_nil in F as [F1 F2].
    destruct (adopt_noncompleted_inv rs NoSel F1 (or_introl eq_refl)) as [->|[q [-> Q]]];
      simpl; [reflexivity|]. rewrite Q. reflexivity.
  Qed.
End Adopt.

(* models src/workflow/VerificationWorkflow.cpp:267-271: may the saved result_path of a
   problem be replaced by [new]? *)
Definition replace_allowed (saved : option nat) (saved_completed : bool) (new : nat) : bool :=
  match saved with
  | None => true
  | Some s => Nat.eqb s new || negb saved_completed
  end.

Theorem completed_never_replaced : forall s n,
  s <> n -> replace_allowed (Some s) true n = false.
Proof. intros s n H. simpl. apply Nat.eqb_neq in H. rewrite H. reflexivity. Qed.

(* ------------------------------------------------------------------ *)
(* Resume reset of cancelled attempts (Workflow.cpp:226-229).          *)

Record prow := { p_result : option nat; p_status : pstatus }.

(* models src/workflow/VerificationWorkflow.cpp:226-229 *)
Definition reset_cancelled (cancelled : nat -> bool) (r : prow) : prow :=
  match p_result r with
  | Some x => if cancelled x then {| p_result := None; p_status := Pending |} else r
  | None => r
  end.

Theorem no_cancelled_evidence_after_reset : forall cancelled rows r x,
  In r (map (reset_cancelled cancelled) rows) -> p_result r = Some x -> cancelled x = false.
Proof.
  intros cancelled rows r x I E. apply in_map_iff in I as [r0 [<- _]].
  unfold reset_cancelled in E |- *. destruct (p_result r0) as [y|] eqn:Y; [|congruence].
  destruct (cancelled y) eqn:C; simpl in E; [discriminate|]. rewrite Y in E. inversion E; subst. exact C.
Qed.

(* ------------------------------------------------------------------ *)
(* The replay index (Workflow.cpp:363-381).                            *)

Record irow := { i_id : nat; i_guarded : bool; i_has_result : bool }.

(* models src/workflow/VerificationWorkflow.cpp:365-380 *)
Definition replay_jobs (rows : list irow) : list irow :=
  filter (fun r => negb (i_guarded r) && i_has_result r) rows.

Definition replay_skipped (rows : list irow) : list irow :=
  filter (fun r => i_guarded r || negb (i_has_result r)) rows.

(* Replay audits plain evidence only, and never a Job without a Result
   (SPEC-veval-check-reuse §5 part 4, SPEC-veval-check §3 step 6). *)
Theorem replay_index_plain_answered : forall rows r,
  In r (replay_jobs rows) -> i_guarded r = false /\ i_has_result r = true.
Proof.
  intros rows r I. apply filter_In in I as [_ H].
  apply andb_true_iff in H as [G R]. apply negb_true_iff in G. auto.
Qed.

Theorem replay_index_partition : forall rows r,
  In r rows -> In r (replay_jobs rows) \/ In r (replay_skipped rows).
Proof.
  intros rows r I. unfold replay_jobs, replay_skipped.
  destruct (i_guarded r) eqn:G, (i_has_result r) eqn:H.
  - right. apply filter_In. rewrite G. auto.
  - right. apply filter_In. rewrite G. auto.
  - left. apply filter_In. rewrite G, H. auto.
  - right. apply filter_In. rewrite G, H. auto.
Qed.

(* ------------------------------------------------------------------ *)
(* Cached qualification (Workflow.cpp:282-286).                         *)

(* The cache key is the sorted result-path list only. *)
(* models src/workflow/VerificationWorkflow.cpp:284 *)
Definition use_cached (paths saved : list nat) (have_ref : bool) : bool :=
  have_ref && (Nat.eqb (length paths) (length saved) &&
               forallb (fun p => Nat.eqb (fst p) (snd p)) (combine paths saved)).

(* HAZARD witness: two qualification states that differ only in database
   rows (e.g. a newly imported guarantee row, Reuse.cpp:64) but have the same
   result paths reuse the same ledger.  Correct today only because guarantee
   rows are inserted before any Result that cites them exists and are never
   deleted (INSERT OR IGNORE, Reuse.cpp:57,64). *)
Theorem cache_ignores_database : forall paths db1 db2 : list nat,
  db1 <> db2 -> use_cached paths paths true = true.
Proof.
  intros paths _ _ _. unfold use_cached. simpl. rewrite Nat.eqb_refl. simpl.
  induction paths as [|p ps IH]; simpl; auto. rewrite Nat.eqb_refl. exact IH.
Qed.

(* ------------------------------------------------------------------ *)
(* Early stop reads the ledger, not the report (Workflow.cpp:49-56).    *)

Inductive lword := LVerified | LRefuted | LRefutedBelow | LConflict | LUnknown.

(* models src/workflow/VerificationWorkflow.cpp:49-56 (sourceDecided), statuses abstracted *)
Definition source_decided (arms : list lword) : bool :=
  existsb (fun w => match w with LVerified | LRefuted => true | _ => false end) arms.

(* Conflict, refuted-below and unknown never stop the queue
   (SPEC-veval-check §3 step 4). *)
Theorem conflict_does_not_stop : forall arms,
  Forall (fun w => w = LConflict \/ w = LRefutedBelow \/ w = LUnknown) arms ->
  source_decided arms = false.
Proof.
  intros arms F. induction F as [|w ws H F IH]; simpl; auto.
  destruct H as [->|[->| ->]]; simpl; exact IH.
Qed.
