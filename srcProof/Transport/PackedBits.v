(* Model of src/transport/PackedBits.h `packedSlices'.

   Abstractions (all stated where used):
   - a port (symbol_exprt) is a natural number; `==' on symbol_exprt is
     equality of those numbers;
   - mp_integer positions are Z; a run's width is a nat (it starts at 1 and
     is only ever incremented, PackedBits.h:26-27);
   - the produced exprt pieces (extractbit / extractbits) are represented by
     the run they are built from: port, low index, width.  The `boolean' flag
     and indexType only choose the expression constructor and do not change
     which bits a piece names, so they are not modelled. *)

From Stdlib Require Import List ZArith Lia Arith Bool.
Import ListNotations.
Open Scope Z_scope.
Open Scope bool_scope.

(* models src/transport/PackedBits.h:12 (SelectedBit) *)
Record sbit := SBit { sport : nat; spos : Z }.

(* models src/transport/PackedBits.h:21 (Run) *)
Record run := Run { rport : nat; rlow : Z; rwidth : nat }.

(* One iteration of the loop at PackedBits.h:23-28.  The C++ `runs' vector
   is kept here REVERSED: the head of `acc' is runs.back().  The output loop
   (PackedBits.h:30) walks runs from rbegin to rend, which is exactly the
   order of this reversed list, so no reversal is needed afterwards. *)
(* models src/transport/PackedBits.h:24-27 *)
Definition step (acc : list run) (b : sbit) : list run :=
  match acc with
  | r :: rest =>
      if Nat.eqb (rport r) (sport b) && Z.eqb (rlow r + Z.of_nat (rwidth r)) (spos b)
      then Run (rport r) (rlow r) (S (rwidth r)) :: rest
      else Run (sport b) (spos b) 1 :: acc
  | [] => [Run (sport b) (spos b) 1]
  end.

(* models src/transport/PackedBits.h:19-37: the pieces, MSB first. *)
Definition packedSlices (selected : list sbit) : list run :=
  fold_left step selected [].

(* What one piece denotes, least-significant bit first:
   extractbits(port, low, width) is bits low .. low+width-1 of port. *)
Fixpoint expandFrom (p : nat) (low : Z) (w : nat) : list sbit :=
  match w with
  | O => []
  | S w' => SBit p low :: expandFrom p (low + 1) w'
  end.

Definition expand (r : run) : list sbit := expandFrom (rport r) (rlow r) (rwidth r).

(* Reading back a concatenation whose operands are MSB first: the LAST
   operand holds the least significant bits, so read the operands in reverse
   and each one from its low bit up. *)
Definition readBackLSB (pieces : list run) : list sbit :=
  concat (map expand (rev pieces)).

Lemma expandFrom_snoc : forall w p low,
  expandFrom p low (S w) = expandFrom p low w ++ [SBit p (low + Z.of_nat w)].
Proof.
  induction w as [|w IH]; intros p low.
  - simpl. f_equal. f_equal. lia.
  - change (expandFrom p low (S (S w))) with (SBit p low :: expandFrom p (low + 1) (S w)).
    rewrite IH. simpl. f_equal. f_equal. f_equal. f_equal. lia.
Qed.

Lemma readBack_cons : forall r rest, readBackLSB (r :: rest) = readBackLSB rest ++ expand r.
Proof.
  intros. unfold readBackLSB. simpl rev. rewrite map_app, concat_app. simpl.
  rewrite app_nil_r. reflexivity.
Qed.

Lemma readBack_step : forall acc b,
  readBackLSB (step acc b) = readBackLSB acc ++ [b].
Proof.
  intros [|r rest] [bp bpos].
  - reflexivity.
  - unfold step.
    destruct (Nat.eqb (rport r) bp && Z.eqb (rlow r + Z.of_nat (rwidth r)) bpos) eqn:E.
    + apply andb_true_iff in E as [E1 E2].
      apply Nat.eqb_eq in E1. apply Z.eqb_eq in E2. subst.
      destruct r as [p low w]. cbn [rport rlow rwidth sport spos] in *.
      rewrite Nat.eqb_refl, Z.eqb_refl. cbn [andb].
      rewrite !readBack_cons. unfold expand. cbn [rport rlow rwidth].
      rewrite (expandFrom_snoc w p low). rewrite app_assoc. reflexivity.
    + cbn [sport spos]. rewrite E. rewrite !readBack_cons. reflexivity.
Qed.

Lemma readBack_fold : forall l acc,
  readBackLSB (fold_left step l acc) = readBackLSB acc ++ l.
Proof.
  induction l as [|b l IH]; intros acc; simpl.
  - rewrite app_nil_r. reflexivity.
  - rewrite IH, readBack_step, <- app_assoc. reflexivity.
Qed.

(* PROVED: run merging loses, duplicates and reorders nothing.  Reading the
   MSB-first pieces back as one concatenation gives exactly the input,
   least-significant bit first. *)
Theorem packedSlices_readback : forall selected,
  readBackLSB (packedSlices selected) = selected.
Proof.
  intros. unfold packedSlices. rewrite readBack_fold. reflexivity.
Qed.

(* ---- maximality ---------------------------------------------------------- *)

(* Two pieces adjacent in the output (hi before lo, MSB first) could have been
   one slice: same port and lo's bits run straight into hi's. *)
Definition mergeable (lo hi : run) : Prop :=
  rport lo = rport hi /\ rlow lo + Z.of_nat (rwidth lo) = rlow hi.

(* Every adjacent pair in the MSB-first output is NOT mergeable, and every
   piece has width >= 1. *)
Fixpoint maximal (pieces : list run) : Prop :=
  match pieces with
  | [] => True
  | hi :: rest =>
      (rwidth hi >= 1)%nat /\
      match rest with
      | [] => True
      | lo :: _ => ~ mergeable lo hi
      end /\ maximal rest
  end.

Lemma maximal_step : forall acc b, maximal acc -> maximal (step acc b).
Proof.
  intros [|r rest] [bp bpos] H; simpl in *.
  - repeat split; auto.
  - destruct H as [Hw [Hadj Hrest]].
    destruct (Nat.eqb (rport r) bp && Z.eqb (rlow r + Z.of_nat (rwidth r)) bpos) eqn:E.
    + simpl. split; [lia|]. split; [|exact Hrest].
      destruct rest as [|lo rest']; [exact I|].
      unfold mergeable in *. simpl. exact Hadj.
    + simpl. split; [lia|]. split.
      * unfold mergeable. simpl. intros [E1 E2].
        rewrite E1, E2 in E. rewrite Nat.eqb_refl, Z.eqb_refl in E. discriminate.
      * repeat split; auto.
Qed.

Lemma maximal_fold : forall l acc, maximal acc -> maximal (fold_left step l acc).
Proof.
  induction l; intros acc H; simpl; auto using maximal_step.
Qed.

(* PROVED: the runs are maximal -- no two neighbouring pieces could be fused
   into one slice, and no piece is empty. *)
Theorem packedSlices_maximal : forall selected, maximal (packedSlices selected).
Proof. intros. apply maximal_fold. exact I. Qed.

(* ---- minimality: no decomposition into fewer slices exists --------------- *)

(* A break is a neighbouring pair of input bits (LSB first) that no single
   slice can hold: different ports, or not consecutive positions. *)
Definition contiguous (a b : sbit) : bool :=
  Nat.eqb (sport a) (sport b) && Z.eqb (spos a + 1) (spos b).

Fixpoint breaks (l : list sbit) : nat :=
  match l with
  | a :: ((b :: _) as rest) => (if contiguous a b then 0 else 1) + breaks rest
  | _ => 0
  end.

Lemma breaks_expandFrom : forall w p low, breaks (expandFrom p low w) = 0%nat.
Proof.
  induction w as [|w IH]; intros p low; [reflexivity|].
  destruct w as [|w']; [reflexivity|].
  change (expandFrom p low (S (S w'))) with (SBit p low :: expandFrom p (low + 1) (S w')).
  change (expandFrom p (low + 1) (S w')) with (SBit p (low + 1) :: expandFrom p (low + 1 + 1) w').
  cbn [breaks]. unfold contiguous; simpl. rewrite Nat.eqb_refl, Z.eqb_refl. simpl.
  specialize (IH p (low + 1)). simpl in IH. exact IH.
Qed.

Lemma breaks_app : forall xs ys,
  (breaks (xs ++ ys) <= breaks xs + breaks ys + 1)%nat.
Proof.
  induction xs as [|a xs IH]; intros ys; simpl; [lia|].
  destruct xs as [|b xs'].
  - destruct ys; simpl; [lia|]. destruct (contiguous a s); lia.
  - specialize (IH ys). simpl app in *. simpl in IH |- *. lia.
Qed.

(* Any LSB-first list of non-empty slices that reads back as `l' has at least
   breaks(l)+1 slices. *)
Lemma slices_lower_bound : forall rs,
  Forall (fun r => (rwidth r >= 1)%nat) rs ->
  rs <> [] ->
  (breaks (concat (map expand rs)) + 1 <= length rs)%nat.
Proof.
  induction rs as [|r rs IH]; intros Hw Hne; [congruence|].
  inversion Hw; subst.
  assert (H0 : breaks (expand r) = 0%nat) by (unfold expand; apply breaks_expandFrom).
  destruct rs as [|r' rs'].
  - cbn [map concat length]. rewrite app_nil_r, H0. lia.
  - specialize (IH H2 ltac:(discriminate)).
    pose proof (breaks_app (expand r) (concat (map expand (r' :: rs')))) as H.
    change (concat (map expand (r :: r' :: rs'))) with
      (expand r ++ concat (map expand (r' :: rs'))).
    change (length (r :: r' :: rs')) with (S (length (r' :: rs'))).
    lia.
Qed.

Lemma maximal_widths : forall ps, maximal ps -> Forall (fun r => (rwidth r >= 1)%nat) ps.
Proof.
  induction ps as [|p ps IH]; simpl; intros H; constructor; tauto.
Qed.

Lemma breaks_app_exact : forall xs a b ys,
  breaks ((xs ++ [a]) ++ (b :: ys)) =
    (breaks (xs ++ [a]) + (if contiguous a b then 0 else 1) + breaks (b :: ys))%nat.
Proof.
  induction xs as [|x xs IH]; intros a b ys.
  - simpl. lia.
  - destruct xs as [|y xs'].
    + simpl. lia.
    + specialize (IH a b ys). simpl app in *. cbn [breaks] in *. rewrite IH. lia.
Qed.

Lemma expand_last : forall r, (rwidth r >= 1)%nat ->
  exists pre, expand r = pre ++ [SBit (rport r) (rlow r + Z.of_nat (rwidth r) - 1)].
Proof.
  intros [p low w] Hw. simpl in *. destruct w as [|w]; [lia|].
  unfold expand. simpl rport. simpl rlow. simpl rwidth.
  rewrite expandFrom_snoc. exists (expandFrom p low w). f_equal. f_equal. f_equal. lia.
Qed.

Lemma expand_head : forall r, (rwidth r >= 1)%nat ->
  exists post, expand r = SBit (rport r) (rlow r) :: post.
Proof.
  intros [p low w] Hw. simpl in *. destruct w as [|w]; [lia|]. eexists. reflexivity.
Qed.



(* A maximal MSB-first decomposition has exactly one break between each pair
   of neighbouring pieces and none inside a piece. *)
Lemma maximal_breaks : forall ps, maximal ps -> ps <> [] ->
  (breaks (readBackLSB ps) + 1 = length ps)%nat.
Proof.
  induction ps as [|hi rest IH]; intros Hm Hne; [congruence|].
  destruct Hm as [Hw [Hadj Hrest]].
  rewrite readBack_cons.
  assert (Hz : breaks (expand hi) = 0%nat) by (unfold expand; apply breaks_expandFrom).
  destruct rest as [|lo rest'].
  - change (readBackLSB []) with (@nil sbit). rewrite app_nil_l, Hz. reflexivity.
  - specialize (IH Hrest ltac:(discriminate)).
    destruct Hrest as [Hwlo _].
    destruct (expand_head hi Hw) as [post Hh].
    rewrite readBack_cons in IH |- *.
    destruct (expand_last lo Hwlo) as [pre Hl].
    rewrite Hl in IH |- *. rewrite Hh. rewrite app_assoc.
    rewrite breaks_app_exact. rewrite <- Hh, Hz.
    unfold contiguous. simpl sport. simpl spos.
    replace (rlow lo + Z.of_nat (rwidth lo) - 1 + 1) with (rlow lo + Z.of_nat (rwidth lo)) by lia.
    destruct (Nat.eqb (rport lo) (rport hi) && Z.eqb (rlow lo + Z.of_nat (rwidth lo)) (rlow hi)) eqn:E.
    + exfalso. apply Hadj. apply andb_true_iff in E as [E1 E2].
      apply Nat.eqb_eq in E1. apply Z.eqb_eq in E2. split; assumption.
    + rewrite <- app_assoc. simpl length in *. lia.
Qed.

(* PROVED: the number of pieces is the least possible.  Any other way of
   writing `selected' (LSB first) as a list of non-empty slices uses at least
   as many slices as packedSlices does. *)
Theorem packedSlices_minimal : forall selected rs,
  Forall (fun r => (rwidth r >= 1)%nat) rs ->
  concat (map expand rs) = selected ->
  (length (packedSlices selected) <= length rs)%nat.
Proof.
  intros selected rs Hw Hrs.
  destruct (packedSlices selected) as [|p ps] eqn:Hp; [simpl; lia|].
  assert (Hrsne : rs <> []).
  { intro; subst rs. simpl in Hrs. subst selected.
    unfold packedSlices in Hp. simpl in Hp. discriminate. }
  pose proof (slices_lower_bound rs Hw Hrsne) as Hlow. rewrite Hrs in Hlow.
  pose proof (maximal_breaks (p :: ps)) as Hb.
  rewrite <- Hp in Hb. rewrite packedSlices_readback in Hb.
  specialize (Hb (packedSlices_maximal selected)).
  rewrite Hp in Hb. specialize (Hb ltac:(discriminate)). lia.
Qed.

(* The concrete MSB-first shape on a small example: bits 0,1 of port 7 then
   bit 5 of port 7 then bit 2 of port 8 give, MSB first,
   [8[2+:1]; 7[5+:1]; 7[0+:2]]. *)
Example packedSlices_example :
  packedSlices [SBit 7 0; SBit 7 1; SBit 7 5; SBit 8 2] =
  [Run 8 2 1; Run 7 5 1; Run 7 0 2].
Proof. reflexivity. Qed.
