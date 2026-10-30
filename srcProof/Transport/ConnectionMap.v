(* Model of the binding side of src/transport/ConnectionMap.cpp:
   `classify' (lines 96-114), the per-equality `record'/`owner' logic of
   `connectionMap' (lines 266-305), and how PropertyTransport.cpp `invert'
   (lines 1150-1250) consumes the four kinds.

   Abstractions:
   - CBMC exprt is cut down to the shapes classify distinguishes
     (ConnectionMap.cpp:97-113): a symbol, a constant, a typecast, the
     "selection/aggregate" ids of lines 103-106 (one constructor, `ESel'),
     and everything else (`EOther').  Each node carries its bit width as a
     nat so that width-changing casts can be talked about; classify itself
     never looks at widths.
   - A hierarchical name is (scope, base): scope is the instance path as a
     list of nat, base the last component.  displayName/rfind('.') at
     ConnectionMap.cpp:269-275 is "drop the last component".
   - Instance edges are the list of instance paths that byInstance holds
     (ConnectionMap.cpp:238-240).
   - The "nested instance handle" filter (ConnectionMap.cpp:291-296) is a
     predicate on names, given as input. *)

From Stdlib Require Import List Arith Lia Bool.
Import ListNotations.
Set Warnings "-register-all".

Record name := Name { scope : list nat; base : nat }.

Definition name_eqb (a b : name) : bool :=
  (if list_eq_dec Nat.eq_dec (scope a) (scope b) then true else false) && Nat.eqb (base a) (base b).

Inductive expr :=
| ESym   : name -> nat -> expr                (* symbol, width *)
| EConst : nat -> expr                        (* constant, width *)
| ECast  : nat -> expr -> expr                (* typecast to a width *)
| ESel   : nat -> list expr -> expr           (* extractbit(s)/index/member/concat/array/vector/struct *)
| EOther : nat -> list expr -> expr.          (* any other operator *)

Definition width (e : expr) : nat :=
  match e with
  | ESym _ w | EConst w | ECast w _ | ESel w _ | EOther w _ => w
  end.

(* models src/transport/ConnectionMap.h:40-45 *)
Inductive kind := Whole | Partial | Constant | Computed.

Definition kind_eqb (a b : kind) : bool :=
  match a, b with
  | Whole, Whole | Partial, Partial | Constant, Constant | Computed, Computed => true
  | _, _ => false
  end.

(* models src/transport/ConnectionMap.cpp:96-114 *)
Fixpoint classify (e : expr) : kind :=
  match e with
  | ESym _ _ => Whole
  | EConst _ => Constant
  | ECast _ op => classify op
  | ESel _ ops =>
      if existsb (fun op => kind_eqb (classify op) Computed) ops
      then Computed else Partial
  | EOther _ _ => Computed
  end.

(* PROVED: classification is total (trivially, it is a function into four
   kinds) and a Whole binding is always a chain of casts over one symbol. *)
Fixpoint stripCasts (e : expr) : expr :=
  match e with ECast _ op => stripCasts op | _ => e end.

Theorem classify_whole_shape : forall e,
  classify e = Whole -> exists n w, stripCasts e = ESym n w.
Proof.
  induction e as [n w| w | w op IH | w ops | w ops]; simpl; intros H.
  - eauto.
  - discriminate.
  - apply IH. exact H.
  - destruct (existsb _ ops); discriminate.
  - discriminate.
Qed.

(* HAZARD: Whole does not mean "the same bits".  The header says Whole
   "transports unchanged" (ConnectionMap.h:41), but classify looks through
   every typecast, width-changing ones included.  An input port of 4 bits
   bound to an 8-bit signal arrives from synthesis as
   `u.p == (unsignedbv[4]) top.wide' (verilog_synthesis.cpp:1424) and is
   classified Whole; `veval sigma' prints exactly
   `in top.u.p <- cast(top.wide, unsignedbv[4]) [whole]'. *)
Definition truncating_binding : expr := ECast 4 (ESym (Name [0] 7) 8).

Theorem classify_whole_changes_width :
  classify truncating_binding = Whole /\
  width truncating_binding <> width (stripCasts truncating_binding).
Proof. simpl. split; [reflexivity|lia]. Qed.

(* HAZARD: Partial does not mean "a fixed set of bits".  A select with a
   signal as its index, `.r(bus[i])', is ESel over two symbols and is
   classified Partial (veval sigma prints `extractbit(top.bus, top.i)
   [partial]').  Only fixedMemberLayout (PropertyTransport.cpp:469,
   `if (!index.has_value()) return false') keeps it from being used. *)
Definition dynamic_select : expr :=
  ESel 1 [ESym (Name [0] 1) 8; ESym (Name [0] 2) 3].

Theorem classify_dynamic_select_partial : classify dynamic_select = Partial.
Proof. reflexivity. Qed.

(* ---- which kinds give transport anything ---------------------------------- *)

Record binding := Binding {
  bport : name;
  bparentSyms : list name;   (* PortBinding::parentSymbols, ConnectionMap.cpp:137-146 *)
  bkind : kind;
  bmembers : list name       (* fixedMemberLayout result's sources; empty unless Partial *)
}.

(* The two maps `invert' fills that a substitution is later built from:
   inverse.whole (PropertyTransport.cpp:1167-1179) and inverse.slices
   (PropertyTransport.cpp:1181-1206).  Keys before canonicalisation. *)
(* models src/transport/PropertyTransport.cpp:1163-1206 *)
Definition invertKeys (b : binding) : list name :=
  match bkind b with
  | Whole => match bparentSyms b with [s] => [s] | _ => [] end
  | Partial => filter (fun s => existsb (name_eqb s) (bmembers b)) (bparentSyms b)
  | Constant | Computed => []
  end.

(* PROVED: only Whole and Partial bindings contribute anything a property can
   be rewritten through; Constant and Computed only feed refusal reasons. *)
Theorem only_whole_partial_transport : forall bs k,
  In k (flat_map invertKeys bs) ->
  exists b, In b bs /\ (bkind b = Whole \/ bkind b = Partial).
Proof.
  intros bs k H. apply in_flat_map in H as [b [Hb Hk]].
  exists b. split; auto. unfold invertKeys in Hk.
  destruct (bkind b); auto; contradiction.
Qed.

(* ---- which equalities become bindings of which edge ---------------------- *)

(* models src/transport/ConnectionMap.cpp:266-278 *)
Definition owner (edges : list (list nat)) (side : expr) : option (list nat) :=
  match side with
  | ESym n _ =>
      if existsb (fun i => if list_eq_dec Nat.eq_dec i (scope n) then true else false) edges
      then Some (scope n) else None
  | _ => None
  end.

Record recorded := Recorded { rinstance : list nat; rport : expr; rparent : expr;
                              risOutput : bool; rkind : kind }.

(* models src/transport/ConnectionMap.cpp:286-304 *)
Definition record (edges : list (list nat)) (isHandle : name -> bool)
           (port parentSide : expr) (isOutput : bool) : list recorded :=
  match owner edges port, port with
  | Some i, ESym n _ =>
      if isHandle n then [] else [Recorded i port parentSide isOutput (classify parentSide)]
  | _, _ => []
  end.

Definition recordEquality edges isHandle (lhs rhs : expr) : list recorded :=
  record edges isHandle lhs rhs false ++ record edges isHandle rhs lhs true.

(* BUG: an output port whose declared type differs from the net it is
   connected to is not recorded at all.  For an output, synthesis emits
   `value == typecast(port, value.type)' (verilog_synthesis.cpp:1414-1418,
   `conditional_cast' adds the cast whenever the types differ, e.g. signed
   vs unsigned of the same width).  `owner' only accepts a bare symbol
   (ConnectionMap.cpp:267), so neither call to `record' fires.

   Concrete: child `output logic signed [7:0] s', parent
   `output logic [7:0] y', `child u(.s(y))'.  `veval sigma' lists no binding
   for top.u.s, and `veval transport' reports a property over `y'
   "does not reach this instance" while the identical property over an
   unsigned output `x' lands (scratch file i.sv in the report).  The header
   (ConnectionMap.h:20-21) says every binding falls into one of the four
   kinds. *)
Definition top_y : name := Name [0] 20.        (* top.y *)
Definition u_s : name := Name [0; 1] 3.         (* top.u.s *)
Definition edges_u : list (list nat) := [[0; 1]].

Theorem output_cast_binding_dropped :
  recordEquality edges_u (fun _ => false) (ESym top_y 8) (ECast 8 (ESym u_s 8)) = [].
Proof. reflexivity. Qed.

(* The same output without a cast is recorded, as an output of top.u. *)
Theorem output_plain_binding_recorded :
  recordEquality edges_u (fun _ => false) (ESym top_y 8) (ESym u_s 8) =
  [Recorded [0; 1] (ESym u_s 8) (ESym top_y 8) true Whole].
Proof. reflexivity. Qed.

(* HAZARD: an equality wholly inside the child -- its own `assign w = k' --
   is recorded as an INPUT binding of the child with port `w', which is not
   a port.  `veval sigma' prints e.g. `in top.u.k <- cast(0, B) [constant]'
   for `assign k = 1'b0' inside the child.  Transport is unaffected only
   because parentSymbols drops names below the instance
   (ConnectionMap.cpp:89), and ModuleSpec.cpp:1319 re-checks `is_input'
   before using a Constant binding.  GraphExport.cpp:122-125 does NOT
   re-check: such equalities enter `fixed_bindings', and ports_bound /
   bits_bound (GraphExport.cpp:130-131) count internal wires as ports. *)
Definition u_w : name := Name [0; 1] 5.
Definition u_k : name := Name [0; 1] 6.

Theorem internal_assign_recorded_as_input :
  recordEquality edges_u (fun _ => false) (ESym u_w 1) (EConst 1) =
  [Recorded [0; 1] (ESym u_w 1) (EConst 1) false Constant].
Proof. reflexivity. Qed.

(* ---- the repaired record (2026-10-26) ----------------------------------- *)

(* models src/transport/ConnectionMap.cpp:286-322 after the repair: an
   output port that arrives as `net == (T_net) port', with T_net and the
   port's type bit vectors of the same width, is recorded as
   `port <- (T_port) net'.  The model's ECast carries only a width, so
   "unsignedbv/signedbv of equal width" is "a cast to the operand's own
   width"; on bit patterns such a cast is the identity, so the inverted
   equality states the same bits. *)
Definition invertSameWidth (port parentSide : expr) : expr * expr :=
  match port with
  | ECast w (ESym n w') => if Nat.eqb w w' then (ESym n w', ECast w' parentSide) else (port, parentSide)
  | _ => (port, parentSide)
  end.

Definition record_fixed (edges : list (list nat)) (isHandle : name -> bool)
           (port parentSide : expr) (isOutput : bool) : list recorded :=
  let '(p, ps) := invertSameWidth port parentSide in record edges isHandle p ps isOutput.

Definition recordEquality_fixed edges isHandle (lhs rhs : expr) : list recorded :=
  record_fixed edges isHandle lhs rhs false ++ record_fixed edges isHandle rhs lhs true.

(* The reproducer (Transport/repro/cast.sv) now binds top.u.s, as an output,
   and the kind is still Whole. *)
Theorem output_cast_binding_fixed :
  recordEquality_fixed edges_u (fun _ => false) (ESym top_y 8) (ECast 8 (ESym u_s 8)) =
  [Recorded [0; 1] (ESym u_s 8) (ECast 8 (ESym top_y 8)) true Whole].
Proof. reflexivity. Qed.

(* Nothing changes for a port that is not a cast. *)
Theorem record_fixed_conservative : forall edges isHandle port ps isOutput,
  (forall w op, port <> ECast w op) ->
  record_fixed edges isHandle port ps isOutput = record edges isHandle port ps isOutput.
Proof.
  intros edges isHandle port ps isOutput H. unfold record_fixed, invertSameWidth.
  destruct port; try reflexivity. exfalso. eapply H. reflexivity.
Qed.

(* The inversion never changes the kind the parent side is classified as,
   because classify looks through casts. *)
Theorem record_fixed_kind : forall edges isHandle port ps isOutput r,
  In r (record_fixed edges isHandle port ps isOutput) -> rkind r = classify ps.
Proof.
  intros edges isHandle port ps isOutput r H. unfold record_fixed, invertSameWidth in H.
  assert (G : forall p q, classify q = classify ps -> In r (record edges isHandle p q isOutput) ->
                          rkind r = classify ps).
  { intros p q E I. unfold record in I.
    destruct (owner edges p); [|contradiction]. destruct p; try contradiction.
    destruct (isHandle n); [contradiction|]. destruct I as [I|[]]. subst. exact E. }
  destruct port as [| | w op | |]; try (cbv beta iota in H; apply (G _ _ eq_refl H)).
  destruct op as [n w'| | | |]; try (cbv beta iota in H; apply (G _ _ eq_refl H)).
  destruct (Nat.eqb w w'); cbv beta iota in H;
    [apply (G (ESym n w') (ECast w' ps) eq_refl H) | apply (G _ _ eq_refl H)].
Qed.

(* A width-changing cast on an output port is still not inverted (it would
   not be a bijection): such a port stays unbound, as before. *)
Theorem width_changing_output_still_dropped :
  recordEquality_fixed edges_u (fun _ => false) (ESym top_y 8) (ECast 8 (ESym u_s 4)) = [].
Proof. reflexivity. Qed.
