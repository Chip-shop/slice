(* Model of the row deduplication at the end of
   src/transport/PropertyTransport.cpp `transportAll' (lines 2530-2618):
   "One row per (property, instance) ... The shallowest route is kept".

   Abstractions:
   - a row is (key, routeDepth, blocked, verdict): `key' stands for the
     string property + '\0' + instance (PropertyTransport.cpp:2539, 2586-2587),
     ordered as nat in place of the (property, instance) lexicographic
     string order of the comparator at :2573-2580; `verdict' stands for
     the rest of the row (result, monitor, ...), which the dedup carries
     but never compares except to warn;
   - std::stable_sort is modelled by a stable insertion sort; the theorems
     below about the kept row use only that the sorted list is a
     permutation of the input and sorted, so they hold for any correct
     sort.  The concrete order-dependence example uses stability, which is
     what std::stable_sort guarantees;
   - the final re-sort by (property, depth, instance) (:2611-2616) only
     reorders kept rows and is not modelled. *)

From Stdlib Require Import List Arith Lia Bool Sorting.Permutation Sorting.Sorted.
Import ListNotations.

Record row := Row { key : nat; rdepth : nat; blocked : bool; verdict : nat }.

Definition mem (x : nat) (l : list nat) : bool := existsb (Nat.eqb x) l.

(* models src/transport/PropertyTransport.cpp:2533-2548 *)
Definition dropBlockedArrived (rows : list row) : list row :=
  let arrived := map key (filter (fun r => negb (blocked r)) rows) in
  filter (fun r => negb (blocked r && mem (key r) arrived)) rows.

(* the comparator at PropertyTransport.cpp:2573-2580, as <= *)
Definition lek (a b : row) : bool :=
  Nat.ltb (key a) (key b) || (Nat.eqb (key a) (key b) && Nat.leb (rdepth a) (rdepth b)).

Fixpoint insert (x : row) (l : list row) : list row :=
  match l with
  | [] => [x]
  | y :: ys => if lek y x then y :: insert x ys else x :: y :: ys
  end.

(* models std::stable_sort at PropertyTransport.cpp:2573 *)
Definition isort (l : list row) : list row := fold_left (fun acc x => insert x acc) l [].

(* models src/transport/PropertyTransport.cpp:2581-2600 (keep the first row
   seen for each key) *)
Fixpoint keepFirst (seen : list nat) (l : list row) : list row :=
  match l with
  | [] => []
  | r :: rs => if mem (key r) seen then keepFirst seen rs
               else r :: keepFirst (key r :: seen) rs
  end.

Definition dedup (rows : list row) : list row :=
  keepFirst [] (isort (dropBlockedArrived rows)).

(* ---- the sort ------------------------------------------------------------ *)

Definition Lek (a b : row) : Prop := lek a b = true.

Lemma lek_total : forall a b, lek a b = false -> lek b a = true.
Proof.
  intros [ka da ? ?] [kb db ? ?]. unfold lek. simpl.
  destruct (Nat.ltb_spec ka kb), (Nat.eqb_spec ka kb), (Nat.leb_spec da db);
  destruct (Nat.ltb_spec kb ka), (Nat.eqb_spec kb ka), (Nat.leb_spec db da);
  simpl; try reflexivity; try lia; discriminate.
Qed.

Lemma lek_trans : forall a b c, Lek a b -> Lek b c -> Lek a c.
Proof.
  unfold Lek, lek. intros [ka da ? ?] [kb db ? ?] [kc dc ? ?]. simpl.
  intros H1 H2. apply orb_true_iff in H1, H2. apply orb_true_iff.
  destruct H1 as [H1|H1]; destruct H2 as [H2|H2];
  repeat match goal with
         | H : _ && _ = true |- _ => apply andb_true_iff in H; destruct H
         | H : Nat.ltb _ _ = true |- _ => apply Nat.ltb_lt in H
         | H : Nat.eqb _ _ = true |- _ => apply Nat.eqb_eq in H
         | H : Nat.leb _ _ = true |- _ => apply Nat.leb_le in H
         end.
  - left. apply Nat.ltb_lt. lia.
  - left. apply Nat.ltb_lt. lia.
  - left. apply Nat.ltb_lt. lia.
  - right. apply andb_true_iff. split; [apply Nat.eqb_eq|apply Nat.leb_le]; lia.
Qed.

Lemma insert_perm : forall x l, Permutation (insert x l) (x :: l).
Proof.
  intros x l. induction l as [|y ys IH]; simpl; [auto|].
  destruct (lek y x); [|auto].
  eapply perm_trans; [apply perm_skip, IH|]. apply perm_swap.
Qed.

Lemma isort_perm : forall l, Permutation (isort l) l.
Proof.
  intros l. unfold isort.
  assert (G : forall l acc, Permutation (fold_left (fun acc x => insert x acc) l acc) (acc ++ l)).
  { induction l0 as [|x xs IH]; intros acc; simpl; [rewrite app_nil_r; auto|].
    eapply perm_trans; [apply IH|].
    eapply perm_trans; [apply Permutation_app_tail, insert_perm|].
    simpl. apply Permutation_middle. }
  apply G.
Qed.

Lemma insert_sorted : forall x l, Sorted Lek l -> Sorted Lek (insert x l).
Proof.
  intros x l H. induction H as [|y ys Hs IH Hhd]; simpl.
  - repeat constructor.
  - destruct (lek y x) eqn:E.
    + constructor; [exact IH|].
      destruct ys as [|z zs]; simpl.
      * constructor. exact E.
      * inversion Hhd; subst. destruct (lek z x); constructor; auto.
    + constructor; [constructor; auto|]. constructor. apply lek_total. exact E.
Qed.

Lemma isort_sorted : forall l, Sorted Lek (isort l).
Proof.
  intros l. unfold isort.
  assert (G : forall l acc, Sorted Lek acc -> Sorted Lek (fold_left (fun acc x => insert x acc) l acc)).
  { induction l0; intros acc H; simpl; auto. apply IHl0. apply insert_sorted. auto. }
  apply G. constructor.
Qed.

Lemma isort_strongly : forall l, StronglySorted Lek (isort l).
Proof.
  intros. apply Sorted_StronglySorted; [|apply isort_sorted].
  intros a b c. apply lek_trans.
Qed.

(* ---- keepFirst on a sorted list ----------------------------------------- *)

Lemma mem_In : forall x l, mem x l = true <-> In x l.
Proof.
  intros x l. unfold mem. rewrite existsb_exists. split.
  - intros [y [Hy E]]. apply Nat.eqb_eq in E. subst. auto.
  - intros H. exists x. rewrite Nat.eqb_refl. auto.
Qed.

Lemma keepFirst_spec : forall l seen r,
  StronglySorted Lek l -> In r (keepFirst seen l) ->
  In r l /\ ~ In (key r) seen /\
  (forall r', In r' l -> key r' = key r -> rdepth r <= rdepth r').
Proof.
  induction l as [|x xs IH]; intros seen r Hs Hin; simpl in Hin; [contradiction|].
  inversion Hs as [|? ? Hxs Hall]; subst.
  destruct (mem (key x) seen) eqn:M.
  - destruct (IH seen r Hxs Hin) as [H1 [H2 H3]].
    split; [right; auto|]. split; auto.
    intros r' [E|E] Ek; [subst r'|auto].
    apply mem_In in M. congruence.
  - destruct Hin as [E|Hin].
    + subst r. split; [left; auto|]. split.
      * intros H. apply mem_In in H. congruence.
      * intros r' [E|E] Ek; [subst; lia|].
        rewrite Forall_forall in Hall. specialize (Hall r' E).
        unfold Lek, lek in Hall. apply orb_true_iff in Hall.
        destruct Hall as [H|H]; [apply Nat.ltb_lt in H; lia|].
        apply andb_true_iff in H as [_ H]. apply Nat.leb_le. exact H.
    + destruct (IH (key x :: seen) r Hxs Hin) as [H1 [H2 H3]].
      split; [right; auto|]. split; [intros H; apply H2; right; auto|].
      intros r' [E|E] Ek; [subst r'; exfalso; apply H2; left; auto|auto].
Qed.

Lemma keepFirst_unique : forall l seen r1 r2,
  In r1 (keepFirst seen l) -> In r2 (keepFirst seen l) -> key r1 = key r2 -> r1 = r2.
Proof.
  induction l as [|x xs IH]; intros seen r1 r2 H1 H2 Ek; simpl in *; [contradiction|].
  assert (Hout : forall r s, In r (keepFirst s xs) -> ~ In (key r) s).
  { clear. induction xs as [|y ys IHy]; intros r s H; simpl in H; [contradiction|].
    destruct (mem (key y) s) eqn:M; [eauto|].
    destruct H as [E|H].
    - subst. intros Hk. apply mem_In in Hk. congruence.
    - intros Hk. apply (IHy r (key y :: s) H). right. auto. }
  destruct (mem (key x) seen); [eauto|].
  destruct H1 as [E1|H1]; destruct H2 as [E2|H2]; subst; auto.
  - exfalso. apply (Hout r2 (key r1 :: seen) H2). left. auto.
  - exfalso. apply (Hout r1 (key r2 :: seen) H1). left. auto.
  - eapply IH; eauto.
Qed.

Lemma keepFirst_complete : forall l seen r,
  In r l -> ~ In (key r) seen -> exists r', In r' (keepFirst seen l) /\ key r' = key r.
Proof.
  induction l as [|x xs IH]; intros seen r Hin Hn; simpl in *; [contradiction|].
  destruct (mem (key x) seen) eqn:M.
  - destruct Hin as [E|Hin]; [subst; apply mem_In in M; contradiction|]. eauto.
  - destruct (Nat.eq_dec (key x) (key r)) as [E|E].
    + exists x. split; [left; reflexivity|exact E].
    + destruct Hin as [Ex|Hin]; [subst; contradiction|].
      destruct (IH (key x :: seen) r Hin) as [r' [H1 H2]].
      * intros [H|H]; auto.
      * exists r'. split; [right; exact H1|exact H2].
Qed.

Lemma Permutation_filter : forall (f : row -> bool) l l',
  Permutation l l' -> Permutation (filter f l) (filter f l').
Proof.
  intros f l l' P. induction P; simpl.
  - constructor.
  - destruct (f x); auto.
  - destruct (f x), (f y); auto. apply perm_swap.
  - eapply perm_trans; eauto.
Qed.

(* ---- the claims ----------------------------------------------------------- *)

(* PROVED: one row per key, every key of the input keeps a row ... *)
Theorem dedup_one_row_per_key : forall rows r1 r2,
  In r1 (dedup rows) -> In r2 (dedup rows) -> key r1 = key r2 -> r1 = r2.
Proof. intros. eapply keepFirst_unique; eauto. Qed.

Lemma drop_keeps_some : forall rows r, In r rows ->
  exists r', In r' (dropBlockedArrived rows) /\ key r' = key r.
Proof.
  intros rows r Hin. unfold dropBlockedArrived.
  destruct (blocked r && mem (key r) (map key (filter (fun r => negb (blocked r)) rows))) eqn:B.
  - apply andb_true_iff in B as [_ M]. apply mem_In in M.
    apply in_map_iff in M as [r' [Ek Hr']]. apply filter_In in Hr' as [Hr' Nb].
    exists r'. split; auto. apply filter_In. split; auto.
    apply negb_true_iff in Nb. rewrite Nb. reflexivity.
  - exists r. split; auto. apply filter_In. split; auto. rewrite B. reflexivity.
Qed.

Theorem dedup_every_key_kept : forall rows r,
  In r rows -> exists r', In r' (dedup rows) /\ key r' = key r.
Proof.
  intros rows r Hin. destruct (drop_keeps_some rows r Hin) as [r0 [H0 E0]].
  assert (H1 : In r0 (isort (dropBlockedArrived rows)))
    by (eapply Permutation_in; [symmetry; apply isort_perm|exact H0]).
  destruct (keepFirst_complete _ [] r0 H1 (fun H => H)) as [r' [H2 E2]].
  exists r'. split; auto. congruence.
Qed.

(* ... it is an arrival whenever the pair arrived by any route, and among the
   rows that survive the blocked filter it has the least route depth. *)
Theorem dedup_shallowest : forall rows r,
  In r (dedup rows) ->
  In r rows /\
  (forall r', In r' rows -> key r' = key r -> blocked r' = false -> blocked r = false) /\
  (forall r', In r' (dropBlockedArrived rows) -> key r' = key r -> rdepth r <= rdepth r').
Proof.
  intros rows r Hin. unfold dedup in Hin.
  destruct (keepFirst_spec _ [] r (isort_strongly _) Hin) as [H1 [_ H3]].
  assert (H1' : In r (dropBlockedArrived rows))
    by (eapply Permutation_in; [apply isort_perm|exact H1]).
  split; [unfold dropBlockedArrived in H1'; apply filter_In in H1'; tauto|].
  split.
  - intros r' Hr' Ek Nb. unfold dropBlockedArrived in H1'. apply filter_In in H1' as [_ F].
    destruct (blocked r) eqn:B; [|reflexivity].
    exfalso. simpl in F.
    assert (M : mem (key r) (map key (filter (fun r => negb (blocked r)) rows)) = true).
    { apply mem_In. apply in_map_iff. exists r'. split; auto.
      apply filter_In. split; auto. rewrite Nb. reflexivity. }
    rewrite M in F. discriminate.
  - intros r' Hr' Ek. apply H3; auto.
    eapply Permutation_in; [symmetry; apply isort_perm|exact Hr'].
Qed.

(* PROVED: the kept row does not depend on the order the rows were produced
   in, provided no two surviving rows of one pair share a route depth. *)
Theorem dedup_order_independent : forall rows1 rows2 r1 r2,
  Permutation rows1 rows2 ->
  (forall a b, In a (dropBlockedArrived rows1) -> In b (dropBlockedArrived rows1) ->
               key a = key b -> rdepth a = rdepth b -> a = b) ->
  In r1 (dedup rows1) -> In r2 (dedup rows2) -> key r1 = key r2 -> r1 = r2.
Proof.
  intros rows1 rows2 r1 r2 P Huniq H1 H2 Ek.
  assert (Pd : Permutation (dropBlockedArrived rows1) (dropBlockedArrived rows2)).
  { unfold dropBlockedArrived.
    assert (Hm : forall k, mem k (map key (filter (fun r => negb (blocked r)) rows1)) =
                           mem k (map key (filter (fun r => negb (blocked r)) rows2))).
    { assert (Pm : Permutation (map key (filter (fun r => negb (blocked r)) rows1))
                               (map key (filter (fun r => negb (blocked r)) rows2)))
        by (apply Permutation_map, Permutation_filter, P).
      intros k.
      destruct (mem k (map key (filter (fun r => negb (blocked r)) rows1))) eqn:A;
      destruct (mem k (map key (filter (fun r => negb (blocked r)) rows2))) eqn:B; auto.
      - rewrite <- B. symmetry. apply mem_In. eapply Permutation_in; [exact Pm|].
        apply mem_In. exact A.
      - rewrite <- A. apply mem_In. eapply Permutation_in; [symmetry; exact Pm|].
        apply mem_In. exact B. }
    rewrite (filter_ext _ (fun r => negb (blocked r && mem (key r)
                 (map key (filter (fun r => negb (blocked r)) rows2))))).
    - apply Permutation_filter. exact P.
    - intros r. rewrite Hm. reflexivity. }
  destruct (dedup_shallowest rows1 r1 H1) as [_ [_ D1]].
  destruct (dedup_shallowest rows2 r2 H2) as [_ [_ D2]].
  unfold dedup in H1, H2.
  assert (In1 : In r1 (dropBlockedArrived rows1))
    by (eapply Permutation_in; [apply isort_perm|]; eapply keepFirst_spec; [apply isort_strongly|exact H1]).
  assert (In2 : In r2 (dropBlockedArrived rows1)).
  { eapply Permutation_in; [symmetry; exact Pd|].
    eapply Permutation_in; [apply isort_perm|]; eapply keepFirst_spec; [apply isort_strongly|exact H2]. }
  assert (In2' : In r2 (dropBlockedArrived rows2)) by (eapply Permutation_in; eauto).
  assert (In1' : In r1 (dropBlockedArrived rows2)) by (eapply Permutation_in; eauto).
  pose proof (D1 r2 In2 (eq_sym Ek)). pose proof (D2 r1 In1' Ek).
  apply Huniq; auto. lia.
Qed.

(* HAZARD: with two surviving rows of one pair at the same route depth, the
   input order decides which survives (and the "two routes disagree"
   warning names whichever came second).  Within one monitor that cannot
   happen -- `visited' (PropertyTransport.cpp:2464, :2482, :2511) lets a pair
   arrive at most once, and its ancestors have distinct depths -- but the
   key is the property NAME, and nothing in transportAll requires the
   monitor set to have distinct names. *)
Theorem dedup_tie_order_dependent :
  dedup [Row 1 0 false 7; Row 1 0 false 8] = [Row 1 0 false 7] /\
  dedup [Row 1 0 false 8; Row 1 0 false 7] = [Row 1 0 false 8].
Proof. split; reflexivity. Qed.

(* A blocked report from the top and an arrival one level down: the arrival
   is kept although it is deeper (the blocked filter runs first). *)
Example dedup_arrival_beats_shallower_block :
  dedup [Row 1 0 true 0; Row 1 1 false 5] = [Row 1 1 false 5].
Proof. reflexivity. Qed.
