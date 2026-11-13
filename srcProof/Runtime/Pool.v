(* Pool admission of the native batch coordinator.

   Byte quantities are modelled as Z.  The C++ keeps estimate, reserve,
   MemAvailable and the charge arithmetic in double and memory.current /
   memory.max in unsigned long long.  Every realistic value is an integer
   below 2^53, where double addition, comparison and multiplication by a small
   integer are exact; the model assumes this.  A fractional GiB option (for
   example --admission-gb 0.1) yields a non-integral byte estimate in C++; the
   model only covers integral byte estimates. *)

From Stdlib Require Import ZArith Lia List Bool.
Import ListNotations.
Open Scope Z_scope.

Definition GiB : Z := 1073741824.

(* models src/verification/ResourcePool.h:7-15: the fields of a constructed Pool.
   limit is the smallest memory.max on the cgroup ancestor chain
   (src/verification/ResourcePool.cpp:39-45); the filesystem walk is abstracted away. *)
Record Pool := mkPool { workers : Z; estimate : Z; reserve : Z; limit : Z }.

(* models the two readings taken by src/verification/ResourcePool.cpp:54-56:
   used = memory.current of the limiting group, available = MemAvailable*1024.
   A missing MemAvailable line leaves available = 0 (Pool.cpp:55). *)
Record Reading := mkReading { used : Z; available : Z }.

(* models src/verification/ResourcePool.cpp:51-62 *)
Definition admit (p : Pool) (r : Reading) (active : Z) : bool :=
  if active >=? workers p then false
  else if workers p =? 1 then true
  else
    let charge := Z.max (used r) (estimate p * active) in
    let needed := charge - used r + estimate p in
    (charge + estimate p <=? limit p) && (needed <=? available r - reserve p).

(* models the parallel-case check of src/verification/ResourcePool.cpp:46 *)
Definition pool_accepts (lim maximum est : Z) : bool :=
  (0 <? lim) && (lim <=? maximum) && (est <=? lim).

(* ------------------------------------------------------------------ *)
(* Worker count.                                                         *)

Theorem admit_below_workers : forall p r n,
  admit p r n = true -> n < workers p.
Proof.
  intros p r n H. unfold admit in H.
  destruct (n >=? workers p) eqn:E; [discriminate|].
  rewrite Z.geb_leb in E. apply Z.leb_gt in E. exact E.
Qed.

(* models src/verification/RunBatch.cpp:157-205: one loop iteration admits at most
   one worker (only when admit says so) and then reaps [f] finished workers
   (clamped to what is active). *)
Definition step (p : Pool) (r : Reading) (want : bool) (f : Z) (active : Z) : Z :=
  let a1 := if want && admit p r active then active + 1 else active in
  a1 - Z.min (Z.max 0 f) a1.

Fixpoint loop (p : Pool) (events : list (Reading * bool * Z)) (active : Z) : Z :=
  match events with
  | [] => active
  | (r, want, f) :: rest => loop p rest (step p r want f active)
  end.

Theorem loop_never_exceeds_workers : forall p events active,
  0 <= active <= workers p -> 0 <= loop p events active <= workers p.
Proof.
  intros p events. induction events as [|[[r want] f] rest IH]; intros active H;
    simpl; [exact H|].
  apply IH. unfold step.
  destruct (want && admit p r active) eqn:A.
  - apply andb_prop in A as [_ A]. apply admit_below_workers in A. lia.
  - lia.
Qed.

(* ------------------------------------------------------------------ *)
(* Serial case: with workers = 1 nothing about memory is consulted.     *)

Theorem admit_serial : forall p r n,
  workers p = 1 -> admit p r n = (n <? 1).
Proof.
  intros p r n H. unfold admit. rewrite H.
  rewrite Z.geb_leb, Z.ltb_antisym.
  destruct (1 <=? n); reflexivity.
Qed.

Theorem admit_serial_ignores_memory : forall p r r' n,
  workers p = 1 -> admit p r n = admit p r' n.
Proof. intros. rewrite !admit_serial by assumption. reflexivity. Qed.

(* models src/verification/ResourcePool.cpp:31: the serial constructor returns before
   parsing --pool-memory-gb, --admission-gb or --reserve-gb and before reading
   any cgroup file, so estimate, reserve and limit keep their defaults (0). *)
Definition serial_pool : Pool := mkPool 1 0 0 0.

Theorem serial_skips_reserve_and_limit : forall r,
  admit serial_pool r 0 = true /\ admit serial_pool r 1 = false.
Proof. intros r. split; reflexivity. Qed.

(* So a serial run is admitted even when the host has less than the
   30 GiB default reserve available, or nothing at all. *)
Example serial_admits_with_no_host_memory :
  admit serial_pool (mkReading (500 * GiB) 0) 0 = true.
Proof. reflexivity. Qed.

(* ------------------------------------------------------------------ *)
(* What the two parallel checks guarantee.                              *)

Theorem admit_parallel_limit : forall p r n,
  workers p <> 1 -> admit p r n = true ->
  used r + estimate p <= limit p /\ estimate p * n + estimate p <= limit p.
Proof.
  intros p r n W H. unfold admit in H.
  destruct (n >=? workers p); [discriminate|].
  apply Z.eqb_neq in W. rewrite W in H.
  apply andb_prop in H as [H1 H2]. apply Z.leb_le in H1.
  set (en := estimate p * n) in *. lia.
Qed.

Theorem admit_parallel_host : forall p r n,
  workers p <> 1 -> admit p r n = true ->
  estimate p <= available r - reserve p /\
  estimate p * n - used r + estimate p <= available r - reserve p.
Proof.
  intros p r n W H. unfold admit in H.
  destruct (n >=? workers p); [discriminate|].
  apply Z.eqb_neq in W. rewrite W in H.
  apply andb_prop in H as [_ H2]. apply Z.leb_le in H2.
  set (en := estimate p * n) in *. lia.
Qed.

(* ------------------------------------------------------------------ *)
(* Against the actual outstanding demand of the active workers.         *)

(* Each active worker i has allocated a_i bytes; base is everything else in
   the cgroup (the coordinator itself, orphans).  The comment at
   src/verification/ResourcePool.cpp:57-58 says admission accounts for workers that have
   not yet allocated their expected memory.  The demand still to come from
   worker i is max(0, estimate - a_i). *)
Fixpoint sum (l : list Z) : Z := match l with [] => 0 | x :: t => x + sum t end.

Definition outstanding (e : Z) (allocs : list Z) : Z :=
  sum (map (fun a => Z.max 0 (e - a)) allocs).

Definition reading_of (base : Z) (allocs : list Z) (avail : Z) : Reading :=
  mkReading (base + sum allocs) avail.

Definition active_of (allocs : list Z) : Z := Z.of_nat (length allocs).

Lemma within_estimate_sum : forall e allocs,
  Forall (fun a => 0 <= a <= e) allocs ->
  sum allocs + outstanding e allocs = e * active_of allocs.
Proof.
  intros e allocs H. induction H as [|a t Ha Ht IH]; unfold outstanding, active_of in *;
    simpl; [lia|].
  lia.
Qed.

(* Sound when no worker has exceeded the estimate: the pool limit then
   covers current use, everyone's outstanding demand and the newcomer, up to
   the non-worker base. *)
Theorem admit_sound_within_estimate : forall p base allocs avail,
  workers p <> 1 -> 0 <= base ->
  Forall (fun a => 0 <= a <= estimate p) allocs ->
  admit p (reading_of base allocs avail) (active_of allocs) = true ->
  base + sum allocs + outstanding (estimate p) allocs + estimate p <= limit p + base /\
  outstanding (estimate p) allocs + estimate p <= avail - reserve p + base.
Proof.
  intros p base allocs avail W B F H.
  pose proof (within_estimate_sum _ _ F) as S.
  unfold admit in H.
  destruct (active_of allocs >=? workers p); [discriminate|].
  apply Z.eqb_neq in W. rewrite W in H.
  apply andb_prop in H as [H1 H2]. apply Z.leb_le in H1. apply Z.leb_le in H2.
  simpl in H1, H2.
  set (en := estimate p * active_of allocs) in *.
  set (o := outstanding (estimate p) allocs) in *.
  set (s := sum allocs) in *. lia.
Qed.

Corollary admit_exact_within_estimate : forall p allocs avail,
  workers p <> 1 ->
  Forall (fun a => 0 <= a <= estimate p) allocs ->
  admit p (reading_of 0 allocs avail) (active_of allocs) = true ->
  sum allocs + outstanding (estimate p) allocs + estimate p <= limit p /\
  outstanding (estimate p) allocs + estimate p <= avail - reserve p.
Proof.
  intros p allocs avail W F H.
  destruct (admit_sound_within_estimate p 0 allocs avail W (Z.le_refl 0) F H). lia.
Qed.

(* BUG: once one worker exceeds the estimate, max(used, estimate*active)
   absorbs the other workers' outstanding demand.  The campaign pool of
   docs/PLAN.md (8 workers, 22 GiB admission, 192 GiB ceiling, 30 GiB reserve):
   one worker at 100 GiB, five just started at 0 bytes.  Admission computes
   charge = max(100, 132) = 132 GiB and admits a seventh worker, although the
   six active workers plus the newcomer are still owed 110 + 22 GiB on top of
   the 100 GiB in use (232 GiB > 192 GiB), and the host check accepts 54 GiB
   of headroom for a demand of 132 GiB. *)
Definition campaign_pool : Pool := mkPool 8 (22 * GiB) (30 * GiB) (192 * GiB).
Definition overrun_allocs : list Z := [100 * GiB; 0; 0; 0; 0; 0].
Definition overrun_reading : Reading := reading_of 0 overrun_allocs (84 * GiB).

Theorem admit_overrun_counterexample :
  admit campaign_pool overrun_reading (active_of overrun_allocs) = true /\
  used overrun_reading + outstanding (estimate campaign_pool) overrun_allocs
    + estimate campaign_pool > limit campaign_pool /\
  outstanding (estimate campaign_pool) overrun_allocs + estimate campaign_pool
    > available overrun_reading - reserve campaign_pool.
Proof. vm_compute. repeat split; reflexivity. Qed.

Theorem admit_not_outstanding_safe : ~ (forall p allocs avail,
  workers p <> 1 ->
  admit p (reading_of 0 allocs avail) (active_of allocs) = true ->
  sum allocs + outstanding (estimate p) allocs + estimate p <= limit p).
Proof.
  intros H.
  specialize (H campaign_pool overrun_allocs (84 * GiB) ltac:(discriminate)
                (proj1 admit_overrun_counterexample)).
  vm_compute in H. apply H. reflexivity.
Qed.

(* ------------------------------------------------------------------ *)
(* Liveness: admission of the first worker.                             *)

Theorem admit_first : forall p r,
  1 < workers p -> 0 <= used r ->
  admit p r 0 = (used r + estimate p <=? limit p) && (estimate p <=? available r - reserve p).
Proof.
  intros p r W U. unfold admit.
  replace (0 >=? workers p) with false by (symmetry; rewrite Z.geb_leb; apply Z.leb_gt; lia).
  replace (workers p =? 1) with false by (symmetry; apply Z.eqb_neq; lia).
  rewrite Z.mul_0_r, Z.max_l by lia.
  f_equal. f_equal. lia.
Qed.

(* HAZARD: the constructor accepts --admission-gb equal to the cgroup limit
   (Pool.cpp:46 rejects only estimate > limit), but while anything at all is
   charged to the group (the coordinator itself runs in it) no worker is ever
   admitted.  The loop at Batch.cpp:157-208 then polls forever with an empty
   active set and prints nothing. *)
Theorem admit_never_when_estimate_is_limit : forall p r n,
  1 < workers p -> estimate p = limit p -> 0 < used r -> 0 <= estimate p -> 0 <= n ->
  admit p r n = false.
Proof.
  intros p r n W E U P N. unfold admit.
  destruct (n >=? workers p); [reflexivity|].
  replace (workers p =? 1) with false by (symmetry; apply Z.eqb_neq; lia).
  replace (Z.max (used r) (estimate p * n) + estimate p <=? limit p) with false.
  - reflexivity.
  - symmetry. apply Z.leb_gt. pose proof (Z.le_max_l (used r) (estimate p * n)). lia.
Qed.

Example constructor_accepts_unadmittable :
  pool_accepts (192 * GiB) (192 * GiB) (192 * GiB) = true.
Proof. reflexivity. Qed.

(* The same livelock when the host never has estimate + reserve available,
   including a /proc/meminfo without MemAvailable (available = 0). *)
Theorem admit_never_when_host_short : forall p r,
  1 < workers p -> 0 <= used r -> available r - reserve p < estimate p ->
  admit p r 0 = false.
Proof.
  intros p r W U A. rewrite admit_first by assumption.
  replace (estimate p <=? available r - reserve p) with false
    by (symmetry; apply Z.leb_gt; lia).
  apply andb_false_r.
Qed.

(* ------------------------------------------------------------------ *)
(* The repaired admission (2026-10-26).                                 *)

(* models src/verification/ResourcePool.cpp (Pool::admit after the repair): each running
   worker's process tree is measured ([residents], read from /proc); the
   charge is what the group uses now plus what each worker may still claim
   before it reaches the estimate. *)
Definition growth (e : Z) (residents : list Z) : Z :=
  sum (map (fun a => Z.max 0 (e - a)) residents).

Definition admit_fixed (p : Pool) (r : Reading) (residents : list Z) : bool :=
  if active_of residents >=? workers p then false
  else if workers p =? 1 then true
  else
    let charge := used r + growth (estimate p) residents in
    let needed := charge - used r + estimate p in
    (charge + estimate p <=? limit p) && (needed <=? available r - reserve p).

Lemma growth_is_outstanding : forall e l, growth e l = outstanding e l.
Proof. reflexivity. Qed.

(* Sound with NO assumption that workers stay within the estimate: if every
   worker ends at max(its current size, the estimate) and the newcomer at the
   estimate, the pool limit and the host headroom both cover it. *)
Theorem admit_fixed_sound : forall p base allocs avail,
  workers p <> 1 ->
  admit_fixed p (reading_of base allocs avail) allocs = true ->
  base + sum (map (fun a => Z.max a (estimate p)) allocs) + estimate p <= limit p /\
  outstanding (estimate p) allocs + estimate p <= avail - reserve p.
Proof.
  intros p base allocs avail W H. unfold admit_fixed in H.
  destruct (active_of allocs >=? workers p); [discriminate|].
  apply Z.eqb_neq in W. rewrite W in H.
  apply andb_prop in H as [H1 H2]. apply Z.leb_le in H1. apply Z.leb_le in H2.
  simpl in H1, H2. rewrite growth_is_outstanding in H1, H2.
  assert (E : forall l, sum (map (fun a => Z.max a (estimate p)) l) =
                        sum l + outstanding (estimate p) l).
  { induction l as [|a t IH]; unfold outstanding in *; simpl; [lia|]. rewrite IH. lia. }
  rewrite E. split; lia.
Qed.

(* The counterexample that broke the old rule is now refused. *)
Theorem admit_fixed_refuses_overrun :
  admit_fixed campaign_pool overrun_reading overrun_allocs = false.
Proof. vm_compute. reflexivity. Qed.

(* And the repair costs nothing once every worker holds its estimate: the
   two rules then agree. *)
Theorem admit_fixed_agrees_at_estimate : forall p base allocs avail,
  0 <= base -> Forall (fun a => a = estimate p) allocs -> 0 <= estimate p ->
  admit_fixed p (reading_of base allocs avail) allocs =
  admit p (reading_of base allocs avail) (active_of allocs).
Proof.
  intros p base allocs avail B F P. unfold admit_fixed, admit.
  assert (G : growth (estimate p) allocs = 0).
  { induction F as [|a t Ha Ht IH]; unfold growth in *; simpl; [reflexivity|].
    rewrite Ha, Z.sub_diag, IH. reflexivity. }
  assert (S : sum allocs = estimate p * active_of allocs).
  { clear G. induction F as [|a t Ha Ht IH]; unfold active_of in *; simpl sum; simpl length.
    - lia.
    - rewrite Nat2Z.inj_succ. lia. }
  rewrite G. cbn [used available reading_of]. rewrite S, Z.add_0_r.
  rewrite (Z.max_l (base + estimate p * active_of allocs)) by lia.
  reflexivity.
Qed.
