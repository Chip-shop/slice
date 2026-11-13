(* Proof-graph resolution: which local proofs may be used, given that a proof
   may rest on other proofs (owner proofs of its transported assumes, the
   child proof behind a lifted guarantee).

   models src/result_validation/ProofDependencies.cpp:84-151 (resolve)

   Abstraction.
   - Nodes are 0..n-1.  The C++ builds `ids` from proof identities and
     throws on a duplicate (ProofGraph.cpp:86-89); the model takes the
     resolved references directly: [Some j] for a reference found in `ids`,
     [None] for one that is not (ProofGraph.cpp:102-105).
   - [proofish i] is `outcome == "completed" && verdict == "proved"`
     (ProofGraph.cpp:100); support edges exist only for such nodes.
   - [local i] is `n.local` (computed by Qualification.cpp:539).
   - The error/disposition strings are not modelled; only `eligible` is.

   Main result ([resolve_correct]): after resolution a node is eligible
   exactly when it is locally good and all its supports are, recursively,
   eligible -- the least such set, so no node on a support cycle, or
   depending on one, is ever eligible ([cycle_never_eligible]).  The result
   does not depend on queue order or on duplicated support references. *)

From Stdlib Require Import List Bool Arith Lia.
Import ListNotations.

Definition upd {A} (f : nat -> A) (p : nat) (v : A) : nat -> A :=
  fun q => if Nat.eqb q p then v else f q.

Definition inb (q : nat) (l : list nat) : bool := existsb (Nat.eqb q) l.

Lemma inb_In : forall q l, inb q l = true <-> In q l.
Proof.
  intros q l. unfold inb. rewrite existsb_exists. split.
  - intros [x [H E]]. apply Nat.eqb_eq in E. subst. exact H.
  - intros H. exists q. split; [exact H | apply Nat.eqb_refl].
Qed.

Lemma inb_false : forall q l, inb q l = false <-> ~ In q l.
Proof.
  intros q l. rewrite <- inb_In. destruct (inb q l); split; intros H.
  - discriminate.
  - exfalso. apply H. reflexivity.
  - discriminate.
  - reflexivity.
Qed.

Lemma forallb_ext_in : forall (f g : nat -> bool) l,
  (forall x, In x l -> f x = g x) -> forallb f l = forallb g l.
Proof.
  intros f g l H. induction l as [|x l IH]; simpl; [reflexivity|].
  rewrite (H x (or_introl eq_refl)), IH; [reflexivity|]. intros y Hy. apply H. right. exact Hy.
Qed.

Lemma inb_app_one : forall q D i, inb q (D ++ [i]) = inb q D || Nat.eqb q i.
Proof.
  intros q D i. unfold inb. rewrite existsb_app. simpl. rewrite orb_false_r. reflexivity.
Qed.

Section Graph.

Variable n : nat.
Variable local : nat -> bool.
Variable proofish : nat -> bool.
Variable sup : nat -> list (option nat).

(* References that resolve point at real nodes. *)
Hypothesis sup_bounded : forall i j, i < n -> In (Some j) (sup i) -> j < n.

(* Support edges: only a completed proof has them (ProofGraph.cpp:100-108). *)
Definition deps (i : nat) : list nat :=
  if proofish i
  then flat_map (fun r => match r with Some j => [j] | None => [] end) (sup i)
  else [].

(* `ok[i] = n.local`, cleared by any unresolved reference (ProofGraph.cpp:99-105). *)
Definition okInit (i : nat) : bool :=
  local i && (if proofish i
              then forallb (fun r => match r with Some _ => true | None => false end) (sup i)
              else true).

Lemma deps_bounded : forall i j, i < n -> In j (deps i) -> j < n.
Proof.
  intros i j Hi H. unfold deps in H. destruct (proofish i); [|destruct H].
  apply in_flat_map in H. destruct H as [[k|] [Hk Hj]]; [|destruct Hj].
  destruct Hj as [<-|[]]. eapply sup_bounded; eauto.
Qed.

(* The intended meaning: a node is usable when it is locally good and every
   support is usable.  Inductive, hence well founded: least fixed point. *)
Inductive Good : nat -> Prop :=
| good_intro : forall i,
    okInit i = true -> (forall j, In j (deps i) -> Good j) -> Good i.

(* ---------------- the algorithm ---------------- *)

(* number of times p lists i as a support = multiplicity of p in reverse[i] *)
Definition c (i p : nat) : nat := count_occ Nat.eq_dec (deps p) i.

(* reverse[i], built by ProofGraph.cpp:106-107 in node order *)
Definition rev_of (i : nat) : list nat :=
  flat_map (fun p => repeat p (c i p)) (seq 0 n).

Record inner := { ip : nat -> nat; io : nat -> bool; iq : list nat }.

(* One iteration of ProofGraph.cpp:120-124:
     ok[p] = ok[p] && ok[i]; if (--pending[p] == 0) ready.push_back(p);
   [oki] is ok[i]; the C++ re-reads ok[i] each iteration, which is the same
   value because i is never in reverse[i] when it is popped
   ([popped_not_self_dependent]). *)
Definition inner_step (oki : bool) (s : inner) (p : nat) : inner :=
  {| ip := upd (ip s) p (ip s p - 1);
     io := upd (io s) p (io s p && oki);
     iq := if Nat.eqb (ip s p - 1) 0 then iq s ++ [p] else iq s |}.

Record st := { D : list nat; Q : list nat; pend : nat -> nat; ok : nat -> bool;
               elig : nat -> bool }.

(* One iteration of the while loop, ProofGraph.cpp:114-125. *)
Definition outer_step (s : st) : option st :=
  match Q s with
  | [] => None
  | i :: q =>
      let r := fold_left (inner_step (ok s i)) (rev_of i)
                         {| ip := pend s; io := ok s; iq := q |} in
      Some {| D := D s ++ [i]; Q := iq r; pend := ip r; ok := io r;
              elig := upd (elig s) i (ok s i) |}
  end.

Fixpoint run (fuel : nat) (s : st) : st :=
  match fuel with
  | 0 => s
  | S f => match outer_step s with None => s | Some s' => run f s' end
  end.

(* ProofGraph.cpp:92-111 *)
Definition init : st :=
  {| D := []; Q := filter (fun i => Nat.eqb (length (deps i)) 0) (seq 0 n);
     pend := fun i => length (deps i); ok := okInit; elig := fun _ => false |}.

(* ProofGraph.cpp:127-133: a node never popped is not eligible. *)
Definition final := run n init.
Definition eligible (i : nat) : bool := inb i (D final) && elig final i.

(* ---------------- the inner loop's net effect ---------------- *)

Lemma repeat_fold :
  forall k oki s p, k <= ip s p ->
  let s' := fold_left (inner_step oki) (repeat p k) s in
  (forall q, ip s' q = if Nat.eqb q p then ip s p - k else ip s q) /\
  (forall q, io s' q = if Nat.eqb q p && (0 <? k) then io s q && oki else io s q) /\
  iq s' = if (0 <? k) && Nat.eqb (ip s p) k then iq s ++ [p] else iq s.
Proof.
  induction k as [|k IH]; intros oki s p Hk; simpl.
  - split; [|split].
    + intros q. destruct (Nat.eqb q p) eqn:E; [apply Nat.eqb_eq in E; subst; lia | reflexivity].
    + intros q. rewrite andb_false_r. reflexivity.
    + reflexivity.
  - set (s1 := inner_step oki s p).
    assert (Hk1 : k <= ip s1 p) by (unfold s1, inner_step, upd; simpl; rewrite Nat.eqb_refl; lia).
    destruct (IH oki s1 p Hk1) as [H1 [H2 H3]].
    repeat split.
    + intros q. rewrite H1. unfold s1, inner_step, upd; simpl. rewrite Nat.eqb_refl.
      destruct (Nat.eqb q p); [lia | reflexivity].
    + intros q. rewrite H2. unfold s1, inner_step, upd; simpl.
      destruct (Nat.eqb q p) eqn:E; simpl; [apply Nat.eqb_eq in E; subst|reflexivity].
      destruct (0 <? k); simpl; [rewrite <- andb_assoc, andb_diag|]; reflexivity.
    + rewrite H3. unfold s1, inner_step, upd; simpl. rewrite Nat.eqb_refl.
      simpl.
      repeat match goal with |- context [Nat.eqb ?a ?b] => destruct (Nat.eqb_spec a b) end;
      destruct k; simpl; try reflexivity; lia.
Qed.

Lemma flat_fold :
  forall (L : list nat) (cnt : nat -> nat) oki s,
  NoDup L -> (forall p, In p L -> cnt p <= ip s p) ->
  let s' := fold_left (inner_step oki) (flat_map (fun p => repeat p (cnt p)) L) s in
  (forall q, ip s' q = if inb q L then ip s q - cnt q else ip s q) /\
  (forall q, io s' q = if inb q L && (0 <? cnt q) then io s q && oki else io s q) /\
  iq s' = iq s ++ filter (fun p => (0 <? cnt p) && Nat.eqb (ip s p) (cnt p)) L.
Proof.
  induction L as [|p L IH]; intros cnt oki s ND Hc; simpl.
  - repeat split; try (intros; reflexivity). rewrite app_nil_r. reflexivity.
  - rewrite fold_left_app.
    inversion ND as [|? ? Hp ND']; subst.
    destruct (repeat_fold (cnt p) oki s p (Hc p (or_introl eq_refl))) as [R1 [R2 R3]].
    set (s1 := fold_left (inner_step oki) (repeat p (cnt p)) s) in *.
    assert (Hc1 : forall q, In q L -> cnt q <= ip s1 q).
    { intros q Hq. rewrite R1. destruct (Nat.eqb q p) eqn:E.
      - apply Nat.eqb_eq in E. subst. contradiction.
      - apply Hc. right. exact Hq. }
    destruct (IH cnt oki s1 ND' Hc1) as [I1 [I2 I3]].
    repeat split.
    + intros q. rewrite I1. unfold inb at 2. simpl. fold (inb q L).
      destruct (Nat.eqb q p) eqn:E; simpl.
      * apply Nat.eqb_eq in E. subst.
        assert (inb p L = false) by (apply inb_false; exact Hp). rewrite H, R1, Nat.eqb_refl. reflexivity.
      * rewrite R1, E. destruct (inb q L); reflexivity.
    + intros q. rewrite I2. unfold inb at 2. simpl. fold (inb q L).
      destruct (Nat.eqb q p) eqn:E; simpl.
      * apply Nat.eqb_eq in E. subst.
        assert (inb p L = false) by (apply inb_false; exact Hp). rewrite H. simpl.
        rewrite R2, Nat.eqb_refl. reflexivity.
      * rewrite R2, E. simpl. destruct (inb q L); simpl; [|reflexivity].
        try (rewrite R2, E); reflexivity.
    + rewrite I3, R3.
      assert (Hf : filter (fun q => (0 <? cnt q) && Nat.eqb (ip s1 q) (cnt q)) L =
                   filter (fun q => (0 <? cnt q) && Nat.eqb (ip s q) (cnt q)) L).
      { apply filter_ext_in. intros q Hq. rewrite R1.
        destruct (Nat.eqb q p) eqn:E; [apply Nat.eqb_eq in E; subst; contradiction|reflexivity]. }
      rewrite Hf. destruct ((0 <? cnt p) && Nat.eqb (ip s p) (cnt p)); simpl;
        try rewrite <- app_assoc; reflexivity.
Qed.

(* ---------------- invariants of the while loop ---------------- *)

Definition notdone (Dl : list nat) (j : nat) : bool := negb (inb j Dl).

Record Inv (s : st) : Prop := {
  inv_boundD : forall i, In i (D s) -> i < n;
  inv_boundQ : forall i, In i (Q s) -> i < n;
  inv_nodup : NoDup (D s ++ Q s);
  inv_pend : forall p, p < n -> pend s p = length (filter (notdone (D s)) (deps p));
  inv_queue : forall p, p < n -> ~ In p (D s) -> (In p (Q s) <-> pend s p = 0);
  inv_ok : forall p, p < n -> ~ In p (D s) ->
           ok s p = okInit p && forallb (fun j => if inb j (D s) then elig s j else true) (deps p);
  inv_done : forall i, In i (D s) ->
             (forall j, In j (deps i) -> In j (D s)) /\
             elig s i = okInit i && forallb (elig s) (deps i);
  inv_good : forall i, In i (D s) -> elig s i = true -> Good i
}.

Lemma filter_notdone_zero :
  forall Dl l, length (filter (notdone Dl) l) = 0 -> forall j, In j l -> In j Dl.
Proof.
  intros Dl l H j Hj. destruct (inb j Dl) eqn:E; [apply inb_In; exact E|].
  exfalso. assert (In j (filter (notdone Dl) l)) by (apply filter_In; unfold notdone; rewrite E; auto).
  destruct (filter (notdone Dl) l); [destruct H0|discriminate].
Qed.

Lemma count_le_filter :
  forall Dl i l, ~ In i Dl -> count_occ Nat.eq_dec l i <= length (filter (notdone Dl) l).
Proof.
  intros Dl i l Hi. induction l as [|x l IH]; simpl; [lia|].
  destruct (Nat.eq_dec x i) as [->|Ne]; unfold notdone at 1.
  - assert (inb i Dl = false) by (apply inb_false; exact Hi). rewrite H. simpl. lia.
  - destruct (negb (inb x Dl)); simpl; lia.
Qed.

Lemma filter_minus_count :
  forall Dl i l, ~ In i Dl ->
  length (filter (notdone Dl) l) - count_occ Nat.eq_dec l i =
  length (filter (notdone (Dl ++ [i])) l).
Proof.
  intros Dl i l Hi. induction l as [|x l IH]; simpl; [reflexivity|].
  pose proof (count_le_filter Dl i l Hi) as Le.
  assert (Nd : notdone (Dl ++ [i]) x = notdone Dl x && negb (Nat.eqb x i)).
  { unfold notdone. rewrite inb_app_one. destruct (inb x Dl), (Nat.eqb x i); reflexivity. }
  rewrite Nd.
  destruct (Nat.eq_dec x i) as [->|Ne].
  - assert (notdone Dl i = true) by (unfold notdone; rewrite (proj2 (inb_false i Dl) Hi); reflexivity).
    rewrite H, Nat.eqb_refl. cbn [length negb andb]. lia.
  - assert (Nat.eqb x i = false) by (apply Nat.eqb_neq; exact Ne). rewrite H. cbn [negb].
    rewrite andb_true_r. destruct (notdone Dl x); cbn [length]; lia.
Qed.

Lemma NoDup_app_iff : forall (l1 l2 : list nat),
  NoDup (l1 ++ l2) <-> NoDup l1 /\ NoDup l2 /\ (forall x, In x l1 -> ~ In x l2).
Proof.
  induction l1 as [|a l1 IH]; intros l2; simpl.
  - split; [intros H; repeat split; auto; constructor | tauto].
  - split.
    + intros H. inversion H as [|? ? Ha Hrest]; subst.
      apply IH in Hrest. destruct Hrest as [N1 [N2 Dj]].
      repeat split; auto.
      * constructor; auto. intros C. apply Ha. apply in_or_app. left. exact C.
      * intros x [<-|Hx] Hx2; [apply Ha; apply in_or_app; right; exact Hx2 | exact (Dj x Hx Hx2)].
    + intros [N1 [N2 Dj]]. inversion N1 as [|? ? Ha N1']; subst. constructor.
      * intros C. apply in_app_or in C. destruct C as [C|C]; [contradiction|].
        exact (Dj a (or_introl eq_refl) C).
      * apply IH. repeat split; auto. all: intros x Hx; apply Dj; right; exact Hx.
Qed.

Lemma forallb_upd_extra :
  forall (f : nat -> bool) Dl i v l,
  ~ In i Dl ->
  forallb (fun j => if inb j (Dl ++ [i]) then upd f i v j else true) l =
  forallb (fun j => if inb j Dl then f j else true) l && (if inb i l then v else true).
Proof.
  intros f Dl i v l Hi. induction l as [|x l IH]; simpl; [reflexivity|].
  rewrite IH. rewrite inb_app_one. unfold upd. unfold inb at 3. simpl. fold (inb i l).
  destruct (Nat.eqb x i) eqn:E.
  - apply Nat.eqb_eq in E. subst.
    assert (inb i Dl = false) by (apply inb_false; exact Hi). rewrite H. simpl.
    rewrite Nat.eqb_refl. simpl.
    destruct v, (forallb (fun j => if inb j Dl then f j else true) l), (inb i l); reflexivity.
  - rewrite orb_false_r. rewrite (Nat.eqb_sym i x), E. simpl.
    destruct (inb x Dl), (f x), (forallb (fun j => if inb j Dl then f j else true) l),
      (inb i l), v; reflexivity.
Qed.

Lemma c_pos_In : forall i p, 0 < c i p <-> In i (deps p).
Proof. intros i p. unfold c. rewrite (count_occ_In Nat.eq_dec). lia. Qed.

(* When i is popped it is not one of its own supports. *)
Lemma popped_not_self_dependent :
  forall s i q, Inv s -> Q s = i :: q -> ~ In i (deps i).
Proof.
  intros s i q I HQ Hin.
  assert (Hi : i < n) by (apply (inv_boundQ s I); rewrite HQ; left; reflexivity).
  assert (Hnd : ~ In i (D s)).
  { pose proof (inv_nodup s I) as N. rewrite HQ in N. apply NoDup_app_iff in N.
    destruct N as [_ [_ Dj]]. intros C. exact (Dj i C (or_introl eq_refl)). }
  assert (P0 : pend s i = 0) by (apply (inv_queue s I i Hi Hnd); rewrite HQ; left; reflexivity).
  rewrite (inv_pend s I i Hi) in P0.
  exact (Hnd (filter_notdone_zero _ _ P0 i Hin)).
Qed.

Lemma step_inv : forall s s', Inv s -> outer_step s = Some s' -> Inv s'.
Proof.
  intros s s' I Hs. unfold outer_step in Hs.
  destruct (Q s) as [|i q] eqn:HQ; [discriminate|]. injection Hs as <-.
  assert (Hi : i < n) by (apply (inv_boundQ s I); rewrite HQ; left; reflexivity).
  pose proof (inv_nodup s I) as N0. rewrite HQ in N0.
  apply NoDup_app_iff in N0. destruct N0 as [ND [NQ Dj]].
  inversion NQ as [|? ? Hiq NQ']; subst.
  assert (Hnd : ~ In i (D s)) by (intros C; exact (Dj i C (or_introl eq_refl))).
  assert (P0 : pend s i = 0) by (apply (inv_queue s I i Hi Hnd); rewrite HQ; left; reflexivity).
  assert (DepsDone : forall j, In j (deps i) -> In j (D s)).
  { rewrite (inv_pend s I i Hi) in P0. exact (filter_notdone_zero _ _ P0). }
  assert (NoSelf : ~ In i (deps i)) by (eapply popped_not_self_dependent; eauto).
  (* p already done never lists i *)
  assert (C0 : forall p, In p (D s) -> c i p = 0).
  { intros p Hp. destruct (c i p) eqn:E; [reflexivity|].
    assert (0 < c i p) by lia. apply c_pos_In in H.
    apply (proj1 (inv_done s I p Hp)) in H. contradiction. }
  assert (Le : forall p, In p (seq 0 n) -> c i p <= ip {| ip := pend s; io := ok s; iq := q |} p).
  { intros p Hp. apply in_seq in Hp. simpl. rewrite (inv_pend s I p ltac:(lia)).
    apply count_le_filter. exact Hnd. }
  destruct (flat_fold (seq 0 n) (c i) (ok s i) {| ip := pend s; io := ok s; iq := q |}
              (seq_NoDup n 0) Le) as [F1 [F2 F3]].
  unfold rev_of. simpl in F1, F2, F3.
  set (r := fold_left (inner_step (ok s i)) (flat_map (fun p => repeat p (c i p)) (seq 0 n))
                      {| ip := pend s; io := ok s; iq := q |}) in *.
  assert (InSeq : forall p, p < n -> inb p (seq 0 n) = true).
  { intros p Hp. apply inb_In. apply in_seq. lia. }
  set (filt := filter (fun p => (0 <? c i p) && Nat.eqb (pend s p) (c i p)) (seq 0 n)) in *.
  assert (Filt : forall p, In p filt <-> p < n /\ 0 < c i p /\ pend s p = c i p).
  { intros p. unfold filt. rewrite filter_In, in_seq, andb_true_iff, Nat.ltb_lt, Nat.eqb_eq. lia. }
  assert (QZero : forall p, In p q -> pend s p = 0).
  { intros p Hp. assert (p < n) by (apply (inv_boundQ s I); rewrite HQ; right; exact Hp).
    apply (inv_queue s I p H). { intros C. exact (Dj p C (or_intror Hp)). }
    rewrite HQ. right. exact Hp. }
  constructor; simpl.
  - (* boundD *)
    intros x Hx. apply in_app_or in Hx. destruct Hx as [Hx|[<-|[]]]; [apply (inv_boundD s I); exact Hx | exact Hi].
  - (* boundQ *)
    intros x Hx. rewrite F3 in Hx. simpl in Hx. apply in_app_or in Hx.
    destruct Hx as [Hx|Hx]; [apply (inv_boundQ s I); rewrite HQ; right; exact Hx | apply Filt in Hx; tauto].
  - (* nodup *)
    rewrite F3, <- app_assoc. simpl.
    assert (FiltNotQ : forall x, In x filt -> ~ In x q).
    { intros x Hf Hq. apply Filt in Hf. rewrite (QZero x Hq) in Hf. lia. }
    assert (FiltNotI : ~ In i filt).
    { intros Hf. apply Filt in Hf. destruct Hf as [_ [Pc _]]. apply c_pos_In in Pc. exact (NoSelf Pc). }
    apply NoDup_app_iff. split; [exact ND|]. split.
    + constructor.
      * intros C. apply in_app_or in C. destruct C; [exact (Hiq H) | exact (FiltNotI H)].
      * apply NoDup_app_iff. split; [exact NQ'|]. split.
        -- unfold filt. apply NoDup_filter. apply seq_NoDup.
        -- intros x Hq Hf. exact (FiltNotQ x Hf Hq).
    + intros x Hx [<-|Hy]; [exact (Hnd Hx)|].
      apply in_app_or in Hy. destruct Hy as [Hy|Hy].
      * exact (Dj x Hx (or_intror Hy)).
      * apply Filt in Hy. destruct Hy as [_ [Pc _]]. rewrite (C0 x Hx) in Pc. lia.
  - (* pend *)
    intros p Hp. rewrite F1, (InSeq p Hp). rewrite (inv_pend s I p Hp).
    unfold c. apply filter_minus_count. exact Hnd.
  - (* queue *)
    intros p Hp Hnd'. assert (HpD : ~ In p (D s)) by (intros C; apply Hnd'; apply in_or_app; left; exact C).
    assert (Hpi : p <> i) by (intros ->; apply Hnd'; apply in_or_app; right; left; reflexivity).
    rewrite F1, (InSeq p Hp), F3. simpl.
    assert (LeP : c i p <= pend s p) by (rewrite (inv_pend s I p Hp); apply count_le_filter; exact Hnd).
    split.
    + intros H. apply in_app_or in H. destruct H as [H|H].
      * rewrite (QZero p H). lia.
      * apply Filt in H. lia.
    + intros H. apply in_or_app.
      destruct (c i p) eqn:Ec.
      * left. assert (pend s p = 0) by lia.
        apply (inv_queue s I p Hp HpD) in H0. rewrite HQ in H0.
        destruct H0 as [E|H0]; [congruence|exact H0].
      * right. apply Filt. rewrite Ec. lia.
  - (* ok *)
    intros p Hp Hnd'. assert (HpD : ~ In p (D s)) by (intros C; apply Hnd'; apply in_or_app; left; exact C).
    rewrite F2, (InSeq p Hp). simpl.
    rewrite forallb_upd_extra by exact Hnd.
    rewrite (inv_ok s I p Hp HpD).
    assert (E : (0 <? c i p) = inb i (deps p)).
    { destruct (inb i (deps p)) eqn:Ein.
      - apply Nat.ltb_lt. apply c_pos_In. apply inb_In. exact Ein.
      - apply Nat.ltb_ge. apply inb_false in Ein.
        destruct (c i p) eqn:Ec; [lia|]. exfalso. apply Ein. apply c_pos_In. lia. }
    rewrite E. destruct (inb i (deps p)); [rewrite andb_assoc; reflexivity | rewrite andb_true_r; reflexivity].
  - (* done *)
    intros x Hx. apply in_app_or in Hx. destruct Hx as [Hx|[<-|[]]].
    + destruct (inv_done s I x Hx) as [Dx Ex]. split.
      * intros j Hj. apply in_or_app. left. exact (Dx j Hj).
      * unfold upd at 1. destruct (Nat.eqb x i) eqn:E; [apply Nat.eqb_eq in E; subst; contradiction|].
        rewrite Ex. f_equal. apply forallb_ext_in. intros j Hj. unfold upd.
        destruct (Nat.eqb j i) eqn:Ej; [apply Nat.eqb_eq in Ej; subst; exfalso; exact (Hnd (Dx i Hj))|reflexivity].
    + split.
      * intros j Hj. apply in_or_app. left. exact (DepsDone j Hj).
      * unfold upd at 1. rewrite Nat.eqb_refl. rewrite (inv_ok s I i Hi Hnd). f_equal.
        apply forallb_ext_in. intros j Hj.
        assert (inb j (D s) = true) by (apply inb_In; exact (DepsDone j Hj)). rewrite H.
        unfold upd. destruct (Nat.eqb j i) eqn:Ej; [apply Nat.eqb_eq in Ej; subst; contradiction|reflexivity].
  - (* good *)
    intros x Hx Ex. apply in_app_or in Hx. unfold upd in Ex.
    destruct Hx as [Hx|[<-|[]]].
    + destruct (Nat.eqb x i) eqn:E; [apply Nat.eqb_eq in E; subst; contradiction|].
      exact (inv_good s I x Hx Ex).
    + rewrite Nat.eqb_refl in Ex. rewrite (inv_ok s I i Hi Hnd) in Ex.
      apply andb_true_iff in Ex. destruct Ex as [Ok All]. constructor; [exact Ok|].
      intros j Hj. rewrite forallb_forall in All. specialize (All j Hj).
      assert (inb j (D s) = true) by (apply inb_In; exact (DepsDone j Hj)). rewrite H in All.
      exact (inv_good s I j (DepsDone j Hj) All).
Qed.

Lemma init_inv : Inv init.
Proof.
  constructor; simpl.
  - intros i [].
  - intros i H. apply filter_In in H. destruct H as [H _]. apply in_seq in H. lia.
  - apply NoDup_filter, seq_NoDup.
  - intros p _. induction (deps p) as [|x l IH]; simpl; [reflexivity|]. rewrite IH. reflexivity.
  - intros p Hp _. rewrite filter_In, in_seq, Nat.eqb_eq. lia.
  - intros p _ _. induction (deps p) as [|x l IH]; simpl; [rewrite andb_true_r; reflexivity|].
    exact IH.
  - intros i [].
  - intros i [].
Qed.

Lemma nodup_bounded_length : forall l, NoDup l -> (forall x, In x l -> x < n) -> length l <= n.
Proof.
  intros l N B. rewrite <- (length_seq n 0).
  apply NoDup_incl_length; [exact N|]. intros x Hx. apply in_seq. specialize (B x Hx). lia.
Qed.

Lemma run_terminates :
  forall fuel s, Inv s -> n <= length (D s) + fuel ->
  Inv (run fuel s) /\ Q (run fuel s) = [].
Proof.
  induction fuel as [|f IH]; intros s I Hf; simpl.
  - split; [exact I|]. destruct (Q s) as [|x q] eqn:HQ; [reflexivity|].
    exfalso. assert (L : length (D s ++ Q s) <= n).
    { apply nodup_bounded_length; [exact (inv_nodup s I)|].
      intros y Hy. apply in_app_or in Hy. destruct Hy; [apply (inv_boundD s I) | apply (inv_boundQ s I)]; auto. }
    rewrite length_app, HQ in L. simpl in L. lia.
  - destruct (outer_step s) as [s'|] eqn:Hs.
    + apply IH; [exact (step_inv s s' I Hs)|].
      unfold outer_step in Hs. destruct (Q s); [discriminate|]. injection Hs as <-. simpl.
      rewrite length_app. simpl. lia.
    + split; [exact I|]. unfold outer_step in Hs. destruct (Q s); [reflexivity|discriminate].
Qed.

Lemma final_inv : Inv final /\ Q final = [].
Proof. apply run_terminates; [exact init_inv | simpl; lia]. Qed.

(* ---------------- main theorem ---------------- *)

Theorem resolve_correct : forall i, i < n -> (eligible i = true <-> Good i).
Proof.
  destruct final_inv as [I QE].
  intros i Hi. unfold eligible. split.
  - intros H. apply andb_true_iff in H. destruct H as [HD HE].
    apply inb_In in HD. exact (inv_good final I i HD HE).
  - intros G. revert Hi. induction G as [i Ok _ IH]. intros Hi.
    assert (DepsIn : forall j, In j (deps i) -> In j (D final) /\ elig final j = true).
    { intros j Hj. specialize (IH j Hj (deps_bounded i j Hi Hj)).
      apply andb_true_iff in IH. destruct IH as [A B]. apply inb_In in A. auto. }
    assert (HD : In i (D final)).
    { destruct (inb i (D final)) eqn:E; [apply inb_In; exact E|].
      apply inb_false in E. exfalso.
      assert (P : pend final i = 0).
      { rewrite (inv_pend final I i Hi).
        assert (filter (notdone (D final)) (deps i) = []).
        { apply (proj2 (forallb_filter_id _ _)) ||
          (destruct (filter (notdone (D final)) (deps i)) as [|x l] eqn:F; [reflexivity|];
           assert (Hx : In x (filter (notdone (D final)) (deps i))) by (rewrite F; left; reflexivity);
           apply filter_In in Hx; destruct Hx as [Hx Nd]; unfold notdone in Nd;
           apply negb_true_iff, inb_false in Nd; exfalso; exact (Nd (proj1 (DepsIn x Hx)))). }
        rewrite H. reflexivity. }
      apply (inv_queue final I i Hi E) in P. rewrite QE in P. exact P. }
    apply andb_true_iff. split; [apply inb_In; exact HD|].
    rewrite (proj2 (inv_done final I i HD)). rewrite Ok. simpl.
    apply forallb_forall. intros j Hj. exact (proj2 (DepsIn j Hj)).
Qed.

(* ---------------- consequences ---------------- *)

(* Transitive support relation: [reaches i j] when j is a support of a
   support ... of i. *)
Inductive reaches : nat -> nat -> Prop :=
| r_one : forall i j, In j (deps i) -> reaches i j
| r_step : forall i j k, In j (deps i) -> reaches j k -> reaches i k.

Lemma good_reaches : forall i, Good i -> forall k, reaches i k -> Good k /\ okInit k = true.
Proof.
  intros i G. induction G as [i Ok Hd IH]. intros k R.
  inversion R as [? ? Hj | ? j ? Hj Rjk]; subst.
  - specialize (Hd k Hj). inversion Hd. auto.
  - exact (IH j Hj k Rjk).
Qed.

Lemma reaches_snoc : forall a b c', reaches a b -> In c' (deps b) -> reaches a c'.
Proof.
  intros a b c' R. induction R as [x y Hy | x y z Hy Ryz IH]; intros Hc.
  - exact (r_step x y c' Hy (r_one y c' Hc)).
  - exact (r_step x y c' Hy (IH Hc)).
Qed.

(* Good gives a finite derivation; a cycle would need an infinite one. *)
Lemma good_no_cycle : forall i, Good i -> ~ reaches i i.
Proof.
  intros i G. induction G as [i Ok Hd IH]. intros R.
  inversion R as [? ? Hj | ? j ? Hj Rji]; subst.
  - exact (IH i Hj R).
  - exact (IH j Hj (reaches_snoc j i j Rji Hj)).
Qed.

(* Circular reasoning is rejected: a node that can reach itself through
   support edges is never eligible. *)
Theorem cycle_never_eligible : forall i, i < n -> reaches i i -> eligible i = false.
Proof.
  intros i Hi R. destruct (eligible i) eqn:E; [|reflexivity].
  apply (resolve_correct i Hi) in E. exfalso. exact (good_no_cycle i E R).
Qed.

(* ... and so is anything that rests on such a node. *)
Theorem depends_on_cycle_never_eligible :
  forall i k, i < n -> reaches i k -> reaches k k -> eligible i = false.
Proof.
  intros i k Hi Rik Rkk. destruct (eligible i) eqn:E; [|reflexivity].
  apply (resolve_correct i Hi) in E. exfalso.
  destruct (good_reaches i E k Rik) as [Gk _]. exact (good_no_cycle k Gk Rkk).
Qed.

(* Soundness: an eligible proof, and every proof it rests on, passed its own
   local checks (Qualification.cpp:539: no errors, completed, unbounded
   method, usable tier, confirmed environment). *)
Theorem eligible_support_closed :
  forall i, i < n -> eligible i = true ->
  local i = true /\ forall k, reaches i k -> local k = true.
Proof.
  intros i Hi E. apply (resolve_correct i Hi) in E. split.
  - inversion E. unfold okInit in H. apply andb_true_iff in H. tauto.
  - intros k R. destruct (good_reaches i E k R) as [_ Ok].
    unfold okInit in Ok. apply andb_true_iff in Ok. tauto.
Qed.

End Graph.
