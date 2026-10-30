(* `veval check' / fast_refute on a stock .sby task: how SBY's status and
   logs become a verdict, and how a module-context (cut) round's verdict is
   accepted.

   models src/fast_refute/TaskBackend.cpp:23-59 (stockOutcome),
          src/fast_refute/TaskContext.cpp:89-140 (runConsflowContext round),
          src/fast_refute/TaskContext.cpp:194-213 (runSmtContext round),
          src/fast_refute/SbyConfig.cpp:49-50 (mode is bmc or prove).

   Abstractions: the SBY status receipt's first token becomes [status]
   (the process/receipt code mismatch and a missing receipt are folded into
   [receipt_ok]); per-engine log searches become booleans:
     - abc engine: [pdr] = engine string starts with "abc pdr" (:37),
       [abc_trace] = engine_i holds trace*.yw/.aiw (:38-41);
     - smtbmc engine: [logs] = both logfile_basecase.txt and
       logfile_induction.txt exist, [base_ok] = basecase log contains
       "Status: passed", [ind_ok] = induction log contains "Status: passed"
       and "Temporal induction successful" (:44-49); [bmc_failed] = the
       basecase log (prove) or logfile.txt (bmc) contains "BMC failed",
       [yw] = engine_i holds trace[0-9]*.yw (:50-55).
   None = an exception (TaskTimeout or a failed `need'). *)

From Stdlib Require Import List Bool Arith Lia Permutation.
Import ListNotations.
From VevalProof Require Import Verdict.Words.

Inductive status := PASS | FAIL | UNKNOWN | TIMEOUT | OtherStatus.
Inductive fmode := FBmc | FProve.     (* SbyConfig.cpp:50 refuses others *)

Inductive feng :=
| FAbc (pdr abc_trace : bool)
| FSmt (logs base_ok ind_ok bmc_failed yw : bool).

Definition is_pass s := match s with PASS => true | _ => false end.
Definition is_fail s := match s with FAIL => true | _ => false end.
Definition is_prove m := match m with FProve => true | _ => false end.
Definition is_bmc m := match m with FBmc => true | _ => false end.

(* One iteration of the engine loop, TaskBackend.cpp:32-56. *)
Definition engine_step (st : status) (md : fmode) (v : word) (e : feng) : word :=
  match e with
  | FAbc pdr tr =>
      let v1 := if is_pass st && is_prove md && pdr then WProved else v in
      if is_fail st && tr then WRefuted else v1
  | FSmt logs b i f y =>
      let v1 := if is_pass st && is_prove md && logs && b && i then WProved else v in
      if is_fail st && f && y then WRefuted else v1
  end.

Definition stock (receipt_ok : bool) (st : status) (md : fmode) (es : list feng) : option word :=
  if negb receipt_ok then None else
  match st with
  | TIMEOUT | OtherStatus => None                                   (* :28-30 *)
  | _ => Some (fold_left (engine_step st md)
                 es (if is_pass st && is_bmc md then WBoundedClean else WUnknown))  (* :31 *)
  end.

Definition proof_engine (e : feng) : bool :=
  match e with FAbc pdr _ => pdr | FSmt logs b i _ _ => logs && b && i end.
Definition cex_engine (e : feng) : bool :=
  match e with FAbc _ tr => tr | FSmt _ _ _ f y => f && y end.

(* Closed form: the loop result does not depend on engine order. *)
Lemma fold_closed : forall st md es v,
  fold_left (engine_step st md) es v =
  if is_pass st && is_prove md && existsb proof_engine es then WProved
  else if is_fail st && existsb cex_engine es then WRefuted
  else v.
Proof.
  intros st md es; induction es as [|e es IH]; intros v; simpl.
  - destruct (is_pass st && is_prove md), (is_fail st); reflexivity.
  - rewrite IH; destruct (existsb proof_engine es), (existsb cex_engine es);
    destruct e as [pdr tr | logs b i f y]; simpl;
    [destruct pdr, tr | destruct logs, b, i, f, y | destruct pdr, tr | destruct logs, b, i, f, y
    |destruct pdr, tr | destruct logs, b, i, f, y | destruct pdr, tr | destruct logs, b, i, f, y];
    destruct st, md; reflexivity.
Qed.

Lemma existsb_perm : forall A (p : A -> bool) l l', Permutation l l' -> existsb p l = existsb p l'.
Proof.
  intros A p l l' H; induction H; simpl; try congruence.
  destruct (p x), (p y); reflexivity.
Qed.

Theorem stock_order_independent : forall r st md es es',
  Permutation es es' -> stock r st md es = stock r st md es'.
Proof.
  intros r st md es es' H; unfold stock; destruct (negb r); [reflexivity|].
  destruct st; try reflexivity;
    rewrite !fold_closed, (existsb_perm _ proof_engine _ _ H), (existsb_perm _ cex_engine _ _ H);
    reflexivity.
Qed.

Theorem stock_bmc_never_proved : forall r st es, stock r st FBmc es <> Some WProved.
Proof.
  intros r st es; unfold stock; destruct (negb r); [discriminate|].
  destruct st; try discriminate; rewrite fold_closed; simpl;
    try (destruct (existsb cex_engine es)); discriminate.
Qed.

Theorem stock_prove_never_bounded : forall r st es, stock r st FProve es <> Some WBoundedClean.
Proof.
  intros r st es; unfold stock; destruct (negb r); [discriminate|].
  destruct st; try discriminate; rewrite fold_closed; simpl;
    try (destruct (existsb proof_engine es)); try (destruct (existsb cex_engine es)); discriminate.
Qed.

(* `proved' from smtbmc engines needs one engine whose base case AND
   induction both passed (and the induction log says it closed). *)
Theorem stock_smt_proved_needs_both_receipts : forall r st es,
  Forall (fun e => match e with FSmt _ _ _ _ _ => True | _ => False end) es ->
  stock r st FProve es = Some WProved ->
  st = PASS /\ exists logs f y, In (FSmt logs true true f y) es /\ logs = true.
Proof.
  intros r st es Hs H; unfold stock in H; destruct (negb r); [discriminate|].
  destruct st; try discriminate; rewrite fold_closed in H; simpl in H.
  - destruct (existsb proof_engine es) eqn:E; [|discriminate].
    split; [reflexivity|].
    apply existsb_exists in E; destruct E as [e [I P]].
    rewrite Forall_forall in Hs; specialize (Hs e I).
    destruct e as [|logs b i f y]; [contradiction|].
    simpl in P; apply andb_true_iff in P; destruct P as [P1 P3];
      apply andb_true_iff in P1; destruct P1 as [P1 P2]; subst.
    exists true, f, y; auto.
  - destruct (existsb cex_engine es); discriminate.
  - discriminate.
Qed.

(* `refuted' needs SBY's FAIL and a counterexample trace. *)
Theorem stock_refuted_needs_fail_and_trace : forall r st md es,
  stock r st md es = Some WRefuted -> st = FAIL /\ existsb cex_engine es = true.
Proof.
  intros r st md es H; unfold stock in H; destruct (negb r); [discriminate|].
  destruct st; try discriminate; rewrite fold_closed in H; simpl in H.
  - destruct md; simpl in H; [discriminate|]; destruct (existsb proof_engine es); discriminate.
  - destruct (existsb cex_engine es) eqn:E; [auto|discriminate].
  - discriminate.
Qed.

(* An induction-step failure alone (no "BMC failed" in the base-case log,
   only trace_induct.yw) never refutes. *)
Theorem induction_step_failure_never_refuted : forall r st md es,
  Forall (fun e => match e with FSmt _ _ _ f _ => f = false | _ => False end) es ->
  stock r st md es <> Some WRefuted.
Proof.
  intros r st md es Hs H; apply stock_refuted_needs_fail_and_trace in H.
  destruct H as [_ E]; apply existsb_exists in E; destruct E as [e [I P]].
  rewrite Forall_forall in Hs; specialize (Hs e I).
  destruct e; [contradiction|]; simpl in P; subst; discriminate.
Qed.

(* An unexpected SBY status token never yields a word: it is an error. *)
Theorem unexpected_status_is_error : forall r md es, stock r OtherStatus md es = None.
Proof. intros; unfold stock; destruct (negb r); reflexivity. Qed.

(* ------------------------------------------------------------------ *)
(* Context rounds.                                                     *)

Inductive ocheck := CRefuted | CBoundedClean | CUnknown | CUnavailable.  (* TaskBackend.h:15 *)

(* models src/fast_refute/TaskContext.cpp:89-138 for one round.
   [scope_empty] = the round runs on the whole design, uncut (:53-55). *)
Definition rtlil_round (scope_empty : bool) (v : word) (c : ocheck) : word :=
  match v with
  | WProved | WBoundedClean => v
  | WRefuted => match c with
                | CRefuted => WRefuted
                | _ => if scope_empty then WRefuted else WUnknown
                end
  | _ => v
  end.

(* Rule 7: on a CUT design, `refuted' only after the original-model check. *)
Theorem cut_refuted_is_confirmed : forall v c,
  rtlil_round false v c = WRefuted -> c = CRefuted /\ v = WRefuted.
Proof. intros v c; destruct v; simpl; try discriminate; destruct c; try discriminate; auto. Qed.

(* HAZARD H4: on the uncut whole design the engine's FAIL stands even when
   the independent original-model check DISAGREES (bounded-clean at a depth
   covering the trace).  Rule 7 allows it (no cut), but the disagreement is
   only in the reason text. *)
Theorem whole_design_keeps_refuted_on_disagreement :
  rtlil_round true WRefuted CBoundedClean = WRefuted.
Proof. reflexivity. Qed.

(* models src/fast_refute/TaskContext.cpp:194-213 (smtbmc shim context):
   a refutation is always confirmed, whatever the scope. *)
Definition smt_round (v : word) (c : ocheck) : word :=
  match v with
  | WRefuted => match c with CRefuted => WRefuted | _ => WUnknown end
  | _ => v
  end.

Theorem smt_round_refuted_confirmed : forall v c,
  smt_round v c = WRefuted -> c = CRefuted.
Proof. intros v c; destruct v; simpl; try discriminate; destruct c; congruence. Qed.

(* The round never upgrades: it maps refuted to refuted/unknown and keeps
   every other word. *)
Theorem rounds_never_upgrade : forall se v c,
  (rtlil_round se v c = v \/ (v = WRefuted /\ rtlil_round se v c = WUnknown)) /\
  (smt_round v c = v \/ (v = WRefuted /\ smt_round v c = WUnknown)).
Proof.
  intros se v c; destruct v; simpl; auto; destruct c, se; auto.
Qed.
