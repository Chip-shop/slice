(* Cancellation, retry and resume in the native runtime.

   The adapter (src/verification/RunJob.cpp) classifies an attempt into
   outcome / verdict / reason.code; the batch coordinator
   (src/verification/RunBatch.cpp) turns a published Result into a queue status, and
   a later `consflow_batch run` re-queues pending, running and cancelled rows.
   The native batch has no explicit retry flag: a cancelled row is retried by
   the next `run` (scripts/experiments/README-artifact.md:131-132, "Resume
   retries only cancelled/unfinished work; ordinary timeout/unknown is a
   completed answer").  The Python `--retry-failed` rule of commit ebc633b is
   legacy and not modelled here.

   Strings are abstracted to enumerations.  Job identities are nat. *)

From Stdlib Require Import List Bool Arith.
Import ListNotations.

Inductive outcome := Completed | Error | Unsupported | NotRun.
Inductive verdict := Proved | Refuted | BoundedClean | Unknown | NoVerdict.

(* reason.code values written by src/verification/RunJob.cpp:130-176.
   CNone is a null code (a completed answer). *)
Inductive code :=
  | CNone | CContract | CIdentity | CProduct | CProgram | CBackend
  | CUnsupported | CBudget | CCancelled | CCancelledBeforeLaunch | CCleanupFailed.

Definition is_error (o : outcome) : bool := match o with Error => true | _ => false end.
Definition is_completed (o : outcome) : bool := match o with Completed => true | _ => false end.

(* How the try block of src/verification/RunJob.cpp:131-164 was left.
   - Finished o v: normal completion with the backend's decision
     (Adapter.cpp:158-161; the deadline downgrade of :160 is folded into v);
   - ThrewUnsupported: catch at :162;
   - ThrewExpired k: catch at :163, k = cancelled() at that moment;
   - ThrewOther phase: catch at :164, with errorCode still the phase word
     assigned before the throwing statement (:131-146), e.g. CProduct while
     the product is parsed and hashed (:143). *)
Inductive body_exit :=
  | Finished (o : outcome) (v : verdict)
  | ThrewUnsupported
  | ThrewExpired (k : bool)
  | ThrewOther (phase : code).

(* The phase words that can be pending when an ordinary exception escapes. *)
Definition phase_word (c : code) : bool :=
  match c with
  | CNone | CContract | CIdentity | CProduct | CProgram | CBackend => true
  | _ => false
  end.

(* models src/verification/RunJob.cpp:159-164 *)
Definition after_try (e : body_exit) (launched : bool) : outcome * verdict * code :=
  match e with
  | Finished o v => (o, v, if is_completed o then CNone else CBackend)
  | ThrewUnsupported => (Unsupported, NoVerdict, CUnsupported)
  | ThrewExpired k =>
      (if launched then Completed else NotRun,
       if launched then Unknown else NoVerdict,
       if k then (if launched then CCancelled else CCancelledBeforeLaunch) else CBudget)
  | ThrewOther phase => (Error, NoVerdict, phase)
  end.

(* models src/verification/RunJob.cpp:165-168 (cancellation override, skipped for
   an error outcome) and :176 (incomplete stage cleanup turns anything into an
   error with code cleanup-failed).  k is cancelled() at :165. *)
Definition finalize (ovc : outcome * verdict * code) (k launched clean : bool)
  : outcome * verdict * code :=
  let '(o, v, c) := ovc in
  let '(o1, v1, c1) :=
    if k && negb (is_error o)
    then (if launched then Completed else NotRun,
          if launched then Unknown else NoVerdict,
          if launched then CCancelled else CCancelledBeforeLaunch)
    else (o, v, c) in
  if clean then (o1, v1, c1) else (Error, NoVerdict, CCleanupFailed).

Definition attempt (e : body_exit) (k launched clean : bool) := finalize (after_try e launched) k launched clean.

Definition code_of (x : outcome * verdict * code) : code := let '(_, _, c) := x in c.
Definition verdict_of (x : outcome * verdict * code) : verdict := let '(_, v, _) := x in v.

(* The cancellation flag is only ever set (src/result_validation/Json.cpp:19-25), so a
   flag seen at the Expired catch is still seen at :165.  An ordinary
   exception leaves a phase word as code. *)
Definition consistent (e : body_exit) (k : bool) : Prop :=
  match e with
  | ThrewExpired k0 => k0 = true -> k = true
  | ThrewOther phase => phase_word phase = true
  | _ => True
  end.

(* models the prefix test rfind("cancelled",0)==0 at src/verification/RunBatch.cpp:148
   and :170; among the adapter's codes exactly these two start with "cancelled". *)
Definition cancelled_code (c : code) : bool :=
  match c with CCancelled | CCancelledBeforeLaunch => true | _ => false end.

Inductive status := Pending | Running | SCancelled | Complete | Failed | Ineligible.

(* models src/verification/RunBatch.cpp:148-151 *)
Definition adopt_status (c : code) : status := if cancelled_code c then SCancelled else Complete.

(* models the queue selection of src/verification/RunBatch.cpp:143 *)
Definition queued (s : status) : bool :=
  match s with Pending | Running | SCancelled => true | _ => false end.

(* ------------------------------------------------------------------ *)
(* Retry only after a clean cancellation.                               *)

Theorem retry_only_clean_cancelled : forall e k launched clean,
  consistent e k ->
  queued (adopt_status (code_of (attempt e k launched clean))) = true ->
  k = true /\ clean = true /\
  (verdict_of (attempt e k launched clean) = Unknown \/
   verdict_of (attempt e k launched clean) = NoVerdict).
Proof.
  intros e k launched clean C Q.
  unfold attempt, finalize, after_try, consistent in *.
  destruct e as [o v| |k0|phase]; destruct k, launched, clean;
    try destruct o; try destruct v; try destruct k0; try destruct phase;
    simpl in *; try discriminate;
    try (specialize (C eq_refl); discriminate C);
    split; try reflexivity; split; try reflexivity; auto.
Qed.

Corollary decided_never_retried : forall e k launched clean,
  consistent e k ->
  let v := verdict_of (attempt e k launched clean) in
  (v = Proved \/ v = Refuted \/ v = BoundedClean) ->
  adopt_status (code_of (attempt e k launched clean)) = Complete.
Proof.
  intros e k launched clean C v V.
  destruct (adopt_status (code_of (attempt e k launched clean))) eqn:S;
    try reflexivity;
    try (unfold adopt_status in S; destruct (cancelled_code _); discriminate S).
  destruct (retry_only_clean_cancelled e k launched clean C) as [_ [_ W]];
    [rewrite S; reflexivity|].
  subst v. destruct W as [W|W]; rewrite W in V; destruct V as [V|[V|V]]; discriminate V.
Qed.

(* An attempt the user did not cancel is never retried: budget exhaustion,
   ordinary unknown, errors and unsupported outcomes are all final. *)
Theorem uncancelled_never_retried : forall e launched clean,
  consistent e false ->
  adopt_status (code_of (attempt e false launched clean)) = Complete.
Proof.
  intros e launched clean C.
  destruct (adopt_status (code_of (attempt e false launched clean))) eqn:S;
    try reflexivity;
    try (unfold adopt_status in S; destruct (cancelled_code _); discriminate S).
  destruct (retry_only_clean_cancelled e false launched clean C) as [K _];
    [rewrite S; reflexivity|discriminate K].
Qed.

(* BUG: an externally cancelled, cleanly reaped attempt can be recorded as a
   final error and is then never retried.  SIGINT/SIGTERM while the adapter
   hashes the product makes fileDigest throw std::runtime_error("cancelled
   while hashing ...") (src/verification/RunnerSupport.cpp:52), not Expired.  The generic
   catch (Adapter.cpp:164) records outcome error with the pending phase word
   product-mismatch (:143), and the override at :165 skips error outcomes.
   No stage started, so cleanup is trivially complete.  The batch adopts it
   as complete (Batch.cpp:148-151) and resume never revisits it, contrary to
   README-artifact.md:131 ("Resume retries only cancelled/unfinished work"). *)
Theorem cancelled_while_hashing_is_final :
  consistent (ThrewOther CProduct) true /\
  attempt (ThrewOther CProduct) true false true = (Error, NoVerdict, CProduct) /\
  queued (adopt_status (code_of (attempt (ThrewOther CProduct) true false true))) = false.
Proof. repeat split. Qed.

Theorem not_every_clean_cancellation_retried : ~ (forall e launched,
  consistent e true ->
  queued (adopt_status (code_of (attempt e true launched true))) = true).
Proof.
  intros H. specialize (H (ThrewOther CProduct) false eq_refl). discriminate H.
Qed.

(* ------------------------------------------------------------------ *)
(* The repair (2026-10-26).                                             *)
(* Support.cpp now throws Expired when cancelled while hashing, and the *)
(* generic catch of Adapter.cpp treats any exception seen under a       *)
(* cancellation as that cancellation (outcome completed/not-run, code   *)
(* cancelled/cancelled-before-launch).  The model reads cancelled() once *)
(* (k); the flag is only ever set, so a flag seen at the catch is still *)
(* seen at the override.                                                *)

Definition after_try_fixed (e : body_exit) (k launched : bool) : outcome * verdict * code :=
  match e with
  | ThrewOther phase =>
      if k then (if launched then Completed else NotRun,
                 if launched then Unknown else NoVerdict,
                 if launched then CCancelled else CCancelledBeforeLaunch)
      else (Error, NoVerdict, phase)
  | _ => after_try e launched
  end.

Definition attempt_fixed (e : body_exit) (k launched clean : bool) :=
  finalize (after_try_fixed e k launched) k launched clean.

(* The hashing reproducer is now retried. *)
Theorem fixed_cancelled_while_hashing_retried :
  queued (adopt_status (code_of (attempt_fixed (ThrewOther CProduct) true false true))) = true /\
  queued (adopt_status (code_of (attempt_fixed (ThrewExpired true) true false true))) = true.
Proof. split; reflexivity. Qed.

(* Every cleanly reaped cancelled attempt is retried, except one whose
   backend itself returned outcome `error' (that word is the backend's,
   not the adapter's). *)
Theorem fixed_clean_cancellation_retried : forall e launched,
  consistent e true -> (forall v, e <> Finished Error v) ->
  queued (adopt_status (code_of (attempt_fixed e true launched true))) = true.
Proof.
  intros e launched C NE. unfold attempt_fixed, finalize, after_try_fixed, after_try.
  destruct e as [o v| |k0|phase]; [destruct o| | |]; try (exfalso; eapply NE; reflexivity);
    destruct launched; simpl; try reflexivity; destruct k0; reflexivity.
Qed.

(* Decisions are still never retried, and an uncancelled attempt is still
   final. *)
Theorem fixed_uncancelled_never_retried : forall e launched clean,
  consistent e false ->
  adopt_status (code_of (attempt_fixed e false launched clean)) = Complete.
Proof.
  intros e launched clean C. unfold attempt_fixed, finalize, after_try_fixed, after_try, consistent in *.
  destruct e as [o v| |k0|phase]; [destruct o| | |]; destruct launched, clean;
    try destruct k0; try destruct phase; try reflexivity; try (specialize (C eq_refl)); discriminate C.
Qed.

Theorem fixed_retry_only_clean_cancelled : forall e k launched clean,
  consistent e k ->
  queued (adopt_status (code_of (attempt_fixed e k launched clean))) = true ->
  k = true /\ clean = true /\
  (verdict_of (attempt_fixed e k launched clean) = Unknown \/
   verdict_of (attempt_fixed e k launched clean) = NoVerdict).
Proof.
  intros e k launched clean C Q.
  unfold attempt_fixed, finalize, after_try_fixed, after_try, consistent in *.
  destruct e as [o v| |k0|phase]; destruct k, launched, clean;
    try destruct o; try destruct v; try destruct k0; try destruct phase;
    simpl in *; try discriminate;
    try (specialize (C eq_refl); discriminate C);
    split; try reflexivity; split; try reflexivity; auto.
Qed.

(* ------------------------------------------------------------------ *)
(* A worker that exits without publishing a Result.                     *)

Inductive exit_obs := Published (c : code) | NoResult.

(* models src/verification/RunBatch.cpp:187-204.  The coordinator never inspects
   whether the adapter reaped its solver session in the NoResult case; the
   parameter [cleanup_confirmed] is deliberately unused. *)
Definition exit_status (coordinator_cancelled : bool) (x : exit_obs)
    (cleanup_confirmed : bool) : status :=
  match x with
  | Published c => adopt_status c
  | NoResult => if coordinator_cancelled then SCancelled else Failed
  end.

(* HAZARD: after Ctrl-C, an adapter that died without a Result (for example
   SIGKILLed by the OOM killer while its setsid'ed solver session survives,
   src/verification/ProcessRunner.cpp:61) is marked cancelled and re-queued, though no
   cleanup was confirmed.  The comment at Batch.cpp:194-196 relies on the
   adapter having cleaned up, which is true only when it exited normally. *)
Theorem no_result_cancel_ignores_cleanup :
  exit_status true NoResult false = SCancelled /\ queued SCancelled = true.
Proof. split; reflexivity. Qed.

(* ------------------------------------------------------------------ *)
(* Resume never runs a finished Job again.                              *)

Record result := mkResult { r_job : nat; r_code : code }.

(* A terminal Result for Job [id]: models the filter of Batch.cpp:170. *)
Definition terminal_for (id : nat) (r : result) : bool :=
  Nat.eqb (r_job r) id && negb (cancelled_code (r_code r)).

Inductive action := Adopt (r : result) | Launch | Fail.

(* models src/verification/RunBatch.cpp:167-172: scan the Job's attempt directory
   before launching; two terminal Results are an error. *)
Definition scan (id : nat) (dir : list result) : action :=
  match filter (terminal_for id) dir with
  | [] => Launch
  | [r] => Adopt r
  | _ => Fail
  end.

Record row := mkRow { job : nat; st : status }.

Definition launches (w : row) (dir : list result) : bool :=
  queued (st w) && match scan (job w) dir with Launch => true | _ => false end.

Theorem launch_only_unfinished : forall w dir,
  launches w dir = true ->
  st w <> Complete /\ st w <> Failed /\
  forall r, In r dir -> terminal_for (job w) r = false.
Proof.
  intros w dir H. unfold launches in H. apply andb_prop in H as [Q S].
  split; [intro E; rewrite E in Q; discriminate Q|].
  split; [intro E; rewrite E in Q; discriminate Q|].
  intros r I. destruct (terminal_for (job w) r) eqn:T; [|reflexivity].
  exfalso. unfold scan in S.
  assert (In r (filter (terminal_for (job w)) dir)) as F by (apply filter_In; auto).
  destruct (filter (terminal_for (job w)) dir) as [|a [|b t]]; try discriminate S.
  inversion F.
Qed.

(* Adoption only ever records Complete for a terminal Result that lies in the
   Job's own attempt directory (Batch.cpp:172 from the scan, :202 from the
   adapter's RESULT line, which names <directory>/attempts/<id>/result.json,
   Adapter.cpp:120-124,214).  Attempt directories are never pruned by the
   batch.  Hence a Complete row always has a terminal Result in its directory,
   and by launch_only_unfinished such a Job is never launched again. *)
Theorem complete_never_relaunched : forall w dir r,
  In r dir -> terminal_for (job w) r = true -> launches w dir = false.
Proof.
  intros w dir r I T. destruct (launches w dir) eqn:L; [|reflexivity].
  destruct (launch_only_unfinished w dir L) as [_ [_ H]].
  rewrite (H r I) in T. discriminate T.
Qed.

(* One `run` walks its queue snapshot once (next++ at Batch.cpp:164).  Rows
   are keyed by (arm, entry, instance) and the Job identity covers the target,
   so the Job identities of one arm's queue are distinct; the launched Jobs of
   one invocation are then distinct as well. *)
Theorem one_run_launches_each_job_once : forall (queue : list row) (dirs : nat -> list result),
  NoDup (map job queue) ->
  NoDup (map job (filter (fun w => launches w (dirs (job w))) queue)).
Proof.
  intros queue dirs. induction queue as [|w t IH]; intros N; simpl; [constructor|].
  inversion N as [|x l Nin Nt]; subst.
  destruct (launches w (dirs (job w))); simpl; [|apply IH; exact Nt].
  constructor; [|apply IH; exact Nt].
  intro I. apply Nin. apply in_map_iff in I as [y [E Y]].
  apply filter_In in Y as [Y _]. rewrite <- E. apply in_map. exact Y.
Qed.

(* HAZARD: the scan is a snapshot.  After a coordinator crash the old adapter
   gets PR_SET_PDEATHSIG SIGTERM (Batch.cpp:179) but may still be running when
   the next `run` scans; if it later publishes a terminal Result (for example
   cleanup-failed) next to the new attempt's, the next scan stops with
   "multiple terminal attempts for one task". *)
Theorem late_terminal_result_blocks_resume : forall id c1 c2,
  cancelled_code c1 = false -> cancelled_code c2 = false ->
  scan id [mkResult id c1; mkResult id c2] = Fail.
Proof.
  intros id c1 c2 H1 H2. unfold scan, terminal_for. simpl.
  rewrite Nat.eqb_refl, H1, H2. reflexivity.
Qed.

(* models src/verification/RunBatch.cpp:118-121: re-preparing never changes the Job
   identity recorded for an existing (arm, entry, instance) row. *)
Definition prepare_row (prior : option nat) (fresh : nat) : option nat :=
  match prior with
  | None => Some fresh
  | Some p => if Nat.eqb p fresh then Some p else None
  end.

Theorem prepare_keeps_identity : forall p fresh q,
  prepare_row (Some p) fresh = Some q -> q = p /\ fresh = p.
Proof.
  intros p fresh q H. simpl in H. destruct (Nat.eqb p fresh) eqn:E; [|discriminate H].
  apply Nat.eqb_eq in E. injection H as H. auto.
Qed.
