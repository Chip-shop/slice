(* The `--escalate sby' driver: which ledger rows are escalated, how the
   adapter's answer becomes a verdict word, how the outcomes are tallied, and
   the per-engine split printed at the end.

   models src/artifacts/SbyEngine.cpp:132-153 (escalationReason),
          src/artifacts/SbyEngine.cpp:263-601 (the per-row loop of escalate),
          src/artifacts/SbyEngine.cpp:606-650 (writeEngineSplit),
          src/artifacts/SbyEngine.cpp:181-196 (tallyOutcome, recordAdapterFailure).

   Abstractions:
   - The adapter's stdout fields (SbyAdapterProcess.cpp:631-654) become an
     [answer] record; "failure non-empty" becomes [None].
   - The sby_verdict string becomes [aword]: the six spellings the driver
     tests (SbyEngine.cpp:490-547) plus AWOther for every other string
     (including "blocked", "adapter-timeout", "unknown-after-escalation").
   - The audit field is "all-premises-hold" or anything else (incl. absent);
     liveness_audit is "checked" or anything else (incl. absent).
   - transport.monitor.isSafetyOnly() becomes [safety].
   - The row detail is abstracted to the class escalationReason computes
     ([reason]) and, for unsupported rows, whether it starts with the exact
     liveness-refusal prefix ([live_prefix], SbyEngine.cpp:90-97).
   - Filesystem steps (product render, request publish) become booleans. *)

From Stdlib Require Import List Bool Arith Lia Permutation.
Import ListNotations.
From VevalProof Require Import Verdict.Words Verdict.SbyCell.

Inductive aword :=
| AWProved          (* "proved-by-induction" *)
| AWBounded (k:nat) (* starts with "bounded-clean-to-K=" *)
| AWRefuted         (* "refuted" *)
| AWDropped         (* "DROPPED-PREMISE" *)
| AWUnaudited       (* "refuted-unaudited" *)
| AWRefused         (* "refused-by-translator" *)
| AWOther.          (* any other string *)

Record answer := {
  an_verdict : aword;
  an_audit_holds : bool;     (* audit == "all-premises-hold", :488 *)
  an_live_checked : bool     (* liveness_audit == "checked", :494 *)
}.

(* SbyStats::Outcomes fields other than `considered' (SbyEngine.h:141-160). *)
Inductive outcome :=
| OProved | ORefuted | OBounded | ORefusedLiveness | ORefusedTranslator
| OWithheld | OUndecided | OAdapterFailed.

Definition outcome_eq_dec (a b : outcome) : {a = b} + {a <> b}.
Proof. decide equality. Defined.

(* What the native adapter prints for a cell token (SbyMain.cpp:15-16). The
   liveness_audit line is the checked lasso status; we abstract it from the
   cell token: the native adapter emits "refuted" only with a checked lasso
   when live (Sby.cpp:252). *)
Definition aword_of_token (t : token) : aword :=
  match t with
  | TProvedByInduction => AWProved
  | TBoundedClean k => AWBounded k
  | TRefuted => AWRefuted
  | TRefutedUnaudited => AWUnaudited
  | TRefused => AWRefused
  | _ => AWOther
  end.

(* ------------------------------------------------------------------ *)
(* The mapping: models src/artifacts/SbyEngine.cpp:487-574.  Returns the
   tally and, for a decision, the new status word.  A [None] status means
   the row keeps its status, except that a liveness candidate becomes
   unknown (the `if (livenessCandidate)' lines). *)

Definition untrusted (safety : bool) (a : answer) : bool :=
  match an_verdict a with
  | AWDropped | AWUnaudited => true
  | AWRefuted => negb (an_audit_holds a) || (negb safety && negb (an_live_checked a))
  | _ => false
  end.

Definition map_answer (safety : bool) (a : answer) : outcome * option word :=
  match an_verdict a with
  | AWProved => (OProved, Some WProved)                                   (* :502 *)
  | AWBounded _ => (OBounded, Some WBoundedClean)                        (* :509 *)
  | AWRefuted => if an_audit_holds a then (ORefuted, Some WRefuted)        (* :514 *)
                 else (OWithheld, None)                                   (* :523 *)
  | AWDropped | AWUnaudited => (OWithheld, None)                          (* :523 *)
  | AWRefused => (if safety then ORefusedTranslator else ORefusedLiveness, None) (* :547 *)
  | AWOther => (OUndecided, None)                                         (* :566 *)
  end.

(* Sanity: the branch order in the C++ is if/else-if; this model takes the
   first matching branch.  The untrusted test is evaluated only when the
   `refuted && auditCertifies' branch did not fire. *)
Lemma map_answer_matches_untrusted : forall safety a,
  an_verdict a <> AWRefuted \/ an_audit_holds a = false ->
  (fst (map_answer safety a) = OWithheld <-> untrusted safety a = true).
Proof.
  intros safety [v h l] Hc; simpl in *; destruct v; simpl; split; intros H;
    try discriminate; try reflexivity;
    try (destruct safety; discriminate);
    try (destruct h; [destruct Hc as [Hc|Hc]; [congruence|discriminate]|]; reflexivity);
    try (destruct h; simpl in *; [destruct Hc as [Hc|Hc]; [congruence|discriminate]|reflexivity]).
Qed.

(* ------------------------------------------------------------------ *)
(* One row.                                                            *)

Inductive reason := RNone | RGaveUp | RWholeDesign.

Record env := {
  ev_found : bool;        (* byKey.find(key) != end, :276-277 *)
  ev_caps : bool;         (* representableAdapterCaps, :291 *)
  ev_product : bool;      (* product rendered and on disk, :318-391 *)
  ev_request : bool;      (* request.json published, :439-451 *)
  ev_answer : option answer;  (* None = answer.failure non-empty, :464 *)
  ev_safety : bool
}.

Definition live_candidate (st : word) (live_prefix : bool) : bool :=
  weqb st WUnsupported && live_prefix.                         (* :90-97 *)

Definition keep (lc : bool) (st : word) : word := if lc then WUnknown else st.

(* models src/artifacts/SbyEngine.cpp:263-601 for one row: returns the tally
   (None = not considered) and the row's new status. *)
Definition escalate_row (st : word) (live_prefix : bool) (r : reason) (e : env)
  : option outcome * word :=
  let lc := live_candidate st live_prefix in
  if negb (weqb st WUnknown) && negb lc then (None, st) else          (* :270 *)
  let eligible := if lc then true else match r with RNone => false | _ => true end in
  if negb eligible then (None, st) else                                (* :274 *)
  if negb (ev_found e) then (None, st) else                            (* :277 *)
  if negb (ev_caps e) then (Some OAdapterFailed, keep lc st) else      (* :291-296 *)
  if negb (ev_product e) then (Some OAdapterFailed, st) else           (* :318-391: no status change *)
  if negb (ev_request e) then (Some OAdapterFailed, keep lc st) else   (* :443-450 *)
  match ev_answer e with
  | None => (Some OAdapterFailed, keep lc st)                          (* :464-467, :188-196 *)
  | Some a => let (o, w) := map_answer (ev_safety e) a in
              (Some o, match w with Some w' => w' | None => keep lc st end)
  end.

(* ---- Rule 1 of SbyEngine.h: nothing is ever downgraded. ---- *)
Theorem escalation_only_touches_unknown_or_unsupported : forall st lp r e,
  st <> WUnknown -> st <> WUnsupported -> escalate_row st lp r e = (None, st).
Proof.
  intros st lp r e H1 H2; unfold escalate_row, live_candidate.
  destruct (weqb st WUnknown) eqn:A; [apply weqb_true in A; contradiction|].
  destruct (weqb st WUnsupported) eqn:B; [apply weqb_true in B; contradiction|].
  reflexivity.
Qed.

Corollary assume_only_never_escalated : forall lp r e,
  escalate_row WAssumeOnly lp r e = (None, WAssumeOnly).
Proof. intros; apply escalation_only_touches_unknown_or_unsupported; discriminate. Qed.

Corollary bounded_clean_never_escalated : forall lp r e,
  escalate_row WBoundedClean lp r e = (None, WBoundedClean).
Proof. intros; apply escalation_only_touches_unknown_or_unsupported; discriminate. Qed.

(* An escalated `proved' comes only from the adapter word
   "proved-by-induction". *)
Theorem escalated_proved_only_from_proof_token : forall st lp r e o,
  escalate_row st lp r e = (o, WProved) -> st <> WProved ->
  exists a, ev_answer e = Some a /\ an_verdict a = AWProved.
Proof.
  intros st lp r e o H Hn; unfold escalate_row in H.
  destruct (negb (weqb st WUnknown) && negb (live_candidate st lp)); [inversion H; congruence|].
  destruct (if live_candidate st lp then true else _); [|inversion H; congruence].
  destruct (ev_found e); [|inversion H; congruence].
  destruct (ev_caps e); [|unfold keep in H; destruct (live_candidate st lp); inversion H; congruence].
  destruct (ev_product e); [|inversion H; congruence].
  destruct (ev_request e); [|unfold keep in H; destruct (live_candidate st lp); inversion H; congruence].
  destruct (ev_answer e) as [a|]; [|unfold keep in H; destruct (live_candidate st lp); inversion H; congruence].
  exists a; split; [reflexivity|].
  destruct a as [v h l]; unfold map_answer in H; simpl in *.
  destruct v; try reflexivity;
    try (destruct h); try (destruct (ev_safety e));
    unfold keep in H; destruct (live_candidate st lp); inversion H; congruence.
Qed.

(* Composed with the native adapter: when every rung of the requested ladder
   is a bmc rung, the escalation never writes `proved'. *)
Theorem composed_bmc_ladder_never_proved : forall st lp r e enc prep eng live ss h l,
  st <> WProved ->
  (forall s, In s ss -> st_mode s <> MProve) ->
  ev_answer e = Some {| an_verdict := aword_of_token (run_cell enc prep eng live ss);
                        an_audit_holds := h; an_live_checked := l |} ->
  snd (escalate_row st lp r e) <> WProved.
Proof.
  intros st lp r e enc prep eng live ss h l Hs Hm Ha Hp.
  destruct (escalate_row st lp r e) as [o w] eqn:E; simpl in Hp; subst w.
  destruct (escalated_proved_only_from_proof_token _ _ _ _ _ E Hs) as [a [Ea Va]].
  rewrite Ha in Ea; inversion Ea; subst a; simpl in Va.
  apply (bmc_cell_never_proved enc prep eng live ss Hm).
  destruct (run_cell enc prep eng live ss); simpl in Va; try discriminate; reflexivity.
Qed.

(* HAZARD (FINDINGS H1): the driver alone does not know the ladder.  Any
   adapter (VEVAL_SBY_ADAPTER, .py doubles) that prints proved-by-induction
   is believed, whatever the stages were.  The statement below has no
   ladder in it at all: that IS the hazard. *)
Theorem driver_believes_proof_token : forall st lp r e h l,
  (st = WUnknown \/ live_candidate st lp = true) ->
  (live_candidate st lp = true \/ r <> RNone) ->
  ev_found e = true -> ev_caps e = true -> ev_product e = true -> ev_request e = true ->
  ev_answer e = Some {| an_verdict := AWProved; an_audit_holds := h; an_live_checked := l |} ->
  escalate_row st lp r e = (Some OProved, WProved).
Proof.
  intros st lp r e h l Hs Hr F C P R A; unfold escalate_row.
  destruct (live_candidate st lp) eqn:LC.
  - simpl; rewrite andb_false_r; simpl; rewrite F, C, P, R, A; reflexivity.
  - destruct Hs as [Hs|Hs]; [subst st|discriminate]; simpl.
    destruct r; [destruct Hr as [Hr|Hr]; [discriminate|congruence]| |];
      simpl; rewrite F, C, P, R, A; reflexivity.
Qed.

(* ---- BUG B1: the liveness lasso gate is dead code. ----
   SbyEngine.h:36-41 and SbyEngine.cpp:477-494 say a liveness refutation is
   accepted only when liveness_audit == "checked".  Because the
   `refuted && auditCertifies' branch (:514) is tested before
   `untrustedRefutation' (:523), a non-safety monitor with a certifying
   premise audit and NO liveness audit is reported refuted. *)
Definition liveness_row_env : env := {|
  ev_found := true; ev_caps := true; ev_product := true; ev_request := true;
  ev_answer := Some {| an_verdict := AWRefuted; an_audit_holds := true; an_live_checked := false |};
  ev_safety := false |}.

Theorem bug_liveness_refuted_without_lasso :
  escalate_row WUnsupported true RNone liveness_row_env = (Some ORefuted, WRefuted)
  /\ untrusted false {| an_verdict := AWRefuted; an_audit_holds := true; an_live_checked := false |} = true.
Proof. split; reflexivity. Qed.

(* The liveness clause of untrustedRefutation never changes the result. *)
Theorem liveness_clause_is_dead : forall safety h l,
  map_answer safety {| an_verdict := AWRefuted; an_audit_holds := h; an_live_checked := l |}
  = map_answer true {| an_verdict := AWRefuted; an_audit_holds := h; an_live_checked := true |}.
Proof. intros; reflexivity. Qed.

(* ---- BUG B3: a translator refusal turns an `unsupported' liveness row
   into `unknown', i.e. into an undecided obligation (rule 7). ---- *)
Definition refused_liveness_env : env := {|
  ev_found := true; ev_caps := true; ev_product := true; ev_request := true;
  ev_answer := Some {| an_verdict := AWRefused; an_audit_holds := false; an_live_checked := false |};
  ev_safety := false |}.

Theorem bug_refused_liveness_becomes_unknown :
  escalate_row WUnsupported true RNone refused_liveness_env = (Some ORefusedLiveness, WUnknown).
Proof. reflexivity. Qed.

(* ---- HAZARD H7: the same tally (adapterFailed) leaves a liveness row
   `unsupported' when the product could not be written, but makes it
   `unknown' when the adapter itself failed. ---- *)
Theorem adapter_failed_two_words :
  escalate_row WUnsupported true RNone
    {| ev_found := true; ev_caps := true; ev_product := false; ev_request := true;
       ev_answer := None; ev_safety := false |} = (Some OAdapterFailed, WUnsupported)
  /\
  escalate_row WUnsupported true RNone
    {| ev_found := true; ev_caps := true; ev_product := true; ev_request := true;
       ev_answer := None; ev_safety := false |} = (Some OAdapterFailed, WUnknown).
Proof. split; reflexivity. Qed.

(* Unexpected adapter word (e.g. "blocked" = SBY/Yosys ERROR, or a typo):
   the row is untouched (or unknown for a liveness candidate) and is counted
   as "still undecided", never as a decision. *)
Theorem unexpected_adapter_word_undecided : forall st lp r e h l,
  ev_found e = true -> ev_caps e = true -> ev_product e = true -> ev_request e = true ->
  ev_answer e = Some {| an_verdict := AWOther; an_audit_holds := h; an_live_checked := l |} ->
  fst (escalate_row st lp r e) = None \/
  escalate_row st lp r e = (Some OUndecided, keep (live_candidate st lp) st).
Proof.
  intros st lp r e h l F C P R A; unfold escalate_row.
  destruct (negb (weqb st WUnknown) && negb (live_candidate st lp)); [left; reflexivity|].
  destruct (if live_candidate st lp then true else _); [|left; reflexivity].
  rewrite F, C, P, R, A; right; reflexivity.
Qed.

(* ------------------------------------------------------------------ *)
(* Tallies: every considered landing ends in exactly one outcome       *)
(* (SbyEngine.h:132-135).                                               *)

Definition outcomes_of (rows : list (option outcome)) : list outcome :=
  flat_map (fun x => match x with Some o => [o] | None => [] end) rows.

Definition considered (rows : list (option outcome)) : nat :=
  cnt (fun x => match x with Some _ => true | None => false end) rows.

Definition tally (o : outcome) (rows : list (option outcome)) : nat :=
  cnt (fun x => match x with Some o' => if outcome_eq_dec o o' then true else false
                        | None => false end) rows.

Definition all_outcomes := [OProved; ORefuted; OBounded; ORefusedLiveness;
  ORefusedTranslator; OWithheld; OUndecided; OAdapterFailed].

Theorem tallies_sum_to_considered : forall rows,
  fold_right (fun o acc => tally o rows + acc) 0 all_outcomes = considered rows.
Proof.
  induction rows as [|x rows IH]; [reflexivity|].
  unfold tally, considered in *; simpl fold_right in *.
  rewrite !(cnt_cons _ _ x).
  destruct x as [o|]; simpl.
  - destruct o; simpl; lia.
  - lia.
Qed.

Theorem tallies_order_independent : forall o rows rows',
  Permutation rows rows' -> tally o rows = tally o rows' /\ considered rows = considered rows'.
Proof. intros; split; apply cnt_perm; assumption. Qed.

(* The whole-design split is a subset of the totals (tallyOutcome,
   SbyEngine.cpp:181-186): each row is tallied in `all', and also in
   `wholeDesign' iff it is a whole-design cell. *)
Theorem whole_design_subset : forall o (rows : list (bool * option outcome)),
  tally o (map snd (filter fst rows)) <= tally o (map snd rows).
Proof.
  intros o rows; induction rows as [|[w x] rows IH]; [simpl; lia|].
  simpl; destruct w; simpl; unfold tally in *.
  - rewrite !(cnt_cons _ _ x); lia.
  - rewrite (cnt_cons _ _ x); destruct x; [destruct (outcome_eq_dec o o0)|]; lia.
Qed.

(* ------------------------------------------------------------------ *)
(* writeEngineSplit, models src/artifacts/SbyEngine.cpp:606-650.           *)
(* A row is (escalated?, status); escalated <-> line.engine non-empty.  *)

Definition split_row := (bool * word)%type.

Definition decided_in_process (rows : list split_row) : nat :=
  cnt (fun r => negb (weqb (snd r) WUnknown) && negb (weqb (snd r) WAssumeOnly)
                && decision (snd r) && negb (fst r)) rows.

Definition decided_escalated (rows : list split_row) : nat :=
  cnt (fun r => negb (weqb (snd r) WUnknown) && negb (weqb (snd r) WAssumeOnly)
                && decision (snd r) && fst r) rows.

(* byEngineStatus[(engine, status)] *)
Definition bucket (key : split_row) (rows : list split_row) : nat :=
  cnt (fun r => negb (weqb (snd r) WUnknown) && negb (weqb (snd r) WAssumeOnly)
                && Bool.eqb (fst r) (fst key) && weqb (snd r) (snd key)) rows.

Theorem decided_is_proved_plus_refuted : forall rows,
  decided_in_process rows + decided_escalated rows
  = cnt (fun r => weqb (snd r) WProved) rows + cnt (fun r => weqb (snd r) WRefuted) rows.
Proof.
  induction rows as [|[e w] rows IH]; [reflexivity|].
  unfold decided_in_process, decided_escalated in *.
  rewrite !(cnt_cons _ _ (e, w)); simpl.
  destruct w, e; simpl; lia.
Qed.

(* bounded-clean, unsupported, assume-only and unknown never add to the
   decided numbers. *)
Theorem non_decisions_not_decided : forall rows w e,
  w <> WProved -> w <> WRefuted ->
  decided_in_process ((e, w) :: rows) = decided_in_process rows /\
  decided_escalated ((e, w) :: rows) = decided_escalated rows.
Proof.
  intros rows w e H1 H2; unfold decided_in_process, decided_escalated;
    rewrite !cnt_cons; destruct w; try congruence; destruct e; simpl; auto.
Qed.

(* The `proved' bucket counts exactly the proved rows: bounded-clean is
   never folded into it. *)
Theorem proved_bucket_exact : forall e rows,
  bucket (e, WProved) rows = cnt (fun r => Bool.eqb (fst r) e && weqb (snd r) WProved) rows.
Proof.
  intros e rows; apply cnt_ext; intros [e' w] _; simpl; destruct w; simpl;
    try rewrite andb_false_r; reflexivity.
Qed.

Theorem bounded_clean_has_own_bucket : forall e rows,
  bucket (e, WBoundedClean) rows = cnt (fun r => Bool.eqb (fst r) e && weqb (snd r) WBoundedClean) rows.
Proof.
  intros e rows; apply cnt_ext; intros [e' w] _; simpl; destruct w; simpl;
    try rewrite andb_false_r; reflexivity.
Qed.

(* assume-only (and unknown) rows appear in no bucket at all. *)
Theorem assume_only_in_no_bucket : forall key rows e,
  bucket key ((e, WAssumeOnly) :: rows) = bucket key rows.
Proof. intros; unfold bucket; rewrite cnt_cons; simpl; reflexivity. Qed.

(* The whole split is order independent. *)
Theorem split_order_independent : forall rows rows' key,
  Permutation rows rows' ->
  decided_in_process rows = decided_in_process rows' /\
  decided_escalated rows = decided_escalated rows' /\
  bucket key rows = bucket key rows'.
Proof. intros; repeat split; apply cnt_perm; assumption. Qed.

(* ------------------------------------------------------------------ *)
(* Eligibility text: escalationReason (SbyEngine.cpp:132-153) reads the *)
(* whole lower-cased detail for the substrings "memory cap" / "timeout". *)
(* The in-process line's detail is built by ProductProof.cpp:482-606:   *)
(* the first attempt's own clause, then, after an unknown, the scout's  *)
(* briefFate clause "; BMC scout also failed: <fate>" (:599-600,        *)
(* briefFate at :135-141).  Abstraction: the detail is reduced to the   *)
(* two fates; an Error's own engine text is assumed not to contain      *)
(* either substring.                                                    *)

Inductive fate := FTimeout | FMemCap | FError | FNoAnswer.

Definition says_timeout (f : fate) := match f with FTimeout => true | _ => false end.
Definition says_memcap (f : fate) := match f with FMemCap => true | _ => false end.

Definition reason_of (first : fate) (scout : option fate) : reason :=
  let any p := p first || match scout with Some s => p s | None => false end in
  if any says_memcap then RGaveUp            (* :150 *)
  else if any says_timeout then RGaveUp      (* :151 *)
  else RNone.

(* Intended behaviour (SbyEngine.cpp:129-131): an errored attempt is left
   alone ... *)
Theorem errored_row_not_escalated : reason_of FError None = RNone.
Proof. reflexivity. Qed.

(* BUG B5: ... unless the BMC scout then timed out.  The scout's clause
   "BMC scout also failed: timeout" makes the ERRORED row a candidate. *)
Theorem bug_errored_row_escalated_via_scout_clause :
  reason_of FError (Some FTimeout) = RGaveUp /\
  fst (escalate_row WUnknown false (reason_of FError (Some FTimeout)) liveness_row_env)
    = Some ORefuted.
Proof. split; reflexivity. Qed.

(* ------------------------------------------------------------------ *)
(* The repaired code (2026-10-26).                                      *)

(* models src/artifacts/SbyEngine.cpp:514 after the repair:
   `verdict == "refuted" && !untrustedRefutation'. *)
Definition map_answer_fixed (safety : bool) (a : answer) : outcome * option word :=
  match an_verdict a with
  | AWRefuted => if negb (untrusted safety a) then (ORefuted, Some WRefuted) else (OWithheld, None)
  | _ => map_answer safety a
  end.

Definition escalate_row_fixed (st : word) (live_prefix : bool) (r : reason) (e : env)
  : option outcome * word :=
  let lc := live_candidate st live_prefix in
  if negb (weqb st WUnknown) && negb lc then (None, st) else
  let eligible := if lc then true else match r with RNone => false | _ => true end in
  if negb eligible then (None, st) else
  if negb (ev_found e) then (None, st) else
  if negb (ev_caps e) then (Some OAdapterFailed, keep lc st) else
  if negb (ev_product e) then (Some OAdapterFailed, keep lc st) else  (* H7 repair *)
  if negb (ev_request e) then (Some OAdapterFailed, keep lc st) else
  match ev_answer e with
  | None => (Some OAdapterFailed, keep lc st)
  | Some a => let (o, w) := map_answer_fixed (ev_safety e) a in
              (Some o, match w with
                       | Some w' => w'
                       (* SbyEngine.cpp:569 after the B3 repair: a translator
                          refusal keeps the row's word -- no engine ran. *)
                       | None => match an_verdict a with AWRefused => st | _ => keep lc st end
                       end)
  end.

(* B3 under rule 7: a liveness row the translator refuses stays `unsupported',
   a non-verdict, and is never turned into an undecided `unknown'. *)
Theorem fixed_refused_liveness_stays_unsupported :
  escalate_row_fixed WUnsupported true RNone refused_liveness_env = (Some ORefusedLiveness, WUnsupported).
Proof. reflexivity. Qed.

Theorem fixed_refusal_keeps_word : forall st lp r e a,
  ev_found e = true -> ev_caps e = true -> ev_product e = true -> ev_request e = true ->
  ev_answer e = Some a -> an_verdict a = AWRefused ->
  snd (escalate_row_fixed st lp r e) = st.
Proof.
  intros st lp r e a F C P Q A V. unfold escalate_row_fixed.
  destruct (negb (weqb st WUnknown) && negb (live_candidate st lp)); [reflexivity|].
  destruct (if live_candidate st lp then true else match r with RNone => false | _ => true end);
    [|reflexivity].
  rewrite F, C, P, Q, A. simpl.
  unfold map_answer_fixed. destruct a as [v h l]; simpl in V; subst v; simpl.
  destruct (ev_safety e); reflexivity.
Qed.

(* SbyEngine.h:36-41 now holds: a refutation is accepted only with a
   certifying premise audit, and for a liveness monitor only with a checked
   lasso. *)
Theorem fixed_refuted_needs_audits : forall safety a,
  fst (map_answer_fixed safety a) = ORefuted ->
  an_verdict a = AWRefuted /\ an_audit_holds a = true /\
  (safety = true \/ an_live_checked a = true).
Proof.
  intros safety [v h l]. unfold map_answer_fixed, untrusted. simpl.
  destruct v; simpl; try (destruct safety; discriminate); try discriminate.
  destruct h, safety, l; simpl; intro H; try discriminate; auto.
Qed.

(* The withholding branch is reachable again for exactly the untrusted
   refutations. *)
Theorem fixed_withholds_untrusted : forall safety a,
  an_verdict a = AWRefuted ->
  (fst (map_answer_fixed safety a) = OWithheld <-> untrusted safety a = true).
Proof.
  intros safety [v h l] E. simpl in E. subst v. unfold map_answer_fixed. simpl.
  destruct (untrusted safety _); simpl; split; intro H; try discriminate; reflexivity.
Qed.

(* Nothing else changed: on a safety monitor, and on every other word,
   the repaired mapping is the old one. *)
Theorem fixed_agrees_on_safety : forall a, map_answer_fixed true a = map_answer true a.
Proof.
  intros [v h l]. unfold map_answer_fixed, untrusted. destruct v; simpl; try reflexivity.
  destruct h; reflexivity.
Qed.

(* The B1 counterexample is now withheld, and the liveness row stays
   undecided (`unknown'), never `refuted'. *)
Theorem liveness_row_without_lasso_withheld :
  escalate_row_fixed WUnsupported true RNone liveness_row_env = (Some OWithheld, WUnknown).
Proof. reflexivity. Qed.

(* models src/artifacts/SbyEngine.cpp:148 after the repair: a detail that
   starts with "error:" is never an escalation candidate. *)
Definition reason_of_fixed (first : fate) (scout : option fate) : reason :=
  match first with FError => RNone | _ => reason_of first scout end.

Theorem errored_row_never_escalated : forall scout, reason_of_fixed FError scout = RNone.
Proof. reflexivity. Qed.

Theorem reason_fixed_agrees : forall first scout,
  first <> FError -> reason_of_fixed first scout = reason_of first scout.
Proof. intros [] scout H; try reflexivity. congruence. Qed.

Theorem errored_row_with_scout_timeout_not_escalated :
  fst (escalate_row_fixed WUnknown false (reason_of_fixed FError (Some FTimeout)) liveness_row_env)
    = None.
Proof. reflexivity. Qed.

(* H7 repaired: every adapter failure -- product not written, caps refused,
   request not published, adapter error -- leaves the same word. *)
Theorem fixed_adapter_failed_one_word : forall st lp r e,
  ev_found e = true ->
  (ev_caps e = false \/ ev_product e = false \/ ev_request e = false \/ ev_answer e = None) ->
  live_candidate st lp = true ->
  escalate_row_fixed st lp r e = (Some OAdapterFailed, WUnknown).
Proof.
  intros st lp r e F H L. unfold escalate_row_fixed. rewrite L. simpl.
  rewrite andb_false_r. simpl. rewrite F. simpl.
  destruct (ev_caps e) eqn:C; simpl; [|reflexivity].
  destruct (ev_product e) eqn:P; simpl; [|reflexivity].
  destruct (ev_request e) eqn:Q; simpl; [|reflexivity].
  destruct H as [H|[H|[H|H]]]; try congruence. rewrite H. reflexivity.
Qed.
