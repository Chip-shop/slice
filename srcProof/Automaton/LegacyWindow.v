(* The legacy SBY encoder's point window `always [k:k]'.

   Covers src/verification/SbyHarness.cpp:177-185 (delayChain) and
   src/verification/SbyHarness.cpp:186-223 (Encoder::encode), as used by
   buildWrapper (SbyEncoding.cpp:270), for the two shapes the encoder accepts
   with a window:

     always (always [k:k] N)               -- e.g. the product of `nexttime [k] N'
     always (P or always [k:k] N)          -- e.g. `!a or nexttime [k] b'

   The wrapper statement is `always @* if (guard) assert (expr)' with
   guard = veval_started (0 at cycle 0, 1 afterwards, SbyEncoding.cpp:278)
   and expr = N, resp. delay_k(P) || N, where delay_k is a chain of k
   registers each initialised to 0 (SbyEncoding.cpp:181).

   Abstractions: P and N are Boolean terms, modelled as functions from the
   cycle number to bool (the trace is fixed); the abort disjuncts of
   SbyEncoding.cpp:215-219 are left out (they only weaken both sides by the
   same per-cycle term and do not affect the counterexample below); the
   `delay' field the encoder returns (SbyEncoding.cpp:220) is not read by
   buildWrapper, so it is not modelled.

   SVA meaning (1800-2017 16.12.11, implicit `always' of a concurrent
   assertion): an attempt starts at every cycle t0 and requires
   P(t0) or N(t0+k); `always [k:k] N' alone requires N(t0+k). *)

From Stdlib Require Import Bool Arith Lia.

Definition sig := nat -> bool.

(* models SbyEncoding.cpp:177-185: k registers, each `initial ... = 1'b0' *)
Definition delay (k : nat) (e : sig) (t : nat) : bool :=
  if k <=? t then e (t - k) else false.

(* models SbyEncoding.cpp:278 (veval_started) *)
Definition started (t : nat) : bool := 1 <=? t.

(* models SbyEncoding.cpp:209-220 and the statement at :270, `or' shape *)
Definition encodedOr (k : nat) (p n : sig) : Prop :=
  forall t, started t = true -> delay k p t || n t = true.

(* models SbyEncoding.cpp:209 with no plain disjunct: expr = N *)
Definition encodedWin (n : sig) : Prop :=
  forall t, started t = true -> n t = true.

(* SVA meaning of `always (P or always [k:k] N)' *)
Definition svaOr (k : nat) (p n : sig) : Prop :=
  forall t0, p t0 || n (t0 + k) = true.

(* SVA meaning of `always (always [k:k] N)' *)
Definition svaWin (k : nat) (n : sig) : Prop :=
  forall t0, n (t0 + k) = true.

(* For k = 1 (the `|=>' shape) the encoding is exact. *)
Theorem encodedOr_k1_exact : forall p n, encodedOr 1 p n <-> svaOr 1 p n.
Proof.
  intros p n; unfold encodedOr, svaOr, delay, started; split.
  - intros H t0. specialize (H (t0 + 1)).
    replace (1 <=? t0 + 1) with true in H by (symmetry; apply Nat.leb_le; lia).
    replace (t0 + 1 - 1) with t0 in H by lia. auto.
  - intros H t Ht. apply Nat.leb_le in Ht.
    replace (1 <=? t) with true by (symmetry; apply Nat.leb_le; lia).
    specialize (H (t - 1)). replace (t - 1 + 1) with t in H by lia. exact H.
Qed.

Theorem encodedWin_k1_exact : forall n, encodedWin n <-> svaWin 1 n.
Proof.
  intros n; unfold encodedWin, svaWin, started; split.
  - intros H t0. apply H. apply Nat.leb_le; lia.
  - intros H t Ht. apply Nat.leb_le in Ht. specialize (H (t - 1)).
    replace (t - 1 + 1) with t in H by lia. exact H.
Qed.

(* The concrete trace of srcProof/Differential/Sva/repro/sby-legacy-window:
   N is low at cycle 1 only; P (= !a) is always true. *)
Definition nLowAt1 : sig := fun t => negb (t =? 1).
Definition always1 : sig := fun _ => true.

(* For k = 2 the property holds ... *)
Lemma win2_sva_holds : svaWin 2 nLowAt1.
Proof. intros t0. unfold nLowAt1. destruct (t0 + 2 =? 1) eqn:E; auto.
  apply Nat.eqb_eq in E. lia. Qed.

Lemma or2_sva_holds : svaOr 2 always1 nLowAt1.
Proof. intros t0. reflexivity. Qed.

(* ... and the encoding refutes it at cycle 1: a false counterexample. *)
Theorem bug_win2_false_cex : svaWin 2 nLowAt1 /\ ~ encodedWin nLowAt1.
Proof.
  split. apply win2_sva_holds.
  intros H. specialize (H 1 eq_refl). discriminate H.
Qed.

Theorem bug_or2_false_cex : svaOr 2 always1 nLowAt1 /\ ~ encodedOr 2 always1 nLowAt1.
Proof.
  split. apply or2_sva_holds.
  intros H. specialize (H 1 eq_refl). discriminate H.
Qed.

(* For k = 0 (`always [0:0] N') the guard skips cycle 0: a missed one. *)
Definition nLowAt0 : sig := fun t => negb (t =? 0).
Theorem bug_win0_missed_cex : encodedWin nLowAt0 /\ ~ svaWin 0 nLowAt0.
Proof.
  split.
  - intros t Ht. unfold started in Ht. apply Nat.leb_le in Ht. unfold nLowAt0.
    destruct (t =? 0) eqn:E; auto. apply Nat.eqb_eq in E. lia.
  - intros H. specialize (H 0). discriminate H.
Qed.

(* A guard that waits k cycles (or registers initialised to the vacuous
   value 1 for the plain disjunct) is exact for every k. *)
Definition guardK (k t : nat) : bool := k <=? t.
Definition encodedOrFixed (k : nat) (p n : sig) : Prop :=
  forall t, guardK k t = true -> delay k p t || n t = true.

Theorem encodedOrFixed_exact : forall k p n, encodedOrFixed k p n <-> svaOr k p n.
Proof.
  intros k p n; unfold encodedOrFixed, svaOr, guardK, delay; split.
  - intros H t0. specialize (H (t0 + k)).
    replace (k <=? t0 + k) with true in H by (symmetry; apply Nat.leb_le; lia).
    replace (t0 + k - k) with t0 in H by lia. auto.
  - intros H t Ht. rewrite Ht. specialize (H (t - k)). apply Nat.leb_le in Ht.
    replace (t - k + k) with t in H by lia. exact H.
Qed.
