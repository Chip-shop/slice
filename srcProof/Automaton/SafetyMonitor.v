(* Safety monitors built from Spot's HOA output.

   Covers:
   - third_party/hw-cbmc/src/temporal-logic/ltl_to_buechi.cpp:98-266
     (vendored; what veval's determinizer consumes: error states, the error
     line, the relational transition constraint),
   - src/automaton/SafetyMonitor.cpp:56-121 (determinizeSafety: keep a
     deterministic range encoding, otherwise the subset bitmap),
   - src/frontend/CompileSvaMonitor.cpp:200-237 (the native helper's own subset
     bitmap, same construction written out as Verilog).

   Abstractions:
   - An HOA edge label is the syntax tree of SvaMonitor.cpp:132-143 /
     ltl_to_buechi.cpp:49-96 over atomic propositions numbered by nat; a
     design-signal valuation is a function nat -> bool.  Atoms that are
     word-level design expressions are abstracted to independent booleans
     (the determinism miter of SafetyMonitor.cpp:67-82 is only more precise
     than that, see [deterministic] below).
   - State numbers are nats; the C++ range checks (stateNumber,
     SafetyMonitor.cpp:41-47, and the 4096 limits) are not modelled.
   - A bitmap is a function nat -> bool; the bit-order of the Verilog/irep
     concatenation is checked separately ([concat_bit_order]).
   - Spot is an external program: the automaton is an input.  The theorems
     say what the monitor reports in terms of the automaton's own language;
     that the automaton recognises the negated property is Spot's contract.
   - Acceptance cleanup (hoa.cpp:586-602) is folded into [acc]: [acc] is the
     post-cleanup accepting set.  Only state-based Buechi acceptance with one
     set is modelled ('--sba', ltl_to_buechi.cpp:149, SvaMonitor.cpp:194);
     generalized acceptance with several sets never reaches this code. *)

From Stdlib Require Import Bool Arith List Lia.
Import ListNotations.

(* ------------------------------------------------------------------ *)
(* Labels, edges, automata                                              *)

(* models src/frontend/CompileSvaMonitor.cpp:132 (condition) and
   third_party/hw-cbmc/src/temporal-logic/ltl_to_buechi.cpp:49
   (hoa_label_to_expr): t, f, atom, !, &, |. *)
Inductive label : Type :=
| LT
| LF
| LAp (n : nat)
| LNot (l : label)
| LAnd (a b : label)
| LOr (a b : label).

Definition valuation := nat -> bool.
Definition word := nat -> valuation.

(* models SvaMonitor.cpp:132-143 *)
Fixpoint evalL (l : label) (v : valuation) : bool :=
  match l with
  | LT => true
  | LF => false
  | LAp n => v n
  | LNot a => negb (evalL a v)
  | LAnd a b => evalL a v && evalL b v
  | LOr a b => evalL a v || evalL b v
  end.

(* One HOA edge with one destination; universal edges are refused at
   ltl_to_buechi.cpp:228 and SvaMonitor.cpp:223. *)
Record edge := mkEdge { src : nat; lab : label; dst : nat }.

(* models hoat after buechi_acceptance_cleanup: Start states, edges, and
   the accepting states (state-based, one acceptance set). *)
Record nfa := mkNfa { starts : list nat; edges : list edge; acc : nat -> bool }.

Definition isLT (l : label) : bool := match l with LT => true | _ => false end.

(* models ltl_to_buechi.cpp:99-113 (is_error_state) and the identical test
   at SvaMonitor.cpp:202-207: accepting, with a [t]-labelled self loop. *)
Definition isErrorState (A : nfa) (q : nat) : bool :=
  acc A q && existsb (fun e => (src e =? q) && (dst e =? q) && isLT (lab e)) (edges A).

(* models ltl_to_buechi.cpp:117-124 (is_safety_only); SvaMonitor.cpp:207
   throws instead when it fails. *)
Definition safetyOnly (A : nfa) : Prop :=
  forall q, acc A q = true -> isErrorState A q = true.

(* ------------------------------------------------------------------ *)
(* Runs                                                                 *)

(* A finite run: [runTo A w t q] means some run of A over w[0..t-1] is in
   state q at cycle t. *)
Inductive runTo (A : nfa) (w : word) : nat -> nat -> Prop :=
| runStart : forall q, In q (starts A) -> runTo A w 0 q
| runStep : forall t e, runTo A w t (src e) -> In e (edges A) ->
    evalL (lab e) (w t) = true -> runTo A w (S t) (dst e).

(* Buechi acceptance of an infinite word: some infinite run visits an
   accepting state infinitely often. *)
Definition stepOK (A : nfa) (w : word) (r : nat -> nat) (i : nat) : Prop :=
  exists e, In e (edges A) /\ src e = r i /\ dst e = r (S i) /\ evalL (lab e) (w i) = true.

Definition accepted (A : nfa) (w : word) : Prop :=
  exists r : nat -> nat,
    In (r 0) (starts A) /\ (forall i, stepOK A w r i) /\
    (forall N, exists i, N <= i /\ acc A (r i) = true).

(* ------------------------------------------------------------------ *)
(* The subset (bitmap) monitor                                          *)

(* models SafetyMonitor.cpp:92-94 (initial bitmap), 96-106 (next-state
   bit per state: OR over incoming edges of active[from] && cond), 119;
   and SvaMonitor.cpp:219-234 (the same, printed as Verilog). *)
Fixpoint active (A : nfa) (w : word) (t : nat) (q : nat) : bool :=
  match t with
  | 0 => existsb (Nat.eqb q) (starts A)
  | S t' => existsb (fun e => (dst e =? q) && active A w t' (src e) && evalL (lab e) (w t'))
                    (edges A)
  end.

(* The error line.  models ltl_to_buechi.cpp:216-242 (edges INTO an error
   state, observing the pre-state and this cycle's input),
   SafetyMonitor.cpp:110-116,120 (the same edges over the bitmap) and
   SvaMonitor.cpp:235-237 (OR of next[e] for error states e). *)
Definition subsetError (A : nfa) (w : word) (t : nat) : bool :=
  existsb (fun e => isErrorState A (dst e) && active A w t (src e) && evalL (lab e) (w t))
          (edges A).

Lemma active_iff : forall A w t q, active A w t q = true <-> runTo A w t q.
Proof.
  intros A w t. induction t as [|t IH]; intros q; simpl.
  - rewrite existsb_exists. split.
    + intros [x [Hin Heq]]. apply Nat.eqb_eq in Heq. subst. now constructor.
    + intros H. inversion H; subst. exists q. split; auto. apply Nat.eqb_refl.
  - rewrite existsb_exists. split.
    + intros [e [Hin H]]. apply andb_true_iff in H as [H Hl].
      apply andb_true_iff in H as [Hd Ha]. apply Nat.eqb_eq in Hd. subst q.
      apply runStep; auto. now apply IH.
    + intros H. inversion H as [|t' e Hr Hin Hl]; subst. exists e. split; auto.
      rewrite Nat.eqb_refl, Hl. apply IH in Hr. now rewrite Hr.
Qed.

Theorem subsetError_iff : forall A w t,
  subsetError A w t = true <-> exists q, runTo A w (S t) q /\ isErrorState A q = true.
Proof.
  intros A w t. unfold subsetError. rewrite existsb_exists. split.
  - intros [e [Hin H]]. apply andb_true_iff in H as [H Hl].
    apply andb_true_iff in H as [He Ha]. exists (dst e). split; auto.
    apply runStep; auto. now apply active_iff.
  - intros [q [Hr He]]. inversion Hr as [|t' e Hr' Hin Hl]; subst. exists e. split; auto.
    rewrite He, Hl. apply active_iff in Hr'. now rewrite Hr'.
Qed.

(* A run depends only on the letters it has read. *)
Lemma runTo_prefix : forall A w w' n q,
  runTo A w n q -> (forall i, i < n -> w' i = w i) -> runTo A w' n q.
Proof.
  intros A w w' n q H. induction H; intros Hw.
  - now constructor.
  - apply runStep; auto. rewrite Hw by lia. auto.
Qed.

(* A finite run as a function of time. *)
Lemma runTo_path : forall A w n q, runTo A w n q ->
  exists r : nat -> nat, r n = q /\ In (r 0) (starts A) /\
    forall i, i < n -> stepOK A w r i.
Proof.
  intros A w n q H. induction H as [q Hs | t e Hr IH Hin Hl].
  - exists (fun _ => q). repeat split; auto. intros i Hi; lia.
  - destruct IH as [r [Hrt [H0 Hst]]].
    exists (fun i => if i <=? t then r i else dst e). repeat split.
    + replace (S t <=? t) with false by (symmetry; apply Nat.leb_gt; lia). reflexivity.
    + simpl. exact H0.
    + intros i Hi. destruct (Nat.eq_dec i t) as [->|Hne].
      * exists e. rewrite Nat.leb_refl. replace (S t <=? t) with false
          by (symmetry; apply Nat.leb_gt; lia). repeat split; auto.
      * destruct (Hst i ltac:(lia)) as [e' [Hin' [Hs' [Hd' Hl']]]].
        exists e'. replace (i <=? t) with true by (symmetry; apply Nat.leb_le; lia).
        replace (S i <=? t) with true by (symmetry; apply Nat.leb_le; lia).
        repeat split; auto.
Qed.

Lemma path_runTo : forall A w r n,
  In (r 0) (starts A) -> (forall i, i < n -> stepOK A w r i) -> runTo A w n (r n).
Proof.
  intros A w r n H0 Hs. induction n as [|n IH].
  - now constructor.
  - destruct (Hs n ltac:(lia)) as [e [Hin [Hsrc [Hdst Hl]]]].
    rewrite <- Hdst. apply runStep; auto. rewrite Hsrc. apply IH. intros; apply Hs; lia.
Qed.

(* No spurious flag: a flag at cycle t means the automaton accepts EVERY
   infinite continuation of w[0..t].  With Spot's contract (the automaton
   recognises the negated property) the prefix is a bad prefix. *)
Theorem flag_is_bad_prefix : forall A w t,
  subsetError A w t = true ->
  forall w', (forall i, i <= t -> w' i = w i) -> accepted A w'.
Proof.
  intros A w t Hf w' Hw.
  apply subsetError_iff in Hf as [q [Hr He]].
  apply (runTo_prefix A w w') in Hr; [|intros i Hi; apply Hw; lia].
  destruct (runTo_path A w' _ _ Hr) as [r [Hrq [H0 Hst]]].
  unfold isErrorState in He. apply andb_true_iff in He as [Hacc Hloop].
  apply existsb_exists in Hloop as [l [Hlin Hl]].
  apply andb_true_iff in Hl as [Hl HisT]. apply andb_true_iff in Hl as [Hls Hld].
  apply Nat.eqb_eq in Hls. apply Nat.eqb_eq in Hld.
  exists (fun i => if i <=? S t then r i else q). repeat split.
  - simpl. exact H0.
  - intros i. destruct (le_lt_dec (S t) i) as [Hge|Hlt].
    + exists l. repeat split; auto.
      * destruct (Nat.leb_spec i (S t)); [replace i with (S t) by lia; now rewrite Hrq|auto].
      * replace (S i <=? S t) with false by (symmetry; apply Nat.leb_gt; lia). auto.
      * destruct (lab l); try discriminate. reflexivity.
    + destruct (Hst i Hlt) as [e [Hin [Hs [Hd Hle]]]]. exists e.
      replace (i <=? S t) with true by (symmetry; apply Nat.leb_le; lia).
      replace (S i <=? S t) with true by (symmetry; apply Nat.leb_le; lia).
      repeat split; auto.
  - intros N. exists (N + S (S t)). split; [lia|].
    replace (N + S (S t) <=? S t) with false by (symmetry; apply Nat.leb_gt; lia). exact Hacc.
Qed.

(* Correctness of the whole safety monitor on the supported fragment: for a
   safety-only automaton (every accepting state absorbing on [t]), the
   monitor raises its error line at some cycle iff the automaton accepts the
   infinite word, i.e. (Spot's contract) iff the trace violates the property. *)
Theorem safety_monitor_exact : forall A w, safetyOnly A ->
  (accepted A w <-> exists t, subsetError A w t = true).
Proof.
  intros A w HS. split.
  - intros [r [H0 [Hst Hinf]]]. destruct (Hinf 1) as [i [Hi Hacc]].
    destruct i as [|j]; [lia|]. exists j. apply subsetError_iff.
    exists (r (S j)). split.
    + apply path_runTo; auto.
    + now apply HS.
  - intros [t Ht]. apply (flag_is_bad_prefix A w t Ht w). auto.
Qed.

(* Edge case: a property already false at cycle 0 is flagged at cycle 0,
   because the error line reads the pre-state and this cycle's input. *)
Theorem flag_at_cycle0 : forall A w q e,
  In q (starts A) -> In e (edges A) -> src e = q -> isErrorState A (dst e) = true ->
  evalL (lab e) (w 0) = true -> subsetError A w 0 = true.
Proof.
  intros A w q e Hq He Hs Herr Hl. apply subsetError_iff. exists (dst e). split; auto.
  apply runStep; auto. rewrite Hs. now constructor.
Qed.

(* ------------------------------------------------------------------ *)
(* The deterministic (range-encoded) path                               *)

(* models the miter at SafetyMonitor.cpp:67-82: UNSAT of
   trans[next:=left] /\ trans[next:=right] /\ left <> right, i.e. any two
   edges leaving the same state that are enabled by the same valuation
   have the same destination.  It ranges over all states, reachable or not. *)
Definition deterministic (A : nfa) : Prop :=
  forall e1 e2 v, In e1 (edges A) -> In e2 (edges A) -> src e1 = src e2 ->
    evalL (lab e1) v = true -> evalL (lab e2) v = true -> dst e1 = dst e2.

(* '--complete' (ltl_to_buechi.cpp:149, SvaMonitor.cpp:194). *)
Definition complete (A : nfa) : Prop :=
  forall q v, exists e, In e (edges A) /\ src e = q /\ evalL (lab e) v = true.

(* The kept relational encoding: a state sequence satisfying init and the
   'trans' disjunction at every cycle (ltl_to_buechi.cpp:171-184, 247-266). *)
Definition rangeRun (A : nfa) (w : word) (r : nat -> nat) : Prop :=
  In (r 0) (starts A) /\ forall i, stepOK A w r i.

(* models ltl_to_buechi.cpp:224-242 read on the range encoding *)
Definition rangeError (A : nfa) (w : word) (r : nat -> nat) (t : nat) : bool :=
  existsb (fun e => isErrorState A (dst e) && (src e =? r t) && evalL (lab e) (w t)) (edges A).

Lemma existsb_ext_in : forall {X} (f g : X -> bool) l,
  (forall x, In x l -> f x = g x) -> existsb f l = existsb g l.
Proof.
  intros X f g l H. induction l as [|x l IH]; simpl; auto.
  rewrite H by (left; auto). rewrite IH; auto. intros; apply H; right; auto.
Qed.

Lemma deterministic_runs_agree : forall A w s0, starts A = [s0] -> deterministic A ->
  forall t q q', runTo A w t q -> runTo A w t q' -> q = q'.
Proof.
  intros A w s0 Hs HD t. induction t as [|t IH]; intros q q' H1 H2.
  - inversion H1; inversion H2; subst. rewrite Hs in *. simpl in *. intuition congruence.
  - inversion H1; subst. inversion H2; subst.
    apply (HD e e0 (w t)); auto.
Qed.

(* Keeping the range encoding (SafetyMonitor.cpp:79) is verdict-preserving:
   for a deterministic automaton with one start state, the bitmap holds
   exactly the one state of the relational run, and the two error lines
   agree at every cycle. *)
Theorem deterministic_keeps_verdict : forall A w s0 r,
  starts A = [s0] -> deterministic A -> rangeRun A w r ->
  forall t, rangeError A w r t = subsetError A w t.
Proof.
  intros A w s0 r Hs HD [H0 Hst] t. unfold rangeError, subsetError.
  apply existsb_ext_in. intros e _. f_equal. f_equal.
  destruct (Nat.eqb_spec (src e) (r t)) as [Heq|Hne].
  - symmetry. apply active_iff. rewrite Heq. apply path_runTo; auto.
  - destruct (active A w t (src e)) eqn:Ha; auto. exfalso. apply Hne.
    apply active_iff in Ha. eapply deterministic_runs_agree; eauto.
    apply path_runTo; auto.
Qed.

(* The relational encoding never blocks the system: with '--complete' a
   run exists for every input word (choice made by the first enabled
   edge). *)
Definition firstSucc (A : nfa) (q : nat) (v : valuation) : nat :=
  match find (fun e => (src e =? q) && evalL (lab e) v) (edges A) with
  | Some e => dst e
  | None => q
  end.

Fixpoint chosenRun (A : nfa) (s0 : nat) (w : word) (i : nat) : nat :=
  match i with
  | 0 => s0
  | S j => firstSucc A (chosenRun A s0 w j) (w j)
  end.

Theorem complete_run_exists : forall A w s0, In s0 (starts A) -> complete A ->
  rangeRun A w (chosenRun A s0 w).
Proof.
  intros A w s0 H0 HC. split; auto. intros i. unfold stepOK. simpl. unfold firstSucc.
  destruct (find (fun e => (src e =? chosenRun A s0 w i) && evalL (lab e) (w i)) (edges A))
    as [e|] eqn:Hf.
  - apply find_some in Hf as [Hin Hp]. apply andb_true_iff in Hp as [Hs Hl].
    apply Nat.eqb_eq in Hs. exists e. auto.
  - exfalso. destruct (HC (chosenRun A s0 w i) (w i)) as [e [Hin [Hs Hl]]].
    apply (find_none _ _ Hf) in Hin. rewrite Hs, Nat.eqb_refl, Hl in Hin. discriminate.
Qed.

(* ------------------------------------------------------------------ *)
(* Bit order of the bitmap                                              *)

(* A concatenation's first operand is its most significant part
   (concatenation_exprt, and Verilog {..}/'b literals).  Bit i (LSB = 0) of
   a concatenation of 1-bit operands is operand (len-1-i). *)
Definition concatBit (ops : list bool) (i : nat) : bool := nth (length ops - 1 - i) ops false.

Lemma nth_map_lt : forall {X Y} (f : X -> Y) l n d d0, n < length l ->
  nth n (map f l) d = f (nth n l d0).
Proof.
  intros X Y f l n d d0 Hn. rewrite nth_indep with (d' := f d0) by (rewrite length_map; lia).
  apply map_nth.
Qed.

(* models SafetyMonitor.cpp:104-106,119: updates are pushed for
   state = count-1 down to 0, then concatenated; extractbit(active, from)
   (SafetyMonitor.cpp:102,115) reads LSB-indexed bit 'from'.  Proved: bit i
   of the concatenation is the update for state i, so states are not
   permuted. *)
Theorem concat_bit_order : forall (f : nat -> bool) count i, i < count ->
  concatBit (map f (rev (seq 0 count))) i = f i.
Proof.
  intros f count i Hi. unfold concatBit.
  rewrite length_map, length_rev, length_seq.
  rewrite (nth_map_lt _ _ _ _ 0) by (rewrite length_rev, length_seq; lia).
  rewrite rev_nth by (rewrite length_seq; lia).
  rewrite length_seq, seq_nth by lia. f_equal. lia.
Qed.

(* models SafetyMonitor.cpp:92-94: initial = OR over starts of 1 << s. *)
Definition initialBitmap (starts : list nat) : nat :=
  fold_right (fun s acc => Nat.lor (Nat.shiftl 1 s) acc) 0 starts.

Theorem initial_bitmap_bits : forall starts q,
  Nat.testbit (initialBitmap starts) q = existsb (Nat.eqb q) starts.
Proof.
  intros st q. induction st as [|s st IH]; simpl.
  - apply Nat.bits_0.
  - rewrite Nat.lor_spec, IH, Nat.shiftl_mul_pow2, Nat.mul_1_l, Nat.pow2_bits_eqb.
    now rewrite Nat.eqb_sym.
Qed.

(* models SvaMonitor.cpp:227-229: a string of '0's of length size with
   character (size-1-start) set for each start, printed as size'b...;
   character k is the k-th most significant bit. *)
Definition initialString (size : nat) (starts : list nat) : list bool :=
  map (fun k => existsb (fun s => k =? size - 1 - s) starts) (seq 0 size).

Theorem initial_string_bits : forall size starts q,
  q < size -> (forall s, In s starts -> s < size) ->
  concatBit (initialString size starts) q = existsb (Nat.eqb q) starts.
Proof.
  intros size st q Hq Hst. unfold concatBit, initialString.
  rewrite length_map, length_seq.
  rewrite (nth_map_lt _ _ _ _ 0) by (rewrite length_seq; lia).
  rewrite seq_nth by lia. simpl.
  apply existsb_ext_in. intros s Hs. specialize (Hst s Hs).
  destruct (Nat.eqb_spec (size - 1 - q) (size - 1 - s)); destruct (Nat.eqb_spec q s); auto; lia.
Qed.
