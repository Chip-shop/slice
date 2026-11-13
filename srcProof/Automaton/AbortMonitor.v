(* The `disable iff (C)' abort, re-applied to the monitor.

   models src/automaton/BuechiMonitor.cpp:427-440:
       error := error && !C
       trans := C ? (next state is an initial state) : trans
   and the identical native-helper encoding src/frontend/CompileSvaMonitor.cpp:234-237:
       states <= C ? <initial literal> : next;   ok = C || !(OR next[err])

   The abort condition C is a non-temporal boolean over design signals
   (BuechiMonitor.cpp:258-272, SvaMonitor.cpp:154), so it is modelled as a
   function of the cycle, [C : nat -> bool].

   What is proved:
   - [abort_error_iff]: the abort monitor raises its error at cycle F iff
     C(F) is false and the plain monitor, restarted at t0 = one past the
     latest C before F (or 0), raises its error at F; C is false on all of
     [t0, F] ([lastStart_clean]).  So the window whose C-freedom is checked
     ends at the cycle the AUTOMATON detects the violation.
   - The comment at BuechiMonitor.cpp:398-400 (and 382-385) claims that this
     detection cycle is the LAST cycle of the SVA attempt's window.  That is
     false whenever Spot's automaton detects the bad prefix before the
     attempt's window closes; [bug_never_property] and [bug_pulse_property]
     prove it on Spot 2.15.1's actual output for two properties. *)

From Stdlib Require Import Bool Arith List Lia.
Import ListNotations.
From VevalProof Require Import Automaton.SafetyMonitor.

(* models BuechiMonitor.cpp:427-440 / SvaMonitor.cpp:234 *)
Fixpoint abortActive (A : nfa) (C : nat -> bool) (w : word) (t : nat) (q : nat) : bool :=
  match t with
  | 0 => existsb (Nat.eqb q) (starts A)
  | S t' => if C t' then existsb (Nat.eqb q) (starts A)
            else existsb (fun e => (dst e =? q) && abortActive A C w t' (src e)
                                   && evalL (lab e) (w t')) (edges A)
  end.

(* models BuechiMonitor.cpp:436-437 (error && !C); SvaMonitor.cpp:237
   (ok = C || !bad, so the assertion fails exactly when this is true). *)
Definition abortError (A : nfa) (C : nat -> bool) (w : word) (t : nat) : bool :=
  negb (C t) &&
  existsb (fun e => isErrorState A (dst e) && abortActive A C w t (src e) && evalL (lab e) (w t))
          (edges A).

(* One past the latest abort strictly before t, or 0. *)
Fixpoint lastStart (C : nat -> bool) (t : nat) : nat :=
  match t with
  | 0 => 0
  | S t' => if C t' then S t' else lastStart C t'
  end.

Definition shift (w : word) (k : nat) : word := fun i => w (k + i).

Lemma lastStart_le : forall C t, lastStart C t <= t.
Proof. intros C t. induction t; simpl; [lia|]. destruct (C t); lia. Qed.

Lemma lastStart_clean : forall C t u, lastStart C t <= u < t -> C u = false.
Proof.
  intros C t. induction t as [|t IH]; intros u Hu; simpl in Hu; [lia|].
  destruct (C t) eqn:Ht; [lia|].
  destruct (Nat.eq_dec u t) as [->|]; auto. apply IH. lia.
Qed.

(* The abort monitor is the plain subset monitor restarted after the
   latest abort. *)
Theorem abort_active_restart : forall A C w t q,
  abortActive A C w t q = active A (shift w (lastStart C t)) (t - lastStart C t) q.
Proof.
  intros A C w t. induction t as [|t IH]; intros q; [reflexivity|].
  cbn [abortActive lastStart]. destruct (C t) eqn:Ht.
  - rewrite Nat.sub_diag. reflexivity.
  - pose proof (lastStart_le C t) as Hle.
    replace (S t - lastStart C t) with (S (t - lastStart C t)) by lia. cbn [active].
    apply existsb_ext_in. intros e _. rewrite IH. unfold shift.
    replace (lastStart C t + (t - lastStart C t)) with t by lia. reflexivity.
Qed.

Theorem abort_error_iff : forall A C w F,
  abortError A C w F = true <->
  C F = false /\ subsetError A (shift w (lastStart C F)) (F - lastStart C F) = true.
Proof.
  intros A C w F. unfold abortError, subsetError.
  rewrite andb_true_iff, negb_true_iff.
  assert (E : existsb (fun e => isErrorState A (dst e) && abortActive A C w F (src e)
                                && evalL (lab e) (w F)) (edges A)
            = existsb (fun e => isErrorState A (dst e)
                 && active A (shift w (lastStart C F)) (F - lastStart C F) (src e)
                 && evalL (lab e) (shift w (lastStart C F) (F - lastStart C F))) (edges A)).
  { apply existsb_ext_in. intros e _. rewrite abort_active_restart. unfold shift.
    pose proof (lastStart_le C F).
    replace (lastStart C F + (F - lastStart C F)) with F by lia. reflexivity. }
  rewrite E. tauto.
Qed.

(* Without aborts the wrapper is the plain monitor. *)
Theorem abort_never_is_plain : forall A w t,
  abortError A (fun _ => false) w t = subsetError A w t.
Proof.
  intros A w t. unfold abortError. simpl.
  assert (H : forall t q, abortActive A (fun _ => false) w t q = active A w t q).
  { intros t' q. rewrite abort_active_restart.
    assert (L : forall u, lastStart (fun _ => false) u = 0) by (induction u; simpl; auto).
    rewrite L, Nat.sub_0_r. reflexivity. }
  unfold subsetError. apply existsb_ext_in. intros e _. now rewrite H.
Qed.

(* ------------------------------------------------------------------ *)
(* Counterexample 1: `disable iff (C) a |=> 1'b0'                       *)

(* Spot 2.15.1, `ltl2tgba --sba --complete --hoaf=1.1 '!G(a -> X(0))'`
   (the call at ltl_to_buechi.cpp:147-152 / SvaMonitor.cpp:194), verbatim:
     name: "Fa"   States: 2   Start: 1   AP: 1 "a"
     State: 0 {0}   [t] 0
     State: 1       [0] 0   [!0] 1
   Spot rewrites X(0) to 0, so the violation is detected on reading a. *)
Definition A_never : nfa :=
  mkNfa [1]
        [mkEdge 0 LT 0; mkEdge 1 (LAp 0) 0; mkEdge 1 (LNot (LAp 0)) 1]
        (fun q => q =? 0).

(* SVA semantics (1800-2017 16.12.1, and the tool's own reading at
   BuechiMonitor.cpp:181-182: an attempt is killed if C holds at ANY cycle
   it occupies).  The attempt at t0 occupies [t0, t0+1]; it fails iff
   a(t0) and C is false on [t0, t0+1]. *)
Definition sva_never_holds (a C : nat -> bool) : Prop :=
  forall t0, a t0 = true -> C t0 = true \/ C (S t0) = true.

(* a at cycle 0 only; reset (C) at cycle 1 only. *)
Definition w_never : word := fun t _ => t =? 0.
Definition C_never : nat -> bool := fun t => t =? 1.

Theorem bug_never_property :
  sva_never_holds (fun t => w_never t 0) C_never /\
  abortError A_never C_never w_never 0 = true.
Proof.
  split.
  - intros t0 H. unfold w_never in H. apply Nat.eqb_eq in H. subst. right. reflexivity.
  - reflexivity.
Qed.

(* ------------------------------------------------------------------ *)
(* Counterexample 2: `disable iff (C) a |=> b ##1 !b' (a one-cycle pulse) *)

(* Spot 2.15.1, `ltl2tgba --sba --complete --hoaf=1.1 '!G(a -> X(b & X(!b)))'`,
   verbatim:
     name: "F(a & X(!b | Xb))"  States: 4  Start: 0  AP: 2 "a" "b"
     State: 0     [!0] 0  [0] 1
     State: 1     [!0&1] 2  [0 | !1] 3
     State: 2     [!0&!1] 0  [0&!1] 1  [1] 3
     State: 3 {0} [t] 3
   From state 1 (an attempt in flight, b due now) reading a again is
   already fatal: the two attempts demand b and !b at the same cycle.  Spot
   reports it one cycle before either attempt's window closes. *)
Definition A_pulse : nfa :=
  mkNfa [0]
        [mkEdge 0 (LNot (LAp 0)) 0; mkEdge 0 (LAp 0) 1;
         mkEdge 1 (LAnd (LNot (LAp 0)) (LAp 1)) 2; mkEdge 1 (LOr (LAp 0) (LNot (LAp 1))) 3;
         mkEdge 2 (LAnd (LNot (LAp 0)) (LNot (LAp 1))) 0;
         mkEdge 2 (LAnd (LAp 0) (LNot (LAp 1))) 1; mkEdge 2 (LAp 1) 3;
         mkEdge 3 LT 3]
        (fun q => q =? 3).

(* Attempt t0 occupies [t0, t0+2]; it fails iff a(t0), C false on the whole
   window, and not (b(t0+1) && !b(t0+2)). *)
Definition sva_pulse_holds (a b C : nat -> bool) : Prop :=
  forall t0, a t0 = true ->
    C t0 = true \/ C (S t0) = true \/ C (S (S t0)) = true \/
    (b (S t0) = true /\ b (S (S t0)) = false).

(* cycle:  0  1  2  3...
   a:      1  1  0  0
   b:      0  1  0  0
   C:      0  0  1  0
   Attempt 0 passes (b at 1, !b at 2).  Attempt 1 needs b at 2 and fails
   there, but C holds at 2, inside its window: disabled.  The monitor
   reports a failure at cycle 1 with C false at 0 and 1. *)
Definition a_pulse (t : nat) : bool := t <=? 1.
Definition b_pulse (t : nat) : bool := t =? 1.
Definition C_pulse (t : nat) : bool := t =? 2.
Definition w_pulse : word := fun t v => match v with 0 => a_pulse t | _ => b_pulse t end.

Theorem bug_pulse_property :
  sva_pulse_holds a_pulse b_pulse C_pulse /\
  abortError A_pulse C_pulse w_pulse 1 = true.
Proof.
  split.
  - intros t0 H. unfold a_pulse in H. destruct t0 as [|[|t0]].
    + right; right; right. split; reflexivity.
    + right; left. reflexivity.
    + simpl in H. destruct t0; discriminate.
  - reflexivity.
Qed.

(* Both automata are deterministic, so SafetyMonitor.cpp:79 keeps their
   range encoding; the subset path gives the same verdict anyway
   ([deterministic_keeps_verdict]).  The defect is in the abort wrapper,
   not in determinization: without the abort the flags are genuine
   violations (attempt 1 really fails at cycle 2). *)
Theorem pulse_flag_without_abort_is_genuine :
  subsetError A_pulse w_pulse 1 = true /\
  ~ sva_pulse_holds a_pulse b_pulse (fun _ => false).
Proof.
  split; [reflexivity|].
  intros H. destruct (H 1 eq_refl) as [X|[X|[X|[X Y]]]]; discriminate.
Qed.
