(* Budget parsing and numeric conversions in the runtime, the outer process
   status flags, and the enum literal of consflow_constants.

   std::stod is abstracted as a pair (value of the longest numeric prefix,
   whether the whole string was consumed).  A GiB amount is a positive
   rational num/den; static_cast<unsigned long long>(gib * 2^30) truncates
   toward zero, which on nonnegative values is Z division. *)

From Stdlib Require Import ZArith Lia Bool.
Open Scope Z_scope.

Definition GiB : Z := 1073741824.

(* ------------------------------------------------------------------ *)
(* Memory GiB -> bytes.                                                  *)

(* models src/verification/RunJob.cpp:135 (also ProcessMain.cpp:43) *)
Definition bytes_of_gib (num den : Z) : Z := num * GiB / den.

(* models the limits.memory_bytes.applied text, src/verification/RunJob.cpp:194 *)
Inductive applied := AppliedRlimit | NoLimitRequested | NoStageStarted.
Definition applied_text (stage_started : bool) (bytes : Z) : applied :=
  if negb stage_started then NoStageStarted
  else if bytes =? 0 then NoLimitRequested else AppliedRlimit.

(* models the schema/CLI check: memory_gb finite and positive
   (src/verification/GenerateJobs.cpp:14, Schema.inc engine.memory_gb "positive") and
   below 1048576 (Adapter.cpp:135) *)
Definition memory_valid (num den : Z) : bool := (0 <? num) && (0 <? den) && (num <? 1048576 * den).

(* BUG: a positive memory_gb below one byte (e.g. --memory 1e-10) passes every
   check, truncates to 0 bytes, so execute() applies no RLIMIT_AS
   (Process.cpp:63, "if (memoryBytes)"), and the Result says no memory limit
   was requested. *)
Theorem tiny_positive_memory_means_unlimited :
  memory_valid 1 (10^10) = true /\
  bytes_of_gib 1 (10^10) = 0 /\
  applied_text true (bytes_of_gib 1 (10^10)) = NoLimitRequested.
Proof. vm_compute. repeat split; reflexivity. Qed.

Theorem whole_gib_exact : forall g, 0 < g -> bytes_of_gib g 1 = g * GiB /\ 0 < bytes_of_gib g 1.
Proof. intros g H. unfold bytes_of_gib, GiB. rewrite Z.div_1_r. lia. Qed.

(* ------------------------------------------------------------------ *)
(* Budget option parsing.                                                *)

(* models src/verification/GenerateJobs.cpp:12-15 and Pool.cpp:23-26 (whole string must
   be consumed; Pool additionally allows zero for the reserve) *)
Definition strict_ok (v : Z) (whole : bool) : bool := whole && (0 <? v).

(* models src/verification/RunBatch.cpp:114: the consumed length is not checked *)
Definition batch_ok (v : Z) (whole : bool) : bool := 0 <? v.

(* HAZARD: `consflow_batch prepare --timeout 1h` parses as 1 (stod stops at
   'h') and silently becomes a one-second budget; consflow_jobs rejects the
   same text. *)
Theorem batch_accepts_unit_suffix :
  batch_ok 1 false = true /\ strict_ok 1 false = false.
Proof. split; reflexivity. Qed.

Theorem strict_implies_batch : forall v w, strict_ok v w = true -> batch_ok v w = true.
Proof. intros v w H. unfold strict_ok in H. apply andb_prop in H as [_ H]. exact H. Qed.

(* ------------------------------------------------------------------ *)
(* Ladder depth range.                                                   *)

(* models src/verification/GenerateJobs.cpp:41 and the schema rung "depth" (int,
   positive): no upper bound *)
Definition depth_valid (d : Z) : bool := 0 <? d.

(* HAZARD: Adapter.cpp:72 and Sby.cpp:207 convert depth to a 32-bit unsigned;
   a depth above 2^32-1 is accepted by validation and the conversion is
   undefined behaviour in C++. *)
Theorem depth_validation_unbounded :
  depth_valid (2^32 + 1) = true /\ 2^32 + 1 > 2^32 - 1.
Proof. split; [reflexivity|lia]. Qed.

(* ------------------------------------------------------------------ *)
(* Outer process flags and receipt status.                               *)

(* The ways execute() can end, src/verification/ProcessRunner.cpp:34-148.
   k is cancelled() where the flags are assigned. *)
Inductive ending :=
  | PreLaunchExpired (k : bool)   (* Process.cpp:42-43 *)
  | BarrierExpired (k : bool)     (* Process.cpp:81-83 *)
  | BarrierFailure                (* Process.cpp:87,91,93,96: error, flags untouched *)
  | EarlyExit                     (* Process.cpp:95 *)
  | RunExpired (k : bool)         (* Process.cpp:107-108 *)
  | RunExited                     (* Process.cpp:106 *)
  | WaitFailure.                  (* Process.cpp:104 *)

(* models every assignment of result.stopped / result.timedOut *)
Definition flags (e : ending) : bool * bool :=
  match e with
  | PreLaunchExpired k | BarrierExpired k | RunExpired k => (k, negb k)
  | _ => (false, false)
  end.

Theorem stopped_and_timed_out_exclusive : forall e,
  fst (flags e) && snd (flags e) = false.
Proof. intros []; try destruct k; reflexivity. Qed.

Inductive pstatus := PSuccess | PTimeout | PCancelled | PFailed.

(* models src/verification/ProcessCommand.cpp:45-46 *)
Definition receipt_status (exit_zero clean stopped timed : bool) : pstatus :=
  if exit_zero && clean && negb stopped && negb timed then PSuccess
  else if timed then PTimeout else if stopped then PCancelled else PFailed.

Theorem success_is_clean : forall x c s t,
  receipt_status x c s t = PSuccess -> x = true /\ c = true /\ s = false /\ t = false.
Proof. intros [] [] [] []; simpl; intro H; try discriminate H; auto. Qed.

(* A "cancelled" receipt says nothing about cleanup; that is carried by the
   separate cleanup_confirmed field (ProcessMain.cpp:48). *)
Example cancelled_receipt_can_be_unclean : receipt_status false false true false = PCancelled.
Proof. reflexivity. Qed.

(* models ProcessMain.cpp:37,43: --timeout 0 means no deadline at all *)
Definition deadline_of (timeout : Z) : option Z := if timeout =? 0 then None else Some timeout.
Example timeout_zero_unbounded : deadline_of 0 = None.
Proof. reflexivity. Qed.

(* ------------------------------------------------------------------ *)
(* consflow_constants enum literal bits.                                 *)

(* models src/verification/DesignConstants.cpp:81 *)
Definition literal_bits (w n : Z) : Z := if n <? 0 then n + 2^w else n.

Theorem literal_bits_twos_complement : forall w n,
  0 < w -> - 2^(w-1) <= n < 2^w ->
  0 <= literal_bits w n < 2^w /\ literal_bits w n mod 2^w = n mod 2^w.
Proof.
  intros w n W R.
  assert (P : 2^w = 2 * 2^(w-1)).
  { replace w with (Z.succ (w-1)) at 1 by lia. apply Z.pow_succ_r. lia. }
  assert (Q : 0 < 2^(w-1)) by (apply Z.pow_pos_nonneg; lia).
  unfold literal_bits. destruct (n <? 0) eqn:N.
  - apply Z.ltb_lt in N. split; [lia|].
    replace (n + 2^w) with (n + 1 * 2^w) by ring. apply Z.mod_add. lia.
  - apply Z.ltb_ge in N. split; [lia|reflexivity].
Qed.

(* ------------------------------------------------------------------ *)
(* The repairs (2026-10-26).                                            *)

(* models src/verification/RunJob.cpp and ProcessMain.cpp after the repair:
   a positive request that rounds to zero bytes is refused. *)
Definition memory_valid_fixed (num den : Z) : bool :=
  memory_valid num den && (0 <? bytes_of_gib num den).

(* A valid request now always applies a limit once a stage starts. *)
Theorem fixed_valid_memory_applies_limit : forall num den,
  memory_valid_fixed num den = true -> applied_text true (bytes_of_gib num den) = AppliedRlimit.
Proof.
  intros num den H. unfold memory_valid_fixed in H. apply andb_prop in H as [_ H].
  apply Z.ltb_lt in H. unfold applied_text. simpl.
  destruct (bytes_of_gib num den =? 0) eqn:E; [apply Z.eqb_eq in E; lia | reflexivity].
Qed.

Theorem fixed_tiny_memory_refused : memory_valid_fixed 1 (10^10) = false.
Proof. vm_compute. reflexivity. Qed.

(* Every whole-GiB request is still accepted. *)
Theorem fixed_whole_gib_accepted : forall g, 0 < g < 1048576 -> memory_valid_fixed g 1 = true.
Proof.
  intros g H. unfold memory_valid_fixed, memory_valid.
  destruct (whole_gib_exact g ltac:(lia)) as [_ P].
  repeat (apply andb_true_intro; split); apply Z.ltb_lt; lia.
Qed.

(* models src/verification/RunBatch.cpp after the repair: the whole string must be
   consumed, as in consflow_jobs. *)
Definition batch_ok_fixed (v : Z) (whole : bool) : bool := strict_ok v whole.

Theorem fixed_batch_rejects_unit_suffix : batch_ok_fixed 1 false = false.
Proof. reflexivity. Qed.

Theorem fixed_batch_agrees_with_jobs : forall v w, batch_ok_fixed v w = strict_ok v w.
Proof. reflexivity. Qed.
