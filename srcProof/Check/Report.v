(* Model of the per-property status decision in src/workflow/CheckReport.cpp
   (publishReport) and of how it uses mergeReplayState from
   src/result_validation/ReplayRules.cpp.  mergeReplayState itself is formalised in
   Qualify/; here it is copied verbatim (as a function on an enumeration of
   the status words) so that this file is self-contained, and only its use by
   check/ is reasoned about.

   Abstractions: status strings become the enumeration [word]; the empty
   string (no replay effect / missing JSON field) is [WEmpty].  JSON rows,
   SQLite rows and files are replaced by their decision-relevant fields. *)

From Stdlib Require Import List Bool Arith Lia Permutation.
Import ListNotations.

(* The status vocabulary.  Ledger statuses come from
   src/result_validation/ResultLedger.cpp:95-100 (unknown, conflict, verified, refuted,
   refuted-below); replay effects from ReplayRules.cpp:55-61 (verified,
   refuted, refuted-below) folded with mergeReplayState in Replay.cpp:271
   (which can add conflict); check/ adds assume-only and not-generated
   (Report.cpp:67). *)
Inductive word :=
| WVerified | WRefuted | WRefutedBelow | WConflict
| WUnknown | WNotGenerated | WAssumeOnly | WEmpty.

Definition word_eqb (a b : word) : bool :=
  match a, b with
  | WVerified, WVerified | WRefuted, WRefuted | WRefutedBelow, WRefutedBelow
  | WConflict, WConflict | WUnknown, WUnknown | WNotGenerated, WNotGenerated
  | WAssumeOnly, WAssumeOnly | WEmpty, WEmpty => true
  | _, _ => false
  end.

Lemma word_eqb_eq : forall a b, word_eqb a b = true <-> a = b.
Proof. destruct a, b; simpl; split; congruence. Qed.

(* models src/result_validation/ReplayRules.cpp:62 (mergeReplayState), copied as given *)
Definition merge (a b : word) : word :=
  if word_eqb a WConflict || word_eqb b WConflict
     || (word_eqb a WVerified && word_eqb b WRefuted)
     || (word_eqb a WRefuted && word_eqb b WVerified)
  then WConflict
  else if word_eqb a WRefuted || word_eqb b WRefuted then WRefuted
  else if word_eqb a WVerified || word_eqb b WVerified then WVerified
  else if word_eqb a WRefutedBelow || word_eqb b WRefutedBelow then WRefutedBelow
  else if word_eqb b WEmpty then a else b.

(* Inventory kinds: Source.cpp:60 only produces "assert" or "assume". *)
Inductive kind := KAssert | KAssume.

(* Evidence for one inventory property, as Report.cpp reads it. *)
Record evidence := {
  ev_kind : kind;
  ev_index_null : bool;        (* index.is_null(): job generation incomplete *)
  ev_jobs_empty : bool;        (* jobs[entry].empty() *)
  ev_ledger : option word;     (* first arm's source.status; None = missing *)
  ev_effect : word             (* replay["source_states"][entry]["status"], WEmpty if absent *)
}.

(* models src/workflow/CheckReport.cpp:67 *)
Definition base_status (e : evidence) : word :=
  match ev_kind e with
  | KAssume => WAssumeOnly
  | KAssert =>
      if ev_index_null e then WUnknown
      else if ev_jobs_empty e then WNotGenerated
      else match ev_ledger e with Some w => w | None => WUnknown end
  end.

(* models src/workflow/CheckReport.cpp:67-69 *)
Definition report_status (e : evidence) : word :=
  let s := base_status e in
  match ev_kind e with
  | KAssert => if word_eqb (ev_effect e) WEmpty then s else merge s (ev_effect e)
  | KAssume => s
  end.

(* Ledger vocabulary, Ledger.cpp:95-100. *)
Definition ledger_word (w : word) : Prop :=
  w = WUnknown \/ w = WConflict \/ w = WVerified \/ w = WRefuted \/ w = WRefutedBelow.

(* Replay effect vocabulary after the Replay.cpp:271 fold. *)
Definition effect_word (w : word) : Prop :=
  w = WEmpty \/ w = WVerified \/ w = WRefuted \/ w = WRefutedBelow \/ w = WConflict.

(* ------------------------------------------------------------------ *)
(* Soundness of the reported words.                                   *)

Theorem report_assume_only :
  forall e, ev_kind e = KAssume -> report_status e = WAssumeOnly.
Proof. intros [k i j l f]; simpl; intros ->; reflexivity. Qed.

(* A property is reported verified only if it is an assertion with
   generated jobs whose ledger says verified, or whose replay effect is
   verified (an ancestor's qualifying proof, R6), and neither side carries a
   refutation or conflict. *)
Theorem report_verified_sound :
  forall e, report_status e = WVerified ->
    ev_kind e = KAssert /\
    (base_status e = WVerified \/ ev_effect e = WVerified) /\
    base_status e <> WRefuted /\ base_status e <> WConflict /\
    ev_effect e <> WRefuted /\ ev_effect e <> WConflict.
Proof.
  intros e. unfold report_status.
  destruct (ev_kind e) eqn:K.
  - destruct (base_status e) eqn:B, (ev_effect e) eqn:F;
      simpl; intro H; try discriminate; repeat split; auto; congruence.
  - intro H. unfold base_status in H. rewrite K in H. discriminate.
Qed.

(* base_status = verified forces the ledger to have said verified on
   generated jobs. *)
Lemma base_verified_from_ledger :
  forall e, base_status e = WVerified ->
    ev_kind e = KAssert /\ ev_index_null e = false /\ ev_jobs_empty e = false /\
    ev_ledger e = Some WVerified.
Proof.
  intros [k i j l f]; unfold base_status; simpl.
  destruct k; [|discriminate].
  destruct i; [discriminate|]. destruct j; [discriminate|].
  destruct l as [w|]; [|discriminate]. intros ->. auto.
Qed.

Theorem report_refuted_sound :
  forall e, report_status e = WRefuted ->
    ev_kind e = KAssert /\
    (base_status e = WRefuted \/ ev_effect e = WRefuted) /\
    base_status e <> WVerified /\ base_status e <> WConflict /\
    ev_effect e <> WVerified /\ ev_effect e <> WConflict.
Proof.
  intros e. unfold report_status.
  destruct (ev_kind e) eqn:K.
  - destruct (base_status e) eqn:B, (ev_effect e) eqn:F;
      simpl; intro H; try discriminate; repeat split; auto; congruence.
  - intro H. unfold base_status in H. rewrite K in H. discriminate.
Qed.

Theorem report_conflict_sound :
  forall e, report_status e = WConflict ->
    base_status e = WConflict \/ ev_effect e = WConflict \/
    (base_status e = WVerified /\ ev_effect e = WRefuted) \/
    (base_status e = WRefuted /\ ev_effect e = WVerified).
Proof.
  intros e. unfold report_status.
  destruct (ev_kind e) eqn:K.
  - destruct (base_status e) eqn:B, (ev_effect e) eqn:F;
      simpl; intro H; try discriminate; tauto.
  - intro H. left. exact H.
Qed.

(* A local counterexample (refuted-below) from replay never downgrades a
   verified ledger answer, and a verified ledger answer survives every
   replay effect except refuted/conflict. *)
Theorem report_verified_stable :
  forall e, ev_kind e = KAssert -> base_status e = WVerified ->
    ev_effect e <> WRefuted -> ev_effect e <> WConflict ->
    report_status e = WVerified.
Proof.
  intros e K B R C. unfold report_status. rewrite K, B.
  destruct (ev_effect e) eqn:F; simpl; try reflexivity; exfalso; auto.
Qed.

(* The reported word never is the empty string when the inputs are in their
   vocabularies (so the report never prints a blank status). *)
Theorem report_status_nonempty :
  forall e, (forall w, ev_ledger e = Some w -> ledger_word w) ->
    report_status e <> WEmpty.
Proof.
  intros [k i j l f] HL. unfold report_status, base_status; simpl in *.
  destruct k; [|discriminate].
  destruct i; [destruct f; simpl; discriminate|].
  destruct j; [destruct f; simpl; discriminate|].
  destruct l as [w|].
  - destruct (HL w eq_refl) as [->|[->|[->|[->| ->]]]]; destruct f; simpl; discriminate.
  - destruct f; simpl; discriminate.
Qed.

(* In check/'s use the second argument of mergeReplayState is always a
   replay effect word, never a non-special word, and on such arguments the
   merge is commutative: the order "ledger first, replay second" does not
   matter.  (mergeReplayState is NOT commutative in general:
   merge_not_commutative below.) *)
Theorem merge_comm_on_effects :
  forall s f, f = WVerified \/ f = WRefuted \/ f = WRefutedBelow \/ f = WConflict ->
    merge s f = merge f s.
Proof.
  intros s f H. destruct H as [->|[->|[->| ->]]]; destruct s; reflexivity.
Qed.

Lemma merge_not_commutative : merge WUnknown WNotGenerated <> merge WNotGenerated WUnknown.
Proof. vm_compute. discriminate. Qed.

(* ------------------------------------------------------------------ *)
(* Determinism and order independence.                                *)

(* Each row's status is a function of that property's own evidence only:
   the report is a map over the inventory (Report.cpp:64). *)
(* models src/workflow/CheckReport.cpp:64 *)
Definition report_rows (es : list evidence) : list word := map report_status es.

Theorem report_row_local :
  forall es1 e es2,
    nth_error (report_rows (es1 ++ e :: es2)) (length es1) = Some (report_status e).
Proof.
  intros. unfold report_rows. rewrite map_app. simpl.
  rewrite nth_error_app2 by (rewrite length_map; lia).
  rewrite length_map, Nat.sub_diag. reflexivity.
Qed.

(* models src/workflow/CheckReport.cpp:114 (counts[status] += 1) *)
Definition count_word (w : word) (rows : list word) : nat :=
  length (filter (word_eqb w) rows).

Lemma perm_filter : forall A (f : A -> bool) l l',
  Permutation l l' -> Permutation (filter f l) (filter f l').
Proof.
  intros A f l l' P. induction P; simpl.
  - constructor.
  - destruct (f x); auto.
  - destruct (f x), (f y); auto using Permutation_refl, perm_swap.
  - eapply Permutation_trans; eauto.
Qed.

Theorem counts_order_independent :
  forall es es' w, Permutation es es' ->
    count_word w (report_rows es) = count_word w (report_rows es').
Proof.
  intros es es' w P. unfold count_word, report_rows.
  apply Permutation_length, perm_filter, Permutation_map, P.
Qed.

(* ------------------------------------------------------------------ *)
(* first_decision freezing (Report.cpp:100-103, SPEC-veval-check §6).  *)

(* A decision is only built for decided words (Report.cpp:10-12, :98-99). *)
Definition decided (w : word) : bool :=
  word_eqb w WVerified || word_eqb w WRefuted || word_eqb w WConflict.

(* models src/workflow/CheckReport.cpp:100-101 *)
Definition next_first {D} (prior current : option D) : option D :=
  match prior with Some d => Some d | None => current end.

Fixpoint publish_seq {D} (prior : option D) (currents : list (option D)) : option D :=
  match currents with
  | [] => prior
  | c :: cs => publish_seq (next_first prior c) cs
  end.

Fixpoint first_some {D} (l : list (option D)) : option D :=
  match l with
  | [] => None
  | Some d :: _ => Some d
  | None :: l' => first_some l'
  end.

(* Once frozen, the first decision survives any later sequence of
   publications, whatever the later statuses are. *)
Theorem first_decision_frozen :
  forall D (d : D) cs, publish_seq (Some d) cs = Some d.
Proof. intros D d cs. induction cs; simpl; auto. Qed.

(* Starting from no prior report, the frozen first decision is exactly the
   first decision ever computed. *)
Theorem first_decision_is_first :
  forall D (cs : list (option D)), publish_seq None cs = first_some cs.
Proof.
  intros D cs. induction cs as [|[d|] cs IH]; simpl; auto.
  apply first_decision_frozen.
Qed.

(* Consequence for the report text: the frozen first decision and the
   current status are independent.  A property first decided "refuted" and
   later "conflict" keeps decided_s and "by <instance>" of the refutation;
   this is the specified behaviour (SPEC-veval-check §6), recorded here so the
   mix is visible. *)
Example first_decision_kept_after_conflict :
  publish_seq (D:=word) None [Some WRefuted; Some WConflict] = Some WRefuted.
Proof. reflexivity. Qed.

(* ------------------------------------------------------------------ *)
(* Attribution of a replay-decided verdict (Report.cpp:32-38).        *)

(* A replay chain rung, reduced to what decision() inspects. *)
Record rung := { r_eligible : bool; r_instance : nat; r_id : nat }.
Record chain := { c_entry : nat; c_effect : word; c_ladder : list rung }.

(* models src/workflow/CheckReport.cpp:32-38: the guard [chosen.is_null()] is
   evaluated once, before the loops, so every matching rung overwrites the
   previous choice. *)
Definition rung_matches (status : word) (dut : nat) (r : rung) : bool :=
  (word_eqb status WVerified && r_eligible r) ||
  (word_eqb status WRefuted && Nat.eqb (r_instance r) dut).

Definition pick_rung (entry : nat) (status : word) (dut : nat)
           (chains : list chain) : option rung :=
  fold_left (fun acc c =>
     if Nat.eqb (c_entry c) entry && word_eqb (c_effect c) status
     then fold_left (fun acc' r => if rung_matches status dut r then Some r else acc')
                    (c_ladder c) acc
     else acc) chains None.

(* The attribution is the LAST matching rung over all chains, not the
   first.  It is deterministic for a fixed replay.json; with more than one
   verified chain for an entry the report names the last one. *)
Example pick_rung_last :
  pick_rung 0 WVerified 9
    [ {| c_entry := 0; c_effect := WVerified; c_ladder := [ {| r_eligible := true; r_instance := 1; r_id := 10 |} ] |};
      {| c_entry := 0; c_effect := WVerified; c_ladder := [ {| r_eligible := true; r_instance := 2; r_id := 20 |} ] |} ]
  = Some {| r_eligible := true; r_instance := 2; r_id := 20 |}.
Proof. reflexivity. Qed.
