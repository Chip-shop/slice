(* Model of src/transport/ConnectionMap.cpp `signalAliases' (lines 335-517).

   Abstractions:
   - irep_idt names are natural numbers, and the order used to pick the
     representative, `id2string(rb) < id2string(ra)' (ConnectionMap.cpp:355),
     is the order on nat.  Any strict total order on names gives the same
     results; nat is one.
   - the std::map `parent' is a total function p : nat -> nat with p x = x
     meaning "absent or its own parent" -- exactly the two cases that make
     the C++ `find' return the name itself (ConnectionMap.cpp:345) -- plus a
     membership flag `dom' telling which names are keys of the map.
   - the equalities that reach `join' (ConnectionMap.cpp:481 and :511) are an
     input list of name pairs; `as_symbol' and `same_width', which decide
     which equalities get there, are modelled separately at the end of this
     file (the tiling check) or not at all (widths).
   - `find' recursion is given fuel x+1; the invariant p x <= x makes that
     enough, and `find_unfold' proves the fuelled function satisfies the
     C++ recursion. *)

From Stdlib Require Import List Arith Lia Bool ZArith.
Import ListNotations.

Record uf := UF { p : nat -> nat; dom : nat -> bool }.

Definition upd {A} (f : nat -> A) (k : nat) (v : A) : nat -> A :=
  fun y => if Nat.eqb y k then v else f y.

(* models src/transport/ConnectionMap.cpp:342-349 (the value it returns) *)
Fixpoint find_f (s : uf) (fuel : nat) (x : nat) : nat :=
  match fuel with
  | O => x
  | S f => if Nat.eqb (p s x) x then x else find_f s f (p s x)
  end.

Definition find (s : uf) (x : nat) : nat := find_f s (S x) x.

Lemma find_f_p : forall s t, p s = p t -> forall n x, find_f s n x = find_f t n x.
Proof.
  intros s t H n. induction n as [|n IH]; intros x; simpl; [reflexivity|].
  rewrite H. destruct (Nat.eqb (p t x) x); auto.
Qed.

(* The invariant every state of the algorithm keeps. *)
Definition Inv (s : uf) : Prop :=
  (forall x, p s x <= x) /\ (forall x, dom s x = false -> p s x = x).

Lemma find_f_stable : forall s, (forall x, p s x <= x) ->
  forall n x m, x < n -> x < m -> find_f s n x = find_f s m x.
Proof.
  intros s Hle n. induction n as [|n IH]; intros x m Hn Hm; [lia|].
  destruct m as [|m]; [lia|]. simpl.
  destruct (Nat.eqb (p s x) x) eqn:E; [reflexivity|].
  apply Nat.eqb_neq in E. specialize (Hle x).
  apply IH; lia.
Qed.

Lemma find_unfold : forall s, (forall x, p s x <= x) -> forall x,
  find s x = if Nat.eqb (p s x) x then x else find s (p s x).
Proof.
  intros s Hle x. unfold find at 1. cbn [find_f].
  destruct (Nat.eqb (p s x) x) eqn:E; [reflexivity|].
  apply Nat.eqb_neq in E. pose proof (Hle x). unfold find.
  apply find_f_stable; auto; lia.
Qed.

(* Strong induction on names. *)
Lemma strong_ind : forall (P : nat -> Prop),
  (forall x, (forall y, y < x -> P y) -> P x) -> forall x, P x.
Proof.
  intros P H x. assert (forall n y, y < n -> P y) as G.
  { induction n; intros y Hy; [lia|]. apply H. intros z Hz. apply IHn. lia. }
  apply (G (S x)). lia.
Qed.

Lemma find_le : forall s, (forall x, p s x <= x) -> forall x, find s x <= x.
Proof.
  intros s Hle. apply strong_ind. intros x IH.
  rewrite find_unfold by auto.
  destruct (Nat.eqb (p s x) x) eqn:E; [lia|].
  apply Nat.eqb_neq in E. specialize (Hle x). specialize (IH (p s x) ltac:(lia)). lia.
Qed.

Lemma find_root : forall s, (forall x, p s x <= x) -> forall x, p s (find s x) = find s x.
Proof.
  intros s Hle. apply strong_ind. intros x IH.
  rewrite find_unfold by auto.
  destruct (Nat.eqb (p s x) x) eqn:E.
  - apply Nat.eqb_eq. exact E.
  - apply Nat.eqb_neq in E. specialize (Hle x). apply IH. lia.
Qed.

Lemma find_of_root : forall s, (forall x, p s x <= x) -> forall x,
  p s x = x -> find s x = x.
Proof.
  intros s Hle x H. rewrite find_unfold by auto. rewrite H, Nat.eqb_refl. reflexivity.
Qed.

Lemma find_idem : forall s, (forall x, p s x <= x) -> forall x, find s (find s x) = find s x.
Proof. intros. apply find_of_root; auto. apply find_root; auto. Qed.

(* ---- path compression ---------------------------------------------------- *)

(* One rewrite `it->second = root' (ConnectionMap.cpp:347). *)
Definition setParent (s : uf) (x v : nat) : uf := UF (upd (p s) x v) (dom s).

(* PROVED: pointing a node straight at its own root changes no node's root. *)
Lemma compress_one_find : forall s x, (forall z, p s z <= z) ->
  forall y, find (setParent s x (find s x)) y = find s y.
Proof.
  intros s x Hle.
  assert (Hle' : forall z, p (setParent s x (find s x)) z <= z).
  { intros z. unfold setParent, upd; simpl. destruct (Nat.eqb z x) eqn:E.
    - apply Nat.eqb_eq in E. subst. apply find_le; auto.
    - apply Hle. }
  set (s' := setParent s x (find s x)) in *.
  assert (Hp : p s' = upd (p s) x (find s x)) by reflexivity.
  apply strong_ind. intros y IH.
  rewrite (find_unfold _ Hle'). rewrite Hp. unfold upd.
  destruct (Nat.eqb y x) eqn:Eyx.
  - apply Nat.eqb_eq in Eyx; subst y.
    destruct (Nat.eqb (find s x) x) eqn:E1.
    + apply Nat.eqb_eq in E1. symmetry; exact E1.
    + apply Nat.eqb_neq in E1. pose proof (find_le s Hle x).
      rewrite IH by lia. apply find_idem; auto.
  - rewrite (find_unfold s Hle y).
    destruct (Nat.eqb (p s y) y) eqn:E2; [reflexivity|].
    apply Nat.eqb_neq in E2. pose proof (Hle y). apply IH. lia.
Qed.

Lemma compress_one_inv : forall s x, Inv s ->
  Inv (setParent s x (find s x)).
Proof.
  intros s x [Hle Hdom]. split.
  - intros z. unfold setParent, upd; simpl. destruct (Nat.eqb z x) eqn:E.
    + apply Nat.eqb_eq in E. subst. apply find_le; auto.
    + apply Hle.
  - intros z Hz. unfold setParent, upd in *; simpl in *. destruct (Nat.eqb z x) eqn:E.
    + apply Nat.eqb_eq in E. subst. apply find_of_root; auto.
    + apply Hdom; auto.
Qed.

(* models src/transport/ConnectionMap.cpp:342-349 with its side effect: the
   whole path from x is compressed, deepest node first. *)
Fixpoint compress_f (s : uf) (fuel : nat) (x : nat) : uf :=
  match fuel with
  | O => s
  | S f =>
      if Nat.eqb (p s x) x then s
      else let s' := compress_f s f (p s x) in
           setParent s' x (find s' (p s x))
  end.

Definition compress (s : uf) (x : nat) : uf := compress_f s (S x) x.

Lemma compress_f_spec : forall n s x, Inv s ->
  Inv (compress_f s n x) /\ (forall y, find (compress_f s n x) y = find s y).
Proof.
  induction n as [|n IH]; intros s x Hinv; simpl; [split; auto|].
  destruct (Nat.eqb (p s x) x) eqn:E; [split; auto|].
  destruct (IH s (p s x) Hinv) as [Hinv' Hfind'].
  assert (Hr : find (compress_f s n (p s x)) (p s x) =
               find (compress_f s n (p s x)) x).
  { rewrite !Hfind'. destruct Hinv as [Hle _].
    rewrite (find_unfold s Hle x), E. reflexivity. }
  rewrite Hr. split.
  - apply compress_one_inv; auto.
  - intros y. rewrite compress_one_find by (destruct Hinv'; auto). apply Hfind'.
Qed.

(* PROVED: `find' with path compression keeps the invariant and changes no
   name's representative.  So every `find' the C++ performs returns what the
   pure `find' on the state returns. *)
Theorem compress_preserves : forall s x, Inv s ->
  Inv (compress s x) /\ (forall y, find (compress s x) y = find s y).
Proof. intros. apply compress_f_spec; auto. Qed.

(* ---- join ---------------------------------------------------------------- *)

(* models src/transport/ConnectionMap.cpp:351-358.  `auto ra = find(a),
   rb = find(b)' evaluates left to right (one declaration, two declarators),
   compressing a's path then b's. *)
Definition join (s : uf) (ab : nat * nat) : uf :=
  let (a, b) := ab in
  let s1 := compress s a in
  let ra := find s a in
  let s2 := compress s1 b in
  let rb := find s1 b in
  if Nat.eqb ra rb then s2
  else
    let lo := if Nat.ltb rb ra then rb else ra in   (* smaller name wins *)
    let hi := if Nat.ltb rb ra then ra else rb in
    (* parent[rb] = ra; parent.emplace(ra, ra) *)
    UF (upd (p s2) hi lo) (upd (upd (dom s2) hi true) lo true).

Lemma link_find : forall s lo hi, (forall x, p s x <= x) ->
  p s lo = lo -> p s hi = hi -> lo < hi ->
  forall y, find (UF (upd (p s) hi lo) (dom s)) y =
            if Nat.eqb (find s y) hi then lo else find s y.
Proof.
  intros s lo hi Hle Hlo Hhi Hlt.
  set (s' := UF (upd (p s) hi lo) (dom s)).
  assert (Hle' : forall x, p s' x <= x).
  { intros x. unfold s', upd; simpl. destruct (Nat.eqb x hi) eqn:E.
    - apply Nat.eqb_eq in E. lia.
    - apply Hle. }
  assert (Hp : p s' = upd (p s) hi lo) by reflexivity.
  apply strong_ind. intros y IH.
  rewrite (find_unfold s' Hle'). rewrite Hp. unfold upd.
  destruct (Nat.eqb y hi) eqn:Ey.
  - apply Nat.eqb_eq in Ey. subst y.
    rewrite (find_of_root s Hle hi Hhi), Nat.eqb_refl.
    destruct (Nat.eqb lo hi) eqn:E; [apply Nat.eqb_eq in E; lia|].
    rewrite IH by lia. rewrite (find_of_root s Hle lo Hlo).
    rewrite E. reflexivity.
  - rewrite (find_unfold s Hle y).
    destruct (Nat.eqb (p s y) y) eqn:E2.
    + rewrite Ey. reflexivity.
    + apply Nat.eqb_neq in E2. pose proof (Hle y). apply IH. lia.
Qed.

(* The effect of one join on representatives: the class whose root is the
   larger name is re-rooted at the smaller one; nothing else moves. *)
Lemma join_spec : forall s a b, Inv s ->
  Inv (join s (a, b)) /\
  let ra := find s a in let rb := find s b in
  forall y, find (join s (a, b)) y =
    if Nat.eqb ra rb then find s y
    else if Nat.eqb (find s y) (Nat.max ra rb) then Nat.min ra rb else find s y.
Proof.
  intros s a b Hinv. unfold join.
  destruct (compress_preserves s a Hinv) as [Hi1 Hf1].
  destruct (compress_preserves (compress s a) b Hi1) as [Hi2 Hf2].
  rewrite !Hf1.
  destruct (Nat.eqb (find s a) (find s b)) eqn:Eab.
  - split; auto. intros y. rewrite Hf2, Hf1. reflexivity.
  - apply Nat.eqb_neq in Eab.
    set (s2 := compress (compress s a) b).
    destruct Hinv as [Hle Hdom].
    assert (Hra : p s2 (find s a) = find s a).
    { pose proof (find_root s2 (proj1 Hi2) a) as R. unfold s2 in R |- *.
      rewrite Hf2, Hf1 in R. exact R. }
    assert (Hrb : p s2 (find s b) = find s b).
    { pose proof (find_root s2 (proj1 Hi2) b) as R. unfold s2 in R |- *.
      rewrite Hf2, Hf1 in R. exact R. }
    set (lo := if Nat.ltb (find s b) (find s a) then find s b else find s a).
    set (hi := if Nat.ltb (find s b) (find s a) then find s a else find s b).
    assert (Hlohi : lo < hi /\ lo = Nat.min (find s a) (find s b) /\
                    hi = Nat.max (find s a) (find s b)).
    { unfold lo, hi. destruct (Nat.ltb (find s b) (find s a)) eqn:L.
      - apply Nat.ltb_lt in L. lia.
      - apply Nat.ltb_ge in L. lia. }
    destruct Hlohi as [Hlt [Elo Ehi]].
    assert (Hplo : p s2 lo = lo) by (unfold lo; destruct (Nat.ltb _ _); auto).
    assert (Hphi : p s2 hi = hi) by (unfold hi; destruct (Nat.ltb _ _); auto).
    split.
    + split.
      * intros x. simpl. unfold upd. destruct (Nat.eqb x hi) eqn:E.
        -- apply Nat.eqb_eq in E. lia.
        -- apply (proj1 Hi2).
      * intros x Hx. simpl in *. unfold upd in *.
        destruct (Nat.eqb x lo) eqn:E'; [discriminate|].
        destruct (Nat.eqb x hi) eqn:E; [discriminate|].
        apply (proj2 Hi2). exact Hx.
    + intros y.
      pose proof (link_find s2 lo hi (proj1 Hi2) Hplo Hphi Hlt y) as L.
      simpl in L |- *.
      assert (Hd : find (UF (upd (p s2) hi lo) (upd (upd (dom s2) hi true) lo true)) y =
                   find (UF (upd (p s2) hi lo) (dom s2)) y)
        by (unfold find; apply find_f_p; reflexivity).
      rewrite Hd, L. unfold s2. rewrite Hf2, Hf1. rewrite <- Elo, <- Ehi. reflexivity.
Qed.

(* ---- the whole algorithm --------------------------------------------------- *)

Definition init : uf := UF (fun x => x) (fun _ => false).

(* models src/transport/ConnectionMap.cpp:471-512: every accepted equality
   from invar(), then every accepted symbol-table definition, joined in
   order.  `pairs' is that sequence. *)
Definition run (pairs : list (nat * nat)) : uf := fold_left join pairs init.

(* models src/transport/ConnectionMap.cpp:514-516: result[k] = find(k) for
   every key k of `parent'.  The `find' there compresses paths, which
   compress_preserves shows does not change any value, so each entry is the
   pure `find' on the final state. *)
Definition result (pairs : list (nat * nat)) (x : nat) : option nat :=
  let s := run pairs in if dom s x then Some (find s x) else None.

(* How every caller reads the map: Reach.cpp:35-38 and the `canonical'
   lambdas in PropertyTransport.cpp (e.g. :1158-1161). *)
Definition canonical (pairs : list (nat * nat)) (x : nat) : nat :=
  match result pairs x with Some r => r | None => x end.

Lemma Inv_init : Inv init.
Proof. split; simpl; auto. Qed.

Lemma Inv_run : forall pairs, Inv (run pairs).
Proof.
  unfold run. intros pairs. assert (forall l s, Inv s -> Inv (fold_left join l s)) as G.
  { induction l as [|[a b] l IH]; intros s H; simpl; auto.
    apply IH. apply (proj1 (join_spec s a b H)). }
  apply G, Inv_init.
Qed.

Lemma canonical_find : forall pairs x, canonical pairs x = find (run pairs) x.
Proof.
  intros. unfold canonical, result.
  destruct (dom (run pairs) x) eqn:E; [reflexivity|].
  destruct (Inv_run pairs) as [Hle Hdom].
  symmetry. apply find_of_root; auto.
Qed.

(* The equivalence the equalities generate. *)
Inductive Conn (pairs : list (nat * nat)) : nat -> nat -> Prop :=
| c_refl : forall x, Conn pairs x x
| c_edge : forall a b, In (a, b) pairs -> Conn pairs a b
| c_sym : forall x y, Conn pairs x y -> Conn pairs y x
| c_trans : forall x y z, Conn pairs x y -> Conn pairs y z -> Conn pairs x z.

Lemma Conn_mono : forall l l' x y, (forall e, In e l -> In e l') ->
  Conn l x y -> Conn l' x y.
Proof.
  intros l l' x y Hsub H. induction H.
  - apply c_refl.
  - apply c_edge. auto.
  - apply c_sym; auto.
  - eapply c_trans; eauto.
Qed.

(* The fold, generalised over an arbitrary starting point and prefix. *)
Lemma fold_spec : forall l pre s,
  Inv s ->
  (forall x y, find s x = find s y <-> Conn pre x y) ->
  (forall x y, Conn pre x y -> find s x <= y) ->
  let s' := fold_left join l s in
  (forall x y, find s' x = find s' y <-> Conn (pre ++ l) x y) /\
  (forall x y, Conn (pre ++ l) x y -> find s' x <= y).
Proof.
  induction l as [|[a b] l IH]; intros pre s Hinv Heq Hmin; simpl.
  - rewrite app_nil_r. split; auto.
  - replace (pre ++ (a, b) :: l) with ((pre ++ [(a, b)]) ++ l)
      by (rewrite <- app_assoc; reflexivity).
    destruct (join_spec s a b Hinv) as [Hinv' Hf].
    assert (Hiff : forall x y, find (join s (a, b)) x = find (join s (a, b)) y <->
                               Conn (pre ++ [(a, b)]) x y).
    { intros x y. rewrite !Hf.
      assert (Hsub : forall u v, Conn pre u v -> Conn (pre ++ [(a, b)]) u v)
        by (intros; eapply Conn_mono; [|eauto]; intros; apply in_or_app; auto).
      assert (Hab : Conn (pre ++ [(a, b)]) a b)
        by (apply c_edge, in_or_app; right; left; reflexivity).
      destruct (Nat.eqb (find s a) (find s b)) eqn:E.
      * apply Nat.eqb_eq in E. split.
        -- intros H. apply Hsub, Heq, H.
        -- intros H. (* a and b already connected, so pre ++ [(a,b)] has the same classes *)
           assert (Hab0 : Conn pre a b) by (apply Heq; exact E).
           apply Heq. clear -H Hab0.
           induction H.
           ++ apply c_refl.
           ++ apply in_app_or in H. destruct H as [H|[H|[]]].
              ** apply c_edge; auto.
              ** inversion H; subst. exact Hab0.
           ++ apply c_sym; auto.
           ++ eapply c_trans; eauto.
      * apply Nat.eqb_neq in E.
        set (ra := find s a) in *. set (rb := find s b) in *.
        (* the new classes: old ones, with the classes of a and b merged *)
        assert (Hnew : forall u, (if Nat.eqb (find s u) (Nat.max ra rb) then Nat.min ra rb else find s u)
                    = (if orb (Nat.eqb (find s u) ra) (Nat.eqb (find s u) rb) then Nat.min ra rb else find s u)).
        { intros u.
          destruct (Nat.eqb_spec (find s u) ra) as [E1|E1];
          destruct (Nat.eqb_spec (find s u) rb) as [E2|E2];
          destruct (Nat.eqb_spec (find s u) (Nat.max ra rb)) as [E3|E3];
          simpl; try reflexivity; lia. }
        rewrite !Hnew.
        assert (Hra : find s ra = ra) by (apply find_idem; destruct Hinv; auto).
        assert (Hrb : find s rb = rb) by (apply find_idem; destruct Hinv; auto).
        assert (Hlo : Nat.min ra rb <> ra -> Nat.min ra rb = rb) by lia.
        assert (Hcls : forall u, orb (Nat.eqb (find s u) ra) (Nat.eqb (find s u) rb) = true ->
                         Conn (pre ++ [(a, b)]) u a).
        { intros u Hu. apply orb_true_iff in Hu. destruct Hu as [Hu|Hu]; apply Nat.eqb_eq in Hu.
          - apply Hsub, Heq. exact Hu.
          - eapply c_trans; [apply Hsub, Heq; exact Hu|]. apply c_sym; exact Hab. }
        assert (Hmin_not_other : forall u, orb (Nat.eqb (find s u) ra) (Nat.eqb (find s u) rb) = false ->
                         find s u <> Nat.min ra rb).
        { intros u Hu Hc. apply orb_false_iff in Hu. destruct Hu as [H1 H2].
          apply Nat.eqb_neq in H1. apply Nat.eqb_neq in H2. lia. }
        split.
        -- intros H.
           destruct (orb (Nat.eqb (find s x) ra) (Nat.eqb (find s x) rb)) eqn:Ex;
           destruct (orb (Nat.eqb (find s y) ra) (Nat.eqb (find s y) rb)) eqn:Ey.
           ++ eapply c_trans; [apply Hcls; exact Ex|]. apply c_sym, Hcls. exact Ey.
           ++ exfalso. apply (Hmin_not_other y Ey). auto.
           ++ exfalso. apply (Hmin_not_other x Ex). auto.
           ++ apply Hsub, Heq. exact H.
        -- intros H.
           (* the merged relation is still respected by the new function *)
           induction H.
           ++ reflexivity.
           ++ apply in_app_or in H. destruct H as [H|[H|[]]].
              ** assert (Hc : find s a0 = find s b0) by (apply Heq, c_edge; auto).
                 rewrite Hc. reflexivity.
              ** inversion H; subst a0 b0.
                 fold ra rb. rewrite Nat.eqb_refl, orb_true_l.
                 rewrite Nat.eqb_refl, orb_true_r. reflexivity.
           ++ auto.
           ++ congruence. }
    refine (IH (pre ++ [(a, b)]) (join s (a, b)) Hinv' Hiff _).
    intros x y H. rewrite (proj2 (Hiff x y) H). rewrite Hf.
    destruct Hinv as [Hle _]. pose proof (find_le s Hle y).
    destruct (Nat.eqb (find s a) (find s b)); [lia|].
    destruct (Nat.eqb (find s y) (Nat.max (find s a) (find s b))) eqn:E2; [|lia].
    apply Nat.eqb_eq in E2. lia.
Qed.

Lemma find_init : forall z, find init z = z.
Proof. intros z. apply find_of_root; simpl; auto. Qed.

Lemma Conn_nil : forall u v, Conn [] u v -> u = v.
Proof. intros u v C. induction C; auto; [contradiction|congruence]. Qed.

Lemma run_spec : forall pairs,
  (forall x y, find (run pairs) x = find (run pairs) y <-> Conn pairs x y) /\
  (forall x y, Conn pairs x y -> find (run pairs) x <= y).
Proof.
  intros pairs.
  assert (H1 : forall u v, find init u = find init v <-> Conn [] u v).
  { intros u v. rewrite !find_init. split; intros E.
    + subst. apply c_refl.
    + apply Conn_nil. exact E. }
  assert (H2 : forall u v, Conn [] u v -> find init u <= v).
  { intros u v C. rewrite find_init. apply Conn_nil in C. lia. }
  pose proof (fold_spec pairs [] init Inv_init H1 H2) as R.
  cbv zeta in R. rewrite app_nil_l in R. exact R.
Qed.

(* PROVED (the three properties the comment at ConnectionMap.cpp:337-339 and
   the header at ConnectionMap.h:130-133 promise). *)
Theorem aliases_same_rep_iff_connected : forall pairs x y,
  canonical pairs x = canonical pairs y <-> Conn pairs x y.
Proof. intros. rewrite !canonical_find. apply run_spec. Qed.

Theorem aliases_rep_is_least : forall pairs x y,
  Conn pairs x y -> canonical pairs x <= y.
Proof. intros. rewrite canonical_find. apply run_spec. auto. Qed.

Lemma canonical_conn : forall pairs x, Conn pairs x (canonical pairs x).
Proof.
  intros. apply aliases_same_rep_iff_connected.
  rewrite !canonical_find. destruct (Inv_run pairs) as [Hle _].
  symmetry. apply find_idem. auto.
Qed.

(* PROVED: the representative map is idempotent. *)
Theorem aliases_idempotent : forall pairs x,
  canonical pairs (canonical pairs x) = canonical pairs x.
Proof.
  intros. rewrite !canonical_find. destruct (Inv_run pairs) as [Hle _].
  apply find_idem. auto.
Qed.

(* PROVED: the answer does not depend on the order (or repetition) of the
   equalities -- only on which equalities there are. *)
Theorem aliases_order_independent : forall l1 l2,
  (forall e, In e l1 <-> In e l2) ->
  forall x, canonical l1 x = canonical l2 x.
Proof.
  intros l1 l2 Hset x.
  assert (C1 : Conn l2 x (canonical l1 x))
    by (eapply Conn_mono; [|apply canonical_conn]; intros e; apply Hset).
  assert (C2 : Conn l1 x (canonical l2 x))
    by (eapply Conn_mono; [|apply canonical_conn]; intros e; apply Hset).
  pose proof (aliases_rep_is_least l2 _ _ C1).
  pose proof (aliases_rep_is_least l1 _ _ C2).
  lia.
Qed.

(* ---- which names are keys of the map --------------------------------------- *)

(* aliasClasses (PropertyTransport.cpp:2355-2359) builds each class from the
   KEYS of this map, and sequentialReach seeds from those classes
   (PropertyTransport.cpp:2172-2175).  A member missing from the keys would be
   a member missing from its class. *)
Definition nonSingleton (s : uf) (x : nat) : Prop :=
  exists y, y <> x /\ find s y = find s x.

Lemma dom_compress_f : forall n t z, dom (compress_f t n z) = dom t.
Proof.
  induction n as [|n IH]; intros t z; simpl; [reflexivity|].
  destruct (Nat.eqb (p t z) z); [reflexivity|]. simpl. apply IH.
Qed.

Lemma dom_join : forall s a b x, Inv s ->
  dom (join s (a, b)) x =
    if Nat.eqb (find s a) (find s b) then dom s x
    else orb (dom s x) (orb (Nat.eqb x (Nat.max (find s a) (find s b)))
                            (Nat.eqb x (Nat.min (find s a) (find s b)))).
Proof.
  intros s a b x Hinv. unfold join.
  destruct (compress_preserves s a Hinv) as [_ Hf1].
  rewrite Hf1.
  destruct (Nat.eqb (find s a) (find s b)) eqn:E.
  - unfold compress. rewrite !dom_compress_f. reflexivity.
  - simpl. unfold upd, compress. rewrite !dom_compress_f.
    apply Nat.eqb_neq in E.
    destruct (Nat.ltb_spec (find s b) (find s a)) as [L|L].
    + replace (Nat.max (find s a) (find s b)) with (find s a) by lia.
      replace (Nat.min (find s a) (find s b)) with (find s b) by lia.
      destruct (Nat.eqb x (find s b)), (Nat.eqb x (find s a)), (dom s x); reflexivity.
    + replace (Nat.max (find s a) (find s b)) with (find s b) by lia.
      replace (Nat.min (find s a) (find s b)) with (find s a) by lia.
      destruct (Nat.eqb x (find s b)), (Nat.eqb x (find s a)), (dom s x); reflexivity.
Qed.

Lemma dom_nonSingleton : forall l s,
  Inv s -> (forall x, dom s x = true <-> nonSingleton s x) ->
  forall x, dom (fold_left join l s) x = true <-> nonSingleton (fold_left join l s) x.
Proof.
  induction l as [|[a b] l IH]; intros s Hinv Hd; simpl; auto.
  destruct (join_spec s a b Hinv) as [Hinv' Hf].
  refine (IH (join s (a, b)) Hinv' _). intros x.
  unfold nonSingleton.
  (* rewrite find after the join everywhere *)
  rewrite (dom_join s a b x Hinv).
  setoid_rewrite Hf.
  destruct Hinv as [Hle _].
  set (ra := find s a) in *. set (rb := find s b) in *.
  assert (Hra : find s ra = ra) by (apply find_idem; auto).
  assert (Hrb : find s rb = rb) by (apply find_idem; auto).
  destruct (Nat.eqb ra rb) eqn:E.
  - apply Hd.
  - apply Nat.eqb_neq in E.
    set (hi := Nat.max ra rb). set (lo := Nat.min ra rb).
    assert (Hhl : hi <> lo /\ ((hi = ra /\ lo = rb) \/ (hi = rb /\ lo = ra))) by (unfold hi, lo; lia).
    assert (Hfhi : find s hi = hi) by (destruct Hhl as [_ [[-> _]|[-> _]]]; auto).
    assert (Hflo : find s lo = lo) by (destruct Hhl as [_ [[_ ->]|[_ ->]]]; auto).
    split.
    + intros H. apply orb_true_iff in H. destruct H as [H|H].
      * apply Hd in H. destruct H as [y [Hy Heq]]. exists y. split; auto. rewrite Heq. reflexivity.
      * apply orb_true_iff in H. destruct H as [H|H]; apply Nat.eqb_eq in H; subst x.
        -- exists lo. split; [lia|]. rewrite Hflo, Hfhi, Nat.eqb_refl.
           destruct (Nat.eqb lo hi) eqn:X; [apply Nat.eqb_eq in X; lia|reflexivity].
        -- exists hi. split; [lia|]. rewrite Hflo, Hfhi, Nat.eqb_refl.
           destruct (Nat.eqb lo hi) eqn:X; [apply Nat.eqb_eq in X; lia|reflexivity].
    + intros [y [Hy Heq]].
      apply orb_true_iff.
      destruct (Nat.eqb (find s y) hi) eqn:Ey; destruct (Nat.eqb (find s x) hi) eqn:Ex.
      * left. apply Hd. exists y. split; auto. apply Nat.eqb_eq in Ey, Ex. congruence.
      * (* find x = lo *)
        destruct (Nat.eqb x lo) eqn:Xl.
        -- right. apply orb_true_iff. right. reflexivity.
        -- left. apply Hd. exists lo. apply Nat.eqb_neq in Xl. split; [lia|]. rewrite Hflo. exact Heq.
      * destruct (Nat.eqb x hi) eqn:Xh.
        -- right. apply orb_true_iff. left. first [exact Xh | reflexivity].
        -- left. apply Hd. exists hi. apply Nat.eqb_neq in Xh. split; [lia|].
           rewrite Hfhi. apply Nat.eqb_eq in Ex. congruence.
      * left. apply Hd. exists y. split; auto.
Qed.

(* PROVED: a name is a key of the result map exactly when it is connected to
   some OTHER name.  Every member of every non-trivial class is present, so
   aliasClasses sees whole classes; a name joined only to itself is absent,
   and `canonical' maps it to itself. *)
Theorem aliases_keys_are_nontrivial : forall pairs x,
  result pairs x <> None <-> exists y, y <> x /\ Conn pairs x y.
Proof.
  intros pairs x. unfold result.
  assert (Hd := dom_nonSingleton pairs init Inv_init).
  assert (Hbase : forall x, dom init x = true <-> nonSingleton init x).
  { intros z. simpl. split; [discriminate|]. intros [y [Hy Heq]].
    rewrite !find_init in Heq. congruence. }
  specialize (Hd Hbase x). fold (run pairs) in Hd.
  destruct (dom (run pairs) x) eqn:E.
  - split; [intros _|intros _; discriminate].
    destruct (proj1 Hd eq_refl) as [y [Hy Heq]]. exists y. split; auto.
    apply aliases_same_rep_iff_connected. rewrite !canonical_find. auto.
  - split; [intros H; congruence|]. intros [y [Hy C]].
    exfalso. assert (nonSingleton (run pairs) x) as N.
    { exists y. split; auto. rewrite <- !canonical_find.
      symmetry. apply aliases_same_rep_iff_connected. exact C. }
    apply Hd in N. discriminate.
Qed.

(* A chain and a self-loop, by computation: 5=3, 3=9, 4=4.  Representatives
   are the least names; 4 is not a key. *)
Example aliases_example :
  map (result [(5,3); (3,9); (4,4)]) [3;4;5;9] = [Some 3; None; Some 3; Some 3].
Proof. vm_compute. reflexivity. Qed.

(* ---- the tiling check in as_symbol (ConnectionMap.cpp:416-459) ------------- *)

Local Open Scope Z_scope.

(* Parts are (index, width), most significant first, all slices of one
   signal.  Widths are nat (verilog_bits is a size).  The check: *)
(* models src/transport/ConnectionMap.cpp:450-458 *)
Fixpoint tiles (expected : Z) (parts : list (Z * nat)) : option Z :=
  match parts with
  | [] => Some expected
  | (i, w) :: rest =>
      if Z.eqb (i + Z.of_nat w - 1) expected then tiles (i - 1) rest else None
  end.

(* models src/transport/ConnectionMap.cpp:396-397, 439, 450-459 *)
Definition tileCheck (whole : nat) (parts : list (Z * nat)) : bool :=
  match parts with
  | [] => false
  | _ => forallb (fun '(i, _) => Z.leb 0 i) parts &&
         match tiles (Z.of_nat whole - 1) parts with
         | Some e => Z.eqb e (-1)
         | None => false
         end
  end.

Definition rngZ (lo : Z) (n : nat) : list Z := map (fun k => lo + Z.of_nat k)%Z (seq 0 n).

Lemma map_seq_shift : forall (f : nat -> Z) m n,
  map f (seq n m) = map (fun k => f (n + k)%nat) (seq 0 m).
Proof.
  intros f m. revert f. induction m as [|m IH]; intros f n; [reflexivity|].
  simpl. rewrite Nat.add_0_r. f_equal.
  rewrite (IH f (S n)), (IH (fun k => f (n + k)%nat) 1%nat).
  apply map_ext. intros k. f_equal. lia.
Qed.

Lemma rngZ_app : forall lo n m, rngZ lo n ++ rngZ (lo + Z.of_nat n) m = rngZ lo (n + m).
Proof.
  intros. unfold rngZ. rewrite seq_app, map_app. f_equal.
  simpl. rewrite (map_seq_shift (fun k => (lo + Z.of_nat k)%Z) m n).
  apply map_ext. intros k. lia.
Qed.

Lemma tiles_bits : forall parts e f, tiles e parts = Some f ->
  concat (map (fun '(i, w) => rngZ i w) (rev parts)) = rngZ (f + 1) (Z.to_nat (e - f)) /\ f <= e.
Proof.
  induction parts as [|[i w] rest IH]; intros e f H; simpl in H.
  - inversion H; subst. replace (f - f)%Z with 0%Z by lia. simpl. split; [reflexivity|lia].
  - destruct (Z.eqb (i + Z.of_nat w - 1) e) eqn:E; [|discriminate].
    apply Z.eqb_eq in E.
    destruct (IH _ _ H) as [Hb Hle].
    simpl rev. rewrite map_app, concat_app, Hb. simpl. rewrite app_nil_r.
    split; [|lia].
    set (n := Z.to_nat (i - 1 - f)) in *.
    assert (Hi : i = f + 1 + Z.of_nat n) by (unfold n; lia).
    rewrite Hi. rewrite rngZ_app. f_equal. unfold n. lia.
Qed.

(* PROVED: when the check accepts, the parts, read back least significant
   first, are bits 0 .. whole-1 of the signal, each exactly once and in
   order -- the aggregate IS the signal. *)
Theorem tileCheck_sound : forall whole parts,
  tileCheck whole parts = true ->
  concat (map (fun '(i, w) => rngZ i w) (rev parts)) = rngZ 0 whole.
Proof.
  intros whole parts H. unfold tileCheck in H.
  destruct parts as [|pt rest]; [discriminate|].
  apply andb_true_iff in H as [_ H].
  destruct (tiles (Z.of_nat whole - 1) (pt :: rest)) as [f|] eqn:T; [|discriminate].
  apply Z.eqb_eq in H. subst f.
  destruct (tiles_bits _ _ _ T) as [Hb _]. rewrite Hb. f_equal; lia.
Qed.

(* The swapped-halves case the comment at ConnectionMap.cpp:403-411 warns
   about, {instr[3:0], instr[7:4]}, is refused; the in-order one accepted. *)
Example tileCheck_swapped : tileCheck 8 [(0, 4%nat); (4, 4%nat)] = false.
Proof. reflexivity. Qed.
Example tileCheck_in_order : tileCheck 8 [(4, 4%nat); (0, 4%nat)] = true.
Proof. reflexivity. Qed.
