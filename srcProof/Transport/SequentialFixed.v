(* Model of the repaired `sequentialReach' in
   src/transport/PropertyTransport.cpp (2026-10-26, lines 2159-2216): the
   first-arrival `visited' set is replaced by `fewest', the fewest stages
   seen per (name, afterClock); an arrival is pruned only when an earlier
   one had no more stages.  Sequential.v models the code before the repair
   and keeps the counterexample.

   Abstractions are those of Sequential.v.  In addition the model carries a
   ghost `log' of every node pushed onto a frontier, with the hop it was
   pushed at; the log is never read by the code being modelled, it only
   names the witnesses in the invariants.

   Proved (sequentialFixed_exact): a name is recorded with r stages exactly
   when some path of at most `bound' hops from a seed crosses r >= 1 clock
   edges to it, and no such path crosses fewer.  This is the claim of
   PropertyTransport.h:772-774. *)

From Stdlib Require Import List Arith Lia Bool.
Import ListNotations.

Record node := Node { nname : nat; after : bool; stages : nat }.

Definition key : Type := (nat * bool)%type.
Definition keq (a b : key) : bool := Nat.eqb (fst a) (fst b) && Bool.eqb (snd a) (snd b).

Lemma keq_spec : forall a b, keq a b = true <-> a = b.
Proof.
  intros [a1 a2] [b1 b2]. unfold keq; simpl. rewrite andb_true_iff, Nat.eqb_eq.
  split.
  - intros [E F]. apply Bool.eqb_prop in F. subst. reflexivity.
  - intros H. inversion H. subst. split; [reflexivity | apply eqb_reflx].
Qed.

Fixpoint lookupF (k : key) (m : list (key * nat)) : option nat :=
  match m with
  | [] => None
  | (k', v) :: rest => if keq k k' then Some v else lookupF k rest
  end.

Fixpoint lookup (k : nat) (m : list (nat * nat)) : option nat :=
  match m with
  | [] => None
  | (k', v) :: rest => if Nat.eqb k k' then Some v else lookup k rest
  end.

Record st := St {
  fewest : list (key * nat);
  next : list node;
  recorded : list (nat * nat);   (* reach.stages *)
  log : list (nat * node)         (* ghost *)
}.

(* models src/transport/PropertyTransport.cpp:2201-2205 *)
Definition recordMin (to stg : nat) (rec : list (nat * nat)) : list (nat * nat) :=
  match lookup to rec with
  | None => (to, stg) :: rec
  | Some old => if Nat.ltb stg old then (to, stg) :: rec else rec
  end.

Definition dstep (d : bool) : nat := if d then 1 else 0.

(* models src/transport/PropertyTransport.cpp:2187-2206 (the `step' lambda) *)
Definition step (h : nat) (s : st) (from : node) (to : nat) (d : bool) : st :=
  let ac := after from || d in
  let stg := stages from + dstep d in
  let go := St (((to, ac), stg) :: fewest s) (next s ++ [Node to ac stg])
               (if ac then recordMin to stg (recorded s) else recorded s)
               ((h, Node to ac stg) :: log s) in
  match lookupF (to, ac) (fewest s) with
  | Some b => if Nat.ltb stg b then go else s
  | None => go
  end.

Section Search.
  Variables comb delayed : nat -> list nat.

  Definition edges (d : bool) (n : nat) : list nat := if d then delayed n else comb n.

  (* models src/transport/PropertyTransport.cpp:2208-2214 (one frontier node) *)
  Definition expand (h : nat) (s : st) (from : node) : st :=
    let s1 := fold_left (fun s to => step h s from to false) (comb (nname from)) s in
    fold_left (fun s to => step h s from to true) (delayed (nname from)) s1.

  (* models src/transport/PropertyTransport.cpp:2183-2216 (the hop loop);
     `next s' is the current frontier, h the hops done so far. *)
  Fixpoint hops (fuel h : nat) (s : st) : st * nat :=
    match fuel with
    | O => (s, h)
    | S f =>
        match next s with
        | [] => (s, h)
        | fr => hops f (S h) (fold_left (expand (S h)) fr (St (fewest s) [] (recorded s) (log s)))
        end
    end.

  (* models src/transport/PropertyTransport.cpp:2175-2181 (seeding) *)
  Definition seed (s : st) (n : nat) : st :=
    match lookupF (n, false) (fewest s) with
    | Some _ => s
    | None => St (((n, false), 0) :: fewest s) (next s ++ [Node n false 0]) (recorded s)
                 ((0, Node n false 0) :: log s)
    end.

  Definition init (seeds : list nat) : st := fold_left seed seeds (St [] [] [] []).

  Definition sequentialFixed (bound : nat) (seeds : list nat) : list (nat * nat) :=
    recorded (fst (hops bound 0 (init seeds))).

  (* ---- specification ------------------------------------------------------ *)

  Variable seeds : list nat.

  Inductive Path : nat -> nat -> nat -> Prop :=
  | p_seed : forall n, In n seeds -> Path n 0 0
  | p_comb : forall m n h k, Path m h k -> In n (comb m) -> Path n (S h) k
  | p_delay : forall m n h k, Path m h k -> In n (delayed m) -> Path n (S h) (S k).

  (* ---- invariants --------------------------------------------------------- *)

  Definition Inv (s : st) (h : nat) : Prop :=
    (forall j nd, In (j, nd) (log s) ->
       j <= h /\ Path (nname nd) j (stages nd) /\ after nd = Nat.ltb 0 (stages nd)) /\
    (forall k v, lookupF k (fewest s) = Some v ->
       exists j nd, In (j, nd) (log s) /\ (nname nd, after nd) = k /\ stages nd = v) /\
    (forall n r, lookup n (recorded s) = Some r ->
       exists j nd, In (j, nd) (log s) /\ nname nd = n /\ after nd = true /\ stages nd = r) /\
    (forall j nd, In (j, nd) (log s) -> after nd = true ->
       exists r, lookup (nname nd) (recorded s) = Some r /\ r <= stages nd) /\
    (forall nd, In (h, nd) (log s) <-> In nd (next s)).

  Definition Relaxed (lg : list (nat * node)) (h : nat) (nd : node) : Prop :=
    forall to d, In to (edges d (nname nd)) ->
      exists j nd', In (j, nd') lg /\ j <= h /\ nname nd' = to /\
                    after nd' = (after nd || d) /\ stages nd' <= stages nd + dstep d.

  Definition AllRelaxed (lg : list (nat * node)) (h : nat) : Prop :=
    forall j nd, In (j, nd) lg -> j < h -> Relaxed lg (S j) nd.

  Lemma Relaxed_mono : forall lg lg' h nd,
    incl lg lg' -> Relaxed lg h nd -> Relaxed lg' h nd.
  Proof.
    intros lg lg' h nd I R to d E. destruct (R to d E) as [j [nd' [H1 H2]]].
    exists j, nd'. split; [apply I; exact H1 | exact H2].
  Qed.

  Lemma lookup_recordMin : forall n to stg rec r,
    lookup n (recordMin to stg rec) = Some r ->
    (n = to /\ r = stg) \/ lookup n rec = Some r.
  Proof.
    intros n to stg rec r H. unfold recordMin in H.
    destruct (lookup to rec) as [old|] eqn:L; [destruct (Nat.ltb stg old)|]; simpl in H;
      try (right; exact H);
      destruct (Nat.eqb n to) eqn:E; try (right; exact H);
      apply Nat.eqb_eq in E; inversion H; left; auto.
  Qed.

  Lemma recordMin_le : forall n to stg rec r,
    lookup n rec = Some r -> exists r', lookup n (recordMin to stg rec) = Some r' /\ r' <= r.
  Proof.
    intros n to stg rec r H. unfold recordMin.
    destruct (lookup to rec) as [old|] eqn:L.
    - destruct (Nat.ltb stg old) eqn:T.
      + simpl. destruct (Nat.eqb n to) eqn:E.
        * apply Nat.eqb_eq in E. subst. rewrite L in H. inversion H. subst.
          apply Nat.ltb_lt in T. exists stg. split; [reflexivity | lia].
        * exists r. split; [exact H | lia].
      + exists r. split; [exact H | lia].
    - simpl. destruct (Nat.eqb n to) eqn:E.
      + apply Nat.eqb_eq in E. subst. congruence.
      + exists r. split; [exact H | lia].
  Qed.

  Lemma recordMin_self : forall to stg rec,
    exists r, lookup to (recordMin to stg rec) = Some r /\ r <= stg.
  Proof.
    intros to stg rec. unfold recordMin.
    destruct (lookup to rec) as [old|] eqn:L.
    - destruct (Nat.ltb stg old) eqn:T.
      + simpl. rewrite Nat.eqb_refl. exists stg. split; [reflexivity | lia].
      + apply Nat.ltb_ge in T. exists old. split; [exact L | lia].
    - simpl. rewrite Nat.eqb_refl. exists stg. split; [reflexivity | lia].
  Qed.

  Lemma after_step : forall from d,
    after from = Nat.ltb 0 (stages from) ->
    (after from || d) = Nat.ltb 0 (stages from + dstep d).
  Proof.
    intros from d H. rewrite H. destruct d; simpl.
    - rewrite orb_true_r. symmetry. apply Nat.ltb_lt. lia.
    - rewrite orb_false_r, Nat.add_0_r. reflexivity.
  Qed.

  Lemma step_log_incl : forall h s from to d, incl (log s) (log (step h s from to d)).
  Proof.
    intros h s from to d x I. unfold step.
    destruct (lookupF _ _); [destruct (Nat.ltb _ _)|]; simpl; auto.
  Qed.

  (* One step leaves a witness for its edge: a logged node at `to', no later
     than this hop, with no more stages. *)
  Lemma step_relaxes : forall h s from to d, Inv s h ->
    exists j nd', In (j, nd') (log (step h s from to d)) /\ j <= h /\ nname nd' = to /\
                  after nd' = (after from || d) /\ stages nd' <= stages from + dstep d.
  Proof.
    intros h s from to d [IL [IF _]]. unfold step.
    destruct (lookupF (to, after from || d) (fewest s)) as [b|] eqn:L.
    - destruct (Nat.ltb (stages from + dstep d) b) eqn:T.
      + exists h, (Node to (after from || d) (stages from + dstep d)).
        simpl. repeat split; auto; lia.
      + apply Nat.ltb_ge in T. destruct (IF _ _ L) as [j [nd [I [K V]]]].
        inversion K. exists j, nd. repeat split; auto; [apply IL in I; lia | lia].
    - exists h, (Node to (after from || d) (stages from + dstep d)).
      simpl. repeat split; auto; lia.
  Qed.

  Lemma step_inv : forall h s from to d,
    Inv s h -> (exists j, S j = h /\ In (j, from) (log s)) -> In to (edges d (nname from)) ->
    Inv (step h s from to d) h.
  Proof.
    intros h s from to d H [j [Ej Ij]] Eto. subst h. pose proof H as [IL [IF [IR [IRmin IN]]]].
    destruct (IL _ _ Ij) as [_ [Pf Af]].
    assert (Pnew : Path to (S j) (stages from + dstep d)).
    { destruct d; simpl in Eto |- *.
      - rewrite Nat.add_1_r. eapply p_delay; eassumption.
      - rewrite Nat.add_0_r. eapply p_comb; eassumption. }
    assert (G : Inv (St (((to, after from || d), stages from + dstep d) :: fewest s)
                        (next s ++ [Node to (after from || d) (stages from + dstep d)])
                        (if after from || d then recordMin to (stages from + dstep d) (recorded s)
                         else recorded s)
                        ((S j, Node to (after from || d) (stages from + dstep d)) :: log s)) (S j)).
    { refine (conj _ (conj _ (conj _ (conj _ _)))); simpl.
      - intros j' nd [E|I].
        + inversion E; subst; simpl. repeat split; [lia | exact Pnew | apply after_step; exact Af].
        + apply IL. exact I.
      - intros k v Lk. destruct (keq k (to, after from || d)) eqn:K.
        + apply keq_spec in K. subst. inversion Lk; subst.
          exists (S j), (Node to (after from || d) (stages from + dstep d)). simpl. auto.
        + destruct (IF k v Lk) as [j' [nd [I R]]]. exists j', nd. split; [right; exact I | exact R].
      - intros n r Lr. destruct (after from || d) eqn:A.
        + destruct (lookup_recordMin _ _ _ _ _ Lr) as [[E1 E2]|Lr'].
          * subst. exists (S j), (Node to true (stages from + dstep d)). simpl. auto.
          * destruct (IR n r Lr') as [j' [nd [I R]]]. exists j', nd. split; [right; exact I | exact R].
        + destruct (IR n r Lr) as [j' [nd [I R]]]. exists j', nd. split; [right; exact I | exact R].
      - intros j' nd [E|I] Ant.
        + inversion E; subst; simpl in *. rewrite Ant. apply recordMin_self.
        + destruct (IRmin j' nd I Ant) as [r [Lr Le]].
          destruct (after from || d).
          * destruct (recordMin_le _ to (stages from + dstep d) _ _ Lr) as [r' [Lr' Le']].
            exists r'. split; [exact Lr' | lia].
          * exists r. auto.
      - intros nd. rewrite in_app_iff. split.
        + intros [E|I].
          * inversion E; subst. right. left. reflexivity.
          * left. apply IN. exact I.
        + intros [I|[E|[]]].
          * right. apply IN. exact I.
          * subst. left. reflexivity. }
    unfold step. cbv zeta. destruct (lookupF (to, after from || d) (fewest s)) as [b|];
      [destruct (Nat.ltb (stages from + dstep d) b); [exact G | exact H] | exact G].
  Qed.

  (* Entries added after a state are all logged at the current hop. *)
  Definition NewAt (lg lg' : list (nat * node)) (h : nat) : Prop :=
    forall j nd, In (j, nd) lg' -> In (j, nd) lg \/ j = h.

  Lemma NewAt_trans : forall a b c h, NewAt a b h -> NewAt b c h -> NewAt a c h.
  Proof.
    intros a b c h AB BC j nd I. destruct (BC j nd I) as [I'|E]; [|right; exact E].
    apply AB. exact I'.
  Qed.

  Lemma step_new : forall h s from to d, NewAt (log s) (log (step h s from to d)) h.
  Proof.
    intros h s from to d j nd I. unfold step in I.
    destruct (lookupF _ _); [destruct (Nat.ltb _ _)|]; simpl in I;
      try (left; exact I);
      (destruct I as [E|I]; [inversion E; right; reflexivity | left; exact I]).
  Qed.

  Lemma steps_facts : forall h d from tos s,
    Inv s h -> (exists j, S j = h /\ In (j, from) (log s)) ->
    (forall to, In to tos -> In to (edges d (nname from))) ->
    let s' := fold_left (fun s to => step h s from to d) tos s in
    Inv s' h /\ incl (log s) (log s') /\ NewAt (log s) (log s') h /\
    forall to, In to tos ->
      exists j nd', In (j, nd') (log s') /\ j <= h /\ nname nd' = to /\
                    after nd' = (after from || d) /\ stages nd' <= stages from + dstep d.
  Proof.
    intros h d from tos. induction tos as [|t tos IH]; intros s H F E; simpl.
    - refine (conj H (conj _ (conj _ _))); [intros x I; exact I | intros j nd I; left; exact I | intros _ []].
    - assert (H1 : Inv (step h s from t d) h)
        by (apply step_inv; [exact H | exact F | apply E; left; reflexivity]).
      assert (F1 : exists j, S j = h /\ In (j, from) (log (step h s from t d))).
      { destruct F as [j [Ej Ij]]. exists j. split; [exact Ej | apply step_log_incl; exact Ij]. }
      destruct (IH (step h s from t d) H1 F1 (fun to I => E to (or_intror I))) as [H2 [Inc2 [N2 R2]]].
      refine (conj H2 (conj _ (conj _ _))).
      + intros x I. apply Inc2. apply step_log_incl. exact I.
      + eapply NewAt_trans; [apply step_new | exact N2].
      + intros to [Et|It].
        * subst. destruct (step_relaxes h s from to d H) as [j [nd' [I R]]].
          exists j, nd'. split; [apply Inc2; exact I | exact R].
        * apply R2. exact It.
  Qed.

  Lemma expand_facts : forall h s from,
    Inv s h -> (exists j, S j = h /\ In (j, from) (log s)) ->
    Inv (expand h s from) h /\ incl (log s) (log (expand h s from)) /\
    NewAt (log s) (log (expand h s from)) h /\ Relaxed (log (expand h s from)) h from.
  Proof.
    intros h s from H F. unfold expand.
    destruct (steps_facts h false from (comb (nname from)) s H F (fun to I => I)) as [H1 [I1 [N1 R1]]].
    assert (F1 : exists j, S j = h /\
                 In (j, from) (log (fold_left (fun s to => step h s from to false) (comb (nname from)) s))).
    { destruct F as [j [Ej Ij]]. exists j. split; [exact Ej | apply I1; exact Ij]. }
    destruct (steps_facts h true from (delayed (nname from)) _ H1 F1 (fun to I => I)) as [H2 [I2 [N2 R2]]].
    refine (conj H2 (conj _ (conj _ _))).
    - intros x I. apply I2, I1. exact I.
    - eapply NewAt_trans; eassumption.
    - intros to d E. destruct d.
      + apply R2. exact E.
      + destruct (R1 to E) as [j [nd' [I R]]]. exists j, nd'. split; [apply I2; exact I | exact R].
  Qed.

  Lemma hop_facts : forall h fr s,
    Inv s h -> (forall nd, In nd fr -> exists j, S j = h /\ In (j, nd) (log s)) ->
    let s' := fold_left (expand h) fr s in
    Inv s' h /\ incl (log s) (log s') /\ NewAt (log s) (log s') h /\
    forall nd, In nd fr -> Relaxed (log s') h nd.
  Proof.
    intros h fr. induction fr as [|x fr IH]; intros s H F; simpl.
    - refine (conj H (conj _ (conj _ _))); [intros y I; exact I | intros j nd I; left; exact I | intros _ []].
    - destruct (expand_facts h s x H (F x (or_introl eq_refl))) as [H1 [I1 [N1 R1]]].
      assert (F1 : forall nd, In nd fr -> exists j, S j = h /\ In (j, nd) (log (expand h s x))).
      { intros nd I. destruct (F nd (or_intror I)) as [j [Ej Ij]].
        exists j. split; [exact Ej | apply I1; exact Ij]. }
      destruct (IH _ H1 F1) as [H2 [I2 [N2 R2]]].
      refine (conj H2 (conj _ (conj _ _))).
      + intros y I. apply I2, I1. exact I.
      + eapply NewAt_trans; eassumption.
      + intros nd [E|I].
        * subst. apply (Relaxed_mono _ _ _ _ I2). exact R1.
        * apply R2. exact I.
  Qed.

  Lemma hops_facts : forall fuel h s,
    Inv s h -> AllRelaxed (log s) h ->
    Inv (fst (hops fuel h s)) (snd (hops fuel h s)) /\
    incl (log s) (log (fst (hops fuel h s))) /\
    AllRelaxed (log (fst (hops fuel h s))) (snd (hops fuel h s)) /\
    snd (hops fuel h s) <= h + fuel /\
    (snd (hops fuel h s) = h + fuel \/ next (fst (hops fuel h s)) = []).
  Proof.
    intros fuel. induction fuel as [|f IH]; intros h s H A; simpl.
    - refine (conj H (conj (fun x I => I) (conj A (conj _ _)))); [lia | left; lia].
    - destruct (next s) as [|x rest] eqn:N; simpl.
      + refine (conj H (conj (fun x I => I) (conj A (conj _ _)))); [lia | right; exact N].
      + destruct H as [IL [IF [IR [IRmin IN]]]].
        assert (H0 : Inv (St (fewest s) [] (recorded s) (log s)) (S h)).
        { refine (conj _ (conj IF (conj IR (conj IRmin _)))); simpl.
          - intros j nd I. destruct (IL j nd I) as [Le R]. split; [lia | exact R].
          - intros nd. split; [intros I; apply IL in I; lia | intros []]. }
        assert (F0 : forall nd, In nd (x :: rest) ->
                     exists j, S j = S h /\ In (j, nd) (log (St (fewest s) [] (recorded s) (log s)))).
        { intros nd I. exists h. split; [reflexivity|]. simpl. apply IN. rewrite N. exact I. }
        destruct (hop_facts (S h) (x :: rest) _ H0 F0) as [H1 [I1 [N1 R1]]].
        simpl in I1, N1.
        assert (A1 : AllRelaxed (log (fold_left (expand (S h)) (x :: rest)
                                      (St (fewest s) [] (recorded s) (log s)))) (S h)).
        { intros j nd I Lt. destruct (N1 j nd I) as [Io|E]; [|lia].
          destruct (Nat.eq_dec j h) as [E|E].
          - subst j. apply R1. rewrite <- N. apply IN. exact Io.
          - apply (Relaxed_mono (log s)); [exact I1|]. apply A; [exact Io | lia]. }
        destruct (IH (S h) _ H1 A1) as [P1 [P0 [P2 [P3 P4]]]].
        simpl in P1, P0, P2, P3, P4. refine (conj P1 (conj _ (conj P2 (conj _ _)))); [intros y I; apply P0, I1; exact I | lia |].
        destruct P4 as [P4|P4]; [left; lia | right; exact P4].
  Qed.

  Lemma seed_step : forall s n,
    In n seeds -> Inv s 0 ->
    (forall j nd, In (j, nd) (log s) -> j = 0 /\ after nd = false /\ stages nd = 0) ->
    Inv (seed s n) 0 /\
    (forall j nd, In (j, nd) (log (seed s n)) -> j = 0 /\ after nd = false /\ stages nd = 0) /\
    incl (log s) (log (seed s n)) /\
    exists nd, In (0, nd) (log (seed s n)) /\ nname nd = n /\ after nd = false /\ stages nd = 0.
  Proof.
    intros s n Sn H Z. pose proof H as [IL [IF [IR [IRmin IN]]]]. unfold seed.
    destruct (lookupF (n, false) (fewest s)) as [v|] eqn:L.
    - refine (conj H (conj Z (conj (fun x I => I) _))).
      destruct (IF _ _ L) as [j [nd [I [K V]]]]. inversion K.
      destruct (Z j nd I) as [Ej [Aj Sj]]. subst. exists nd. auto.
    - refine (conj _ (conj _ (conj _ _))).
      + refine (conj _ (conj _ (conj _ (conj _ _)))); simpl.
        * intros j nd [E|I].
          -- inversion E; subst; simpl. split; [lia|]. split; [apply p_seed; exact Sn | reflexivity].
          -- apply IL. exact I.
        * intros k v Lk. destruct (keq k (n, false)) eqn:K.
          -- apply keq_spec in K. subst. inversion Lk; subst.
             exists 0, (Node n false 0). simpl. auto.
          -- destruct (IF k v Lk) as [j [nd [I R]]]. exists j, nd. split; [right; exact I | exact R].
        * intros m r Lr. destruct (IR m r Lr) as [j [nd [I R]]].
          exists j, nd. split; [right; exact I | exact R].
        * intros j nd [E|I] Ant.
          -- inversion E; subst. discriminate.
          -- apply (IRmin j nd I Ant).
        * intros nd. rewrite in_app_iff. split.
          -- intros [E|I].
             ++ inversion E; subst. right. left. reflexivity.
             ++ left. apply IN. exact I.
          -- intros [I|[E|[]]].
             ++ right. apply IN. exact I.
             ++ subst. left. reflexivity.
      + intros j nd [E|I]; [inversion E; subst; auto | apply Z; exact I].
      + intros x I. right. exact I.
      + exists (Node n false 0). simpl. auto.
  Qed.

  Lemma seeds_facts : forall l s,
    (forall n, In n l -> In n seeds) -> Inv s 0 ->
    (forall j nd, In (j, nd) (log s) -> j = 0 /\ after nd = false /\ stages nd = 0) ->
    Inv (fold_left seed l s) 0 /\
    (forall j nd, In (j, nd) (log (fold_left seed l s)) -> j = 0 /\ after nd = false /\ stages nd = 0) /\
    forall n, In n l -> exists nd, In (0, nd) (log (fold_left seed l s)) /\ nname nd = n /\
                                   after nd = false /\ stages nd = 0.
  Proof.
    intros l. induction l as [|n l IH]; intros s Sl H Z; simpl.
    - refine (conj H (conj Z _)). intros _ [].
    - destruct (seed_step s n (Sl n (or_introl eq_refl)) H Z) as [H1 [Z1 [I1 W1]]].
      destruct (IH (seed s n) (fun m I => Sl m (or_intror I)) H1 Z1) as [H2 [Z2 W2]].
      refine (conj H2 (conj Z2 _)).
      intros m [E|I]; [|apply W2; exact I].
      subst. destruct W1 as [nd [I R]].
      (* the hop-0 entry persists through the remaining seeds *)
      assert (P : forall l' s', incl (log s') (log (fold_left seed l' s'))).
      { intros l'. induction l' as [|m' l' IHl]; intros s' x Ix; simpl; [exact Ix|].
        apply IHl. unfold seed. destruct (lookupF _ _); [exact Ix | right; exact Ix]. }
      exists nd. split; [apply P; exact I | exact R].
  Qed.

  Lemma init_facts :
    Inv (init seeds) 0 /\ AllRelaxed (log (init seeds)) 0 /\
    forall n, In n seeds -> exists nd, In (0, nd) (log (init seeds)) /\ nname nd = n /\
                                       after nd = false /\ stages nd = 0.
  Proof.
    destruct (seeds_facts seeds (St [] [] [] []) (fun n I => I)) as [H [_ W]].
    - refine (conj _ (conj _ (conj _ (conj _ _)))); simpl; try (intros; contradiction);
        try (intros; discriminate). intros nd. split; intros [].
    - intros j nd [].
    - refine (conj H (conj _ W)). intros j nd _ Lt. lia.
  Qed.

  Variable bound : nat.

  Definition final : st * nat := hops bound 0 (init seeds).

  Lemma final_facts :
    Inv (fst final) (snd final) /\ incl (log (init seeds)) (log (fst final)) /\
    AllRelaxed (log (fst final)) (snd final) /\ snd final <= bound /\
    (snd final = bound \/ next (fst final) = []).
  Proof.
    destruct init_facts as [H [A _]].
    destruct (hops_facts bound 0 (init seeds) H A) as [P1 [P0 [P2 [P3 P4]]]].
    unfold final. refine (conj P1 (conj P0 (conj P2 (conj _ _)))); [lia|].
    destruct P4 as [P4|P4]; [left; lia | right; exact P4].
  Qed.

  (* Every path within the bound has a pushed witness at its end, no later
     than its own length, with no more stages. *)
  Lemma path_witnessed : forall n i k, Path n i k -> i <= bound ->
    exists j nd, In (j, nd) (log (fst final)) /\ j <= i /\ nname nd = n /\
                 after nd = Nat.ltb 0 k /\ stages nd <= k.
  Proof.
    destruct final_facts as [[IL [_ [_ [_ IN]]]] [I0 [A [Hb Hend]]]].
    destruct init_facts as [_ [_ W]].
    intros n i k P. induction P as [n Sn | m n h k P IH E | m n h k P IH E]; intros Le.
    - destruct (W n Sn) as [nd [I R]]. exists 0, nd. split; [apply I0; exact I|].
      destruct R as [R1 [R2 R3]]. repeat split; auto; lia.
    - destruct (IH ltac:(lia)) as [j0 [y [Iy [Ly [Ny [Ay Sy]]]]]].
      assert (Lt : j0 < snd final).
      { destruct Hend as [Hend|Hend]; [lia|].
        destruct (IL j0 y Iy) as [Lj _].
        destruct (Nat.eq_dec j0 (snd final)) as [Ej|Ej]; [|lia].
        subst j0. apply IN in Iy. rewrite Hend in Iy. destruct Iy. }
      destruct (A j0 y Iy Lt n false ltac:(simpl; rewrite Ny; exact E)) as [j [nd [I [Lj [Nn [An Sn]]]]]].
      exists j, nd. repeat split; auto; [lia | rewrite An, Ay, orb_false_r; reflexivity | simpl in Sn; lia].
    - destruct (IH ltac:(lia)) as [j0 [y [Iy [Ly [Ny [Ay Sy]]]]]].
      assert (Lt : j0 < snd final).
      { destruct Hend as [Hend|Hend]; [lia|].
        destruct (IL j0 y Iy) as [Lj _].
        destruct (Nat.eq_dec j0 (snd final)) as [Ej|Ej]; [|lia].
        subst j0. apply IN in Iy. rewrite Hend in Iy. destruct Iy. }
      destruct (A j0 y Iy Lt n true ltac:(simpl; rewrite Ny; exact E)) as [j [nd [I [Lj [Nn [An Sn]]]]]].
      exists j, nd. repeat split; auto; [lia | | simpl in Sn; lia].
      rewrite An, orb_true_r. symmetry. apply Nat.ltb_lt. lia.
  Qed.

  (* MAIN (PropertyTransport.h:772-774 now holds): a name is recorded with
     r stages iff some path of at most `bound' hops crosses r >= 1 clock
     edges to it and none crosses fewer; every name reachable across a clock
     edge within the bound is recorded. *)
  Theorem sequentialFixed_exact :
    (forall n r, lookup n (sequentialFixed bound seeds) = Some r ->
       (exists h, h <= bound /\ Path n h r) /\ 1 <= r /\
       forall h k, h <= bound -> Path n h k -> 1 <= k -> r <= k) /\
    (forall n h k, h <= bound -> Path n h k -> 1 <= k ->
       exists r, lookup n (sequentialFixed bound seeds) = Some r).
  Proof.
    destruct final_facts as [[IL [_ [IR [IRmin _]]]] [_ [_ [Hb _]]]].
    unfold sequentialFixed. fold final. split.
    - intros n r L. destruct (IR n r L) as [j [nd [I [Nn [An Sn]]]]].
      destruct (IL j nd I) as [Lj [P Ap]]. subst n r.
      split; [exists j; split; [lia | exact P]|]. split.
      + rewrite An in Ap. symmetry in Ap. apply Nat.ltb_lt in Ap. lia.
      + intros h k Lh Pk Lk. destruct (path_witnessed _ _ _ Pk Lh) as [j2 [nd2 [I2 [_ [N2 [A2 S2]]]]]].
        assert (T : after nd2 = true) by (rewrite A2; apply Nat.ltb_lt; lia).
        destruct (IRmin j2 nd2 I2 T) as [r2 [L2 Le2]]. rewrite N2, L in L2. inversion L2. lia.
    - intros n h k Lh Pk Lk. destruct (path_witnessed _ _ _ Pk Lh) as [j2 [nd2 [I2 [_ [N2 [A2 S2]]]]]].
      assert (T : after nd2 = true) by (rewrite A2; apply Nat.ltb_lt; lia).
      destruct (IRmin j2 nd2 I2 T) as [r2 [L2 _]]. rewrite N2 in L2. exists r2. exact L2.
  Qed.
End Search.

(* The counterexample of Sequential.v, replayed: s -> a1 -> a2 -> n_aux0 -> n
   crosses one clock edge, and the repaired search records 1 (it recorded 2
   before the repair). *)
Definition combEx (x : nat) : list nat :=
  match x with 0 => [1] | 1 => [2] | 2 => [4] | 3 => [4] | _ => [] end.
Definition delayedEx (x : nat) : list nat :=
  match x with 0 => [3] | 4 => [9] | _ => [] end.

Theorem sequential_fewest_stages_example :
  lookup 9 (sequentialFixed combEx delayedEx 4 [0]) = Some 1.
Proof. vm_compute. reflexivity. Qed.
