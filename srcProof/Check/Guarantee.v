(* Model of building a lifted guarantee in src/workflow/ProvenAssumptions.cpp and of the
   candidate filter in src/workflow/ModelReuse.cpp (freezeDecision, circularGuarantee).

   Abstractions:
   - renameGuarantee's character scanner (Guarantee.cpp:129-164) is modelled
     one level up, on the token stream it produces: identifiers, system
     function names, literals, member/scope separators, and other characters.
   - hw-cbmc vector types are records {width, signed, offset, increasing};
     the C++ type comparison is irept::operator==, which skips every
     named_sub whose name starts with '#' (lib/cbmc/src/util/irep.cpp:133-170),
     and the element offset and direction are stored as such comments
     (third_party/hw-cbmc/src/verilog/verilog_elaborate_type.cpp:159-160).
   - Ledger proof nodes, landings, jobs and results are records of the fields
     the checks read; ids, entries, instances and hashes are naturals. *)

From Stdlib Require Import List Bool Arith Lia String.
Import ListNotations.
Open Scope string_scope.
Open Scope list_scope.

(* ================================================================== *)
(* 1. Renaming a child sentence into the parent's names.              *)

Inductive tok :=
| TIdent (s : string)          (* identifier or escaped identifier *)
| TSys (s : string) (call : bool)  (* $name; call = next non-space char is '(' *)
| TLit (s : string)            (* number or based literal, copied verbatim *)
| TMember                      (* '.' or '::' *)
| TOther (s : string).         (* any other character, copied verbatim *)

(* models src/workflow/ProvenAssumptions.cpp:25-29 *)
Definition keywords : list string :=
  ["always"; "s_always"; "eventually"; "s_eventually"; "nexttime"; "s_nexttime"; "implies";
   "iff"; "and"; "or"; "not"; "until"; "until_with"; "s_until"; "s_until_with"; "throughout";
   "within"; "intersect"; "first_match"; "strong"; "weak"; "disable"; "accept_on"; "reject_on";
   "sync_accept_on"; "sync_reject_on"; "posedge"; "negedge"; "true"; "false"].

Definition is_keyword (s : string) : bool := existsb (String.eqb s) keywords.

(* One binding row of the typed edge (Guarantee.cpp:117-121). *)
Record binding := { b_usable : bool; b_parent : string }.

Fixpoint lookup (s : string) (bs : list (string * binding)) : option binding :=
  match bs with
  | [] => None
  | (k, b) :: r => if String.eqb k s then Some b else lookup s r
  end.

(* models src/workflow/ProvenAssumptions.cpp:129-164 (renameGuarantee), on tokens.
   None = the C++ throws (names-internal-signal / binding-not-a-rename). *)
Definition rename_tok (bs : list (string * binding)) (t : tok) : option tok :=
  match t with
  | TMember => None                                   (* :137-138 *)
  | TLit s => Some (TLit s)                           (* :140-144 *)
  | TSys s call => if call then Some (TSys s call) else None   (* :151-156 *)
  | TIdent s =>
      if is_keyword s then Some (TIdent s)            (* :150 *)
      else match lookup s bs with                     (* :157-160 *)
           | None => None
           | Some b => if b_usable b then Some (TIdent (b_parent b)) else None
           end
  | TOther s => Some (TOther s)                       (* :161 *)
  end.

Fixpoint rename (bs : list (string * binding)) (ts : list tok) : option (list tok) :=
  match ts with
  | [] => Some []
  | t :: r =>
      match rename_tok bs t, rename bs r with
      | Some t', Some r' => Some (t' :: r')
      | _, _ => None
      end
  end.

(* The rename is one pass over the input tokens: each output token depends
   only on the corresponding input token (simultaneous substitution; a
   substituted name is never looked up again). *)
Theorem rename_app : forall bs a b,
  rename bs (a ++ b) =
  match rename bs a, rename bs b with
  | Some x, Some y => Some (x ++ y)
  | _, _ => None
  end.
Proof.
  intros bs a b. induction a as [|t a IH]; simpl.
  - destruct (rename bs b); reflexivity.
  - rewrite IH. destruct (rename_tok bs t), (rename bs a), (rename bs b); reflexivity.
Qed.

Definition swap_bindings : list (string * binding) :=
  [("a", {| b_usable := true; b_parent := "b" |});
   ("b", {| b_usable := true; b_parent := "a" |})].

(* SPEC-veval-check-reuse §3 4a: a->b, b->a turns `a != b' into `b != a'. *)
Theorem rename_swap :
  rename swap_bindings [TIdent "a"; TOther "!="; TIdent "b"]
  = Some [TIdent "b"; TOther "!="; TIdent "a"].
Proof. reflexivity. Qed.

(* What a successful rename guarantees, token by token. *)
Definition renamed_ok (bs : list (string * binding)) (t t' : tok) : Prop :=
  match t, t' with
  | TIdent s, TIdent p =>
      (is_keyword s = true /\ p = s) \/
      (is_keyword s = false /\ exists b, lookup s bs = Some b /\ b_usable b = true /\ p = b_parent b)
  | TSys s c, TSys s' c' => s = s' /\ c = true /\ c' = true
  | TLit s, TLit s' => s = s'
  | TOther s, TOther s' => s = s'
  | _, _ => False
  end.

Theorem rename_sound : forall bs ts out,
  rename bs ts = Some out -> Forall2 (renamed_ok bs) ts out.
Proof.
  intros bs ts. induction ts as [|t r IH]; intros out H; simpl in H.
  - inversion H; constructor.
  - destruct (rename_tok bs t) as [t'|] eqn:T; [|discriminate].
    destruct (rename bs r) as [r'|] eqn:R; [|discriminate].
    inversion H; subst. constructor; [|apply IH; reflexivity].
    destruct t; simpl in T |- *; try discriminate.
    + destruct (is_keyword s) eqn:K.
      * inversion T; subst; simpl. left; auto.
      * destruct (lookup s bs) as [b|] eqn:L; [|discriminate].
        destruct (b_usable b) eqn:U; [|discriminate].
        inversion T; subst; simpl. right. split; auto. exists b. auto.
    + destruct call; inversion T; subst; simpl; auto.
    + inversion T; reflexivity.
    + inversion T; reflexivity.
Qed.

(* BUG (keyword list).  `true' and `false' are not reserved words of
   SystemVerilog, and hw-cbmc's scanner (third_party/hw-cbmc/src/verilog/
   scanner.l) has no token for them, so a module port may be named `true'.
   renameGuarantee copies such a port name unchanged instead of substituting
   its binding.  Here the child port `true' is bound (usable, whole, same
   type) to the parent's `t2', and the "renamed" sentence still says `true',
   which at the parent is a different signal. *)
Definition true_bindings : list (string * binding) :=
  [("y", {| b_usable := true; b_parent := "y" |});
   ("true", {| b_usable := true; b_parent := "t2" |})].

Theorem rename_keeps_bound_port_true :
  rename true_bindings [TIdent "y"; TOther "|->"; TIdent "true"]
  = Some [TIdent "y"; TOther "|->"; TIdent "true"].
Proof. reflexivity. Qed.

(* The property the header claims (Guarantee.h:13-14: "Each identifier is
   substituted exactly once") fails: a usable bound port is not replaced by
   its parent signal. *)
Theorem rename_not_substitution :
  ~ (forall bs s b out,
       lookup s bs = Some b -> b_usable b = true ->
       rename bs [TIdent s] = Some out -> out = [TIdent (b_parent b)]).
Proof.
  intro H.
  specialize (H true_bindings "true" {| b_usable := true; b_parent := "t2" |}
                [TIdent "true"] eq_refl eq_refl eq_refl).
  inversion H.
Qed.

(* ================================================================== *)
(* 2. Bit selects across a whole-port binding.                         *)

Record vtype := { v_width : nat; v_signed : bool; v_offset : nat; v_increasing : bool }.

(* models src/workflow/ProvenAssumptions.cpp:97 (b.port.type() == b.parentExpr.type()):
   irept::operator== ignores '#offset' and '#increasing'. *)
Definition code_type_eq (a b : vtype) : bool :=
  Nat.eqb (v_width a) (v_width b) && Bool.eqb (v_signed a) (v_signed b).

(* Position (from the least significant bit) that `x[i]' selects in a
   vector of type t; None when i is out of the declared range. *)
Definition position (t : vtype) (i : nat) : option nat :=
  if Nat.leb (v_offset t) i && Nat.ltb i (v_offset t + v_width t)
  then Some (if v_increasing t then v_offset t + v_width t - 1 - i else i - v_offset t)
  else None.

(* The product wrapper redeclares a port as [W-1:0] (observed in every
   generated chain_spec.sv; e.g. `input logic [7:0] x' for `input [8:1] x'),
   so a sentence landed on a child indexes the normalised range. *)
Definition normalised (t : vtype) : vtype :=
  {| v_width := v_width t; v_signed := v_signed t; v_offset := 0; v_increasing := false |}.

(* A whole-port connection is positional: position k of the child port is
   position k of the parent signal. *)

(* If the parent-side name is itself normalised (a public port of the parent
   wrapper, Guarantee.cpp:105-112), indices mean the same bit on both
   sides. *)
Theorem public_port_index_preserved :
  forall c p i, code_type_eq c p = true ->
    position (normalised c) i = position (normalised p) i.
Proof.
  intros c p i H. unfold code_type_eq in H. apply andb_true_iff in H as [W S].
  apply Nat.eqb_eq in W. unfold position, normalised; simpl. rewrite W. reflexivity.
Qed.

(* BUG (internal parent wire).  When the parent signal is not a public port,
   Guarantee.cpp:107 maps the child port to `u_dut.<wire>', which keeps the
   wire's DECLARED range.  The type check cannot see the offset, so a child
   port [7:0] bound to a parent wire [8:1] is accepted, and the renamed
   `u_dut.wint[1]' selects position 0 while the child's `y[1]' meant
   position 1. *)
Definition child_y : vtype := {| v_width := 8; v_signed := false; v_offset := 0; v_increasing := false |}.
Definition parent_wint : vtype := {| v_width := 8; v_signed := false; v_offset := 1; v_increasing := false |}.

Theorem internal_wire_wrong_bit :
  code_type_eq child_y parent_wint = true /\
  position (normalised child_y) 1 = Some 1 /\
  position parent_wint 1 = Some 0.
Proof. vm_compute. auto. Qed.

(* The same with a reversed range [0:7]: x[0] is the most significant bit. *)
Theorem internal_wire_reversed_range :
  let p := {| v_width := 8; v_signed := false; v_offset := 0; v_increasing := true |} in
  code_type_eq child_y p = true /\
  position (normalised child_y) 0 = Some 0 /\ position p 0 = Some 7.
Proof. vm_compute. auto. Qed.

(* models src/workflow/ProvenAssumptions.cpp:97-116 (usable flag of one binding) *)
Record bind_in := {
  bi_whole : bool;            (* b.kind == BindingKind::Whole *)
  bi_symbol : bool;           (* b.parentExpr.id() == ID_symbol *)
  bi_child : vtype; bi_parent : vtype;
  bi_under_parent : bool;     (* symbol starts with "<parent>." *)
  bi_first : bool             (* bound.insert(name).second *)
}.

Definition usable (b : bind_in) : bool :=
  bi_whole b && bi_symbol b && code_type_eq (bi_child b) (bi_parent b) &&
  bi_under_parent b && bi_first b.

Theorem offset_binding_usable :
  usable {| bi_whole := true; bi_symbol := true; bi_child := child_y;
            bi_parent := parent_wint; bi_under_parent := true; bi_first := true |} = true.
Proof. reflexivity. Qed.

(* Correct-by-construction alternative: if the comparison included offset
   and direction, the only usable bindings would be index preserving.
   (Recorded as the repair the proof suggests, not as code behaviour.) *)
Definition full_type_eq (a b : vtype) : bool :=
  code_type_eq a b && Nat.eqb (v_offset a) (v_offset b) && Bool.eqb (v_increasing a) (v_increasing b).

Theorem full_type_eq_index_preserved :
  forall c p i, v_offset c = 0 -> v_increasing c = false ->
    full_type_eq c p = true -> position c i = position p i.
Proof.
  intros c p i O D H. unfold full_type_eq, code_type_eq in H.
  repeat rewrite andb_true_iff in H. destruct H as [[[W S] Of] Inc].
  apply Nat.eqb_eq in W. apply Nat.eqb_eq in Of. apply Bool.eqb_prop in Inc.
  unfold position. rewrite W, <- Of, <- Inc. reflexivity.
Qed.

(* ================================================================== *)
(* 3. circularGuarantee (Reuse.cpp:16-27).                             *)

Record pnode := { n_source : nat; n_support : list nat }.

Section Circular.
  (* The std::map built at Reuse.cpp:17-18 (last duplicate wins). *)
  Variable nodes : nat -> option pnode.
  Variable entry : nat.

  (* models src/workflow/ModelReuse.cpp:19-26: FIFO work list with a visited set.
     Fuel is a modelling device; None (fuel exhausted) has no C++ analogue. *)
  Fixpoint bfs (fuel : nat) (queue visited : list nat) : option bool :=
    match fuel with
    | 0 => None
    | S f =>
      match queue with
      | [] => Some false
      | id :: rest =>
        if existsb (Nat.eqb id) visited then bfs f rest visited
        else match nodes id with
             | None => bfs f rest (id :: visited)
             | Some n => if Nat.eqb (n_source n) entry then Some true
                         else bfs f (rest ++ n_support n) (id :: visited)
             end
      end
    end.

  Inductive reach (s : nat) : nat -> Prop :=
  | reach_self : reach s s
  | reach_step : forall x n y, reach s x -> nodes x = Some n -> In y (n_support n) -> reach s y.

  Definition closed (q v : list nat) : Prop :=
    forall x n, In x v -> nodes x = Some n ->
      n_source n <> entry /\ forall y, In y (n_support n) -> In y v \/ In y q.

  Lemma existsb_in : forall id v, existsb (Nat.eqb id) v = true <-> In id v.
  Proof.
    intros id v. rewrite existsb_exists. split.
    - intros [x [I E]]. apply Nat.eqb_eq in E. subst. exact I.
    - intro I. exists id. split; auto. apply Nat.eqb_refl.
  Qed.

  Lemma bfs_false_closed : forall f q v,
    closed q v -> bfs f q v = Some false ->
    exists V, closed [] V /\ forall x, In x v \/ In x q -> In x V.
  Proof.
    induction f as [|f IH]; intros q v C H; simpl in H; [discriminate|].
    destruct q as [|id rest].
    - exists v. split; [exact C|]. intros x [I|I]; [exact I|inversion I].
    - destruct (existsb (Nat.eqb id) v) eqn:E.
      + apply existsb_in in E.
        destruct (IH rest v) as [V [CV IV]]; auto.
        * intros x n I N. destruct (C x n I N) as [S Y]. split; auto.
          intros y Iy. destruct (Y y Iy) as [A|[A|A]]; auto. subst. auto.
        * exists V. split; auto. intros x [I|[I|I]]; auto. subst. auto.
      + destruct (nodes id) as [n|] eqn:N.
        * destruct (Nat.eqb (n_source n) entry) eqn:S; [discriminate|].
          destruct (IH (rest ++ n_support n) (id :: v)) as [V [CV IV]]; auto.
          -- intros x m [I|I] M.
             ++ subst. rewrite N in M. inversion M; subst. split.
                ** intro Q. apply Nat.eqb_eq in Q. congruence.
                ** intros y Iy. right. apply in_or_app. auto.
             ++ destruct (C x m I M) as [S' Y]. split; auto.
                intros y Iy. destruct (Y y Iy) as [A|[A|A]].
                ** left. right. exact A.
                ** left. left. exact A.
                ** right. apply in_or_app. auto.
          -- exists V. split; auto. intros x [I|[I|I]]; apply IV.
             ++ left. right. exact I.
             ++ left. left. exact I.
             ++ right. apply in_or_app. auto.
        * destruct (IH rest (id :: v)) as [V [CV IV]]; auto.
          -- intros x m [I|I] M.
             ++ subst. congruence.
             ++ destruct (C x m I M) as [S' Y]. split; auto.
                intros y Iy. destruct (Y y Iy) as [A|[A|A]].
                ** left. right. exact A.
                ** left. left. exact A.
                ** right. exact A.
          -- exists V. split; auto. intros x [I|[I|I]]; apply IV.
             ++ left. right. exact I.
             ++ left. left. exact I.
             ++ right. exact I.
  Qed.

  (* A false answer from the precheck means no proof node reachable from
     the support attempt through d2.support belongs to the target entry. *)
  Theorem circular_false_sound : forall f s,
    bfs f [s] [] = Some false ->
    forall x n, reach s x -> nodes x = Some n -> n_source n <> entry.
  Proof.
    intros f s H.
    destruct (bfs_false_closed f [s] [] ) as [V [CV IV]]; auto.
    - intros x n I. inversion I.
    - assert (RV : forall x, reach s x -> In x V).
      { intros x R. induction R.
        - apply IV. right. left. reflexivity.
        - destruct (CV x n IHR H0) as [_ Y]. destruct (Y y H1) as [A|A]; [exact A | inversion A]. }
      intros x n R N. exact (proj1 (CV x n (RV x R) N)).
  Qed.

  Lemma bfs_true_reach : forall f q v s,
    (forall x, In x q -> reach s x) -> bfs f q v = Some true ->
    exists x n, reach s x /\ nodes x = Some n /\ n_source n = entry.
  Proof.
    induction f as [|f IH]; intros q v s Q H; simpl in H; [discriminate|].
    destruct q as [|id rest]; [discriminate|].
    destruct (existsb (Nat.eqb id) v).
    - apply (IH rest v s); auto. intros x I. apply Q. right. exact I.
    - destruct (nodes id) as [n|] eqn:N.
      + destruct (Nat.eqb (n_source n) entry) eqn:S.
        * exists id, n. repeat split; auto. apply Q. left. auto. apply Nat.eqb_eq. exact S.
        * apply (IH (rest ++ n_support n) (id :: v) s); auto.
          intros x I. apply in_app_or in I as [I|I].
          -- apply Q. right. exact I.
          -- apply reach_step with id n; auto. apply Q. left. auto.
      + apply (IH rest (id :: v) s); auto. intros x I. apply Q. right. exact I.
  Qed.

  Theorem circular_true_sound : forall f s,
    bfs f [s] [] = Some true ->
    exists x n, reach s x /\ nodes x = Some n /\ n_source n = entry.
  Proof.
    intros f s H. apply (bfs_true_reach f [s] [] s); auto.
    intros x [I|I]; [subst; constructor|inversion I].
  Qed.
End Circular.

(* ================================================================== *)
(* 4. The candidate filter and record (Reuse.cpp:108-147,               *)
(*    Guarantee.cpp:169-235).                                           *)

Record cand_in := {
  (* ledger landing (Reuse.cpp:110-111) *)
  ci_from_entry : nat; ci_from_instance : nat; ci_eligible : bool; ci_proved_verdict : bool;
  ci_circular : bool;                 (* circularGuarantee(...) *)
  (* the support Result (Guarantee.cpp:172-186) *)
  ci_has_guarantee : bool; ci_result_proved : bool; ci_unbounded_method : bool;
  ci_source_design : list nat; ci_target_design : list nat;
  ci_src_single_clock : bool; ci_dst_single_clock : bool;
  ci_src_clock : list tok; ci_dst_clock : list tok;
  ci_src_edge : nat; ci_dst_edge : nat;
  ci_reset_ok : bool;                 (* :181-185 *)
  ci_premises_ok : bool;              (* :186-207, every premise found at the target *)
  ci_sentence : list tok;
  (* the typed edge (Reuse.cpp:129-130) *)
  ci_edge_present : bool; ci_edge_parent : nat; ci_bindings : list (string * binding);
  ci_label_fresh : bool;              (* :133 *)
  ci_frontend_ok : bool               (* :141-143 *)
}.

Record grecord := {
  g_from_entry : nat; g_from_instance : nat; g_to_instance : nat;
  g_to_sentence : list tok; g_to_clock : list tok; g_to_edge : nat }.

Definition list_nat_eqb (a b : list nat) : bool :=
  Nat.eqb (List.length a) (List.length b) && forallb (fun p => Nat.eqb (fst p) (snd p)) (combine a b).

Lemma list_nat_eqb_eq : forall a b, list_nat_eqb a b = true -> a = b.
Proof.
  induction a as [|x a IH]; destruct b as [|y b]; unfold list_nat_eqb; simpl; try discriminate; auto.
  intro H. apply andb_true_iff in H as [L F]. apply andb_true_iff in F as [E F].
  apply Nat.eqb_eq in E. subst. f_equal. apply IH. unfold list_nat_eqb.
  rewrite L, F. reflexivity.
Qed.

Definition tok_eqb (a b : tok) : bool :=
  match a, b with
  | TIdent s, TIdent t => String.eqb s t
  | TSys s c, TSys t d => String.eqb s t && Bool.eqb c d
  | TLit s, TLit t => String.eqb s t
  | TMember, TMember => true
  | TOther s, TOther t => String.eqb s t
  | _, _ => false
  end.

Lemma tok_eqb_eq : forall a b, tok_eqb a b = true -> a = b.
Proof.
  destruct a, b; simpl; try discriminate; intro H; auto;
    try (apply String.eqb_eq in H; subst; reflexivity).
  apply andb_true_iff in H as [A B]. apply String.eqb_eq in A. apply Bool.eqb_prop in B. subst. auto.
Qed.

Fixpoint toks_eqb (a b : list tok) : bool :=
  match a, b with
  | [], [] => true
  | x :: a', y :: b' => tok_eqb x y && toks_eqb a' b'
  | _, _ => false
  end.

Lemma toks_eqb_eq : forall a b, toks_eqb a b = true -> a = b.
Proof.
  induction a; destruct b; simpl; try discriminate; auto.
  intro H. apply andb_true_iff in H as [A B]. f_equal; auto using tok_eqb_eq.
Qed.

(* models Reuse.cpp:109-147 together with Guarantee.cpp:172-235, in the order
   the C++ checks run.  [p_entry] and [inst] are P and I; [children] are the
   rows of `instances WHERE parent = I' (Reuse.cpp:103). *)
Definition candidate (p_entry inst : nat) (children : list nat) (c : cand_in) : option grecord :=
  if Nat.eqb (ci_from_entry c) p_entry then None else                               (* :109 *)
  if negb (existsb (Nat.eqb (ci_from_instance c)) children) then None else         (* :111 *)
  if negb (ci_eligible c && ci_proved_verdict c) then None else                     (* :111 *)
  if ci_circular c then None else                                                   (* :116 *)
  if ci_has_guarantee c then None else                                              (* :119 *)
  if negb (ci_edge_present c && Nat.eqb (ci_edge_parent c) inst) then None else    (* :130 *)
  (* buildGuarantee *)
  if ci_has_guarantee c then None else                                              (* G:172 *)
  if negb (list_nat_eqb (ci_source_design c) (ci_target_design c)) then None else  (* G:173 *)
  if negb (ci_result_proved c && ci_unbounded_method c) then None else             (* G:174-176 *)
  if negb (ci_src_single_clock c && ci_dst_single_clock c) then None else          (* G:178 *)
  match rename (ci_bindings c) (ci_src_clock c) with                                (* G:179 *)
  | None => None
  | Some clk =>
    if negb (toks_eqb clk (ci_dst_clock c) && Nat.eqb (ci_src_edge c) (ci_dst_edge c)) then None else
    if negb (ci_reset_ok c && ci_premises_ok c) then None else
    match rename (ci_bindings c) (ci_sentence c) with                               (* G:225 *)
    | None => None
    | Some s =>
      if negb (ci_label_fresh c && ci_frontend_ok c) then None else
      Some {| g_from_entry := ci_from_entry c; g_from_instance := ci_from_instance c;
              g_to_instance := inst; g_to_sentence := s;
              g_to_clock := ci_dst_clock c; g_to_edge := ci_dst_edge c |}
    end
  end.

(* Everything a built guarantee is known to satisfy. *)
Theorem candidate_sound : forall p inst children c g,
  candidate p inst children c = Some g ->
  ci_from_entry c <> p /\                               (* not self *)
  In (ci_from_instance c) children /\                   (* direct child *)
  ci_edge_parent c = inst /\ g_to_instance g = inst /\  (* lands at that parent only *)
  ci_eligible c = true /\ ci_proved_verdict c = true /\
  ci_result_proved c = true /\ ci_unbounded_method c = true /\
  ci_circular c = false /\ ci_has_guarantee c = false /\  (* precheck, one hop *)
  ci_source_design c = ci_target_design c /\            (* same design inputs *)
  rename (ci_bindings c) (ci_src_clock c) = Some (ci_dst_clock c) /\
  ci_src_edge c = ci_dst_edge c /\                      (* matching clock *)
  rename (ci_bindings c) (ci_sentence c) = Some (g_to_sentence g) /\ (* matching text *)
  ci_premises_ok c = true /\ ci_reset_ok c = true.
Proof.
  intros p inst children c g H. unfold candidate in H.
  destruct (Nat.eqb (ci_from_entry c) p) eqn:E1; [discriminate|].
  destruct (existsb (Nat.eqb (ci_from_instance c)) children) eqn:E2; simpl in H; [|discriminate].
  destruct (ci_eligible c) eqn:E3, (ci_proved_verdict c) eqn:E4; simpl in H; try discriminate.
  destruct (ci_circular c) eqn:E5; [discriminate|].
  destruct (ci_has_guarantee c) eqn:E6; [discriminate|].
  destruct (ci_edge_present c) eqn:E7, (Nat.eqb (ci_edge_parent c) inst) eqn:E8; simpl in H; try discriminate.
  destruct (list_nat_eqb (ci_source_design c) (ci_target_design c)) eqn:E9; simpl in H; [|discriminate].
  destruct (ci_result_proved c) eqn:E10, (ci_unbounded_method c) eqn:E11; simpl in H; try discriminate.
  destruct (ci_src_single_clock c && ci_dst_single_clock c); simpl in H; [|discriminate].
  destruct (rename (ci_bindings c) (ci_src_clock c)) as [clk|] eqn:E12; [|discriminate].
  destruct (toks_eqb clk (ci_dst_clock c)) eqn:E13, (Nat.eqb (ci_src_edge c) (ci_dst_edge c)) eqn:E14;
    simpl in H; try discriminate.
  destruct (ci_reset_ok c) eqn:E15, (ci_premises_ok c) eqn:E16; simpl in H; try discriminate.
  destruct (rename (ci_bindings c) (ci_sentence c)) as [s|] eqn:E17; [|discriminate].
  destruct (ci_label_fresh c && ci_frontend_ok c); simpl in H; [|discriminate].
  inversion H; subst; simpl.
  apply toks_eqb_eq in E13. subst.
  repeat split; auto.
  - apply Nat.eqb_neq. exact E1.
  - apply existsb_exists in E2 as [x [I X]]. apply Nat.eqb_eq in X. subst. exact I.
  - apply Nat.eqb_eq. exact E8.
  - apply list_nat_eqb_eq. exact E9.
  - apply Nat.eqb_eq. exact E14.
Qed.

(* OPTIMIZATION: the one-hop check runs twice on every candidate
   (Reuse.cpp:119 and Guarantee.cpp:172).  The first one alone already
   rejects every result that carries a lifted guarantee, so the second is
   dead in its only src/ caller (test/workflow/Reuse.cpp:154 calls
   buildGuarantee directly to exercise it). *)
Lemma second_one_hop_check_redundant : forall p inst children c,
  candidate p inst children c =
  (if ci_has_guarantee c then None else candidate p inst children c).
Proof.
  intros. destruct (ci_has_guarantee c) eqn:G; [|reflexivity].
  unfold candidate. rewrite G.
  destruct (Nat.eqb (ci_from_entry c) p); [reflexivity|].
  destruct (negb (existsb (Nat.eqb (ci_from_instance c)) children)); [reflexivity|].
  destruct (negb (ci_eligible c && ci_proved_verdict c)); [reflexivity|].
  destruct (ci_circular c); reflexivity.
Qed.

(* The end-to-end instance of the keyword bug: every check passes, and the
   recorded parent sentence still names the child's `true'. *)
Definition true_candidate : cand_in := {|
  ci_from_entry := 1; ci_from_instance := 20; ci_eligible := true; ci_proved_verdict := true;
  ci_circular := false; ci_has_guarantee := false; ci_result_proved := true; ci_unbounded_method := true;
  ci_source_design := [7]; ci_target_design := [7];
  ci_src_single_clock := true; ci_dst_single_clock := true;
  ci_src_clock := [TIdent "clk"]; ci_dst_clock := [TIdent "clk"]; ci_src_edge := 0; ci_dst_edge := 0;
  ci_reset_ok := true; ci_premises_ok := true;
  ci_sentence := [TIdent "always"; TOther "("; TIdent "y"; TOther "|->"; TIdent "true"; TOther ")"];
  ci_edge_present := true; ci_edge_parent := 10;
  ci_bindings := ("clk", {| b_usable := true; b_parent := "clk" |}) :: true_bindings;
  ci_label_fresh := true; ci_frontend_ok := true |}.

Theorem true_candidate_built :
  exists g, candidate 2 10 [20] true_candidate = Some g /\
    g_to_sentence g = [TIdent "always"; TOther "("; TIdent "y"; TOther "|->"; TIdent "true"; TOther ")"].
Proof. eexists. split; reflexivity. Qed.

(* ================================================================== *)
(* 5. The repaired code (2026-10-26).                                   *)

(* models src/workflow/ProvenAssumptions.cpp:25-29 after the repair: `true' and
   `false' left the keyword list. *)
Definition keywords_fixed : list string :=
  ["always"; "s_always"; "eventually"; "s_eventually"; "nexttime"; "s_nexttime"; "implies";
   "iff"; "and"; "or"; "not"; "until"; "until_with"; "s_until"; "s_until_with"; "throughout";
   "within"; "intersect"; "first_match"; "strong"; "weak"; "disable"; "accept_on"; "reject_on";
   "sync_accept_on"; "sync_reject_on"; "posedge"; "negedge"].

Definition is_keyword_fixed (s : string) : bool := existsb (String.eqb s) keywords_fixed.

(* models src/workflow/ProvenAssumptions.cpp:31 (booleanWord) *)
Definition boolean_word (s : string) : bool := String.eqb s "true" || String.eqb s "false".

(* models src/workflow/ProvenAssumptions.cpp:162: a boolean word is kept only when the
   edge has no binding of that name (edge["bindings"][name].is_null(); every
   declared port has an entry, usable or not). *)
Definition rename_tok_fixed (bs : list (string * binding)) (t : tok) : option tok :=
  match t with
  | TMember => None
  | TLit s => Some (TLit s)
  | TSys s call => if call then Some (TSys s call) else None
  | TIdent s =>
      if is_keyword_fixed s then Some (TIdent s)
      else match lookup s bs with
           | None => if boolean_word s then Some (TIdent s) else None
           | Some b => if b_usable b then Some (TIdent (b_parent b)) else None
           end
  | TOther s => Some (TOther s)
  end.

Fixpoint rename_fixed (bs : list (string * binding)) (ts : list tok) : option (list tok) :=
  match ts with
  | [] => Some []
  | t :: r =>
      match rename_tok_fixed bs t, rename_fixed bs r with
      | Some t', Some r' => Some (t' :: r')
      | _, _ => None
      end
  end.

(* Guarantee.h:13-14 now holds for every name that is not a reserved word
   of SystemVerilog (a port can never be named by a reserved word). *)
Theorem rename_fixed_substitution : forall bs s b out,
  is_keyword_fixed s = false ->
  lookup s bs = Some b -> b_usable b = true ->
  rename_fixed bs [TIdent s] = Some out -> out = [TIdent (b_parent b)].
Proof.
  intros bs s b out K L U H. simpl in H. rewrite K, L, U in H.
  inversion H; reflexivity.
Qed.

(* A bound port is never copied unchanged unless it is bound to itself. *)
Theorem rename_fixed_bound_never_kept : forall bs s b out,
  is_keyword_fixed s = false -> lookup s bs = Some b ->
  rename_fixed bs [TIdent s] = Some out -> b_parent b <> s -> out <> [TIdent s].
Proof.
  intros bs s b out K L H N E. simpl in H. rewrite K, L in H.
  destruct (b_usable b); [|discriminate].
  inversion H as [H1]. rewrite <- H1 in E. inversion E. auto.
Qed.

Theorem true_port_now_renamed :
  rename_fixed true_bindings [TIdent "y"; TOther "|->"; TIdent "true"]
  = Some [TIdent "y"; TOther "|->"; TIdent "t2"].
Proof. reflexivity. Qed.

(* With no port of that name, the literal stays a literal. *)
Theorem true_literal_kept :
  rename_fixed [("y", {| b_usable := true; b_parent := "y" |})]
    [TIdent "y"; TOther "|->"; TIdent "true"]
  = Some [TIdent "y"; TOther "|->"; TIdent "true"].
Proof. reflexivity. Qed.

(* models src/workflow/ProvenAssumptions.cpp:35 (zeroBased): #offset empty or 0 and
   not #increasing. *)
Definition zero_based (t : vtype) : bool := Nat.eqb (v_offset t) 0 && negb (v_increasing t).

(* models src/workflow/ProvenAssumptions.cpp:97-119 after the repair.  public = the
   parent signal is exposed by the parent wrapper (Guarantee.cpp:111-115);
   otherwise it is read as u_dut.<name> and must be zero based (:117-119). *)
Definition usable_fixed (b : bind_in) (public : bool) : bool :=
  usable b && (public || zero_based (bi_parent b)).

(* The type the renamed name has where the guarantee is read: a public port
   is redeclared [W-1:0] by the wrapper; u_dut.<name> keeps its declared
   range. *)
Definition read_type (b : bind_in) (public : bool) : vtype :=
  if public then normalised (bi_parent b) else bi_parent b.

(* Every usable binding now preserves every bit index: `y[i]' on the child
   wrapper and the renamed `x[i]' on the parent wrapper select the same
   position. *)
Theorem usable_fixed_index_preserved : forall b public i,
  usable_fixed b public = true ->
  position (normalised (bi_child b)) i = position (read_type b public) i.
Proof.
  intros b public i H. unfold usable_fixed, usable in H.
  repeat rewrite andb_true_iff in H.
  destruct H as [[[[[Wh Sy] T] _] _] P].
  unfold code_type_eq in T. apply andb_true_iff in T as [W _]. apply Nat.eqb_eq in W.
  unfold read_type. destruct public.
  - unfold position, normalised; simpl. rewrite W. reflexivity.
  - simpl in P. unfold zero_based in P. apply andb_true_iff in P as [O I].
    apply Nat.eqb_eq in O. apply negb_true_iff in I.
    unfold position, normalised; simpl. rewrite W, O, I. reflexivity.
Qed.

(* The reproducer of section 2 (Check/repro/wrong-bit) is now refused. *)
Theorem offset_binding_refused :
  usable_fixed {| bi_whole := true; bi_symbol := true; bi_child := child_y;
                  bi_parent := parent_wint; bi_under_parent := true; bi_first := true |} false = false.
Proof. reflexivity. Qed.

(* ... and so is the reversed range. *)
Theorem reversed_binding_refused :
  usable_fixed {| bi_whole := true; bi_symbol := true; bi_child := child_y;
                  bi_parent := {| v_width := 8; v_signed := false; v_offset := 0; v_increasing := true |};
                  bi_under_parent := true; bi_first := true |} false = false.
Proof. reflexivity. Qed.
