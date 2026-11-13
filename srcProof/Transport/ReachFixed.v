(* Model of the repaired src/lowering/SignalReachability.cpp `reach' (2026-10-26): the
   walk over whole bindings runs to a fixed point with a work list, and each
   signal keeps EVERY boundary name of its alias class.  Reach.v models the
   code before the repair (one pass in depth order, one name per class) and
   keeps the counterexamples that motivated it.

   Abstractions:
   - names (irep_idt) are nat; `canonical' is an input function nat -> nat;
     a boundary port's identifier and the `member' string it is reported
     under are the same nat;
   - `uses' (Reach.cpp:96-108) is an input list of (canonical parent
     symbol, edge, canonical port) triples, one per Whole binding with one
     parent symbol of an edge below the boundary; edges are named by nat;
   - std::set / std::map values are lists with membership by Nat.eqb; maps
     are functions nat -> list nat (absent key = empty);
   - the initial work list is the frontier in some order (std::set order in
     the C++; nothing below depends on it).

   Proved: the walk always stops (with an explicit fuel bound), and when it
   stops, `origin[x]' is exactly the set of boundary names b such that x is
   reachable from b, and `arrived[e]' is exactly the set of boundary names
   that reach some whole parent symbol of e.  Hence the report is
   independent of the order of edges, of uses, and of the boundary. *)

From Stdlib Require Import List Arith Lia Bool.
Import ListNotations.

Record use := Use { u_par : nat; u_edge : nat; u_port : nat }.

Definition mem (x : nat) (l : list nat) : bool := existsb (Nat.eqb x) l.

Lemma mem_In : forall x l, mem x l = true <-> In x l.
Proof.
  intros x l. unfold mem. rewrite existsb_exists. split.
  - intros [y [H E]]. apply Nat.eqb_eq in E. subst. exact H.
  - intros H. exists x. split; [exact H | apply Nat.eqb_refl].
Qed.

Lemma mem_false : forall x l, mem x l = false <-> ~ In x l.
Proof.
  intros x l. split.
  - intros M H. apply mem_In in H. congruence.
  - intros H. destruct (mem x l) eqn:M; [|reflexivity].
    exfalso. apply H. apply mem_In. exact M.
Qed.

(* std::set::insert of a range *)
Definition union (a b : list nat) : list nat := a ++ filter (fun z => negb (mem z a)) b.

Lemma union_In : forall z a b, In z (union a b) <-> In z a \/ In z b.
Proof.
  intros z a b. unfold union. rewrite in_app_iff, filter_In. split.
  - intros [H|[H _]]; auto.
  - intros [H|H]; [auto|]. destruct (mem z a) eqn:M.
    + left. apply mem_In. exact M.
    + right. split; [exact H|]. reflexivity.
Qed.

(* target.size() != before *)
Definition grew (a names : list nat) : bool := existsb (fun z => negb (mem z a)) names.

Lemma grew_true : forall a n, grew a n = true -> exists z, In z n /\ ~ In z a.
Proof.
  intros a n G. unfold grew in G. apply existsb_exists in G as [z [H M]].
  exists z. split; [exact H|]. apply mem_false. destruct (mem z a); [discriminate|reflexivity].
Qed.

Lemma grew_intro : forall a n z, In z n -> ~ In z a -> grew a n = true.
Proof.
  intros a n z H N. unfold grew. apply existsb_exists. exists z. split; [exact H|].
  apply mem_false in N. rewrite N. reflexivity.
Qed.

Definition upd (f : nat -> list nat) (k : nat) (v : list nat) : nat -> list nat :=
  fun z => if Nat.eqb z k then v else f z.

Record st := St {
  fr : list nat;              (* frontier *)
  org : nat -> list nat;      (* origin *)
  arr : nat -> list nat;      (* arrived, per edge *)
  work : list nat             (* the deque *)
}.

Section Walk.
  Variable canon : nat -> nat.
  Variable boundary : list nat.
  Variable uses : list use.

  (* models src/lowering/SignalReachability.cpp:116-123 (one use of a popped parent) *)
  Definition stepUse (names : list nat) (s : st) (u : use) : st :=
    let p := u_port u in
    let isnew := negb (mem p (fr s)) in
    St (if isnew then p :: fr s else fr s)
       (upd (org s) p (union (org s p) names))
       (upd (arr s) (u_edge u) (union (arr s (u_edge u)) names))
       (if isnew || grew (org s p) names then work s ++ [p] else work s).

  Definition usesOf (x : nat) : list use := filter (fun u => Nat.eqb (u_par u) x) uses.

  (* models src/lowering/SignalReachability.cpp:111-124 (one pop of the deque) *)
  Definition pop (s : st) : st :=
    match work s with
    | [] => s
    | x :: rest => fold_left (stepUse (org s x)) (usesOf x) (St (fr s) (org s) (arr s) rest)
    end.

  (* models src/lowering/SignalReachability.cpp:111 (while (!work.empty())), with fuel *)
  Fixpoint run (fuel : nat) (s : st) : st :=
    match fuel with
    | 0 => s
    | S n => match work s with [] => s | _ => run n (pop s) end
    end.

  (* models src/lowering/SignalReachability.cpp:57-73 and :110 *)
  Definition initFold : st :=
    fold_left (fun s b =>
                 let c := canon b in
                 St (if mem c (fr s) then fr s else c :: fr s)
                    (upd (org s) c (union (org s c) [b])) (arr s) (work s))
              boundary (St [] (fun _ => []) (fun _ => []) []).

  Definition init : st := St (fr initFold) (org initFold) (arr initFold) (fr initFold).

  (* ---- the specification ------------------------------------------------ *)

  (* x is reachable from boundary name b through whole bindings. *)
  Inductive R (b : nat) : nat -> Prop :=
  | R0 : In b boundary -> R b (canon b)
  | R1 : forall u, In u uses -> R b (u_par u) -> R b (u_port u).

  Lemma R_boundary : forall b x, R b x -> In b boundary.
  Proof. intros b x H. induction H; assumption. Qed.

  Definition Sound (s : st) : Prop :=
    (forall b x, In b (org s x) -> R b x) /\
    (forall b e, In b (arr s e) -> exists u, In u uses /\ u_edge u = e /\ R b (u_par u)).

  Definition Base (s : st) : Prop := forall b, In b boundary -> In b (org s (canon b)).

  Definition Complete (s : st) : Prop :=
    forall u b, In u uses -> In b (org s (u_par u)) ->
      In (u_par u) (work s) \/ (In b (arr s (u_edge u)) /\ In b (org s (u_port u))).

  Definition Live (s : st) : Prop :=
    (forall x, In x (work s) -> org s x <> []) /\
    (forall x, org s x <> [] -> In x (fr s)).

  Definition Grows (s s' : st) : Prop :=
    (forall x b, In b (org s x) -> In b (org s' x)) /\
    (forall e b, In b (arr s e) -> In b (arr s' e)) /\
    (forall x, In x (work s) -> In x (work s')).

  Definition Inv (s : st) : Prop := Sound s /\ Base s /\ Complete s /\ Live s.

  Lemma Grows_refl : forall s, Grows s s.
  Proof. intros s. repeat split; auto. Qed.

  Lemma Grows_trans : forall a b c, Grows a b -> Grows b c -> Grows a c.
  Proof.
    intros a b c [O1 [A1 W1]] [O2 [A2 W2]]. repeat split; auto.
  Qed.

  (* ---- one use ------------------------------------------------------------ *)

  Lemma org_step : forall names s u z,
    org (stepUse names s u) z =
    if Nat.eqb z (u_port u) then union (org s (u_port u)) names else org s z.
  Proof. reflexivity. Qed.

  Lemma arr_step : forall names s u e,
    arr (stepUse names s u) e =
    if Nat.eqb e (u_edge u) then union (arr s (u_edge u)) names else arr s e.
  Proof. reflexivity. Qed.

  Lemma stepUse_grows : forall names s u, Grows s (stepUse names s u).
  Proof.
    intros names s u. repeat split.
    - intros x b H. rewrite org_step. destruct (Nat.eqb x (u_port u)) eqn:E; [|exact H].
      apply Nat.eqb_eq in E. subst. apply union_In. left. exact H.
    - intros e b H. rewrite arr_step. destruct (Nat.eqb e (u_edge u)) eqn:E; [|exact H].
      apply Nat.eqb_eq in E. subst. apply union_In. left. exact H.
    - intros x H. simpl. destruct (_ || _); [apply in_app_iff; left|]; exact H.
  Qed.

  Lemma stepUse_hits : forall names s u b, In b names ->
    In b (arr (stepUse names s u) (u_edge u)) /\ In b (org (stepUse names s u) (u_port u)).
  Proof.
    intros names s u b H. rewrite arr_step, org_step, !Nat.eqb_refl.
    split; apply union_In; right; exact H.
  Qed.

  (* ---- invariants through one pop --------------------------------------- *)

  Definition FoldInv (names : list nat) (s : st) (rm : list use) : Prop :=
    forall u b, In u uses -> In b (org s (u_par u)) ->
      In (u_par u) (work s) \/ (In b (arr s (u_edge u)) /\ In b (org s (u_port u))) \/
      (In u rm /\ In b names).

  Lemma foldinv_step : forall names s v rm,
    FoldInv names s (v :: rm) -> FoldInv names (stepUse names s v) rm.
  Proof.
    intros names s v rm H u b Hu Hb.
    destruct (stepUse_grows names s v) as [GO [GA GW]].
    assert (Old : In b (org s (u_par u)) ->
                  In (u_par u) (work (stepUse names s v)) \/
                  (In b (arr (stepUse names s v) (u_edge u)) /\
                   In b (org (stepUse names s v) (u_port u))) \/
                  (In u rm /\ In b names)).
    { intros Hold. destruct (H u b Hu Hold) as [W|[[A O]|[[E|I] N]]].
      - left. apply GW. exact W.
      - right. left. split; [apply GA | apply GO]; assumption.
      - subst. right. left. apply stepUse_hits. exact N.
      - right. right. split; assumption. }
    rewrite org_step in Hb. destruct (Nat.eqb (u_par u) (u_port v)) eqn:E.
    - apply Nat.eqb_eq in E. apply union_In in Hb as [Hb|Hb].
      + apply Old. rewrite E. exact Hb.
      + destruct (in_dec Nat.eq_dec b (org s (u_port v))) as [I|NI].
        * apply Old. rewrite E. exact I.
        * left. rewrite E. simpl.
          rewrite (grew_intro _ _ _ Hb NI), orb_true_r.
          apply in_app_iff. right. left. reflexivity.
    - apply Old. exact Hb.
  Qed.

  Lemma foldinv_fold : forall names rm s,
    FoldInv names s rm -> FoldInv names (fold_left (stepUse names) rm s) [].
  Proof.
    intros names rm. induction rm as [|v rm IH]; intros s H; simpl.
    - exact H.
    - apply IH. apply foldinv_step. exact H.
  Qed.

  Lemma fold_grows : forall names rm s, Grows s (fold_left (stepUse names) rm s).
  Proof.
    intros names rm. induction rm as [|v rm IH]; intros s; simpl.
    - apply Grows_refl.
    - eapply Grows_trans; [apply stepUse_grows | apply IH].
  Qed.

  Lemma fold_sound : forall x names rm s,
    (forall b, In b names -> R b x) ->
    (forall u, In u rm -> In u uses /\ u_par u = x) ->
    Sound s -> Sound (fold_left (stepUse names) rm s).
  Proof.
    intros x names rm. induction rm as [|v rm IH]; intros s N U [SO SA]; simpl.
    - split; assumption.
    - destruct (U v (or_introl eq_refl)) as [Vu Vp].
      apply IH; [exact N | intros u I; apply U; right; exact I |]. split.
      + intros b z H. rewrite org_step in H. destruct (Nat.eqb z (u_port v)) eqn:E.
        * apply Nat.eqb_eq in E. subst z. apply union_In in H as [H|H].
          -- apply SO. exact H.
          -- apply R1; [exact Vu|]. rewrite Vp. apply N. exact H.
        * apply SO. exact H.
      + intros b e H. rewrite arr_step in H. destruct (Nat.eqb e (u_edge v)) eqn:E.
        * apply Nat.eqb_eq in E. subst e. apply union_In in H as [H|H].
          -- apply SA. exact H.
          -- exists v. repeat split; [exact Vu|]. rewrite Vp. apply N. exact H.
        * apply SA. exact H.
  Qed.

  Lemma fold_live : forall names rm s,
    names <> [] -> Live s -> Live (fold_left (stepUse names) rm s).
  Proof.
    intros names rm. induction rm as [|v rm IH]; intros s NE [LW LF]; simpl.
    - split; assumption.
    - apply IH; [exact NE|]. split.
      + intros z H. simpl in H. rewrite org_step.
        destruct (Nat.eqb z (u_port v)) eqn:E.
        * destruct names as [|n ns]; [congruence|].
          intro C. assert (In n (union (org s (u_port v)) (n :: ns))) as I
            by (apply union_In; right; left; reflexivity).
          rewrite C in I. exact I.
        * destruct (_ || _).
          -- apply in_app_iff in H as [H|[H|[]]].
             ++ apply LW. exact H.
             ++ subst. rewrite Nat.eqb_refl in E. discriminate.
          -- apply LW. exact H.
      + intros z H. rewrite org_step in H. simpl.
        destruct (Nat.eqb z (u_port v)) eqn:E.
        * apply Nat.eqb_eq in E. subst. destruct (mem (u_port v) (fr s)) eqn:M; simpl.
          -- apply mem_In. exact M.
          -- left. reflexivity.
        * destruct (mem (u_port v) (fr s)); simpl; [|right]; apply LF; exact H.
  Qed.

  Lemma usesOf_spec : forall x u, In u (usesOf x) <-> In u uses /\ u_par u = x.
  Proof.
    intros x u. unfold usesOf. rewrite filter_In, Nat.eqb_eq. reflexivity.
  Qed.

  Theorem pop_inv : forall s, Inv s -> Inv (pop s).
  Proof.
    intros s H0. pose proof H0 as [S [B [C [LW LF]]]]. unfold pop.
    destruct (work s) as [|x rest] eqn:W; [exact H0|].
    set (s1 := St (fr s) (org s) (arr s) rest).
    assert (NE : org s x <> []) by (apply LW; try rewrite W; left; reflexivity).
    repeat split.
    - apply (fold_sound x); [ | intros u I; apply usesOf_spec; exact I | exact S].
      intros b H. apply S. exact H.
    - apply (fold_sound x); [ | intros u I; apply usesOf_spec; exact I | exact S].
      intros b H. apply S. exact H.
    - intros b H. apply (fold_grows (org s x) (usesOf x) s1). apply B. exact H.
    - intros u b Hu Hb.
      assert (F : FoldInv (org s x) s1 (usesOf x)).
      { intros u' b' Hu' Hb'. simpl in Hb'. destruct (C u' b' Hu' Hb') as [I|I].
        - try rewrite W in I. destruct I as [E|I].
          + right. right. split; [apply usesOf_spec; auto | rewrite E; exact Hb'].
          + left. exact I.
        - right. left. exact I. }
      destruct (foldinv_fold _ _ _ F u b Hu Hb) as [I|[I|[[] _]]]; [left|right]; exact I.
    - apply fold_live; [exact NE|]. split.
      + intros z H. apply LW. right. exact H.
      + exact LF.
    - apply fold_live; [exact NE|]. split.
      + intros z H. apply LW. right. exact H.
      + exact LF.
  Qed.

  (* ---- the initial state -------------------------------------------------- *)

  Definition InitInv (s : st) (seen : list nat) : Prop :=
    work s = [] /\ (forall e, arr s e = []) /\
    (forall b x, In b (org s x) -> In b seen /\ x = canon b) /\
    (forall b, In b seen -> In b (org s (canon b))) /\
    (forall x, org s x <> [] -> In x (fr s)).

  Lemma initFold_inv : forall bs s seen,
    InitInv s seen ->
    InitInv (fold_left (fun s b =>
                 let c := canon b in
                 St (if mem c (fr s) then fr s else c :: fr s)
                    (upd (org s) c (union (org s c) [b])) (arr s) (work s)) bs s)
            (seen ++ bs).
  Proof.
    intros bs. induction bs as [|b bs IH]; intros s seen H; simpl.
    - rewrite app_nil_r. exact H.
    - replace (seen ++ b :: bs) with ((seen ++ [b]) ++ bs) by (rewrite <- app_assoc; reflexivity).
      apply IH. destruct H as [W [A [O [Bs F]]]]. refine (conj _ (conj _ (conj _ (conj _ _)))); simpl.
      + exact W.
      + exact A.
      + intros b' x I. unfold upd in I. destruct (Nat.eqb x (canon b)) eqn:E.
        * apply Nat.eqb_eq in E. apply union_In in I as [I|[I|[]]].
          -- rewrite <- E in I. destruct (O b' x I) as [I1 E1]. split; [apply in_app_iff; left|]; assumption.
          -- subst. split; [apply in_app_iff; right; left|]; reflexivity.
        * destruct (O b' x I) as [I1 E1]. split; [apply in_app_iff; left|]; assumption.
      + intros b' I. unfold upd. apply in_app_iff in I as [I|[I|[]]].
        * destruct (Nat.eqb (canon b') (canon b)) eqn:E.
          -- apply Nat.eqb_eq in E. apply union_In. left. rewrite <- E. apply Bs. exact I.
          -- apply Bs. exact I.
        * subst. rewrite Nat.eqb_refl. apply union_In. right. left. reflexivity.
      + intros x N. unfold upd in N. destruct (Nat.eqb x (canon b)) eqn:E.
        * apply Nat.eqb_eq in E. subst. destruct (mem (canon b) (fr s)) eqn:M.
          -- apply mem_In. exact M.
          -- left. reflexivity.
        * destruct (mem (canon b) (fr s)); [|right]; apply F; exact N.
  Qed.

  Lemma init_inv : Inv init.
  Proof.
    destruct (initFold_inv boundary (St [] (fun _ => []) (fun _ => []) []) []) as [W [A [O [Bs F]]]].
    { repeat split; simpl; intros; try contradiction; reflexivity. }
    fold initFold in W, A, O, Bs, F. simpl in Bs, O.
    unfold init. repeat split; simpl.
    - intros b x I. destruct (O b x I) as [I1 E]. subst. apply R0. exact I1.
    - intros b e I. rewrite A in I. contradiction.
    - exact Bs.
    - intros u b _ I. simpl in I |- *. left. apply F. intro N. rewrite N in I. exact I.
    - intros x I. intro N. (* every frontier element came from a boundary name *)
      assert (Fr : forall x, In x (fr initFold) -> exists b, In b boundary /\ x = canon b).
      { unfold initFold.
        assert (G : forall bs s, (forall x, In x (fr s) -> exists b, In b boundary /\ x = canon b) ->
                  (forall b, In b bs -> In b boundary) ->
                  forall x, In x (fr (fold_left (fun s b =>
                 let c := canon b in
                 St (if mem c (fr s) then fr s else c :: fr s)
                    (upd (org s) c (union (org s c) [b])) (arr s) (work s)) bs s)) ->
                  exists b, In b boundary /\ x = canon b).
        { intros bs. induction bs as [|b bs IH]; intros s H Hb y Hy; simpl in Hy.
          - apply H. exact Hy.
          - refine (IH _ _ _ y Hy); [| intros b' Ib'; apply Hb; right; exact Ib'].
            intros z Iz. simpl in Iz. destruct (mem (canon b) (fr s)).
            + apply H. exact Iz.
            + destruct Iz as [Iz|Iz]; [|apply H; exact Iz].
              exists b. split; [apply Hb; left; reflexivity | symmetry; exact Iz]. }
        apply G; [intros y []| auto]. }
      destruct (Fr x I) as [b [Ib E]]. subst. pose proof (Bs b Ib) as Ob. rewrite N in Ob. exact Ob.
    - exact F.
  Qed.

  (* ---- partial correctness ---------------------------------------------- *)

  Theorem stopped_exact : forall s, Inv s -> work s = [] ->
    (forall b x, In b (org s x) <-> R b x) /\
    (forall b e, In b (arr s e) <-> exists u, In u uses /\ u_edge u = e /\ R b (u_par u)).
  Proof.
    intros s [[SO SA] [B [C _]]] W.
    assert (K : forall b x, R b x -> In b (org s x)).
    { intros b x H. induction H as [I | u Iu _ IH].
      - apply B. exact I.
      - destruct (C u b Iu IH) as [I|[_ I]]; [rewrite W in I; contradiction | exact I]. }
    split; intros b; split.
    - apply SO.
    - apply K.
    - apply SA.
    - intros [u [Iu [E Hr]]]. subst. destruct (C u b Iu (K _ _ Hr)) as [I|[I _]];
        [rewrite W in I; contradiction | exact I].
  Qed.

  Theorem run_inv : forall n s, Inv s -> Inv (run n s).
  Proof.
    intros n. induction n as [|n IH]; intros s H; simpl; [exact H|].
    destruct (work s); [exact H|]. apply IH. apply pop_inv. exact H.
  Qed.

  (* ---- termination -------------------------------------------------------- *)

  Definition nodes : list nat := nodup Nat.eq_dec (map canon boundary ++ map u_port uses).
  Definition pairs : list (nat * nat) := list_prod (nodup Nat.eq_dec boundary) nodes.

  Definition missing (s : st) : nat :=
    length (filter (fun bx => negb (mem (fst bx) (org s (snd bx)))) pairs).

  Definition measure (s : st) : nat := 2 * missing s + length (work s).

  Lemma filter_le : forall {A} (f g : A -> bool) l,
    (forall a, In a l -> g a = true -> f a = true) ->
    length (filter g l) <= length (filter f l).
  Proof.
    intros A f g l. induction l as [|a l IH]; intros H; simpl; [lia|].
    destruct (g a) eqn:G.
    - rewrite (H a (or_introl eq_refl) G). simpl.
      assert (length (filter g l) <= length (filter f l)) by (apply IH; intros z Hz Hg; apply H; [right; exact Hz | exact Hg]). lia.
    - assert (length (filter g l) <= length (filter f l)) by (apply IH; intros z Hz Hg; apply H; [right; exact Hz | exact Hg]).
      destruct (f a); simpl; lia.
  Qed.

  Lemma filter_lt : forall {A} (f g : A -> bool) l,
    (forall a, In a l -> g a = true -> f a = true) ->
    (exists a, In a l /\ f a = true /\ g a = false) ->
    length (filter g l) < length (filter f l).
  Proof.
    intros A f g l. induction l as [|a l IH]; intros H [w [Iw [Fw Gw]]]; [destruct Iw|].
    simpl. destruct Iw as [E|Iw].
    - subst w. rewrite Fw, Gw. simpl.
      assert (length (filter g l) <= length (filter f l)) by (apply filter_le; intros z Hz Hg; apply H; [right; exact Hz | exact Hg]). lia.
    - assert (length (filter g l) < length (filter f l))
        by (apply IH; [intros z Hz Hg; apply H; [right; exact Hz | exact Hg] | exists w; auto]).
      destruct (g a) eqn:G.
      + rewrite (H a (or_introl eq_refl) G). simpl. lia.
      + destruct (f a); simpl; lia.
  Qed.

  Lemma missing_mono : forall s s', Grows s s' -> missing s' <= missing s.
  Proof.
    intros s s' [GO _]. unfold missing. apply filter_le.
    intros [b x] _ H. simpl in *. apply negb_true_iff in H. apply negb_true_iff.
    apply mem_false. apply mem_false in H. intro I. apply H. apply GO. exact I.
  Qed.

  (* One use never increases the measure; a push pays for itself. *)
  Lemma stepUse_measure : forall x names s v,
    Sound s -> Live s ->
    (forall b, In b names -> R b x) -> names <> [] ->
    In v uses ->
    measure (stepUse names s v) <= measure s.
  Proof.
    intros x names s v [SO _] [_ LF] N NE Vu. unfold measure.
    pose proof (missing_mono _ _ (stepUse_grows names s v)) as M.
    simpl. destruct (negb (mem (u_port v) (fr s)) || grew (org s (u_port v)) names) eqn:P.
    - assert (G : grew (org s (u_port v)) names = true).
      { apply orb_true_iff in P as [P|P]; [|exact P].
        apply negb_true_iff, mem_false in P.
        destruct names as [|n ns]; [congruence|].
        apply (grew_intro _ _ n); [left; reflexivity|].
        intro I. apply P. apply LF. intro E. rewrite E in I. exact I. }
      destruct (grew_true _ _ G) as [b [Ib NI]].
      assert (Lt : missing (stepUse names s v) < missing s).
      { unfold missing. apply filter_lt.
        - intros [b' z] _ H. simpl in *. apply negb_true_iff in H. apply negb_true_iff.
          apply mem_false. apply mem_false in H. intro I. apply H.
          apply (stepUse_grows names s v). exact I.
        - exists (b, u_port v). split; [|split].
          + apply in_prod; apply nodup_In.
            * apply (R_boundary b x). apply N. exact Ib.
            * apply in_app_iff. right. apply in_map. exact Vu.
          + simpl. apply negb_true_iff, mem_false. exact NI.
          + simpl. apply negb_false_iff, mem_In. apply stepUse_hits. exact Ib. }
      rewrite length_app. simpl. lia.
    - lia.
  Qed.

  Lemma fold_measure : forall x names rm s,
    Sound s -> Live s ->
    (forall b, In b names -> R b x) -> names <> [] ->
    (forall u, In u rm -> In u uses /\ u_par u = x) ->
    measure (fold_left (stepUse names) rm s) <= measure s.
  Proof.
    intros x names rm. induction rm as [|v rm IH]; intros s S L N NE U; simpl; [lia|].
    destruct (U v (or_introl eq_refl)) as [Vu Vp].
    assert (S' : Sound (stepUse names s v)).
    { apply (fold_sound x names [v] s N); [|exact S].
      intros u [E|[]]. subst. auto. }
    assert (L' : Live (stepUse names s v)) by (apply (fold_live names [v] s NE L)).
    pose proof (stepUse_measure x names s v S L N NE Vu).
    pose proof (IH (stepUse names s v) S' L' N NE (fun u I => U u (or_intror I))). lia.
  Qed.

  Lemma pop_measure : forall s, Inv s -> work s <> [] -> measure (pop s) < measure s.
  Proof.
    intros s [S [_ [_ [LW LF]]]] NW. unfold pop.
    destruct (work s) as [|x rest] eqn:W; [congruence|].
    set (s1 := St (fr s) (org s) (arr s) rest).
    assert (NE : org s x <> []) by (apply LW; left; reflexivity).
    assert (M1 : measure s1 < measure s).
    { unfold measure. replace (missing s1) with (missing s) by reflexivity.
      rewrite W. simpl. lia. }
    assert (L1 : Live s1).
    { split; [intros z H; apply LW; right; exact H | exact LF]. }
    pose proof (fold_measure x (org s x) (usesOf x) s1 S L1
                  (fun b H => proj1 S b x H) NE (fun u I => proj1 (usesOf_spec x u) I)).
    lia.
  Qed.

  Theorem run_stops : forall n s, Inv s -> measure s < n -> work (run n s) = [].
  Proof.
    intros n. induction n as [|n IH]; intros s H M; [lia|]. simpl.
    destruct (work s) eqn:W; [exact W|].
    apply IH; [apply pop_inv; exact H|].
    pose proof (pop_measure s H ltac:(rewrite W; discriminate)). lia.
  Qed.

  (* The repaired walk: run until the deque is empty. *)
  Definition reachFixed : st := run (S (measure init)) init.

  Theorem reachFixed_stops : work reachFixed = [].
  Proof. apply run_stops; [apply init_inv | lia]. Qed.

  (* MAIN: origin and arrived are exactly the reachability sets. *)
  Theorem reachFixed_exact :
    (forall b x, In b (org reachFixed x) <-> R b x) /\
    (forall b e, In b (arr reachFixed e) <-> exists u, In u uses /\ u_edge u = e /\ R b (u_par u)).
  Proof.
    apply stopped_exact; [apply run_inv; apply init_inv | apply reachFixed_stops].
  Qed.
End Walk.

(* The report depends only on the SETS of uses and boundary names: any
   order of edges (std::sort is not stable), of bindings, or of ports gives
   the same instances with the same `from' names. *)
Theorem reachFixed_order_independent :
  forall canon b1 b2 us1 us2,
    (forall x, In x b1 <-> In x b2) -> (forall u, In u us1 <-> In u us2) ->
    forall b e, In b (arr (reachFixed canon b1 us1) e) <-> In b (arr (reachFixed canon b2 us2) e).
Proof.
  intros canon b1 b2 us1 us2 HB HU.
  assert (RR : forall b x, R canon b1 us1 b x <-> R canon b2 us2 b x).
  { intros b x. split; intro H; induction H.
    - apply R0. apply HB. assumption.
    - apply R1; [apply HU|]; assumption.
    - apply R0. apply HB. assumption.
    - apply R1; [apply HU|]; assumption. }
  intros b e.
  rewrite (proj2 (reachFixed_exact canon b1 us1)), (proj2 (reachFixed_exact canon b2 us2)).
  split; intros [u [I [E H]]]; exists u; repeat split; auto;
    [apply HU | apply RR | apply HU | apply RR]; auto.
Qed.

(* The two counterexamples of Reach.v, replayed on the repaired walk. *)

(* reach1: z_send (instance 20) carries boundary name 1 to its port 2;
   a_recv (instance 10) is bound to that port.  Either order reports both. *)
Definition canonEx (x : nat) : nat := if Nat.eqb x 3 then 2 else x.

Theorem reach1_both_orders :
  arr (reachFixed canonEx [1] [Use 2 10 2; Use 1 20 2]) 10 <> [] /\
  arr (reachFixed canonEx [1] [Use 1 20 2; Use 2 10 2]) 10 <> [] /\
  arr (reachFixed canonEx [1] [Use 2 10 2; Use 1 20 2]) 20 <> [].
Proof. vm_compute. repeat split; discriminate. Qed.

(* reach2: boundary names 1 (`a') and 2 (`b') are one class; the edge u
   (instance 10) lists both. *)
Definition canonAB (x : nat) : nat := if Nat.eqb x 2 then 1 else if Nat.eqb x 3 then 1 else x.

Theorem reach2_lists_both :
  forall b, In b (arr (reachFixed canonAB [1; 2] [Use 1 10 1]) 10) <-> b = 1 \/ b = 2.
Proof.
  intros b. vm_compute. split.
  - intros [H|[H|[]]]; auto.
  - intros [H|H]; subst; auto.
Qed.
