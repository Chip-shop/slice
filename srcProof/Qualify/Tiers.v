(* Premise tiers of a local proof and how they combine.

   models src/result_validation/ValidateResults.cpp:22-31 (usable, worst)

   Abstraction: tiers are strings in C++. The four known spellings become
   constructors; every other spelling becomes [TOther], so the model can say
   what [worst] does with a spelling it does not know. *)

From Stdlib Require Import List Bool Permutation.
Import ListNotations.

Inductive tier :=
| Unconditional          (* "unconditional" *)
| ConditionalGranted     (* "conditional-granted" *)
| ConditionalUndecided   (* "conditional-undecided" *)
| ConditionalRefuted     (* "conditional-refuted" *)
| TOther.                (* any other string *)

Definition tier_eqb (a b : tier) : bool :=
  match a, b with
  | Unconditional, Unconditional
  | ConditionalGranted, ConditionalGranted
  | ConditionalUndecided, ConditionalUndecided
  | ConditionalRefuted, ConditionalRefuted
  | TOther, TOther => true
  | _, _ => false
  end.

Lemma tier_eqb_spec : forall a b, tier_eqb a b = true <-> a = b.
Proof. destruct a, b; simpl; split; congruence. Qed.

(* models Qualification.cpp:22-24 *)
Definition usable (t : tier) : bool :=
  match t with
  | Unconditional | ConditionalGranted => true
  | _ => false
  end.

Definition memb (t : tier) (l : list tier) : bool := existsb (tier_eqb t) l.

(* models Qualification.cpp:25-31: scan the fixed severity list and return
   the first spelling present in [tiers]; fall back to "unconditional". *)
Definition worst (l : list tier) : tier :=
  if memb ConditionalRefuted l then ConditionalRefuted
  else if memb ConditionalUndecided l then ConditionalUndecided
  else if memb ConditionalGranted l then ConditionalGranted
  else if memb Unconditional l then Unconditional
  else Unconditional.

(* Severity rank of the known tiers; the intended meaning of [worst] is the
   maximum rank. *)
Definition rank (t : tier) : nat :=
  match t with
  | Unconditional => 0
  | ConditionalGranted => 1
  | ConditionalUndecided => 2
  | ConditionalRefuted => 3
  | TOther => 0
  end.

Lemma memb_In : forall t l, memb t l = true <-> In t l.
Proof.
  intros t l. unfold memb. rewrite existsb_exists. split.
  - intros [x [Hx He]]. apply tier_eqb_spec in He. subst. exact Hx.
  - intros H. exists t. split; [exact H | apply tier_eqb_spec; reflexivity].
Qed.

Lemma memb_perm : forall t l l', Permutation l l' -> memb t l = memb t l'.
Proof.
  intros t l l' P. destruct (memb t l) eqn:E1, (memb t l') eqn:E2; auto.
  - apply memb_In in E1. apply (Permutation_in _ P) in E1.
    apply memb_In in E1. congruence.
  - apply memb_In in E2. apply (Permutation_in _ (Permutation_sym P)) in E2.
    apply memb_In in E2. congruence.
Qed.

(* [worst] does not depend on the order premises are listed in. *)
Theorem worst_perm : forall l l', Permutation l l' -> worst l = worst l'.
Proof.
  intros l l' P. unfold worst.
  rewrite !(memb_perm _ _ _ P). reflexivity.
Qed.

(* Every known tier in the list is no more severe than the result. *)
Theorem worst_upper : forall l t, In t l -> rank t <= rank (worst l).
Proof.
  intros l t H. unfold worst.
  destruct t; simpl;
    repeat match goal with
           | |- context [memb ?x l] => destruct (memb x l) eqn:?
           end; simpl; auto;
    try (apply memb_In in H; congruence);
    repeat constructor.
Qed.

(* The result is one of the inputs (or the empty default). *)
Theorem worst_member : forall l, l = [] \/ In (worst l) l \/ worst l = Unconditional.
Proof.
  intros l. unfold worst.
  repeat match goal with
         | |- context [memb ?x l] => destruct (memb x l) eqn:?
         end; try (right; left; apply memb_In; assumption); auto.
Qed.

(* The combined tier is usable exactly when every KNOWN premise tier is. *)
Theorem worst_usable_known :
  forall l, (forall t, In t l -> t <> TOther) ->
  usable (worst l) = true <-> (forall t, In t l -> usable t = true).
Proof.
  intros l Hk. split.
  - intros U t Ht. pose proof (worst_upper l t Ht) as R.
    destruct (worst l), t; simpl in *; try discriminate; auto; try (inversion R; fail);
      try (exfalso; apply (Hk TOther Ht); reflexivity);
      inversion R as [|? R1]; inversion R1 as [|? R2]; inversion R2.
  - intros All. unfold worst.
    destruct (memb ConditionalRefuted l) eqn:E1.
    { apply memb_In, All in E1. discriminate. }
    destruct (memb ConditionalUndecided l) eqn:E2.
    { apply memb_In, All in E2. discriminate. }
    destruct (memb ConditionalGranted l); [reflexivity|].
    destruct (memb Unconditional l); reflexivity.
Qed.

(* Hazard, proved: a spelling [worst] does not know is silently treated as
   "unconditional" -- the most permissive answer, so a misspelt or new tier
   makes the proof usable instead of refusing it.  Today every tier fed to
   [worst] comes from [tier()] or from an earlier [worst], so the set is
   closed; nothing enforces that. *)
Theorem worst_unknown_is_permissive :
  worst [TOther] = Unconditional /\ usable (worst [TOther]) = true /\ usable TOther = false.
Proof. repeat split. Qed.

(* No premises at all leave a proof unconditional. *)
Theorem worst_nil : worst [] = Unconditional.
Proof. reflexivity. Qed.

(* models Qualification.cpp worst() after the repair (2026-10-27): a spelling
   outside the four known tiers makes the result `conditional-undecided'. *)
Definition known (t : tier) : bool :=
  match t with TOther => false | _ => true end.

Definition worst_fixed (l : list tier) : tier :=
  if forallb known l then worst l else ConditionalUndecided.

(* An unknown spelling can no longer make a proof usable. *)
Theorem worst_fixed_unknown_not_usable : forall l,
  existsb (fun t => negb (known t)) l = true -> usable (worst_fixed l) = false.
Proof.
  intros l H. unfold worst_fixed.
  destruct (forallb known l) eqn:F; [|reflexivity].
  exfalso. apply existsb_exists in H as [t [I N]].
  rewrite forallb_forall in F. specialize (F t I). rewrite F in N. discriminate.
Qed.

(* On the four known spellings nothing changes. *)
Theorem worst_fixed_agrees_on_known : forall l,
  forallb known l = true -> worst_fixed l = worst l.
Proof. intros l H. unfold worst_fixed. rewrite H. reflexivity. Qed.
