(* Replay: where a local counterexample stops on its way to the root, what
   that means for the source property, and how several chains combine.

   models src/result_validation/ReplayRules.cpp:41-71 (replayStop, replayEffect,
   mergeReplayState) and the call sites Replay.cpp:271,513-561,
   Refresh.cpp:84-90, check/Report.cpp:68-69.

   Abstraction: the state and stop strings become constructors; every other
   spelling is [SOther n] / [StOther] so the model can say what the code does
   with spellings it does not list.  JSON Results are reduced to the fields
   the rules read. *)

From Stdlib Require Import List Bool Permutation.
Import ListNotations.

(* ---------- source states ---------- *)

Inductive state :=
| SEmpty                 (* "" : no state yet *)
| SVerified              (* "verified" *)
| SRefuted               (* "refuted" *)
| SRefutedBelow          (* "refuted-below" *)
| SConflict              (* "conflict" *)
| SOther (n : nat).      (* "unknown", "not-generated", ... : any other spelling *)

Definition known_eqb (a b : state) : bool :=
  match a, b with
  | SVerified, SVerified | SRefuted, SRefuted
  | SRefutedBelow, SRefutedBelow | SConflict, SConflict => true
  | _, _ => false
  end.

(* models ReplayRules.cpp:62-71 *)
Definition merge (a b : state) : state :=
  match a, b with
  | SConflict, _ | _, SConflict => SConflict
  | SVerified, SRefuted | SRefuted, SVerified => SConflict
  | SRefuted, _ | _, SRefuted => SRefuted
  | SVerified, _ | _, SVerified => SVerified
  | SRefutedBelow, _ | _, SRefutedBelow => SRefutedBelow
  | _, SEmpty => a                       (* return b.empty() ? a : b *)
  | _, _ => b
  end.

(* What a replay chain can contribute: replayEffect only ever returns these
   three (ReplayRules.cpp:54-60). *)
Inductive effect := EVerified | ERefuted | ERefutedBelow.

Definition of_effect (e : effect) : state :=
  match e with
  | EVerified => SVerified
  | ERefuted => SRefuted
  | ERefutedBelow => SRefutedBelow
  end.

(* ---------- algebra on the states replay actually merges ---------- *)

Definition decided (s : state) : Prop :=
  match s with SVerified | SRefuted | SRefutedBelow | SConflict => True | _ => False end.

Theorem merge_comm_decided :
  forall a b, decided a -> decided b -> merge a b = merge b a.
Proof. destruct a, b; simpl; tauto || reflexivity. Qed.

Theorem merge_assoc_decided :
  forall a b c, decided a -> decided b -> decided c ->
  merge a (merge b c) = merge (merge a b) c.
Proof. destruct a, b, c; simpl; tauto || reflexivity. Qed.

Theorem merge_idem : forall a, decided a -> merge a a = a.
Proof. destruct a; simpl; tauto || reflexivity. Qed.

(* Conflict is absorbing: once two chains disagree nothing undoes it. *)
Theorem merge_conflict_absorbs : forall a, merge SConflict a = SConflict /\ merge a SConflict = SConflict.
Proof. destruct a; split; reflexivity. Qed.

(* Merging an effect into an undecided state yields the effect. *)
Theorem merge_into_undecided :
  forall a e, ~ decided a -> merge a (of_effect e) = of_effect e.
Proof. destruct a, e; simpl; tauto || reflexivity. Qed.

(* After one effect the state is decided, so every later merge is inside the
   commutative, associative fragment. *)
Lemma merge_effect_decided : forall a e, decided (merge a (of_effect e)).
Proof. destruct a, e; simpl; exact I. Qed.

Definition fold_effects (s0 : state) (es : list effect) : state :=
  fold_left (fun s e => merge s (of_effect e)) es s0.

Definition isR e := match e with ERefuted => true | _ => false end.
Definition isV e := match e with EVerified => true | _ => false end.
Definition isB e := match e with ERefutedBelow => true | _ => false end.

(* Closed form: the result depends only on the start state and on WHICH
   effects occurred, not on how often or in what order. *)
Definition canon (s : state) (r v b : bool) : state :=
  let s1 := if r then merge s SRefuted else s in
  let s2 := if v then merge s1 SVerified else s1 in
  if b then merge s2 SRefutedBelow else s2.

Lemma canon_step : forall s e r v b,
  canon (merge s (of_effect e)) r v b = canon s (isR e || r) (isV e || v) (isB e || b).
Proof. intros s e r v b. destruct s, e, r, v, b; reflexivity. Qed.

Lemma canon_nil : forall s, canon s false false false = s.
Proof. reflexivity. Qed.

Theorem fold_effects_closed : forall es s,
  fold_effects s es = canon s (existsb isR es) (existsb isV es) (existsb isB es).
Proof.
  induction es as [|e es IH]; intros s; [reflexivity|].
  unfold fold_effects in *. simpl. rewrite IH, canon_step. reflexivity.
Qed.

Lemma existsb_perm : forall (f : effect -> bool) l l',
  Permutation l l' -> existsb f l = existsb f l'.
Proof.
  intros f l l' P. induction P; simpl; try congruence.
  destruct (f x), (f y); reflexivity.
Qed.

(* The source state reached after replay does not depend on the order the
   chains are run in (Replay.cpp iterates candidates in file order; a resumed
   run applies the saved prefix first, Replay.cpp:262-272). *)
Theorem replay_order_independent :
  forall s0 es es', Permutation es es' -> fold_effects s0 es = fold_effects s0 es'.
Proof.
  intros s0 es es' P. rewrite !fold_effects_closed.
  rewrite !(existsb_perm _ _ _ P). reflexivity.
Qed.

(* Re-running a chain (a duplicate effect) changes nothing. *)
Theorem replay_duplicate_harmless :
  forall s0 e es, In e es -> fold_effects s0 (e :: es) = fold_effects s0 es.
Proof.
  intros s0 e es H. rewrite !fold_effects_closed. simpl.
  assert (Hr : isR e = true -> existsb isR es = true)
    by (intros; apply existsb_exists; eauto).
  assert (Hv : isV e = true -> existsb isV es = true)
    by (intros; apply existsb_exists; eauto).
  assert (Hb : isB e = true -> existsb isB es = true)
    by (intros; apply existsb_exists; eauto).
  destruct e; simpl in *; [rewrite Hv | rewrite Hr | rewrite Hb]; reflexivity.
Qed.

(* Soundness of the summary: "verified" survives only if no chain produced a
   root-confirmed counterexample and the start state was not "refuted". *)
Theorem fold_verified_no_refuted :
  forall s0 es, fold_effects s0 es = SVerified ->
  ~ In ERefuted es /\ s0 <> SRefuted /\ s0 <> SConflict.
Proof.
  intros s0 es H. rewrite fold_effects_closed in H.
  destruct (existsb isR es) eqn:R.
  - exfalso. destruct s0, (existsb isV es), (existsb isB es); discriminate.
  - repeat split.
    + intros Hin. assert (existsb isR es = true) by (apply existsb_exists; exists ERefuted; auto). congruence.
    + intros ->. destruct (existsb isV es), (existsb isB es); discriminate.
    + intros ->. destruct (existsb isV es), (existsb isB es); discriminate.
Qed.

(* ---------- what a single chain means ---------- *)

(* models ReplayRules.cpp:41-53 replayStop.  [answer] is the ancestor's
   Result reduced to the fields read. *)
Inductive outcome := Completed | NotCompleted.
Inductive verdict := VProved | VRefuted | VUnknown | VBoundedClean | VOtherVerdict.

Inductive stop :=
| StContinue            (* "" : keep climbing *)
| StNotDecided          (* "not-decided-at" *)
| StExcluded            (* "excluded-at" *)
| StConditional         (* "conditional-proof-at" *)
| StUndecided           (* "undecided-at" *)
| StRootReached         (* "root-reached", set by Replay.cpp:548-551 *)
| StNoLanding.          (* "no-landing-at", Replay.cpp:445-458 *)

Definition replay_stop (o : outcome) (v : verdict) (candidate d2_eligible : bool) : stop :=
  match o with
  | NotCompleted => StNotDecided
  | Completed =>
      match v with
      | VRefuted => if candidate then StContinue else StNotDecided
      | VProved => if d2_eligible then StExcluded else StConditional
      | VUnknown | VBoundedClean => StUndecided
      | VOtherVerdict => StNotDecided
      end
  end.

(* models ReplayRules.cpp:54-60 *)
Definition replay_effect (st : stop) (root_confirmed : bool) : effect :=
  match st with
  | StExcluded => EVerified
  | StRootReached => if root_confirmed then ERefuted else ERefutedBelow
  | _ => ERefutedBelow
  end.

(* A chain says "verified" only because an ancestor returned a completed,
   qualified proof (rule 7: never from a bounded or undecided answer). *)
Theorem effect_verified_needs_qualified_proof :
  forall o v c d,
  replay_effect (replay_stop o v c d) false = EVerified ->
  o = Completed /\ v = VProved /\ d = true.
Proof. intros o v c d. destruct o, v, c, d; simpl; intuition discriminate. Qed.

Theorem effect_verified_independent_of_root :
  forall st r, replay_effect st r = EVerified <-> st = StExcluded.
Proof. intros st r. destruct st, r; simpl; split; congruence. Qed.

(* "refuted" needs the chain to reach the root AND the root context to be
   confirmed; a bounded-clean or unknown ancestor stops the chain below. *)
Theorem effect_refuted_needs_root :
  forall st r, replay_effect st r = ERefuted <-> st = StRootReached /\ r = true.
Proof. intros st r. destruct st, r; simpl; split; intuition congruence. Qed.

Theorem bounded_ancestor_never_verifies :
  forall c d r, replay_effect (replay_stop Completed VBoundedClean c d) r = ERefutedBelow.
Proof. reflexivity. Qed.

(* ---------- the ancestor ladder of one chain ---------- *)

(* What one rung above the candidate yields: no executable Job there, or the
   stop computed by [replay_stop] on its answer. *)
Inductive rung := RNoJob | RStop (s : stop).

(* models Replay.cpp:436-551: [cur] is chain["stop_reason"] (None = null).
   A missing Job records "no-landing-at" and keeps climbing; a continuing
   refutation clears the stop; any other stop ends the climb. *)
Fixpoint climb (cur : option stop) (rs : list rung) : option stop :=
  match rs with
  | [] => cur
  | RNoJob :: rest => climb (Some StNoLanding) rest
  | RStop StContinue :: rest => climb None rest
  | RStop s :: _ => Some s
  end.

Definition chain_stop (rs : list rung) : stop :=
  match climb None rs with
  | None => StRootReached
  | Some s => s
  end.

Definition chain_effect (rs : list rung) (root_confirmed : bool) : effect :=
  replay_effect (chain_stop rs) root_confirmed.

Lemma climb_none :
  forall rs c, climb c rs = None ->
  (rs = [] /\ c = None) \/ (rs <> [] /\ last rs RNoJob = RStop StContinue).
Proof.
  induction rs as [|r rs IH]; intros c H; simpl in H.
  - left. auto.
  - right. split; [discriminate|].
    destruct r as [|st].
    + destruct (IH _ H) as [[_ E]|[NE L]]; [discriminate|].
      destruct rs; [contradiction|]. exact L.
    + destruct st; try discriminate.
      destruct (IH _ H) as [[-> _]|[NE L]]; [reflexivity|].
      destruct rs; [contradiction|]. exact L.
Qed.

(* "refuted" from a chain needs the root's own answer to be a continuing
   (audited, unguarded) refutation -- a missing root Job, or any rung that
   stops, can not lead there -- plus the root-context confirmation.  The
   empty ladder is the candidate that already sits at the root. *)
Lemma climb_some_origin :
  forall rs c s, climb c rs = Some s -> c = Some s \/ s = StNoLanding \/ In (RStop s) rs.
Proof.
  induction rs as [|x rs IH]; intros c s C; simpl in C; [left; exact C|].
  destruct x as [|st].
  - destruct (IH _ _ C) as [E|[E|E]]; [injection E; intros <-; right; left; reflexivity
                                       | right; left; exact E | right; right; right; exact E].
  - destruct st;
      try (injection C; intros <-; right; right; left; reflexivity);
      destruct (IH _ _ C) as [E|[E|E]]; try discriminate;
      try (right; left; exact E); right; right; right; exact E.
Qed.

(* "refuted" from a chain needs the root's own answer to be a continuing
   (audited, unguarded) refutation -- a missing root Job, or any rung that
   stops, can not lead there -- plus the root-context confirmation.  The
   empty ladder is the candidate that already sits at the root. *)
Theorem chain_refuted_needs_root_refutation :
  forall rs r, (forall s, In (RStop s) rs -> s <> StRootReached) ->
  chain_effect rs r = ERefuted ->
  r = true /\ (rs = [] \/ last rs RNoJob = RStop StContinue).
Proof.
  intros rs r Hr H. unfold chain_effect, chain_stop in H.
  destruct (climb None rs) eqn:C.
  - destruct s; simpl in H; try discriminate.
    exfalso. destruct (climb_some_origin _ _ _ C) as [E|[E|E]]; try discriminate.
    exact (Hr _ E eq_refl).
  - simpl in H. destruct r; [|discriminate]. split; [reflexivity|].
    destruct (climb_none _ _ C) as [[-> _]|[_ L]]; auto.
Qed.

(* "verified" from a chain needs some ancestor to have answered with a
   completed qualified proof ("excluded-at"). *)
Theorem chain_verified_needs_excluding_rung :
  forall rs r, chain_effect rs r = EVerified -> In (RStop StExcluded) rs.
Proof.
  intros rs r H. unfold chain_effect, chain_stop in H.
  destruct (climb None rs) eqn:C; [|destruct r; discriminate].
  apply effect_verified_independent_of_root in H. subst s.
  destruct (climb_some_origin _ _ _ C) as [E|[E|E]]; [discriminate|discriminate|exact E].
Qed.

(* A rung without a Job does not stop the climb: a later refuting ancestor
   overrides it.  This is what the code does (Replay.cpp:457 `continue`); the
   proof records it so a reader does not assume "no-landing-at" is final. *)
Theorem no_job_rung_is_not_final :
  chain_stop [RNoJob; RStop StContinue] = StRootReached /\
  chain_stop [RNoJob] = StNoLanding.
Proof. split; reflexivity. Qed.
(* ---------- where the merge is NOT order independent ---------- *)

(* Hazard, proved: on two different undecided spellings the merge returns
   its second argument, so it is not commutative there.  Replay only ever
   merges an effect (Replay.cpp:271,561; Refresh.cpp:90) and check/Report.cpp:69
   only when the replay effect is non-empty, so no caller reaches this today. *)
Theorem merge_not_comm_on_undecided :
  merge (SOther 0) (SOther 1) = SOther 1 /\ merge (SOther 1) (SOther 0) = SOther 0.
Proof. split; reflexivity. Qed.

(* Hazard, proved: merging an empty effect keeps the old state, but merging
   an old empty state with "unknown" yields "unknown": the empty string is a
   right identity only. *)
Theorem merge_empty_right_identity_only :
  merge (SOther 0) SEmpty = SOther 0 /\ merge SEmpty (SOther 0) = SOther 0 /\
  merge SEmpty SEmpty = SEmpty.
Proof. repeat split. Qed.

(* Every rung stop comes from [replay_stop], which never says "root-reached";
   so the side condition of [chain_refuted_needs_root_refutation] holds for
   every ladder Replay.cpp builds. *)
Theorem replay_stop_not_root :
  forall o v c d, replay_stop o v c d <> StRootReached /\ replay_stop o v c d <> StNoLanding.
Proof. intros o v c d. destruct o, v, c, d; simpl; split; discriminate. Qed.
