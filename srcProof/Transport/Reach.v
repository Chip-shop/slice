(* Model of src/lowering/SignalReachability.cpp `reach' (lines 30-131).

   Abstractions:
   - names (irep_idt) are nat; `canonical' (Reach.cpp:35-38) is an input
     function nat -> nat (Aliases.v models where it comes from);
   - the boundary signals (Reach.cpp:57-73) are an input list, already in
     sorted_symbol_names order and already filtered to the boundary's ports;
     the `member' string a boundary signal is reported under is the name
     itself;
   - an edge is its instance id, its hierarchy depth, and its bindings as
     (kind, parentSymbols(), port).  The prefix filter at Reach.cpp:95-96
     is assumed already applied: every edge given is below the boundary;
   - std::sort by depth (Reach.cpp:86-89) is NOT stable, so the order of
     equal-depth edges is unspecified.  The model takes the edge list in the
     order the loop visits it, and the theorems quantify over (or exhibit)
     orders that are sorted by depth;
   - std::set<irep_idt> / std::map<irep_idt, std::string> are lists with
     membership by Nat.eqb; std::map::emplace keeps the first value. *)

From Stdlib Require Import List Arith Lia Bool.
Import ListNotations.

Inductive kind := Whole | Partial | Constant | Computed.

Record bind := Bind { bkind : kind; bsyms : list nat; bport : nat }.
Record edge := Edge { inst : nat; edepth : nat; binds : list bind }.

Definition mem (x : nat) (l : list nat) : bool := existsb (Nat.eqb x) l.

Fixpoint lookup (k : nat) (m : list (nat * nat)) : option nat :=
  match m with
  | [] => None
  | (k', v) :: rest => if Nat.eqb k k' then Some v else lookup k rest
  end.

(* std::map::emplace: no effect when the key is present. *)
Definition emplace (k v : nat) (m : list (nat * nat)) : list (nat * nat) :=
  match lookup k m with Some _ => m | None => m ++ [(k, v)] end.

Record st := St { frontier : list nat; origin : list (nat * nat) }.

(* models src/lowering/SignalReachability.cpp:57-73 *)
Definition initState (canon : nat -> nat) (boundary : list nat) : st :=
  fold_left (fun s b => St (canon b :: frontier s) (emplace (canon b) b (origin s)))
            boundary (St [] []).

(* One binding of the inner loop, Reach.cpp:100-117.  Returns the new state
   and the boundary name it brought, if any. *)
(* models src/lowering/SignalReachability.cpp:101-116 *)
Definition stepBind (canon : nat -> nat) (s : st) (b : bind) : st * option nat :=
  match bkind b, bsyms b with
  | Whole, [sym] =>
      let par := canon sym in
      if mem par (frontier s) then
        let port := canon (bport b) in
        let fr := port :: frontier s in
        match lookup par (origin s) with
        | Some o => (St fr (emplace port o (origin s)), Some o)
        | None => (St fr (origin s), None)
        end
      else (s, None)
  | _, _ => (s, None)
  end.

Fixpoint stepBinds canon (s : st) (bs : list bind) : st * list nat :=
  match bs with
  | [] => (s, [])
  | b :: rest =>
      let (s1, o) := stepBind canon s b in
      let (s2, os) := stepBinds canon s1 rest in
      (s2, match o with Some x => x :: os | None => os end)
  end.

(* models src/lowering/SignalReachability.cpp:94-128: the instance and the (set of)
   boundary names arriving there, for every edge where that set is
   non-empty. *)
Fixpoint walk canon (s : st) (es : list edge) : list (nat * list nat) :=
  match es with
  | [] => []
  | e :: rest =>
      let (s1, arrived) := stepBinds canon s (binds e) in
      match arrived with [] => [] | _ => [(inst e, arrived)] end ++ walk canon s1 rest
  end.

Definition reach canon boundary es : list (nat * list nat) :=
  walk canon (initState canon boundary) es.

Definition reported canon boundary es (i : nat) : Prop :=
  exists from, In (i, from) (reach canon boundary es).

(* What the header promises to bound (Reach.h:3-8): the classes reachable
   from the boundary by whole bindings and renames ... *)
Inductive Holds (canon : nat -> nat) (boundary : list nat) (es : list edge) : nat -> Prop :=
| h_boundary : forall b, In b boundary -> Holds canon boundary es (canon b)
| h_whole : forall e b sym, In e es -> In b (binds e) -> bkind b = Whole ->
    bsyms b = [sym] -> Holds canon boundary es (canon sym) ->
    Holds canon boundary es (canon (bport b)).

(* ... and the instances they arrive at. *)
Definition Reachable canon boundary es (i : nat) : Prop :=
  exists e b sym, In e es /\ inst e = i /\ In b (binds e) /\ bkind b = Whole /\
                  bsyms b = [sym] /\ Holds canon boundary es (canon sym).

Definition sortedByDepth (es : list edge) : Prop :=
  forall i j e1 e2, i < j -> nth_error es i = Some e1 -> nth_error es j = Some e2 ->
                    edepth e1 <= edepth e2.

(* ---- soundness: what is reported is reachable (any order) ---------------- *)

Definition FrontierOK canon boundary es (s : st) : Prop :=
  forall x, In x (frontier s) -> Holds canon boundary es x.

Lemma mem_In : forall x l, mem x l = true <-> In x l.
Proof.
  intros x l. unfold mem. rewrite existsb_exists. split.
  - intros [y [Hy E]]. apply Nat.eqb_eq in E. subst. auto.
  - intros H. exists x. rewrite Nat.eqb_refl. auto.
Qed.

Lemma init_ok : forall canon boundary es,
  FrontierOK canon boundary es (initState canon boundary).
Proof.
  intros canon boundary es. unfold initState.
  assert (G : forall l s, (forall b, In b l -> In b boundary) ->
            FrontierOK canon boundary es s ->
            FrontierOK canon boundary es
              (fold_left (fun s b => St (canon b :: frontier s) (emplace (canon b) b (origin s))) l s)).
  { induction l as [|b l IH]; intros s Hsub Hok; simpl; auto.
    apply IH; [intros; apply Hsub; simpl; auto|].
    intros x [Hx|Hx]; simpl in *.
    - subst. apply h_boundary. apply Hsub. simpl; auto.
    - apply Hok; auto. }
  apply G; auto. intros x [].
Qed.

Lemma stepBind_ok : forall canon boundary es e s b,
  In e es -> In b (binds e) ->
  FrontierOK canon boundary es s ->
  FrontierOK canon boundary es (fst (stepBind canon s b)) /\
  (snd (stepBind canon s b) <> None ->
     Holds canon boundary es (canon (hd 0 (bsyms b))) /\ bkind b = Whole /\
     exists sym, bsyms b = [sym]).
Proof.
  intros canon boundary es e s [k syms port] He Hb Hok.
  unfold stepBind; simpl.
  destruct k; try (split; [auto|simpl; congruence]).
  destruct syms as [|sym [|s2 rest]]; try (split; [auto|simpl; congruence]).
  destruct (mem (canon sym) (frontier s)) eqn:M; [|split; [auto|simpl; congruence]].
  apply mem_In in M.
  assert (Hport : Holds canon boundary es (canon port)).
  { apply (h_whole canon boundary es e (Bind Whole [sym] port) sym He Hb eq_refl eq_refl).
    apply Hok. exact M. }
  destruct (lookup (canon sym) (origin s)); simpl.
  - split.
    + intros x [Hx|Hx]; [subst; exact Hport|apply Hok; auto].
    + intros _. split; [apply Hok; auto|split; [reflexivity|eauto]].
  - split.
    + intros x [Hx|Hx]; [subst; exact Hport|apply Hok; auto].
    + congruence.
Qed.

Lemma stepBinds_ok : forall canon boundary es e bs s,
  In e es -> (forall b, In b bs -> In b (binds e)) ->
  FrontierOK canon boundary es s ->
  FrontierOK canon boundary es (fst (stepBinds canon s bs)) /\
  (fst (stepBinds canon s bs) = fst (stepBinds canon s bs)) /\
  (snd (stepBinds canon s bs) <> [] -> Reachable canon boundary es (inst e)).
Proof.
  intros canon boundary es e bs. induction bs as [|b bs IH]; intros s He Hsub Hok.
  - simpl. split; auto. split; auto. congruence.
  - simpl.
    destruct (stepBind_ok canon boundary es e s b He (Hsub b (or_introl eq_refl)) Hok) as [Hok1 Hfire].
    destruct (stepBind canon s b) as [s1 o] eqn:E1. simpl in Hok1, Hfire.
    destruct (IH s1 He (fun x Hx => Hsub x (or_intror Hx)) Hok1) as [Hok2 [_ Hreach]].
    destruct (stepBinds canon s1 bs) as [s2 os] eqn:E2. simpl in *.
    split; auto. split; auto.
    intros Hne. destruct o as [x|].
    + destruct (Hfire ltac:(congruence)) as [Hh [Hk [sym Hs]]].
      exists e, b, sym. rewrite Hs in Hh. simpl in Hh.
      repeat split; auto.
    + apply Hreach. exact Hne.
Qed.

(* PROVED: every instance `reach' lists is reachable by whole bindings and
   renames, whatever order the edges come in. *)
Theorem reach_sound : forall canon boundary es i,
  reported canon boundary es i -> Reachable canon boundary es i.
Proof.
  intros canon boundary es i [from Hin]. unfold reach in Hin.
  assert (G : forall l s, (forall e, In e l -> In e es) ->
            FrontierOK canon boundary es s ->
            In (i, from) (walk canon s l) -> Reachable canon boundary es i).
  { induction l as [|e l IH]; intros s Hsub Hok H; simpl in H; [contradiction|].
    destruct (stepBinds_ok canon boundary es e (binds e) s (Hsub e (or_introl eq_refl))
                (fun b Hb => Hb) Hok) as [Hok1 [_ Hr]].
    destruct (stepBinds canon s (binds e)) as [s1 arrived] eqn:E. simpl in *.
    apply in_app_or in H. destruct H as [H|H].
    - destruct arrived as [|x xs]; [contradiction|].
      destruct H as [H|[]]. inversion H; subst. apply Hr. congruence.
    - eapply IH; eauto. }
  eapply G; eauto. apply init_ok.
Qed.

(* ---- the upper bound fails: a reachable instance can be left out --------- *)

(* BUG.  Two siblings at depth 1, a_recv sorting before z_send:

     module snd(input logic [3:0] p); endmodule
     module rcv(input logic [3:0] q); endmodule
     module top(input logic [7:0] in);
       snd z_send(.p(in));
       rcv a_recv(.q(z_send.p));
     endmodule

   `veval sigma' gives  a_recv:  q <- top.z_send.p  [whole]
                        z_send:  p <- cast(top.in, unsignedbv[4])  [whole]
   The cast changes the width, so signalAliases does not join p with `in';
   it does join a_recv.q with z_send.p.  Names: in = 1, z_send.p = 2,
   a_recv.q = 3 (class representative 2), instance a_recv = 10,
   z_send = 20.  `veval reach --top top' reports only z_send; renaming the
   instances so the receiver sorts last reports both.  *)
Definition canonEx (x : nat) : nat := if Nat.eqb x 3 then 2 else x.
Definition a_recv : edge := Edge 10 1 [Bind Whole [2] 3].
Definition z_send : edge := Edge 20 1 [Bind Whole [1] 2].

Lemma ex_sorted : sortedByDepth [a_recv; z_send].
Proof.
  intros i j e1 e2 Hij H1 H2.
  destruct i as [|[|i]], j as [|[|j]]; simpl in H1, H2; try discriminate; try lia;
    try (destruct i; discriminate); try (destruct j; discriminate);
    injection H1 as <-; injection H2 as <-; simpl; lia.
Qed.

Theorem reach_misses_reachable :
  sortedByDepth [a_recv; z_send] /\
  Reachable canonEx [1] [a_recv; z_send] 10 /\
  ~ reported canonEx [1] [a_recv; z_send] 10.
Proof.
  split; [apply ex_sorted|]. split.
  - exists a_recv, (Bind Whole [2] 3), 2. repeat split; simpl; auto.
    change 2 with (canonEx 2).
    apply (h_whole canonEx [1] [a_recv; z_send] z_send (Bind Whole [1] 2) 1);
      simpl; auto.
    change 1 with (canonEx 1). apply h_boundary. simpl; auto.
  - intros [from H]. vm_compute in H. destruct H as [H|[]]. discriminate.
Qed.

(* The other depth-sorted order of the same two edges reports it: the
   answer depends on instance names. *)
Theorem reach_order_dependent :
  sortedByDepth [z_send; a_recv] /\
  reach canonEx [1] [a_recv; z_send] = [(20, [1])] /\
  reach canonEx [1] [z_send; a_recv] = [(20, [1]); (10, [1])].
Proof.
  split; [|split; reflexivity].
  intros i j e1 e2 Hij H1 H2.
  destruct i as [|[|i]], j as [|[|j]]; simpl in H1, H2; try discriminate; try lia;
    try (destruct i; discriminate); try (destruct j; discriminate);
    injection H1 as <-; injection H2 as <-; simpl; lia.
Qed.

(* ---- when the bound does hold ------------------------------------------- *)

(* If every Whole binding is also a rename (its port and its one parent
   symbol are in the same alias class) the frontier never changes, and the
   one pass is exact and order-independent.  That is the case whenever the
   binding equality `port == parent' passes `as_symbol'/`same_width' in
   signalAliases -- i.e. whenever no width-changing cast sits between them. *)
Definition WholeIsAlias (canon : nat -> nat) (es : list edge) : Prop :=
  forall e b sym, In e es -> In b (binds e) -> bkind b = Whole -> bsyms b = [sym] ->
                  canon (bport b) = canon sym.

Lemma holds_alias : forall canon boundary es x,
  WholeIsAlias canon es -> Holds canon boundary es x ->
  exists b, In b boundary /\ x = canon b.
Proof.
  intros canon boundary es x Hw H. induction H.
  - eauto.
  - rewrite (Hw e b sym H H0 H1 H2). exact IHHolds.
Qed.

Lemma init_frontier : forall canon boundary x,
  In x (frontier (initState canon boundary)) <-> exists b, In b boundary /\ x = canon b.
Proof.
  intros canon boundary x. unfold initState.
  assert (G : forall l s, In x (frontier
              (fold_left (fun s b => St (canon b :: frontier s) (emplace (canon b) b (origin s))) l s))
              <-> In x (frontier s) \/ exists b, In b l /\ x = canon b).
  { induction l as [|b l IH]; intros s; simpl.
    - split; [auto|]. intros [H|[b [[] _]]]. auto.
    - rewrite IH. simpl. split.
      + intros [[H|H]|[b' [Hb' E]]]; [right; exists b; auto|left; auto|right; eauto].
      + intros [H|[b' [[Hb'|Hb'] E]]]; [left; right; auto|left; left; subst; auto|right; eauto]. }
  rewrite G. simpl. split; [intros [[]|H]; auto|auto].
Qed.

Lemma lookup_snoc_self : forall m k v, lookup k (m ++ [(k, v)]) <> None.
Proof.
  induction m as [|[k' v'] m IHm]; intros k v; simpl.
  - rewrite Nat.eqb_refl. congruence.
  - destruct (Nat.eqb k k'); [congruence|apply IHm].
Qed.

Lemma lookup_snoc_keep : forall m k k2 v, lookup k m <> None -> lookup k (m ++ [(k2, v)]) <> None.
Proof.
  induction m as [|[k' v'] m IHm]; intros k k2 v Hl; simpl in *; [congruence|].
  destruct (Nat.eqb k k'); [congruence|apply IHm; auto].
Qed.

Lemma emplace_keep : forall z k v m, lookup z m <> None -> lookup z (emplace k v m) <> None.
Proof.
  intros z k v m H. unfold emplace. destruct (lookup k m); auto. apply lookup_snoc_keep. auto.
Qed.

(* PROVED: under WholeIsAlias, an instance is reported exactly when it is
   reachable, in every order. *)
Theorem reach_exact_when_whole_is_alias : forall canon boundary es i,
  WholeIsAlias canon es ->
  (* every boundary class has an origin -- true of initState *)
  (reported canon boundary es i <-> Reachable canon boundary es i).
Proof.
  intros canon boundary es i Hw. split; [apply reach_sound|].
  intros [e [b [sym [He [Hi [Hb [Hk [Hsy Hh]]]]]]]].
  destruct (holds_alias canon boundary es _ Hw Hh) as [b0 [Hb0 Ecanon]].
  unfold reported, reach.
  (* Invariant: the frontier is exactly the boundary classes, and each of
     them has an origin. *)
  set (Inv := fun s : st =>
          (forall x, In x (frontier s) <-> exists b, In b boundary /\ x = canon b) /\
          (forall x, In x (frontier s) -> lookup x (origin s) <> None)).
  assert (Hinit : Inv (initState canon boundary)).
  { split; [apply init_frontier|].
    intros x Hx. unfold initState in *.
    assert (G : forall l s, (In x (frontier s) -> lookup x (origin s) <> None) ->
       In x (frontier (fold_left (fun s b => St (canon b :: frontier s) (emplace (canon b) b (origin s))) l s)) ->
       lookup x (origin (fold_left (fun s b => St (canon b :: frontier s) (emplace (canon b) b (origin s))) l s)) <> None).
    { induction l as [|c l IH]; intros s Hs H; simpl in *; auto.
      apply IH; auto. simpl. intros [E|E].
      - subst. unfold emplace. destruct (lookup (canon c) (origin s)) eqn:L; [congruence|].
        apply lookup_snoc_self.
      - unfold emplace. destruct (lookup (canon c) (origin s)) eqn:L; [apply Hs; auto|].
        apply lookup_snoc_keep. apply Hs. auto. }
    apply (G boundary (St [] [])); simpl; auto. }
  (* stepping a binding of an edge in es keeps the invariant *)
  assert (Hstep : forall s c, (exists e', In e' es /\ In c (binds e')) ->
            Inv s -> Inv (fst (stepBind canon s c))).
  { intros s [k syms port] [e' [He' Hc]] [Hf Ho]. unfold stepBind. simpl.
    destruct k; simpl; try (split; auto; fail).
    destruct syms as [|x [|y rest]]; simpl; try (split; auto; fail).
    destruct (mem (canon x) (frontier s)) eqn:M; simpl; [|split; auto].
    apply mem_In in M.
    pose proof (Hw e' (Bind Whole [x] port) x He' Hc eq_refl eq_refl) as Ep.
    simpl in Ep.
    assert (Hfr : forall z, In z (canon port :: frontier s) <->
                             exists b, In b boundary /\ z = canon b).
    { intros z. rewrite <- Hf. simpl. split; [intros [E|E]; [subst; rewrite Ep; auto|auto]|auto]. }
    destruct (lookup (canon x) (origin s)) eqn:L; simpl.
    - split; [exact Hfr|].
      intros z [E|E].
      + subst z. apply emplace_keep. rewrite Ep, L. congruence.
      + apply emplace_keep. apply Ho. exact E.
    - exfalso. apply (Ho (canon x)); auto. }
  assert (Hsteps : forall bs s, (forall c, In c bs -> exists e', In e' es /\ In c (binds e')) ->
            Inv s -> Inv (fst (stepBinds canon s bs))).
  { induction bs as [|c bs IH]; intros s Hbs Hs; simpl; auto.
    pose proof (Hstep s c (Hbs c (or_introl eq_refl)) Hs) as H1.
    destruct (stepBind canon s c) as [s1 o]. simpl in H1.
    pose proof (IH s1 (fun c' Hc' => Hbs c' (or_intror Hc')) H1) as H2.
    destruct (stepBinds canon s1 bs) as [s2 os]. exact H2. }
  (* the edge e fires: binding b's parent class is in the frontier *)
  assert (Hfire : forall bs s, In b bs ->
            (forall c, In c bs -> exists e', In e' es /\ In c (binds e')) ->
            Inv s -> snd (stepBinds canon s bs) <> []).
  { induction bs as [|c bs IH]; intros s Hin Hbs Hs; [contradiction|].
    simpl. destruct Hin as [Hin|Hin].
    - subst c. unfold stepBind at 1. rewrite Hk, Hsy.
      assert (M : mem (canon sym) (frontier s) = true)
        by (apply mem_In, (proj1 Hs); eauto).
      rewrite M.
      destruct (lookup (canon sym) (origin s)) eqn:L.
      + destruct (stepBinds canon _ bs). simpl. congruence.
      + exfalso. apply (proj2 Hs (canon sym)); auto. apply mem_In. exact M.
    - pose proof (Hstep s c (Hbs c (or_introl eq_refl)) Hs) as H1.
      pose proof (IH (fst (stepBind canon s c)) Hin (fun c' Hc' => Hbs c' (or_intror Hc')) H1) as H2.
      destruct (stepBind canon s c) as [s1 o]. simpl in H2.
      destruct (stepBinds canon s1 bs) as [s2 os]. simpl in *.
      destruct o; [congruence|exact H2]. }
  assert (G : forall l s, In e l -> (forall e', In e' l -> In e' es) -> Inv s ->
            exists from, In (inst e, from) (walk canon s l)).
  { induction l as [|e1 l IH]; intros s Hin Hsub Hs; [contradiction|].
    simpl.
    pose proof (Hsteps (binds e1) s (fun c Hc => ex_intro _ e1 (conj (Hsub e1 (or_introl eq_refl)) Hc)) Hs) as Hs1.
    destruct Hin as [Hin|Hin].
    - subst e1.
      pose proof (Hfire (binds e) s Hb (fun c Hc => ex_intro _ e (conj He Hc)) Hs) as F.
      destruct (stepBinds canon s (binds e)) as [s1 arrived]. simpl in F.
      destruct arrived as [|x xs]; [congruence|].
      exists (x :: xs). simpl. auto.
    - destruct (stepBinds canon s (binds e1)) as [s1 arrived] eqn:E1. simpl in Hs1.
      destruct (IH s1 Hin (fun e' H => Hsub e' (or_intror H)) Hs1) as [from Hf].
      exists from. apply in_or_app. right. exact Hf. }
  subst i. apply (G es (initState canon boundary) He (fun _ H => H) Hinit).
Qed.

(* ---- the `from' list -------------------------------------------------- *)

(* BUG.  Reach.h:34-37 says `from' is the boundary signals that arrive at
   the instance and "one that mentions anything else does not" travel there.
   origin.emplace (Reach.cpp:71) keeps ONE boundary name per alias class,
   so a second boundary name in the same class is never listed although a
   property over it is carried (transport looks names up by class).

   Concrete: module top(input [3:0] a, output [3:0] b); assign b = a;
   kid u(.q(a)); -- `veval reach --top top --to top.u' prints only `a'.
   Names: a = 1, b = 2 (class representative 1), u.q = 3 (class 1),
   instance u = 10. *)
Definition canonAB (x : nat) : nat := if Nat.eqb x 2 then 1 else if Nat.eqb x 3 then 1 else x.

Theorem reach_from_omits_alias :
  reach canonAB [1; 2] [Edge 10 1 [Bind Whole [1] 3]] = [(10, [1])] /\
  canonAB 2 = canonAB 1.
Proof. split; reflexivity. Qed.
