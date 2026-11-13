(* The native SBY cell: how one stage's SBY status becomes an adapter token,
   and how a ladder of stages becomes the cell's single token.

   models src/verification/SbyRunner.cpp:151-267 (auditPremises, runSby).

   Abstractions (all stated where used):
   - SBY's status file (work/status, first token) becomes [sby_status];
     a missing file is the C++ default "ERROR" (Sby.cpp:219-220).
   - The regexes over SBY's stdout become booleans/tokens:
     "Temporal induction successful" -> [st_induction_closed] (Sby.cpp:136),
     "returned pass for basecase|...basecase: pass" -> [st_basecase_completed]
     (Sby.cpp:137), the capture of "engine_0 (...) returned X for basecase"
     -> [st_basecase] (Sby.cpp:140).
   - A VCD trace becomes a record: whether its file name contains "induct"
     (Sby.cpp:153), whether it can be opened (Sby.cpp:160), and whether the
     VCD read-back found every premise witness declared and 1 in every frame
     (Sby.cpp:159-180, collapsed to one boolean [tr_premises_hold]).
   - The liveness lasso check (Sby.cpp:244-250) becomes [st_lasso_checked];
     [st_live_compiled] is liveness_reduction.status == "compiled".
   - The deadline/cancellation checkpoints (Sby.cpp:11-14) become
     [st_expired] (stage start) and an [AuditExpired] audit result. *)

From Stdlib Require Import List Bool Arith Lia.
Import ListNotations.
From VevalProof Require Import Verdict.Words.

(* Stage mode string, Sby.cpp:207; compared with == "prove" / == "bmc". *)
Inductive mode := MProve | MBmc | MOtherMode.

(* request["engines"], Sby.cpp:201; only == "abc pdr" is tested (:257). *)
Inductive engines := EAbcPdr | ESmtbmc | EOtherEngines.

(* First token of work/status, overridden by TIMEOUT (Sby.cpp:219-221).
   SOther is any token the code does not compare against (e.g. UNKNOWN). *)
Inductive sby_status := SPass | SFail | SError | STimeout | SOther.

(* The regex capture for "returned X for basecase" (Sby.cpp:140); empty when
   the summary line is absent. *)
Inductive phase_tok := PAbsent | PPass | PFail | POtherTok.

Record trace := {
  tr_induct : bool;          (* file name contains "induct", Sby.cpp:153 *)
  tr_readable : bool;        (* std::ifstream opened, Sby.cpp:160 *)
  tr_premises_hold : bool    (* witnesses declared and 1 in every frame *)
}.

Record stage := {
  st_mode : mode;
  st_depth : nat;
  st_expired : bool;               (* checkpoint at Sby.cpp:206 throws *)
  st_status_file : sby_status;     (* SPass/SFail/SError/SOther *)
  st_timed_out : bool;             (* done.timedOut, Sby.cpp:221 *)
  st_stopped : bool;               (* done.stopped, Sby.cpp:262 *)
  st_cleanup : bool;               (* done.cleanupComplete, Sby.cpp:241 *)
  st_induction_closed : bool;
  st_basecase_completed : bool;
  st_basecase : phase_tok;
  st_traces : list trace;
  st_live_compiled : bool;
  st_lasso_checked : bool;
  st_audit_expired : bool          (* checkpoint inside the audit loop *)
}.

(* The adapter's vocabulary (the strings passed to finish()). *)
Inductive token :=
| TProvedByInduction            (* "proved-by-induction" *)
| TBoundedClean (k : nat)       (* "bounded-clean-to-K=" ++ k *)
| TRefuted                      (* "refuted" *)
| TRefutedUnaudited             (* "refuted-unaudited" *)
| TUnknownAfter                 (* "unknown-after-escalation" *)
| TBlocked                      (* "blocked" *)
| TAdapterTimeout               (* "adapter-timeout" (Expired) *)
| TRefused                      (* "refused-by-translator" (Unsupported) *)
| TPrepared.                    (* "prepared" *)

(* The premise audit's outcome, models Sby.cpp:151-183. *)
Inductive audit :=
| AHold | ANotBasecaseFailure | ANoTrace | AFalseOrAbsent
| AuditUnsupported   (* Unsupported("trace unreadable"), Sby.cpp:160 *)
| AuditExpired.      (* checkpoint inside the loop, Sby.cpp:172 *)

Definition basecase_traces (ts : list trace) := filter (fun t => negb (tr_induct t)) ts.

(* models src/verification/SbyRunner.cpp:151-183 *)
Definition audit_premises (s : stage) : audit :=
  match st_basecase s with
  | PPass | POtherTok => ANotBasecaseFailure          (* :156 base!="" && !="FAIL" *)
  | PAbsent | PFail =>
      match basecase_traces (st_traces s) with
      | [] => ANoTrace                                   (* :157 *)
      | traced =>
          if existsb (fun t => negb (tr_readable t)) traced then AuditUnsupported
          else if st_audit_expired s then AuditExpired
          else if forallb tr_premises_hold traced then AHold
          else AFalseOrAbsent
      end
  end.

Inductive step := Stop (t : token) | Continue.

Definition effective_status (s : stage) : sby_status :=
  if st_timed_out s then STimeout else st_status_file s.      (* :221 *)

(* One rung, models src/verification/SbyRunner.cpp:205-262.  [live] is
   !items(wrapper["liveness"]).empty() (:204). *)
Definition run_stage (eng : engines) (live : bool) (s : stage) : step :=
  if st_expired s then Stop TAdapterTimeout else
  if negb (st_cleanup s) then Stop TBlocked else                      (* :241 *)
  match effective_status s with
  | SFail =>                                                          (* :242-254 *)
      let live_checked := negb live || (st_live_compiled s && st_lasso_checked s) in
      match audit_premises s with
      | AuditUnsupported => Stop TRefused
      | AuditExpired => Stop TAdapterTimeout
      | AHold => if live_checked then Stop TRefuted else Stop TRefutedUnaudited
      | _ => Stop TRefutedUnaudited
      end
  | SPass =>                                                          (* :256-260 *)
      let receipt := match eng with
                     | EAbcPdr => true
                     | _ => st_induction_closed s && st_basecase_completed s
                     end in
      match st_mode s with
      | MProve => if receipt && (negb live || st_live_compiled s)
                  then Stop TProvedByInduction else Stop TUnknownAfter
      | MBmc => if negb live then Stop (TBoundedClean (st_depth s)) else Stop TUnknownAfter
      | MOtherMode => Stop TUnknownAfter
      end
  | SError => Stop TBlocked                                           (* :261 *)
  | _ => if st_stopped s then Stop TUnknownAfter else Continue        (* :262 *)
  end.

(* The ladder: first rung that stops wins; exhausting it is
   "unknown-after-escalation" (Sby.cpp:205-264). *)
Fixpoint run_ladder (eng : engines) (live : bool) (ss : list stage) : token :=
  match ss with
  | [] => TUnknownAfter
  | s :: rest => match run_stage eng live s with
                 | Stop t => t
                 | Continue => run_ladder eng live rest
                 end
  end.

(* The whole cell.  [encodable] is the translator check at Sby.cpp:195, and
   [prepare] is request["prepare_only"] (:200). *)
Definition run_cell (encodable prepare : bool) (eng : engines) (live : bool)
  (ss : list stage) : token :=
  if negb encodable then TRefused
  else if prepare then TPrepared
  else run_ladder eng live ss.

(* ------------------------------------------------------------------ *)
(* Rule 7: a proof token only from a prove rung with a full receipt.  *)

Lemma stage_proved_inv : forall eng live s,
  run_stage eng live s = Stop TProvedByInduction ->
  st_mode s = MProve /\ effective_status s = SPass /\
  (eng = EAbcPdr \/ (st_induction_closed s = true /\ st_basecase_completed s = true)).
Proof.
  intros eng live s H; unfold run_stage in H.
  destruct (st_expired s); [discriminate|].
  destruct (negb (st_cleanup s)); [discriminate|].
  destruct (effective_status s) eqn:E.
  - destruct (st_mode s) eqn:M; try (destruct (negb live); discriminate); try discriminate.
    destruct eng.
    + split; [reflexivity|split; [reflexivity|left; reflexivity]].
    + destruct (st_induction_closed s), (st_basecase_completed s); simpl in H;
        try discriminate; auto.
    + destruct (st_induction_closed s), (st_basecase_completed s); simpl in H;
        try discriminate; auto.
  - destruct (audit_premises s); try discriminate.
    destruct (negb live || (st_live_compiled s && st_lasso_checked s)); discriminate.
  - discriminate.
  - destruct (st_stopped s); discriminate.
  - destruct (st_stopped s); discriminate.
Qed.

Theorem smtbmc_proved_needs_basecase_and_induction : forall live s,
  run_stage ESmtbmc live s = Stop TProvedByInduction ->
  st_mode s = MProve /\ st_basecase_completed s = true /\ st_induction_closed s = true.
Proof.
  intros live s H; destruct (stage_proved_inv _ _ _ H) as [M [_ [E|[I B]]]];
    [discriminate|auto].
Qed.

Lemma ladder_token_from_stage : forall eng live ss t,
  run_ladder eng live ss = t -> t <> TUnknownAfter ->
  exists s, In s ss /\ run_stage eng live s = Stop t.
Proof.
  intros eng live ss; induction ss as [|s rest IH]; simpl; intros t H N.
  - congruence.
  - destruct (run_stage eng live s) eqn:R.
    + exists s; split; [left; reflexivity|congruence].
    + destruct (IH t H N) as [s' [I R']]; exists s'; split; [right|]; assumption.
Qed.

(* A ladder with no prove rung never yields the proof token. *)
Theorem bmc_ladder_never_proved : forall eng live ss,
  (forall s, In s ss -> st_mode s <> MProve) ->
  run_ladder eng live ss <> TProvedByInduction.
Proof.
  intros eng live ss Hm H.
  destruct (ladder_token_from_stage _ _ _ _ H ltac:(discriminate)) as [s [I R]].
  destruct (stage_proved_inv _ _ _ R) as [M _]; exact (Hm s I M).
Qed.

Theorem bmc_cell_never_proved : forall enc prep eng live ss,
  (forall s, In s ss -> st_mode s <> MProve) ->
  run_cell enc prep eng live ss <> TProvedByInduction.
Proof.
  intros enc prep eng live ss Hm; unfold run_cell.
  destruct (negb enc); [discriminate|]; destruct prep; [discriminate|].
  apply bmc_ladder_never_proved; exact Hm.
Qed.

(* Symmetrically, a pure proof ladder never answers bounded-clean. *)
Theorem prove_ladder_never_bounded : forall eng live ss k,
  (forall s, In s ss -> st_mode s <> MBmc) ->
  run_ladder eng live ss <> TBoundedClean k.
Proof.
  intros eng live ss k Hm H.
  destruct (ladder_token_from_stage _ _ _ _ H ltac:(discriminate)) as [s [I R]].
  apply (Hm s I); unfold run_stage in R.
  destruct (st_expired s); [discriminate|].
  destruct (negb (st_cleanup s)); [discriminate|].
  destruct (effective_status s).
  - destruct (st_mode s); try reflexivity;
      [destruct (_ && _); discriminate | discriminate].
  - destruct (audit_premises s); try discriminate;
      destruct (_ || _); discriminate.
  - discriminate.
  - destruct (st_stopped s); discriminate.
  - destruct (st_stopped s); discriminate.
Qed.

(* ------------------------------------------------------------------ *)
(* Refutation needs a base-case failure, a base-case trace, and held  *)
(* premises; an induction-step failure alone never refutes.           *)

Lemma all_readable_held : forall l,
  existsb (fun t => negb (tr_readable t)) l = false ->
  forallb tr_premises_hold l = true ->
  Forall (fun t => tr_readable t = true /\ tr_premises_hold t = true) l.
Proof.
  induction l as [|t l IH]; simpl; intros X F; [constructor|].
  apply orb_false_iff in X; destruct X as [X1 X2].
  apply andb_true_iff in F; destruct F as [F1 F2].
  constructor; [split; [apply negb_false_iff; exact X1 | exact F1] | apply IH; assumption].
Qed.

Theorem stage_refuted_inv : forall eng live s,
  run_stage eng live s = Stop TRefuted ->
  effective_status s = SFail /\
  (st_basecase s = PAbsent \/ st_basecase s = PFail) /\
  basecase_traces (st_traces s) <> [] /\
  Forall (fun t => tr_readable t = true /\ tr_premises_hold t = true)
         (basecase_traces (st_traces s)).
Proof.
  intros eng live s H; unfold run_stage in H.
  destruct (st_expired s); [discriminate|].
  destruct (negb (st_cleanup s)); [discriminate|].
  destruct (effective_status s) eqn:E.
  - destruct (st_mode s); try discriminate;
      [destruct (_ && _); discriminate | destruct (negb live); discriminate].
  - destruct (audit_premises s) eqn:A; try discriminate.
    unfold audit_premises in A.
    destruct (st_basecase s) eqn:B; try discriminate;
    (destruct (basecase_traces (st_traces s)) as [|t0 rest] eqn:T; [discriminate|];
     destruct (existsb (fun t => negb (tr_readable t)) (t0 :: rest)) eqn:X; [discriminate|];
     destruct (st_audit_expired s); [discriminate|];
     destruct (forallb tr_premises_hold (t0 :: rest)) eqn:F; [|discriminate];
     split; [reflexivity|]; split; [auto|]; split; [discriminate|];
     apply all_readable_held; assumption).
  - discriminate.
  - destruct (st_stopped s); discriminate.
  - destruct (st_stopped s); discriminate.
Qed.

(* SBY names the induction half's counterexample trace_induct.vcd; a failure
   that left only such traces is never a refutation. *)
Theorem induction_only_traces_never_refuted : forall eng live s,
  Forall (fun t => tr_induct t = true) (st_traces s) ->
  run_stage eng live s <> Stop TRefuted.
Proof.
  intros eng live s Hi H.
  destruct (stage_refuted_inv _ _ _ H) as [_ [_ [Hne _]]].
  apply Hne; unfold basecase_traces.
  clear H Hne; induction Hi as [|t ts Ht _ IH]; [reflexivity|].
  simpl; rewrite Ht; simpl; exact IH.
Qed.

(* When SBY's own summary says the base case passed, the FAIL is not a
   base-case failure and is never reported as a refutation. *)
Theorem basecase_pass_never_refuted : forall eng live s,
  st_basecase s = PPass -> run_stage eng live s <> Stop TRefuted.
Proof.
  intros eng live s B H; destruct (stage_refuted_inv _ _ _ H) as [_ [[X|X] _]];
    congruence.
Qed.

(* ------------------------------------------------------------------ *)
(* Unexpected status tokens.                                           *)

(* An SBY status the code does not expect (anything but PASS/FAIL/ERROR,
   e.g. UNKNOWN or a future token) never produces a word: the ladder moves
   on (or says unknown when cancelled). *)
Theorem unexpected_status_no_word : forall eng live s,
  st_expired s = false -> st_cleanup s = true -> effective_status s = SOther ->
  run_stage eng live s = Continue \/ run_stage eng live s = Stop TUnknownAfter.
Proof.
  intros eng live s X C E; unfold run_stage; rewrite X, C, E; simpl.
  destruct (st_stopped s); auto.
Qed.

(* ------------------------------------------------------------------ *)
(* BUG (see FINDINGS.md B2): a counterexample whose base-case trace    *)
(* cannot be opened is reported as a translator refusal, which the     *)
(* consflow_engine adapter turns into outcome `unsupported'.            *)

Definition fail_with_unreadable_trace : stage := {|
  st_mode := MBmc; st_depth := 25; st_expired := false;
  st_status_file := SFail; st_timed_out := false; st_stopped := false;
  st_cleanup := true; st_induction_closed := false;
  st_basecase_completed := false; st_basecase := PAbsent;
  st_traces := [ {| tr_induct := false; tr_readable := false; tr_premises_hold := true |} ];
  st_live_compiled := false; st_lasso_checked := false; st_audit_expired := false |}.

Theorem bug_unreadable_counterexample_is_refusal :
  run_cell true false ESmtbmc false [fail_with_unreadable_trace] = TRefused.
Proof. reflexivity. Qed.

(* Contrast: the SAME failure with no trace at all is refuted-unaudited,
   i.e. an undecided result.  The two inputs differ only in whether a trace
   file exists, yet land in different classes (non-verdict vs undecided). *)
Definition fail_without_trace : stage :=
  {| st_mode := MBmc; st_depth := 25; st_expired := false;
     st_status_file := SFail; st_timed_out := false; st_stopped := false;
     st_cleanup := true; st_induction_closed := false;
     st_basecase_completed := false; st_basecase := PAbsent; st_traces := [];
     st_live_compiled := false; st_lasso_checked := false; st_audit_expired := false |}.

Theorem missing_trace_is_unaudited :
  run_cell true false ESmtbmc false [fail_without_trace] = TRefutedUnaudited.
Proof. reflexivity. Qed.

(* Totality/determinism of the cell is by construction (a Coq function);
   stated for the record: every input yields exactly one token. *)
Theorem run_cell_total : forall enc prep eng live ss,
  exists! t, run_cell enc prep eng live ss = t.
Proof. intros; eexists; split; [reflexivity|intros; congruence]. Qed.

(* ------------------------------------------------------------------ *)
(* The repaired cell (2026-10-26).                                      *)
(* Sby.cpp now throws std::runtime_error, not Unsupported, for an       *)
(* unreadable trace (and for a missing plugin or a helper killed by a   *)
(* signal or out of memory, which this model folds into `encodable').   *)
(* consflow_engine turns any runtime_error into outcome `error' with no *)
(* verdict -- the same decision as TBlocked (Adapter.v sby_decision) -- *)
(* so the model reports it as TBlocked.                                 *)

Definition run_stage_fixed (eng : engines) (live : bool) (s : stage) : step :=
  match run_stage eng live s with
  | Stop TRefused => Stop TBlocked
  | r => r
  end.

Fixpoint run_ladder_fixed (eng : engines) (live : bool) (ss : list stage) : token :=
  match ss with
  | [] => TUnknownAfter
  | s :: rest => match run_stage_fixed eng live s with
                 | Stop t => t
                 | Continue => run_ladder_fixed eng live rest
                 end
  end.

Definition run_cell_fixed (encodable prepare : bool) (eng : engines) (live : bool)
  (ss : list stage) : token :=
  if negb encodable then TRefused
  else if prepare then TPrepared
  else run_ladder_fixed eng live ss.

(* The only refusal a stage could produce was the unreadable trace. *)
Lemma stage_refused_only_unreadable : forall eng live s,
  run_stage eng live s = Stop TRefused -> audit_premises s = AuditUnsupported.
Proof.
  intros eng live s H. unfold run_stage, effective_status in H.
  destruct (audit_premises s) eqn:A; [ | | | | reflexivity | ];
    repeat match type of H with
           | context [if ?c then _ else _] => destruct c
           | context [match ?c with _ => _ end] => destruct c
           end; discriminate.
Qed.

(* A refusal now means exactly "no encoding can carry it". *)
Theorem fixed_refusal_only_untranslatable : forall enc prep eng live ss,
  run_cell_fixed enc prep eng live ss = TRefused -> enc = false.
Proof.
  intros enc prep eng live ss H. unfold run_cell_fixed in H.
  destruct enc; [|reflexivity]. destruct prep; [discriminate|]. simpl in H.
  exfalso. induction ss as [|s rest IH]; simpl in H; [discriminate|].
  unfold run_stage_fixed in H. destruct (run_stage eng live s) as [t|] eqn:R.
  - destruct t; discriminate.
  - apply IH. exact H.
Qed.

(* Nothing else changed. *)
Theorem fixed_stage_agrees : forall eng live s,
  run_stage eng live s <> Stop TRefused -> run_stage_fixed eng live s = run_stage eng live s.
Proof.
  intros eng live s H. unfold run_stage_fixed.
  destruct (run_stage eng live s) as [[]|]; try reflexivity. congruence.
Qed.

Theorem fixed_unreadable_counterexample_blocked :
  run_cell_fixed true false ESmtbmc false [fail_with_unreadable_trace] = TBlocked.
Proof. reflexivity. Qed.
