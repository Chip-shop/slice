(* Shared vocabulary for the Verdict models.

   Every status in the C++ is a std::string.  The models replace each string
   by an enumeration of the spellings the code actually compares against,
   plus one catch-all constructor for "any other string".  A catch-all is
   always kept so that no theorem silently assumes a closed alphabet the C++
   does not enforce. *)

From Stdlib Require Import List Bool Arith Lia.
Import ListNotations.

(* The public verdict words of a ProofLine status.
   models src/artifacts/VerdictReport.cpp:20-22 (kVerdicts) plus `unattempted'
   (src/artifacts/VerdictReport.cpp:305) and any other string (WOther); the
   status field is read unvalidated from verdicts.json at
   src/artifacts/ProductProof.cpp:818, so WOther is reachable. *)
Inductive word :=
| WProved | WRefuted | WBoundedClean | WUnknown
| WUnsupported | WAssumeOnly | WUnattempted | WOther.

Definition word_eq_dec (a b : word) : {a = b} + {a <> b}.
Proof. decide equality. Defined.

Definition weqb (a b : word) : bool := if word_eq_dec a b then true else false.

Lemma weqb_true : forall a b, weqb a b = true <-> a = b.
Proof. intros a b; unfold weqb; destruct (word_eq_dec a b); split; congruence. Qed.

Lemma weqb_refl : forall a, weqb a a = true.
Proof. intros a; apply weqb_true; reflexivity. Qed.

(* A "decision" in the sense of src/artifacts/SbyEngine.cpp:622. *)
Definition decision (w : word) : bool :=
  match w with WProved | WRefuted => true | _ => false end.

(* Counting helper used by every summary model: the number of list elements
   satisfying a boolean test.  All C++ summaries in scope are counters of
   this shape (a ++ per matching row). *)
Definition cnt {A} (p : A -> bool) (l : list A) : nat := length (filter p l).

Lemma cnt_cons : forall A (p : A -> bool) x l,
  cnt p (x :: l) = (if p x then 1 else 0) + cnt p l.
Proof. intros; unfold cnt; simpl; destruct (p x); reflexivity. Qed.

Lemma cnt_app : forall A (p : A -> bool) l1 l2, cnt p (l1 ++ l2) = cnt p l1 + cnt p l2.
Proof. intros; unfold cnt; rewrite filter_app, length_app; reflexivity. Qed.

(* Order independence of every counter: a permutation of the rows gives the
   same count. *)
From Stdlib Require Import Permutation.

Lemma cnt_perm : forall A (p : A -> bool) l l', Permutation l l' -> cnt p l = cnt p l'.
Proof.
  intros A p l l' H; induction H.
  - reflexivity.
  - rewrite !cnt_cons, IHPermutation; reflexivity.
  - rewrite !cnt_cons; lia.
  - congruence.
Qed.

Lemma cnt_le_length : forall A (p : A -> bool) l, cnt p l <= length l.
Proof.
  intros A p l; induction l as [|x l IH]; [unfold cnt; simpl; lia|].
  rewrite cnt_cons; simpl; destruct (p x); lia.
Qed.

Lemma cnt_ext : forall A (p q : A -> bool) l,
  (forall x, In x l -> p x = q x) -> cnt p l = cnt q l.
Proof.
  intros A p q l H; induction l as [|x l IH]; [reflexivity|].
  rewrite !cnt_cons, (H x (or_introl eq_refl)).
  rewrite IH; [reflexivity|].
  intros y Hy; apply H; right; exact Hy.
Qed.
