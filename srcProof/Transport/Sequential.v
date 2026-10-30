(* Model of src/transport/PropertyTransport.cpp `sequentialReach'
   (lines 2139-2221): the bounded forward search behind REGISTERED(k) and
   CROSS-CLOCK, bounded by `sequentialHops' = maxSequentialHops = 4
   (PropertyTransport.h:823, PropertyTransport.cpp:59).

   Abstractions:
   - names are nat; attribution.combinational / attribution.delayed (the
     inverted drive maps, source -> what it feeds) are functions
     nat -> list nat, [] meaning "not a key";
   - the seeds (the alias class members, then the key,
     PropertyTransport.cpp:2172-2175) are an input list;
   - std::set / std::map are association lists; `route' and `lastRegister'
     are kept per node but not used by any theorem below except through
     the recorded stage count;
   - the byClass post-pass (PropertyTransport.cpp:2208-2218) is not modelled;
     it only picks, per class, the member with the fewest RECORDED stages,
     so a wrong recorded count flows straight through it. *)

From Stdlib Require Import List Arith Lia Bool.
Import ListNotations.

Record node := Node { nname : nat; after : bool; stages : nat }.

Record st := St {
  visited : list (nat * bool);
  next : list node;
  recorded : list (nat * nat)   (* reach.stages *)
}.

Definition pair_eqb (a b : nat * bool) : bool :=
  Nat.eqb (fst a) (fst b) && Bool.eqb (snd a) (snd b).

Definition isVisited (k : nat * bool) (v : list (nat * bool)) : bool :=
  existsb (pair_eqb k) v.

Fixpoint lookup (k : nat) (m : list (nat * nat)) : option nat :=
  match m with
  | [] => None
  | (k', v) :: rest => if Nat.eqb k k' then Some v else lookup k rest
  end.

Definition set (k v : nat) (m : list (nat * nat)) : list (nat * nat) := (k, v) :: m.

(* models src/transport/PropertyTransport.cpp:2180-2195 (the `step' lambda) *)
Definition step (s : st) (from : node) (to : nat) (delayed : bool) : st :=
  let ac := after from || delayed in
  if isVisited (to, ac) (visited s) then s
  else
    let stg := stages from + (if delayed then 1 else 0) in
    let s1 := St ((to, ac) :: visited s) (next s ++ [Node to ac stg]) (recorded s) in
    if negb ac then s1
    else match lookup to (recorded s) with
         | None => St (visited s1) (next s1) (set to stg (recorded s1))
         | Some old => if Nat.ltb stg old
                       then St (visited s1) (next s1) (set to stg (recorded s1))
                       else s1
         end.

(* models src/transport/PropertyTransport.cpp:2197-2203 (one frontier node) *)
Definition expand (comb delayed : nat -> list nat) (s : st) (from : node) : st :=
  let s1 := fold_left (fun s to => step s from to false) (comb (nname from)) s in
  fold_left (fun s to => step s from to true) (delayed (nname from)) s1.

(* models src/transport/PropertyTransport.cpp:2177-2206 (the hop loop) *)
Fixpoint hops (comb delayed : nat -> list nat) (fuel : nat)
         (frontier : list node) (vis : list (nat * bool)) (rec : list (nat * nat))
  : list (nat * nat) :=
  match fuel with
  | O => rec
  | S f =>
      match frontier with
      | [] => rec
      | _ =>
          let s := fold_left (expand comb delayed) frontier (St vis [] rec) in
          hops comb delayed f (next s) (visited s) (recorded s)
      end
  end.

(* models src/transport/PropertyTransport.cpp:2168-2175 (seeding) *)
Definition seedAll (seeds : list nat) : list node * list (nat * bool) :=
  fold_left (fun '(fr, vis) n =>
               if isVisited (n, false) vis then (fr, vis)
               else (fr ++ [Node n false 0], (n, false) :: vis))
            seeds ([], []).

Definition sequentialReach comb delayed (bound : nat) (seeds : list nat) : list (nat * nat) :=
  let (fr, vis) := seedAll seeds in hops comb delayed bound fr vis [].

(* models src/transport/PropertyTransport.h:823 *)
Definition maxSequentialHops : nat := 4.

(* ---- what the header claims ------------------------------------------- *)

(* A path from a seed: each hop is a combinational or a delayed edge.
   `Path n h k' : n is reached in exactly h hops crossing k clock edges. *)
Inductive Path (comb delayed : nat -> list nat) (seeds : list nat) : nat -> nat -> nat -> Prop :=
| p_seed : forall n, In n seeds -> Path comb delayed seeds n 0 0
| p_comb : forall m n h k, Path comb delayed seeds m h k -> In n (comb m) ->
           Path comb delayed seeds n (S h) k
| p_delay : forall m n h k, Path comb delayed seeds m h k -> In n (delayed m) ->
            Path comb delayed seeds n (S h) (S k).

(* PropertyTransport.h:772-774: "`stages[n]' is the fewest clocked stages on
   some path to `n' within the hop bound".  And attribute()'s comment
   (PropertyTransport.cpp:1036-1039): "The fewest clocked stages, not the
   first match found".

   BUG.  The search is breadth-first by HOPS and marks (name, afterClock)
   visited on first arrival, so a later arrival with fewer clocked stages
   is discarded before the comparison at PropertyTransport.cpp:2190 is
   reached.  The recorded count is the count along the hop-shortest path.

   Concrete RTL, checked with `veval transport --top top':
       module kid(input logic clk, input logic [7:0] d); ... endmodule
       module top(input clk, input [7:0] s, input sel, input [7:0] c);
         always_ff @(posedge clk) r <= s;             [s = 0, r = 3]
         assign a1 = s + 8'd1; assign a2 = a1 ^ c;     [a1 = 1, a2 = 2]
         always_ff @(posedge clk) n <= sel ? r : a2;   [n_aux0 = 4, n = 9]
         kid u(.clk(clk), .d(n));
         p: assert property (@(posedge clk) s != 0);
   The tool prints "reaches this instance after 2 clocked stage(s), via
   top.s -> top.r -> top.n_aux0 -> top.n" (3 hops).  The path
   s -> a1 -> a2 -> n_aux0 -> n is 4 hops -- inside the bound -- and crosses
   ONE clock edge; replacing `r' by a constant makes the tool print exactly
   that path with "after 1 clocked stage(s)". *)
Definition combEx (x : nat) : list nat :=
  match x with 0 => [1] | 1 => [2] | 2 => [4] | 3 => [4] | _ => [] end.
Definition delayedEx (x : nat) : list nat :=
  match x with 0 => [3] | 4 => [9] | _ => [] end.

Theorem sequential_not_fewest_stages :
  Path combEx delayedEx [0] 9 4 1 /\ 4 <= maxSequentialHops /\
  lookup 9 (sequentialReach combEx delayedEx maxSequentialHops [0]) = Some 2.
Proof.
  split.
  - apply (p_delay _ _ _ 4 9 3 0); [|simpl; auto].
    apply (p_comb _ _ _ 2 4 2 0); [|simpl; auto].
    apply (p_comb _ _ _ 1 2 1 0); [|simpl; auto].
    apply (p_comb _ _ _ 0 1 0 0); [|simpl; auto].
    apply p_seed. simpl; auto.
  - split; [unfold maxSequentialHops; lia|]. vm_compute. reflexivity.
Qed.

(* ---- the comparison never fires (an Optimization, and the reason) -------- *)

(* Invariant: every recorded name has been visited after a clock edge. *)
Definition RecVisited (s : st) : Prop :=
  forall n, lookup n (recorded s) <> None -> isVisited (n, true) (visited s) = true.

Lemma isVisited_cons : forall k k' v, isVisited k v = true -> isVisited k (k' :: v) = true.
Proof. intros. unfold isVisited in *. simpl. rewrite H. apply orb_true_r. Qed.

Lemma isVisited_self : forall k v, isVisited k (k :: v) = true.
Proof.
  intros [a b] v. unfold isVisited. simpl. unfold pair_eqb. simpl.
  rewrite Nat.eqb_refl, eqb_reflx. reflexivity.
Qed.

(* PROVED: at the point PropertyTransport.cpp:2189-2190 looks the name up,
   it is never already recorded.  So `stages < seen->second' is dead code:
   reach.stages[n] is written exactly once, by the first arrival. *)
Theorem step_lookup_always_fresh : forall s from to delayed,
  RecVisited s ->
  isVisited (to, after from || delayed) (visited s) = false ->
  (after from || delayed) = true ->
  lookup to (recorded s) = None.
Proof.
  intros s from to delayed Hinv Hv Hac.
  destruct (lookup to (recorded s)) eqn:L; [|reflexivity].
  exfalso. assert (H := Hinv to). rewrite L in H.
  specialize (H ltac:(discriminate)). rewrite Hac in Hv. congruence.
Qed.

Lemma step_inv : forall s from to delayed, RecVisited s -> RecVisited (step s from to delayed).
Proof.
  intros s from to delayed H. unfold step.
  destruct (isVisited (to, after from || delayed) (visited s)) eqn:V; [exact H|].
  destruct (negb (after from || delayed)) eqn:N.
  - intros n Hn. simpl in *. apply isVisited_cons. apply H. exact Hn.
  - apply negb_false_iff in N.
    destruct (lookup to (recorded s)) as [old|] eqn:L.
    + exfalso. pose proof (step_lookup_always_fresh s from to delayed H V N). congruence.
    + intros n Hn. simpl in *.
      destruct (Nat.eqb n to) eqn:E.
      * apply Nat.eqb_eq in E. subst. rewrite N. apply isVisited_self.
      * apply isVisited_cons. apply H. exact Hn.
Qed.

Lemma expand_inv : forall comb delayed s from, RecVisited s -> RecVisited (expand comb delayed s from).
Proof.
  intros comb delayed s from H. unfold expand.
  assert (G : forall l s d, RecVisited s -> RecVisited (fold_left (fun s to => step s from to d) l s)).
  { induction l; intros; simpl; auto. apply IHl. apply step_inv. auto. }
  apply G, G, H.
Qed.

(* PROVED: the invariant holds in every state the search passes through, so
   step_lookup_always_fresh applies to every call of `step'. *)
Theorem search_states_inv : forall comb delayed frontier vis rec,
  RecVisited (St vis [] rec) ->
  RecVisited (fold_left (expand comb delayed) frontier (St vis [] rec)).
Proof.
  intros comb delayed frontier.
  assert (G : forall l s, RecVisited s -> RecVisited (fold_left (expand comb delayed) l s)).
  { induction l; intros; simpl; auto. apply IHl. apply expand_inv. auto. }
  intros. apply G. auto.
Qed.

(* The hop bound does what the header says it does: nothing more than
   `bound' hops away is ever recorded.  Here: a chain 0 -d-> 1 -d-> 2 -d-> 3
   -d-> 4 -d-> 5 records 1..4 under the bound of 4 and not 5. *)
Definition chain (x : nat) : list nat := if Nat.ltb x 5 then [S x] else [].

Example sequential_bound_four :
  map (fun n => lookup n (sequentialReach (fun _ => []) chain 4 [0])) [1;2;3;4;5]
  = [Some 1; Some 2; Some 3; Some 4; None].
Proof. vm_compute. reflexivity. Qed.
