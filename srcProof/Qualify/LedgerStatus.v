(* The per-source status written into the ledger.

   models src/result_validation/ResultLedger.cpp:65-96 (the loop over one source entry's
   landings and the status cascade).

   Abstraction: a landing is reduced to the three facts the cascade reads:
   its qualification decision is eligible (ProofGraph eligible && resolved),
   its verdict is "refuted", and its root report is confirmed. *)

From Stdlib Require Import List Bool Permutation.
Import ListNotations.

Record landing := { l_eligible : bool; l_refuted : bool; l_root_confirmed : bool }.

Inductive status := Unknown | Conflict | Verified | Refuted | RefutedBelow.

(* Ledger.cpp:75-81: good / refuted / below accumulate over the landings. *)
Definition good (ls : list landing) := existsb l_eligible ls.
Definition rootRefuted (ls : list landing) :=
  existsb (fun l => l_refuted l && l_root_confirmed l) ls.
Definition below (ls : list landing) := existsb l_refuted ls.

(* Ledger.cpp:91-96 *)
Definition ledger_status (failure : bool) (ls : list landing) : status :=
  if failure then Unknown
  else if good ls && rootRefuted ls then Conflict
  else if good ls then Verified
  else if rootRefuted ls then Refuted
  else if below ls then RefutedBelow
  else Unknown.

Lemma existsb_perm : forall (A : Type) (f : A -> bool) l l',
  Permutation l l' -> existsb f l = existsb f l'.
Proof.
  intros A f l l' P. induction P; simpl; try congruence.
  destruct (f x), (f y); reflexivity.
Qed.

(* The status does not depend on the order landings are listed in (they are
   sorted by attempt id, Ledger.cpp:69-70, but nothing depends on it). *)
Theorem ledger_order_independent :
  forall f ls ls', Permutation ls ls' -> ledger_status f ls = ledger_status f ls'.
Proof.
  intros f ls ls' P. unfold ledger_status, good, rootRefuted, below.
  rewrite !(existsb_perm _ _ _ _ P). reflexivity.
Qed.

Theorem verified_needs_eligible :
  forall f ls, ledger_status f ls = Verified ->
  f = false /\ (exists l, In l ls /\ l_eligible l = true) /\
  ~ (exists l, In l ls /\ l_refuted l = true /\ l_root_confirmed l = true).
Proof.
  intros f ls H. unfold ledger_status in H.
  destruct f; [discriminate|].
  destruct (good ls) eqn:G, (rootRefuted ls) eqn:R; simpl in H; try discriminate.
  - split; [reflexivity|]. split.
    + apply existsb_exists in G. exact G.
    + intros [l [Hl [A B]]].
      assert (existsb (fun l => l_refuted l && l_root_confirmed l) ls = true)
        by (apply existsb_exists; exists l; rewrite A, B; auto).
      unfold rootRefuted in R. congruence.
  - destruct (below ls); discriminate.
Qed.

Theorem refuted_needs_root_confirmation :
  forall f ls, ledger_status f ls = Refuted ->
  (exists l, In l ls /\ l_refuted l = true /\ l_root_confirmed l = true) /\
  ~ (exists l, In l ls /\ l_eligible l = true).
Proof.
  intros f ls H. unfold ledger_status in H.
  destruct f; [discriminate|].
  destruct (good ls) eqn:G, (rootRefuted ls) eqn:R; simpl in H; try discriminate;
    try (destruct (below ls); discriminate).
  split.
  - apply existsb_exists in R. destruct R as [l [Hl E]].
    apply andb_true_iff in E. exists l. tauto.
  - intros [l [Hl E]].
    assert (existsb l_eligible ls = true) by (apply existsb_exists; eauto).
    unfold good in G. congruence.
Qed.

(* A run-level failure hides every landing, including a qualifying proof.
   That is deliberate (Ledger.cpp:91); stated so it is visible. *)
Theorem failure_hides_proofs :
  ledger_status true [{| l_eligible := true; l_refuted := false; l_root_confirmed := false |}] = Unknown.
Proof. reflexivity. Qed.

(* A local counterexample whose root context is not confirmed is only ever
   "refuted-below", never "refuted". *)
Theorem unconfirmed_refutation_is_below :
  ledger_status false [{| l_eligible := false; l_refuted := true; l_root_confirmed := false |}]
  = RefutedBelow.
Proof. reflexivity. Qed.
