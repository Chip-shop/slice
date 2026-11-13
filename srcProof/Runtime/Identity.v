(* Job identity (job_id) and what a result depends on outside it.

   Abstractions: JSON values become records; paths, digests, tool binaries and
   option words become nat; SHA-256 of canonical JSON is idealised as
   injective, so an identity is modelled as the hashed body itself. *)

From Stdlib Require Import List Bool Arith ZArith Lia.
Import ListNotations.

Inductive role := Design | Harness | Product | Include.

(* models one element of job.inputs, src/verification/GenerateJobs.cpp:77 *)
Record input := mkInput { i_role : role; i_path : nat; i_sha : nat; i_dir : option nat }.

(* models the defaults_applied words of src/verification/GenerateJobs.cpp:22,26,29,30
   (memory and timeout words are the ones that matter here) *)
Inductive note := NoteMethod | NoteSolver | NoteMemory32 | NoteTimeoutNull.

(* models job.engine, src/verification/GenerateJobs.cpp:46-47; method/solver/ladder are
   abstracted to nat; timeout in seconds and memory in GiB as Z *)
Record engine := mkEngine {
  e_name : nat; e_method : nat; e_solver : option nat; e_ladder : nat;
  e_timeout : option Z; e_memory : option Z }.

(* models job.provenance, src/verification/GenerateJobs.cpp:124-125 *)
Record provenance := mkProv {
  p_binary : nat; p_effective : option (nat * nat); p_generator : nat; p_defaults : list note }.

(* models the Job body of src/verification/GenerateJobs.cpp:114-125 (target, frontend,
   premises and setup abstracted to nat) *)
Record job := mkJob {
  j_target : nat; j_inputs : list input; j_frontend : nat; j_premises : nat;
  j_setup : nat; j_engine : engine; j_prov : provenance }.

(* models src/verification/RunnerSupport.cpp:59-64 (identity: every member except
   job_id, canonical JSON, SHA-256 idealised as injective) *)
Definition identity (j : job) : job := j.

Theorem identity_covers_every_field : forall j1 j2,
  identity j1 = identity j2 -> j1 = j2.
Proof. intros j1 j2 H. exact H. Qed.

(* ------------------------------------------------------------------ *)
(* What the run reads that is not in the Job.                           *)

(* content: current digest of the bytes at each path; headers: header files
   reached through an --include directory but not passed as --include-file
   (never hashed, Jobs.cpp:55-59,80-81); tools: the executed solver/yosys/sby
   binaries; helpers: CONSFLOW_* helper overrides (Batch.cpp:28-30). *)
Record context := mkCtx { content : nat -> nat; headers : nat; tools : nat; helpers : nat }.

Definition solver_view (j : job) (c : context) :=
  (map (fun i => (i_path i, content c (i_path i))) (j_inputs j), headers c, tools c, helpers c).

(* models src/verification/RunJob.cpp:138-144: each input is only checked to
   exist; a digest is recomputed for the product alone *)
Definition adapter_accepts (j : job) (c : context) : bool :=
  forallb (fun i => match i_role i with
                    | Product => Nat.eqb (content c (i_path i)) (i_sha i)
                    | _ => true end) (j_inputs j).

(* models src/verification/RunJob.cpp:140: verified_inputs[].sha256 is copied
   from the Job, not computed from the file *)
Definition verified_inputs (j : job) (c : context) : list (role * nat * nat) :=
  map (fun i => (i_role i, i_path i, i_sha i)) (j_inputs j).

Definition eng0 : engine := mkEngine 0 0 None 0 None (Some 32%Z).
Definition prov0 : provenance := mkProv 0 None 0 [].
Definition design_in : input := mkInput Design 10 1 None.
Definition product_in : input := mkInput Product 11 2 None.
Definition job0 : job := mkJob 0 [design_in; product_in] 0 0 0 eng0 prov0.

(* design.sv edited (digest 1 -> 7) after consflow_jobs ran *)
Definition edited : context := mkCtx (fun p => if Nat.eqb p 10 then 7 else 2) 0 0 0.
Definition original : context := mkCtx (fun p => if Nat.eqb p 10 then 1 else 2) 0 0 0.

(* BUG: the Result's verified_inputs claims the Job's design digest although
   the solver read different bytes; the run is accepted. *)
Theorem stale_design_reported_as_verified :
  adapter_accepts job0 edited = true /\
  In (Design, 10, 1) (verified_inputs job0 edited) /\
  content edited 10 = 7.
Proof. repeat split; simpl; auto. Qed.

Theorem verified_inputs_ignore_files : forall j c1 c2,
  verified_inputs j c1 = verified_inputs j c2.
Proof. reflexivity. Qed.

(* HAZARD: one identity, accepted runs, different solver input. *)
Theorem same_identity_different_input : exists j c1 c2,
  adapter_accepts j c1 = true /\ adapter_accepts j c2 = true /\
  solver_view j c1 <> solver_view j c2.
Proof.
  exists job0, original, edited. repeat split; try reflexivity.
  intro H. simpl in H. injection H as H. discriminate H.
Qed.

Theorem unlisted_header_outside_identity : forall j c,
  solver_view j c <> solver_view j (mkCtx (content c) (S (headers c)) (tools c) (helpers c)).
Proof.
  intros j c H. unfold solver_view in H. simpl in H. inversion H. lia.
Qed.

(* ------------------------------------------------------------------ *)
(* defaults_applied after a batch budget override.                       *)

(* models src/verification/GenerateJobs.cpp:28-30 for the timeout/memory words
   (--no-memory-limit not modelled) *)
Definition gen_notes (timeout memory : option Z) : list note :=
  match memory with None => [NoteMemory32] | Some _ => [] end ++
  match timeout with None => [NoteTimeoutNull] | Some _ => [] end.

Definition gen_job (timeout memory : option Z) : job :=
  mkJob 0 [product_in] 0 0 0
    (mkEngine 0 0 None 0 timeout (Some match memory with None => 32%Z | Some m => m end))
    (mkProv 0 None 0 (gen_notes timeout memory)).

(* The words claim what the engine carries. *)
Definition notes_truthful (j : job) : Prop :=
  (In NoteMemory32 (p_defaults (j_prov j)) -> e_memory (j_engine j) = Some 32%Z) /\
  (In NoteTimeoutNull (p_defaults (j_prov j)) -> e_timeout (j_engine j) = None).

Theorem generated_notes_truthful : forall t m, notes_truthful (gen_job t m).
Proof.
  intros t m. unfold notes_truthful, gen_job, gen_notes. simpl.
  destruct t, m; simpl; split; intros H; try reflexivity;
    repeat (destruct H as [H|H]; try discriminate H); contradiction.
Qed.

(* models src/verification/RunBatch.cpp:113-116: --timeout/--memory replace
   engine.timeout_s/memory_gb, provenance (and its defaults_applied) is kept,
   and the identity is recomputed *)
Definition override (t m : option Z) (j : job) : job :=
  let e := j_engine j in
  mkJob (j_target j) (j_inputs j) (j_frontend j) (j_premises j) (j_setup j)
    (mkEngine (e_name e) (e_method e) (e_solver e) (e_ladder e)
       (match t with Some _ => t | None => e_timeout e end)
       (match m with Some _ => m | None => e_memory e end))
    (j_prov j).

(* BUG: the supplement workflow of docs/PLAN.md (Jobs generated with default
   budgets, then `consflow_batch prepare --timeout 3600 --memory 192`) yields
   a Job, and through Adapter.cpp:185 a Result, whose defaults_applied says
   "engine.memory_gb=32.0" and "engine.timeout_s=null (no total limit was
   requested)" while the engine carries 192 GiB and 3600 s. *)
Theorem override_makes_notes_false :
  ~ notes_truthful (override (Some 3600%Z) (Some 192%Z) (gen_job None None)).
Proof.
  intros [M _]. specialize (M (or_introl eq_refl)). discriminate M.
Qed.

(* OPTIMIZATION: identity covers words that do not change the solve.  The
   default and an explicit `--memory 32` give the same engine but different
   job_ids; so do a batch override and generating with the same budgets. *)
Theorem explicit_default_changes_identity :
  j_engine (gen_job None None) = j_engine (gen_job None (Some 32%Z)) /\
  identity (gen_job None None) <> identity (gen_job None (Some 32%Z)).
Proof. split; [reflexivity|]. discriminate. Qed.

Theorem override_vs_generated_identity :
  j_engine (override (Some 3600%Z) (Some 192%Z) (gen_job None None)) =
  j_engine (gen_job (Some 3600%Z) (Some 192%Z)) /\
  identity (override (Some 3600%Z) (Some 192%Z) (gen_job None None)) <>
  identity (gen_job (Some 3600%Z) (Some 192%Z)).
Proof. split; [reflexivity|]. discriminate. Qed.

(* ------------------------------------------------------------------ *)
(* Runtime fingerprint versus the binaries the adapter executes.        *)

Fixpoint first_hit (has : nat -> bool) (ds : list nat) : option nat :=
  match ds with [] => None | d :: t => if has d then Some d else first_hit has t end.

Record env := mkEnv { oss : option nat; home_oss : nat; path : list nat; ebmc_env : option nat }.

(* models src/verification/RunBatch.cpp:31,35 with program() at
   src/verification/ProcessRunner.cpp:16-28: the prefix is OSS_CAD_BIN only when set *)
Definition fingerprint_dir (e : env) (has : nat -> bool) : option nat :=
  first_hit has (match oss e with Some d => d :: path e | None => path e end).

(* models src/verification/RunJob.cpp:20,26: the prefix falls back to
   $HOME/.local/oss-cad-suite/bin *)
Definition adapter_dir (e : env) (has : nat -> bool) : option nat :=
  first_hit has (match oss e with Some d => d | None => home_oss e end :: path e).

Theorem fingerprint_matches_when_oss_set : forall e has d,
  oss e = Some d -> fingerprint_dir e has = adapter_dir e has.
Proof. intros e has d H. unfold fingerprint_dir, adapter_dir. rewrite H. reflexivity. Qed.

(* HAZARD: OSS_CAD_BIN unset, yosys both in ~/.local/oss-cad-suite/bin (1)
   and on PATH (2): the fingerprint hashes the PATH copy, the adapter runs
   the other one, so replacing it passes the "runtime files changed" check. *)
Theorem fingerprint_can_hash_another_binary : exists e has,
  oss e = None /\ fingerprint_dir e has <> adapter_dir e has.
Proof.
  exists (mkEnv None 1 [2] None), (fun _ => true). split; [reflexivity|].
  simpl. discriminate.
Qed.

(* models src/verification/RunBatch.cpp:38 and Adapter.cpp:39-40: without
   EBMC_BINARY the adapter runs the vendored ebmc, which is not recorded *)
Definition fingerprint_ebmc (e : env) : option nat := ebmc_env e.
Definition adapter_ebmc (e : env) (vendored : nat) : nat :=
  match ebmc_env e with Some b => b | None => vendored end.

Theorem vendored_ebmc_unrecorded : forall e vendored,
  ebmc_env e = None -> fingerprint_ebmc e = None /\ adapter_ebmc e vendored = vendored.
Proof. intros e v H. unfold fingerprint_ebmc, adapter_ebmc. rewrite H. auto. Qed.

(* ------------------------------------------------------------------ *)
(* The repairs (2026-10-26).                                            *)

(* models src/verification/RunJob.cpp after the repair: every input, not only
   the product, is hashed before solving; a mismatch stops the attempt
   (input-mismatch). *)
Definition adapter_accepts_fixed (j : job) (c : context) : bool :=
  forallb (fun i => Nat.eqb (content c (i_path i)) (i_sha i)) (j_inputs j).

(* verified_inputs is still copied from the Job, but on an accepted run it
   now states the bytes the solver read. *)
Theorem fixed_verified_inputs_truthful : forall j c r p s,
  adapter_accepts_fixed j c = true -> In (r, p, s) (verified_inputs j c) -> content c p = s.
Proof.
  intros j c r p s A I. unfold verified_inputs in I. apply in_map_iff in I as [i [E Ii]].
  inversion E; subst. unfold adapter_accepts_fixed in A. rewrite forallb_forall in A.
  apply Nat.eqb_eq. apply A. exact Ii.
Qed.

Theorem fixed_stale_design_refused : adapter_accepts_fixed job0 edited = false.
Proof. reflexivity. Qed.

(* The listed inputs the solver reads are now exactly the Job's: two accepted
   runs of one Job see the same listed bytes (unlisted headers, tools and
   helpers remain outside, see the hazards above). *)
Theorem fixed_same_identity_same_listed_input : forall j c1 c2,
  adapter_accepts_fixed j c1 = true -> adapter_accepts_fixed j c2 = true ->
  map (fun i => (i_path i, content c1 (i_path i))) (j_inputs j) =
  map (fun i => (i_path i, content c2 (i_path i))) (j_inputs j).
Proof.
  intros j c1 c2 A1 A2. unfold adapter_accepts_fixed in *. rewrite forallb_forall in A1, A2.
  apply map_ext_in. intros i I. specialize (A1 i I). specialize (A2 i I).
  apply Nat.eqb_eq in A1. apply Nat.eqb_eq in A2. rewrite A1, A2. reflexivity.
Qed.

Definition note_eqb (a b : note) : bool :=
  match a, b with
  | NoteMethod, NoteMethod | NoteSolver, NoteSolver
  | NoteMemory32, NoteMemory32 | NoteTimeoutNull, NoteTimeoutNull => true
  | _, _ => false
  end.

(* models src/verification/RunBatch.cpp after the repair: an override also drops the
   matching engine.<field>= note from provenance.defaults_applied. *)
Definition override_fixed (t m : option Z) (j : job) : job :=
  let e := j_engine j in
  let p := j_prov j in
  let drop (n : note) (l : list note) := filter (fun x => negb (note_eqb x n)) l in
  let notes := p_defaults p in
  let notes := match t with Some _ => drop NoteTimeoutNull notes | None => notes end in
  let notes := match m with Some _ => drop NoteMemory32 notes | None => notes end in
  mkJob (j_target j) (j_inputs j) (j_frontend j) (j_premises j) (j_setup j)
    (mkEngine (e_name e) (e_method e) (e_solver e) (e_ladder e)
       (match t with Some _ => t | None => e_timeout e end)
       (match m with Some _ => m | None => e_memory e end))
    (mkProv (p_binary p) (p_effective p) (p_generator p) notes).

(* The words stay truthful through any override. *)
Theorem fixed_override_keeps_notes_truthful : forall t m j,
  notes_truthful j -> notes_truthful (override_fixed t m j).
Proof.
  intros t m j [NM NT]. unfold notes_truthful, override_fixed. simpl. split; intro H.
  - destruct m as [m|].
    + apply filter_In in H as [_ H]. simpl in H. discriminate H.
    + apply NM. destruct t as [t|]; [apply filter_In in H as [H _]|]; exact H.
  - destruct t as [t|].
    + destruct m as [m|]; [apply filter_In in H as [H _]|];
        apply filter_In in H as [_ H]; simpl in H; discriminate H.
    + apply NT. destruct m as [m|]; [apply filter_In in H as [H _]|]; exact H.
Qed.

Theorem fixed_supplement_notes_truthful :
  notes_truthful (override_fixed (Some 3600%Z) (Some 192%Z) (gen_job None None)).
Proof. apply fixed_override_keeps_notes_truthful, generated_notes_truthful. Qed.
