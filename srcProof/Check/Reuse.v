(* Model of the persistence of reuse decisions in src/workflow/ModelReuse.cpp
   (importDecision, prepare, finish) and of result adoption identity in
   src/workflow/VerificationWorkflow.cpp:230-264.

   Abstractions: SQLite tables are association lists; a decision is a record
   of the fields compared; sha256 is modelled as an injective function, so
   pair_id = pairId(plain) is represented by the plain job id itself, and
   variant_id = sha256(plain || ids) by the pair (plain, ids).  File I/O and
   the solver are inputs. *)

From Stdlib Require Import List Bool Arith Lia.
Import ListNotations.

Record decision := {
  d_plain : nat;            (* plain_job_id (and, via pairId, pair_id) *)
  d_instance : nat; d_entry : nat;
  d_records : list nat      (* guarantee ids, sorted (Reuse.cpp:156) *)
}.

Fixpoint list_eqb (a b : list nat) : bool :=
  match a, b with
  | [], [] => true
  | x :: a', y :: b' => Nat.eqb x y && list_eqb a' b'
  | _, _ => false
  end.

Lemma list_eqb_eq : forall a b, list_eqb a b = true <-> a = b.
Proof.
  induction a; destruct b; simpl; split; intro H; try discriminate; auto.
  - apply andb_true_iff in H as [E L]. apply Nat.eqb_eq in E. apply IHa in L. subst. reflexivity.
  - inversion H; subst. rewrite Nat.eqb_refl. simpl. apply IHa. reflexivity.
Qed.

Definition dec_eqb (a b : decision) : bool :=
  Nat.eqb (d_plain a) (d_plain b) && Nat.eqb (d_instance a) (d_instance b) &&
  Nat.eqb (d_entry a) (d_entry b) && list_eqb (d_records a) (d_records b).

Lemma dec_eqb_eq : forall a b, dec_eqb a b = true <-> a = b.
Proof.
  intros [p i e r] [p' i' e' r']; unfold dec_eqb; simpl.
  rewrite !andb_true_iff, !Nat.eqb_eq, list_eqb_eq. split.
  - intros [[[-> ->] ->] ->]. reflexivity.
  - intro H. inversion H. auto.
Qed.

(* reuse_state, keyed by plain job id *)
Definition store := list (nat * decision).

Fixpoint find (k : nat) (s : store) : option decision :=
  match s with
  | [] => None
  | (k', d) :: r => if Nat.eqb k k' then Some d else find k r
  end.

Inductive res (A : Type) := Ok (a : A) | Fail.
Arguments Ok {A}. Arguments Fail {A}.

(* models src/workflow/ModelReuse.cpp:30-75 (importDecision), with the frozen
   database binding check of :39-49 abstracted as [bound_ok]. *)
Definition import (bound_ok : bool) (s : store) (d : decision) : res store :=
  match find (d_plain d) s with
  | Some prior => if dec_eqb prior d && bound_ok then Ok s else Fail
  | None => Ok ((d_plain d, d) :: s)
  end.

(* A stored decision is never changed by a later import: either the import
   is identical and a no-op, or the run stops ("frozen reuse decision
   changed"). *)
Theorem import_never_changes : forall b s d prior s',
  find (d_plain d) s = Some prior -> import b s d = Ok s' -> s' = s /\ prior = d.
Proof.
  intros b s d prior s' F I. unfold import in I. rewrite F in I.
  destruct (dec_eqb prior d) eqn:E; simpl in I; [|discriminate].
  destruct b; [|discriminate]. inversion I; subst. split; auto. apply dec_eqb_eq. exact E.
Qed.

Theorem import_idempotent : forall s d s',
  import true s d = Ok s' -> import true s' d = Ok s'.
Proof.
  intros s d s' I. unfold import in *.
  destruct (find (d_plain d) s) as [prior|] eqn:F.
  - destruct (dec_eqb prior d) eqn:E; simpl in I; [|discriminate]. inversion I; subst.
    rewrite F, E. reflexivity.
  - inversion I; subst. simpl. rewrite Nat.eqb_refl.
    assert (dec_eqb d d = true) as -> by (apply dec_eqb_eq; reflexivity). reflexivity.
Qed.

(* models src/workflow/ModelReuse.cpp:233-237 (prepare): a saved decision is used as
   is; only an absent one is computed from the CURRENT ledger. *)
Definition prepare {L} (freeze : L -> nat -> decision) (s : store) (ledger : L) (plain : nat)
  : res (store * decision) :=
  match find plain s with
  | Some d => Ok (s, d)
  | None =>
      let d := freeze ledger plain in
      match import true s d with
      | Ok s' => Ok (s', d)
      | Fail => Fail
      end
  end.

(* The guarantee set of a pair is decided once: a later prepare (after more
   owner Results arrived, or after resume) returns the same decision, even
   though the ledger has changed (SPEC-veval-check-reuse §3 4b). *)
Theorem prepare_frozen : forall L (freeze : L -> nat -> decision) s l1 l2 plain s1 d1,
  (forall l p, d_plain (freeze l p) = p) ->
  prepare freeze s l1 plain = Ok (s1, d1) ->
  prepare freeze s1 l2 plain = Ok (s1, d1).
Proof.
  intros L freeze s l1 l2 plain s1 d1 FP P. unfold prepare in *.
  destruct (find plain s) as [d|] eqn:F.
  - inversion P; subst. rewrite F. reflexivity.
  - unfold import in P. rewrite FP, F in P. inversion P; subst. simpl.
    rewrite Nat.eqb_refl. reflexivity.
Qed.

(* models src/workflow/ModelReuse.cpp:164 and :174-177: the variant directory is a
   function of the decision; with a saved `job-registered' stage, finish()
   returns the saved selection without regenerating anything. *)
Definition variant_id (d : decision) : option (nat * list nat) :=
  match d_records d with [] => None | ids => Some (d_plain d, ids) end.

Theorem variant_id_injective_on_records : forall d1 d2 v,
  variant_id d1 = Some v -> variant_id d2 = Some v ->
  d_plain d1 = d_plain d2 /\ d_records d1 = d_records d2.
Proof.
  intros [p1 i1 e1 r1] [p2 i2 e2 r2] v; unfold variant_id; simpl.
  destruct r1, r2; try discriminate; intros A B; rewrite <- B in A; inversion A; auto.
Qed.

Inductive stage := NoGuarantees | RecordWritten | VariantWritten | JobRegistered.

(* models src/workflow/ModelReuse.cpp:172-232 as a stage transition *)
Definition finish_stage (st : stage) (generated_ok : bool) : res stage :=
  match st with
  | NoGuarantees => Ok NoGuarantees
  | JobRegistered => Ok JobRegistered
  | _ => if generated_ok then Ok JobRegistered else Fail
  end.

Theorem finish_registered_stable : forall g, finish_stage JobRegistered g = Ok JobRegistered.
Proof. reflexivity. Qed.

(* ------------------------------------------------------------------ *)
(* Result adoption identity (Workflow.cpp:233-257, Reuse.cpp:215).     *)

Record job := { j_id : nat; j_target : nat }.
Record result := { res_job : option nat; res_target : nat; res_completed : bool; res_cancelled : bool }.

(* models src/workflow/VerificationWorkflow.cpp:233-257: None = not imported (unbound or
   cancelled receipt kept as diagnosis), Some (Ok j) = imported for Job j,
   Some Fail = the run stops. *)
Definition accept_result (jobs : list job) (r : result) : option (res job) :=
  match res_job r with
  | None => if res_completed r then Some Fail else None
  | Some id =>
      match List.find (fun j => Nat.eqb (j_id j) id) jobs with
      | None => Some Fail                                      (* foreign Job result *)
      | Some j =>
          if res_cancelled r then None
          else if Nat.eqb (res_target r) (j_target j) then Some (Ok j) else Some Fail
      end
  end.

(* An adopted Result names a Job of this run and the exact target of that
   Job; nothing else is imported as an answer. *)
Theorem accept_result_identity : forall jobs r j,
  accept_result jobs r = Some (Ok j) ->
  In j jobs /\ res_job r = Some (j_id j) /\ res_target r = j_target j /\ res_cancelled r = false.
Proof.
  intros jobs r j A. unfold accept_result in A.
  destruct (res_job r) as [id|] eqn:J.
  - destruct (List.find (fun j0 => Nat.eqb (j_id j0) id) jobs) as [j0|] eqn:F; [|discriminate].
    destruct (res_cancelled r) eqn:C; [discriminate|].
    destruct (Nat.eqb (res_target r) (j_target j0)) eqn:T; [|discriminate].
    inversion A; subst. apply find_some in F as [I E]. apply Nat.eqb_eq in E.
    apply Nat.eqb_eq in T. subst. auto.
  - destruct (res_completed r); discriminate.
Qed.

(* HAZARD witness: accept_result never looks at the Result's own input hashes.  Two
   Results with the same bound job id and target but produced from different
   design inputs are admitted alike; correctness rests on the job id being a
   content hash of the inputs (consflow_jobs.py) and on the manifest freezing
   every attempt directory (Journal.cpp:31, Workflow.cpp:273). *)
Theorem accept_result_ignores_inputs : forall jobs (r1 r2 : result),
  res_job r1 = res_job r2 -> res_target r1 = res_target r2 ->
  res_completed r1 = res_completed r2 -> res_cancelled r1 = res_cancelled r2 ->
  accept_result jobs r1 = accept_result jobs r2.
Proof.
  intros jobs [j1 t1 c1 x1] [j2 t2 c2 x2]; simpl; intros -> -> -> ->. reflexivity.
Qed.

(* models src/workflow/ModelReuse.cpp:210-215: the guarded Job selected from the
   variant's index must be unique for the entry and differ from the plain
   Job. *)
Definition select_guarded (entry plain : nat) (rows : list (nat * nat)) : res nat :=
  match filter (fun r => Nat.eqb (snd r) entry) rows with
  | [(id, _)] => if Nat.eqb id plain then Fail else Ok id
  | _ => Fail
  end.

Theorem select_guarded_distinct : forall e p rows id,
  select_guarded e p rows = Ok id -> id <> p /\ In (id, e) rows.
Proof.
  intros e p rows id S. unfold select_guarded in S.
  destruct (filter (fun r => Nat.eqb (snd r) e) rows) as [|[i x] [|]] eqn:F; try discriminate.
  destruct (Nat.eqb i p) eqn:E; [discriminate|]. inversion S; subst.
  split; [apply Nat.eqb_neq; exact E|].
  assert (In (id, x) (filter (fun r => Nat.eqb (snd r) e) rows)) as I by (rewrite F; left; auto).
  apply filter_In in I as [I X]. simpl in X. apply Nat.eqb_eq in X. subst. exact I.
Qed.
