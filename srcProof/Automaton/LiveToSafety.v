(* The response-liveness monitor and the liveness-to-safety reduction.

   Part 1 models src/frontend/CompileSvaMonitor.cpp:163-186: the one-bit `pending'
   register for `[disable iff (C)] trig |-> s_eventually resp' (and the
   `s_eventually resp' / `!trig || s_eventually resp' shapes), with
   ok = !pending, emitted as `assert (s_eventually ok)' (mode live,
   SvaMonitor.cpp:245; src/verification/SbyHarness.cpp:270).

   Part 2 models src/yosys/LivenessToSafetyPass.cpp:59-94: one $live cell
   (ok = A || !EN), a snapshot of the full synchronous state plus an
   explicit initial-phase bit, a free `save' input, the `armed'/`saved'
   registers, and the assertion !loop.

   Abstractions:
   - The flattened design is a deterministic step function of
     (initstate, state, input), where initstate is Yosys's $initstate (true
     at cycle 0 only).  `state' is exactly the collected FF/$anyconst Q bits
     (LiveToSafety.cpp:35-58), modelled as an abstract type S with decidable
     equality; inputs (ports, $anyseq) are an abstract type I.  The monitor's
     own `save' input is a separate schedule [save : nat -> bool].
   - $assume cells pass through the pass untouched (only $fair/$assert/memory
     are refused, LiveToSafety.cpp:39); they are modelled as a predicate
     [assumef] that must hold at every cycle of the finite trace (SBY checks
     assumptions at every step, including the last).
   - One sampling domain: every FF steps once per cycle (Sby.cpp:216 writes
     no `multiclock', so SBY steps every FF each step).  See FINDINGS for the
     $ff (gclk) hazard.
   - `bad' at a cycle is !ok = !(A || !EN) as a function of
     (initstate, state, input) (LiveToSafety.cpp:80-85). *)

From Stdlib Require Import Bool Arith List Lia.
Import ListNotations.

(* ================================================================== *)
(* Part 1: the pending-bit response monitor                             *)

Section Response.
  Variables launch finish abort : nat -> bool.

  (* models SvaMonitor.cpp:182-184:
       initial pending = 1'b0;
       pending <= !(abort) && !(finish) && (pending || launch); *)
  Fixpoint pending (t : nat) : bool :=
    match t with
    | 0 => false
    | S u => negb (abort u) && negb (finish u) && (pending u || launch u)
    end.

  (* SVA: `disable iff (abort) launch |-> s_eventually finish'.  The
     attempt at t0 is discharged by a response at some t >= t0 (overlapping:
     the same cycle counts) or killed by an abort anywhere in its window. *)
  Definition svaResponse : Prop :=
    forall t0, launch t0 = true -> exists t, t0 <= t /\ (finish t = true \/ abort t = true).

  (* `assert (s_eventually ok)' with ok = !pending, read as GF ok *)
  Definition GFok : Prop := forall N, exists t, N <= t /\ pending t = false.

  Lemma bounded_dec : forall (P : nat -> Prop), (forall n, {P n} + {~ P n}) ->
    forall k, {exists n, n < k /\ P n} + {forall n, n < k -> ~ P n}.
  Proof.
    intros P Pd k. induction k as [|k IH].
    - right. intros n Hn. lia.
    - destruct IH as [Hex|Hno].
      + left. destruct Hex as [n [Hn HP]]. exists n. split; [lia|auto].
      + destruct (Pd k) as [HP|HnP].
        * left. exists k. split; [lia|auto].
        * right. intros n Hn. destruct (Nat.eq_dec n k) as [->|]; auto. apply Hno. lia.
  Qed.

  Lemma pending_origin : forall t, pending t = true ->
    exists t0, t0 < t /\ launch t0 = true /\
      forall u, t0 <= u < t -> finish u = false /\ abort u = false.
  Proof.
    induction t as [|t IH]; simpl; [discriminate|].
    intros H. apply andb_true_iff in H as [H Hpl].
    apply andb_true_iff in H as [Ha Hf]. apply negb_true_iff in Ha, Hf.
    destruct (pending t) eqn:Hp.
    - destruct (IH eq_refl) as [t0 [Hlt [Hl Hclean]]]. exists t0.
      split; [lia|]. split; [exact Hl|]. intros v Hv.
      destruct (Nat.eq_dec v t) as [->|Hne]; [auto|]. apply Hclean. lia.
    - simpl in Hpl. exists t. split; [lia|]. split; [exact Hpl|]. intros v Hv.
      replace v with t by lia. auto.
  Qed.

  Lemma pending_S : forall u,
    pending (S u) = negb (abort u) && negb (finish u) && (pending u || launch u).
  Proof. reflexivity. Qed.

  Lemma pending_persists : forall t0 n, launch t0 = true ->
    (forall u, t0 <= u <= t0 + n -> finish u = false /\ abort u = false) ->
    pending (S (t0 + n)) = true.
  Proof.
    intros t0 n Hl Hc. induction n as [|n IH].
    - simpl. rewrite Nat.add_0_r in *. destruct (Hc t0 ltac:(lia)) as [-> ->].
      rewrite Hl, orb_true_r. reflexivity.
    - replace (t0 + S n) with (S (t0 + n)) by lia. rewrite pending_S.
      rewrite IH by (intros; apply Hc; lia). destruct (Hc (S (t0 + n)) ltac:(lia)) as [-> ->].
      reflexivity.
  Qed.

  (* The one-bit encoding is exact (SvaMonitor.cpp:163-164 claim). *)
  Theorem response_monitor_exact : svaResponse <-> GFok.
  Proof.
    split.
    - intros HS N. destruct (pending N) eqn:HpN.
      + destruct (pending_origin N HpN) as [t0 [Hlt [Hl Hclean]]].
        destruct (HS t0 Hl) as [t [Hle Hfa]].
        assert (N <= t).
        { destruct (le_lt_dec N t); auto. destruct (Hclean t ltac:(lia)) as [F A].
          rewrite F, A in Hfa. destruct Hfa; discriminate. }
        exists (S t). split; [lia|]. simpl. destruct Hfa as [-> | ->].
        * rewrite andb_false_r. reflexivity.
        * reflexivity.
      + exists N. auto.
    - intros HG t0 Hl. destruct (HG (S t0)) as [t [Hle Hp]].
      assert (Dec : forall m, {finish (t0 + m) = true \/ abort (t0 + m) = true}
                              + {~ (finish (t0 + m) = true \/ abort (t0 + m) = true)}).
      { intros m. destruct (finish (t0 + m)); [left; left; reflexivity|].
        destruct (abort (t0 + m)); [left; right; reflexivity|].
        right. intros [X|X]; discriminate. }
      destruct (bounded_dec _ Dec (t - t0)) as [Hex|Hno].
      + destruct Hex as [m [Hm HP]]. exists (t0 + m). split; [lia|auto].
      + exfalso. assert (Ht : pending (S (t0 + (t - S t0))) = true).
        { apply pending_persists; auto. intros u Hu.
          specialize (Hno (u - t0) ltac:(lia)). replace (t0 + (u - t0)) with u in Hno by lia.
          destruct (finish u), (abort u); auto; exfalso; apply Hno; auto. }
        replace (S (t0 + (t - S t0))) with t in Ht by lia. congruence.
  Qed.

  (* The violation witness the reduction produces (bad forever after some
     cycle) is exactly a launched attempt that is never answered and never
     aborted. *)
  Theorem response_violation_witness :
    (exists t0, launch t0 = true /\ forall t, t0 <= t -> finish t = false /\ abort t = false)
    <-> (exists N, forall u, N <= u -> pending u = true).
  Proof.
    split.
    - intros [t0 [Hl Hc]]. exists (S t0). intros u Hu.
      replace u with (S (t0 + (u - S t0))) by lia.
      apply pending_persists; auto. intros; apply Hc; lia.
    - intros [N HN]. destruct (pending_origin N (HN N (le_n N))) as [t0 [Hlt [Hl Hclean]]].
      exists t0. split; auto. intros t Ht. destruct (le_lt_dec N t) as [HNt|HtN].
      + specialize (HN (S t) ltac:(lia)). simpl in HN.
        apply andb_true_iff in HN as [HN _]. apply andb_true_iff in HN as [Ha Hf].
        apply negb_true_iff in Ha, Hf. auto.
      + apply Hclean. lia.
  Qed.
End Response.

(* ================================================================== *)
(* Part 2: the liveness-to-safety reduction                             *)

Section L2S.
  Context {S I : Type}.
  Variable S_eq_dec : forall x y : S, {x = y} + {x <> y}.
  Variable step : bool -> S -> I -> S.
  Variable badf : bool -> S -> I -> bool.
  Variable assumef : bool -> S -> I -> bool.

  Definition execution (s : nat -> S) (i : nat -> I) : Prop :=
    forall u, s (Datatypes.S u) = step (u =? 0) (s u) (i u).

  Definition badAt (s : nat -> S) (i : nat -> I) (u : nat) : bool := badf (u =? 0) (s u) (i u).
  Definition assumeAt (s : nat -> S) (i : nat -> I) (u : nat) : bool :=
    assumef (u =? 0) (s u) (i u).

  (* models LiveToSafety.cpp:67-73: phase has init 0 and D = 1, so it is 0
     at cycle 0 and 1 afterwards; it is appended to the snapshot. *)
  Definition phase (u : nat) : bool := negb (u =? 0).
  Definition cur (s : nat -> S) (u : nat) : S * bool := (s u, phase u).

  Definition pair_eq_dec : forall x y : S * bool, {x = y} + {x <> y}.
  Proof. decide equality. apply bool_dec. Defined.

  (* models LiveToSafety.cpp:83-91:
       capture   = save && !armed && bad
       nextSaved = capture ? current : saved     (saved has no init attribute)
       nextArmed = bad && (armed || save)        (armed init 0) *)
  Fixpoint mon (s : nat -> S) (i : nat -> I) (save : nat -> bool) (saved0 : S * bool)
           (u : nat) : bool * (S * bool) :=
    match u with
    | 0 => (false, saved0)
    | Datatypes.S v =>
        let '(a, sv) := mon s i save saved0 v in
        let b := badAt s i v in
        (b && (a || save v), if save v && negb a && b then cur s v else sv)
    end.

  (* models LiveToSafety.cpp:92-94: loop = armed && bad && (current == saved) *)
  Definition loopAt s i save saved0 u : bool :=
    let '(a, sv) := mon s i save saved0 u in
    a && badAt s i u && (if pair_eq_dec (cur s u) sv then true else false).

  Lemma mon_armed_inv : forall s i save saved0 u,
    fst (mon s i save saved0 u) = true ->
    exists t, t < u /\ snd (mon s i save saved0 u) = cur s t /\
      forall v, t <= v < u -> badAt s i v = true.
  Proof.
    intros s i save saved0 u. induction u as [|u IH]; simpl; [discriminate|].
    destruct (mon s i save saved0 u) as [a sv] eqn:Hm. simpl in IH. simpl.
    intros H. apply andb_true_iff in H as [Hb Has].
    destruct a.
    - destruct (IH eq_refl) as [t [Hlt [Hsv Hbad]]]. exists t.
      rewrite andb_false_r. simpl. repeat split; auto.
      intros v Hv. destruct (Nat.eq_dec v u) as [->|]; auto. apply Hbad. lia.
    - simpl in Has. rewrite Has, Hb. simpl. exists u. repeat split; auto.
      intros v Hv. replace v with u by lia. auto.
  Qed.

  Lemma mod_succ : forall n p, 0 < p ->
    Datatypes.S n mod p = if Datatypes.S (n mod p) =? p then 0 else Datatypes.S (n mod p).
  Proof.
    intros n p Hp. pose proof (Nat.div_mod_eq n p) as Hd.
    pose proof (Nat.mod_upper_bound n p ltac:(lia)) as Hb.
    destruct (Nat.eqb_spec (Datatypes.S (n mod p)) p) as [He|Hne].
    - symmetry. apply (Nat.mod_unique _ _ (Datatypes.S (n / p))); lia.
    - symmetry. apply (Nat.mod_unique _ _ (n / p)); lia.
  Qed.

  (* The lasso: the finite prefix up to t, then the cycle [t, t') forever. *)
  Definition idx (t t' u : nat) : nat := if u <? t then u else t + (u - t) mod (t' - t).

  Lemma idx_range : forall t t' u, t < t' -> idx t t' u < t' /\ (t <= u -> t <= idx t t' u).
  Proof.
    intros t t' u H. unfold idx. destruct (Nat.ltb_spec u t).
    - split; lia.
    - pose proof (Nat.mod_upper_bound (u - t) (t' - t) ltac:(lia)). split; lia.
  Qed.

  Lemma idx_zero : forall t t' u, 1 <= t -> (idx t t' u =? 0) = (u =? 0).
  Proof.
    intros t t' u Ht. unfold idx. destruct (Nat.ltb_spec u t); auto.
    destruct (Nat.eqb_spec u 0); [lia|]. apply Nat.eqb_neq. lia.
  Qed.

  Lemma idx_succ : forall (s : nat -> S) t t' u, t < t' -> s t = s t' ->
    s (idx t t' (Datatypes.S u)) = s (Datatypes.S (idx t t' u)).
  Proof.
    intros s t t' u Htt' Heq. unfold idx.
    destruct (Nat.ltb_spec (Datatypes.S u) t) as [Hlt|Hge].
    - replace (u <? t) with true by (symmetry; apply Nat.ltb_lt; lia). reflexivity.
    - destruct (Nat.ltb_spec u t) as [Hlt'|Hge'].
      + replace (Datatypes.S u - t) with 0 by lia. rewrite Nat.Div0.mod_0_l.
        f_equal. lia.
      + replace (Datatypes.S u - t) with (Datatypes.S (u - t)) by lia.
        rewrite mod_succ by lia.
        pose proof (Nat.mod_upper_bound (u - t) (t' - t) ltac:(lia)) as Hb.
        destruct (Nat.eqb_spec (Datatypes.S ((u - t) mod (t' - t))) (t' - t)) as [E|E].
        * rewrite Nat.add_0_r, Heq. f_equal. lia.
        * f_equal. lia.
  Qed.

  Lemma lasso_execution : forall s i t t',
    execution s i -> 1 <= t -> t < t' -> s t = s t' ->
    execution (fun u => s (idx t t' u)) (fun u => i (idx t t' u)).
  Proof.
    intros s i t t' He Ht Htt' Heq u. simpl.
    rewrite <- (idx_zero t t' u Ht). rewrite idx_succ by auto. apply He.
  Qed.

  (* SOUNDNESS.  If the assertion fails at cycle t' of a finite trace (any
     save schedule, any initial value of the uninitialised `saved'
     register), there is an infinite execution from the same initial state,
     agreeing with the trace before the loop, satisfying every assumption at
     every cycle, on which ok never holds again: a genuine violation of
     GF ok.  The hypothesis uses only armed && current == saved; the
     `bad' conjunct of loop (LiveToSafety.cpp:93) is not needed. *)
  Theorem l2s_sound : forall s i save saved0 t',
    execution s i ->
    (forall u, u <= t' -> assumeAt s i u = true) ->
    fst (mon s i save saved0 t') = true -> cur s t' = snd (mon s i save saved0 t') ->
    exists s' i' t, execution s' i' /\ s' 0 = s 0 /\
      (forall u, u < t -> s' u = s u /\ i' u = i u) /\
      (forall u, assumeAt s' i' u = true) /\
      (forall u, t <= u -> badAt s' i' u = true).
  Proof.
    intros s i save saved0 t' He Hass Harm Hcur.
    destruct (mon_armed_inv s i save saved0 t' Harm) as [t [Htt' [Hsv Hbad]]].
    rewrite Hsv in Hcur. unfold cur, phase in Hcur. injection Hcur as Hs Hph.
    assert (Ht : 1 <= t).
    { destruct t; [|lia]. destruct t'; [lia|]. discriminate. }
    exists (fun u => s (idx t t' u)), (fun u => i (idx t t' u)), t.
    split; [|split; [|split; [|split]]].
    - apply lasso_execution; auto.
    - unfold idx. destruct (Nat.ltb_spec 0 t); [reflexivity|lia].
    - intros u Hu. unfold idx. replace (u <? t) with true by (symmetry; apply Nat.ltb_lt; lia).
      split; reflexivity.
    - intros u. unfold assumeAt. rewrite <- (idx_zero t t' u Ht).
      apply Hass. destruct (idx_range t t' u Htt'). lia.
    - intros u Hu. unfold badAt. rewrite <- (idx_zero t t' u Ht).
      apply Hbad. destruct (idx_range t t' u Htt') as [A B]. specialize (B Hu). lia.
  Qed.

  Corollary l2s_sound_loop : forall s i save saved0 t',
    execution s i -> (forall u, u <= t' -> assumeAt s i u = true) ->
    loopAt s i save saved0 t' = true ->
    exists s' i' t, execution s' i' /\ s' 0 = s 0 /\
      (forall u, assumeAt s' i' u = true) /\ (forall u, t <= u -> badAt s' i' u = true).
  Proof.
    intros s i save saved0 t' He Ha H. unfold loopAt in H.
    destruct (mon s i save saved0 t') as [a sv] eqn:Hm.
    apply andb_true_iff in H as [H Heq]. apply andb_true_iff in H as [Harm _].
    destruct (pair_eq_dec (cur s t') sv) as [E|]; [|discriminate].
    destruct (l2s_sound s i save saved0 t' He Ha) as [s' [i' [t [A [B [_ [D E']]]]]]].
    - rewrite Hm. exact Harm.
    - rewrite Hm. exact E.
    - exists s', i', t. auto.
  Qed.

  (* Pigeonhole over an enumerated finite state type. *)
  Lemma pigeon : forall (f : nat -> S) k (l : list S) b,
    (forall j, b <= j < b + k -> In (f j) l) -> length l < k ->
    exists i j, b <= i /\ i < j /\ j < b + k /\ f i = f j.
  Proof.
    intros f k. induction k as [|k IH]; intros l b Hin Hlen; [lia|].
    destruct (bounded_dec (fun m => f (b + Datatypes.S m) = f b)
                (fun m => S_eq_dec (f (b + Datatypes.S m)) (f b)) k) as [[m [Hm Heq]]|Hno].
    - exists b, (b + Datatypes.S m). repeat split; try lia. auto.
    - destruct (IH (remove S_eq_dec (f b) l) (Datatypes.S b)) as [i [j [Hi [Hij [Hj Hf]]]]].
      + intros j Hj. apply in_in_remove.
        * intros E. apply (Hno (j - b - 1)); [lia|]. replace (b + Datatypes.S (j - b - 1)) with j by lia.
          auto.
        * apply Hin. lia.
      + pose proof (remove_length_lt S_eq_dec l (f b) (Hin b ltac:(lia))). lia.
      + exists i, j. repeat split; lia || auto.
  Qed.

  (* COMPLETENESS for finite-state designs.  If an infinite execution
     satisfies every assumption and from some cycle on ok never holds, then
     some save schedule makes the assertion fail at a finite cycle, with
     every assumption holding up to it (so a bounded engine can find it). *)
  Theorem l2s_complete : forall (enum : list S), (forall x, In x enum) ->
    forall s i saved0 N, execution s i ->
    (forall u, N <= u -> badAt s i u = true) ->
    exists save t', loopAt s i save saved0 t' = true.
  Proof.
    intros enum Henum s i saved0 N He Hbad.
    set (b := Nat.max N 1).
    destruct (pigeon s (Datatypes.S (length enum)) enum b ltac:(intros; apply Henum) ltac:(lia))
      as [t [t' [Hbt [Htt' [_ Hst]]]]].
    exists (fun u => u =? t), t'.
    assert (Before : forall u, u <= t -> fst (mon s i (fun u => u =? t) saved0 u) = false).
    { induction u as [|u IH]; intros Hu; simpl; auto.
      destruct (mon s i (fun u => u =? t) saved0 u) as [a sv]. simpl in *.
      rewrite IH by lia. replace (u =? t) with false by (symmetry; apply Nat.eqb_neq; lia).
      apply andb_false_r. }
    assert (After : forall n, Datatypes.S t + n <= t' ->
               mon s i (fun u => u =? t) saved0 (Datatypes.S t + n) = (true, cur s t)).
    { induction n as [|n IH]; intros Hn.
      - rewrite Nat.add_0_r. simpl. pose proof (Before t (le_n t)) as Bt.
        destruct (mon s i (fun u => u =? t) saved0 t) as [a sv]. simpl in Bt. subst a.
        rewrite Nat.eqb_refl, Hbad by lia. reflexivity.
      - replace (Datatypes.S t + Datatypes.S n) with (Datatypes.S (Datatypes.S t + n)) by lia.
        cbn [mon]. rewrite IH by lia. rewrite Hbad by lia.
        destruct (Datatypes.S t + n =? t); reflexivity. }
    unfold loopAt. replace t' with (Datatypes.S t + (t' - Datatypes.S t)) by lia.
    rewrite After by lia. replace (Datatypes.S t + (t' - Datatypes.S t)) with t' by lia.
    rewrite Hbad by lia.
    destruct (pair_eq_dec (cur s t') (cur s t)) as [|Hne]; auto.
    exfalso. apply Hne. unfold cur, phase. rewrite Hst.
    replace (t =? 0) with false by (symmetry; apply Nat.eqb_neq; lia).
    replace (t' =? 0) with false by (symmetry; apply Nat.eqb_neq; lia). reflexivity.
  Qed.

  (* The uninitialised `saved' register (no init attribute,
     LiveToSafety.cpp:75,89) cannot matter: whether the loop fires does not
     depend on its initial value. *)
  Theorem saved_init_irrelevant : forall s i save x y u,
    loopAt s i save x u = loopAt s i save y u.
  Proof.
    intros s i save x y u. unfold loopAt.
    destruct (mon s i save x u) as [a1 v1] eqn:H1. destruct (mon s i save y u) as [a2 v2] eqn:H2.
    assert (Ha : a1 = a2 /\ (a1 = true -> v1 = v2)).
    { revert a1 v1 a2 v2 H1 H2. induction u as [|u IH]; intros a1 v1 a2 v2 H1 H2.
      - simpl in *. inversion H1; inversion H2; subst. split; auto. discriminate.
      - simpl in H1, H2.
        destruct (mon s i save x u) as [b1 w1] eqn:E1, (mon s i save y u) as [b2 w2] eqn:E2.
        destruct (IH b1 w1 b2 w2 eq_refl eq_refl) as [-> Hw].
        inversion H1; inversion H2; subst. split; auto. intros Hb.
        destruct b2; simpl; [rewrite Hw; auto; rewrite andb_false_r; auto|].
        destruct (badAt s i u); [|discriminate]. simpl in Hb. rewrite Hb. reflexivity. }
    destruct Ha as [-> Hv]. destruct a2; simpl; auto. rewrite (Hv eq_refl). reflexivity.
  Qed.
End L2S.

(* ================================================================== *)
(* The initial-phase bit is necessary                                   *)

(* Same monitor without the phase bit: the snapshot is the design state
   alone.  models LiveToSafety.cpp with lines 69-73 removed. *)
Section NoPhase.
  Context {S I : Type}.
  Variable S_eq_dec : forall x y : S, {x = y} + {x <> y}.
  Variable badf : bool -> S -> I -> bool.

  Fixpoint monNP (s : nat -> S) (i : nat -> I) (save : nat -> bool) (saved0 : S) (u : nat)
    : bool * S :=
    match u with
    | 0 => (false, saved0)
    | Datatypes.S v =>
        let '(a, sv) := monNP s i save saved0 v in
        let b := badf (v =? 0) (s v) (i v) in
        (b && (a || save v), if save v && negb a && b then s v else sv)
    end.

  Definition loopNP s i save saved0 u : bool :=
    let '(a, sv) := monNP s i save saved0 u in
    a && badf (u =? 0) (s u) (i u) && (if S_eq_dec (s u) sv then true else false).
End NoPhase.

(* A one-register design: x starts at 0; at the $initstate cycle it loads
   0, afterwards 1.  ok = x.  So x = 0,0,1,1,1,... and ok holds forever from
   cycle 2: GF ok is TRUE on the only execution. *)
Definition ex_step (init : bool) (x : bool) (_ : unit) : bool := negb init.
Definition ex_bad (_ : bool) (x : bool) (_ : unit) : bool := negb x.
Definition ex_s (u : nat) : bool := 2 <=? u.

Lemma ex_s_exec : execution ex_step ex_s (fun _ => tt).
Proof. intros u. unfold ex_s, ex_step. destruct u as [|[|u]]; reflexivity. Qed.

(* Without the phase bit, saving at cycle 0 closes a spurious loop at
   cycle 1 (x(0) = x(1) = 0, ok false at 0 and 1), although the next step
   from x(1) is under initstate = 0 and leaves the loop. *)
Theorem no_phase_spurious :
  loopNP bool_dec ex_bad ex_s (fun _ => tt) (fun u => u =? 0) false 1 = true /\
  forall s i, execution ex_step s i -> s 0 = false -> forall u, 2 <= u -> badAt ex_bad s i u = false.
Proof.
  split; [reflexivity|].
  intros s i He H0 u Hu. unfold badAt, ex_bad.
  destruct u as [|[|u]]; [lia|lia|]. rewrite He. unfold ex_step.
  replace (Datatypes.S u =? 0) with false by reflexivity. reflexivity.
Qed.

(* With the phase bit the same design never fails the assertion, for any
   save schedule and any initial `saved' (a consequence of [l2s_sound]). *)
Theorem with_phase_no_spurious : forall save saved0 u,
  loopAt bool_dec ex_bad ex_s (fun _ => tt) save saved0 u = false.
Proof.
  intros save saved0 u. destruct (loopAt bool_dec ex_bad ex_s (fun _ => tt) save saved0 u) eqn:H;
    auto.
  destruct (l2s_sound_loop bool_dec ex_step ex_bad (fun _ _ _ => true) ex_s (fun _ => tt)
              save saved0 u ex_s_exec (fun _ _ => eq_refl) H)
    as [s' [i' [t [He [H0 [_ Hb]]]]]].
  specialize (Hb (t + 2) ltac:(lia)). unfold badAt, ex_bad in Hb.
  replace (t + 2) with (Datatypes.S (t + 1)) in Hb by lia. rewrite He in Hb.
  unfold ex_step in Hb. replace (t + 1 =? 0) with false in Hb by (symmetry; apply Nat.eqb_neq; lia).
  discriminate.
Qed.
