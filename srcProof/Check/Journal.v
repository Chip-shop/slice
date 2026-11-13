(* Model of the resume time accounting in src/workflow/RunJournal.cpp and of the
   task-input acceptance decisions in src/workflow/SbyInput.cpp.

   Abstractions: clock readings and budgets are integers (only their order
   and differences matter); a missing JSON number is None; numeric(null) is
   0 as in Support (numeric() default).  SBY's own expansion is an input:
   the model starts from the expanded [options] and [engines] rows. *)

From Stdlib Require Import List Bool ZArith Lia String.
Import ListNotations.
Open Scope Z_scope.

(* ================================================================== *)
(* Journal: charging the gap after an unclean exit.                    *)

Record manifest := {
  m_running : bool;                 (* value["status"] == "running" *)
  m_same_boot : bool;
  m_ckpt_mono : option Z;           (* checkpoint_monotonic *)
  m_ckpt_wall : option Z;           (* checkpoint_unix_s *)
  m_budget : option Z;              (* total_budget_s; null when no deadline *)
  m_active : Z                      (* active_s *)
}.

Definition numeric (x : option Z) : Z := match x with Some v => v | None => 0 end.

(* models src/workflow/RunJournal.cpp:32-53 *)
Definition resumed_prior (m : manifest) (start wall : Z) : Z :=
  m_active m +
  if negb (m_running m) then 0
  else if m_same_boot m then
         match m_ckpt_mono m with
         | Some c => Z.max 0 (start - c)
         | None => numeric (m_budget m)
         end
       else
         match m_ckpt_wall m with
         | Some c => if 0 <=? wall - c then wall - c else numeric (m_budget m)
         | None => numeric (m_budget m)
         end.

(* "Never give spent budget back": resume never lowers the accumulated
   active time, provided the saved budget is not negative. *)
Theorem resume_never_refunds : forall m start wall,
  0 <= numeric (m_budget m) -> m_active m <= resumed_prior m start wall.
Proof.
  intros m start wall B. unfold resumed_prior.
  destruct (m_running m); simpl; [|lia].
  destruct (m_same_boot m).
  - destruct (m_ckpt_mono m); lia.
  - destruct (m_ckpt_wall m) as [c|]; [|lia].
    destruct (0 <=? wall - c) eqn:E; [apply Z.leb_le in E|]; lia.
Qed.

(* A clean exit charges nothing for the downtime. *)
Theorem clean_exit_no_charge : forall m start wall,
  m_running m = false -> resumed_prior m start wall = m_active m.
Proof. intros m s w R. unfold resumed_prior. rewrite R. simpl. lia. Qed.

(* HAZARD witness: with no deadline (total_budget_s = null) an unclean exit
   whose checkpoint is unusable is charged 0 seconds, i.e. the unknown gap
   is not counted at all; only timing_incomplete records it.  And a negative
   saved budget would refund time.  Journal.cpp:42,50 rely on
   Workflow.cpp:141 writing a non-negative number or null. *)
Example no_deadline_gap_free :
  resumed_prior {| m_running := true; m_same_boot := true; m_ckpt_mono := None;
                   m_ckpt_wall := None; m_budget := None; m_active := 100 |} 500 900 = 100.
Proof. reflexivity. Qed.

Example negative_budget_refunds :
  resumed_prior {| m_running := true; m_same_boot := false; m_ckpt_mono := None;
                   m_ckpt_wall := None; m_budget := Some (-5); m_active := 100 |} 500 900 < 100.
Proof. vm_compute. reflexivity. Qed.

(* models src/workflow/RunJournal.cpp:66: elapsed is monotone within an invocation *)
Definition elapsed (prior epoch now : Z) : Z := prior + now - epoch.

Theorem elapsed_monotone : forall p e t1 t2, t1 <= t2 -> elapsed p e t1 <= elapsed p e t2.
Proof. intros. unfold elapsed. lia. Qed.

(* ================================================================== *)
(* Input: which expanded SBY tasks are accepted (Input.cpp:171-201).    *)

Open Scope string_scope.

Definition solvers : list string := ["z3"; "boolector"; "cvc5"; "yices"].

Inductive method := Smtbmc (solver : string) | AbcPdr.

Record task := {
  t_mode : string;
  t_depth : option Z;        (* std::stoul result as a mathematical integer; see below *)
  t_engines : list (list string)
}.

Inductive accepted := Accept (mode : string) (depth : Z) (m : method) | Reject.

(* strtoul wraps a leading '-' modulo 2^64 (C11 7.22.1.4) *)
Definition stoul (z : Z) : Z := if Z.ltb z 0 then (z + Z.pow 2 64)%Z else z.

(* models src/workflow/SbyInput.cpp:190-201 (engine row) *)
Definition pick_engine (mode : string) (d : Z) (engines : list (list string)) : accepted :=
  match engines with
  | [[e; a]] =>
      if String.eqb e "smtbmc" then
        if existsb (String.eqb a) solvers then Accept mode d (Smtbmc a) else Reject
      else if String.eqb e "abc" && String.eqb a "pdr" && String.eqb mode "prove"
           then Accept mode d AbcPdr else Reject
  | _ => Reject
  end.

(* models src/workflow/SbyInput.cpp:178-189 (mode, depth) followed by the engine *)
Definition depth_of (t : task) : option Z :=
  match t_depth t with
  | None => Some 20%Z                                   (* Support.h:33 *)
  | Some z => let d := stoul z in
              if Z.leb 1 d && Z.leb d 1000000 then Some d else None
  end.

Definition accept (t : task) : accepted :=
  if negb (String.eqb (t_mode t) "prove" || String.eqb (t_mode t) "bmc") then Reject else
  match depth_of t with
  | None => Reject
  | Some d => pick_engine (t_mode t) d (t_engines t)
  end.

Lemma pick_shape : forall mo0 d0 es mo d m,
  pick_engine mo0 d0 es = Accept mo d m ->
  mo = mo0 /\ d = d0 /\
  match m with
  | Smtbmc s => In s solvers /\ es = [["smtbmc"; s]]
  | AbcPdr => mo0 = "prove" /\ es = [["abc"; "pdr"]]
  end.
Proof.
  intros mo0 d0 es mo d m P. unfold pick_engine in P.
  destruct es as [|[|e [|a [|]]] [|]]; try discriminate.
  destruct (String.eqb e "smtbmc") eqn:S.
  - destruct (existsb (String.eqb a) solvers) eqn:X; [|discriminate].
    inversion P; subst. apply String.eqb_eq in S; subst.
    apply existsb_exists in X as [s' [I Q]]. apply String.eqb_eq in Q; subst. auto.
  - destruct (String.eqb e "abc") eqn:Ab, (String.eqb a "pdr") eqn:Pd, (String.eqb mo0 "prove") eqn:Pr;
      simpl in P; try discriminate.
    inversion P; subst. apply String.eqb_eq in Ab, Pd, Pr. subst. auto.
Qed.

Lemma depth_bounds : forall t d, depth_of t = Some d -> (1 <= d <= 1000000)%Z.
Proof.
  intros t d D. unfold depth_of in D. destruct (t_depth t) as [z|].
  - destruct (Z.leb 1 (stoul z) && Z.leb (stoul z) 1000000) eqn:B; [|discriminate].
    inversion D; subst. apply andb_true_iff in B as [B1 B2]. apply Z.leb_le in B1, B2. lia.
  - inversion D; subst. lia.
Qed.

(* The accepted question is exactly the task's: mode is prove or bmc,
   abc pdr only answers a prove task, depth is within bounds, and exactly
   one engine was given. *)
Theorem accept_shape : forall t mo d m,
  accept t = Accept mo d m ->
  mo = t_mode t /\ (mo = "prove" \/ mo = "bmc") /\ (1 <= d <= 1000000)%Z /\
  match m with
  | Smtbmc s => In s solvers /\ t_engines t = [["smtbmc"; s]]
  | AbcPdr => mo = "prove" /\ t_engines t = [["abc"; "pdr"]]
  end.
Proof.
  intros t mo d m A. unfold accept in A.
  destruct (String.eqb (t_mode t) "prove" || String.eqb (t_mode t) "bmc") eqn:MB; simpl in A; [|discriminate].
  destruct (depth_of t) as [d0|] eqn:D; [|discriminate].
  apply pick_shape in A as [-> [-> M]].
  pose proof (depth_bounds t d0 D) as DB.
  assert (MO : t_mode t = "prove" \/ t_mode t = "bmc")
    by (apply orb_true_iff in MB as [P|P]; apply String.eqb_eq in P; auto).
  split; [reflexivity|]. split; [exact MO|]. split; [lia|]. exact M.
Qed.

(* `depth -1' wraps to 2^64-1 and is rejected by the bound, not silently
   accepted; `depth 0' is rejected too. *)
Example negative_depth_rejected :
  accept {| t_mode := "prove"; t_depth := Some (-1); t_engines := [["smtbmc"; "z3"]] |} = Reject.
Proof. reflexivity. Qed.

Example abc_pdr_bmc_rejected :
  accept {| t_mode := "bmc"; t_depth := None; t_engines := [["abc"; "pdr"]] |} = Reject.
Proof. reflexivity. Qed.
