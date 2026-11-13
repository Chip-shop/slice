(* The by-verdict summary (Result/<bench>/by-verdict/INDEX.md).

   models src/artifacts/VerdictReport.cpp:20-22 (kVerdicts),
          src/artifacts/VerdictReport.cpp:297-363 (writeByVerdict counts),
          src/artifacts/VerdictReport.cpp:268-275 (the total row).

   Abstraction: a ledger row is reduced to its status word ([word] of
   Words.v, with WOther for any string outside the known spellings; the
   status is read unvalidated at src/artifacts/ProductProof.cpp:818). *)

From Stdlib Require Import List Bool Arith Lia Permutation.
Import ListNotations.
From VevalProof Require Import Verdict.Words.

Definition kverdicts := [WProved; WRefuted; WBoundedClean; WUnknown; WAssumeOnly; WUnsupported].

(* ResultWriter.cpp:304-309: `unattempted' gets a bucket only if a row has it. *)
Definition buckets (rows : list word) : list word :=
  if existsb (fun w => weqb w WUnattempted) rows then kverdicts ++ [WUnattempted] else kverdicts.

(* counts[status]++ for rows whose status is a bucket (:321-327). *)
Definition count (b : word) (rows : list word) : nat :=
  if existsb (weqb b) (buckets rows) then cnt (fun w => weqb w b) rows else 0.

Definition total (rows : list word) : nat :=
  fold_right (fun b acc => count b rows + acc) 0 (buckets rows).

(* Each word is counted in its own bucket: proved counts only proved. *)
Theorem proved_bucket_exact : forall rows,
  count WProved rows = cnt (fun w => weqb w WProved) rows.
Proof. intros; unfold count, buckets; destruct (existsb _ rows); reflexivity. Qed.

Theorem bounded_clean_not_in_proved : forall rows,
  count WProved (WBoundedClean :: rows) = count WProved rows.
Proof.
  intros; rewrite !proved_bucket_exact, cnt_cons; reflexivity.
Qed.

(* unsupported and assume-only are never counted as unknown. *)
Theorem non_verdicts_not_unknown : forall rows,
  count WUnknown (WUnsupported :: WAssumeOnly :: rows) = count WUnknown rows.
Proof.
  intros; unfold count, buckets; simpl.
  destruct (existsb (fun w => weqb w WUnattempted) rows); simpl;
    rewrite !cnt_cons; reflexivity.
Qed.

Theorem counts_order_independent : forall b rows rows',
  Permutation rows rows' -> count b rows = count b rows'.
Proof.
  intros b rows rows' H; unfold count, buckets.
  assert (E : existsb (fun w => weqb w WUnattempted) rows =
              existsb (fun w => weqb w WUnattempted) rows').
  { induction H; simpl; try congruence.
    destruct (weqb x WUnattempted), (weqb y WUnattempted); reflexivity. }
  rewrite E, (cnt_perm _ _ _ _ H); reflexivity.
Qed.

(* (1) The total never exceeds the number of rows. *)
Lemma bucket_counts_disjoint : forall rows bs,
  NoDup bs ->
  fold_right (fun b acc => cnt (fun w => weqb w b) rows + acc) 0 bs
  = cnt (fun w => existsb (weqb w) bs) rows.
Proof.
  intros rows bs Nd; induction Nd as [|b bs Nb Nd IH]; simpl.
  - unfold cnt; induction rows; simpl; auto.
  - rewrite IH; clear IH.
    induction rows as [|w rows IHr]; [reflexivity|].
    rewrite !cnt_cons, <- IHr; clear IHr.
    destruct (weqb w b) eqn:E; simpl; [|lia].
    apply weqb_true in E; subst w.
    assert (Hn : existsb (weqb b) bs = false).
    { apply not_true_iff_false; intros Hx; apply existsb_exists in Hx.
      destruct Hx as [x [Ix Ex]]; apply weqb_true in Ex; subst; contradiction. }
    rewrite Hn; lia.
Qed.

Lemma kverdicts_nodup : NoDup kverdicts.
Proof. unfold kverdicts; repeat constructor; simpl; intuition discriminate. Qed.

Lemma kverdicts_u_nodup : NoDup (kverdicts ++ [WUnattempted]).
Proof. unfold kverdicts; simpl; repeat constructor; simpl; intuition discriminate. Qed.

(* Directly, by the definition of count over its own bucket list. *)
Lemma count_on_bucket : forall b rows,
  In b (buckets rows) -> count b rows = cnt (fun w => weqb w b) rows.
Proof.
  intros b rows I; unfold count.
  assert (existsb (weqb b) (buckets rows) = true) as ->; [|reflexivity].
  apply existsb_exists; exists b; split; [exact I|apply weqb_refl].
Qed.

Lemma fold_on_own_buckets : forall rows bs,
  incl bs (buckets rows) ->
  fold_right (fun b acc => count b rows + acc) 0 bs
  = fold_right (fun b acc => cnt (fun w => weqb w b) rows + acc) 0 bs.
Proof.
  intros rows bs; induction bs as [|b bs IH]; intros Hi; [reflexivity|]; simpl.
  rewrite count_on_bucket by (apply Hi; left; reflexivity).
  rewrite IH by (intros x Ix; apply Hi; right; exact Ix); reflexivity.
Qed.

Theorem total_counts_rows_with_a_bucket : forall rows,
  total rows = cnt (fun w => existsb (weqb w) (buckets rows)) rows.
Proof.
  intros rows; unfold total.
  rewrite fold_on_own_buckets by (intros x I; exact I).
  apply bucket_counts_disjoint.
  unfold buckets; destruct (existsb _ rows); [apply kverdicts_u_nodup|apply kverdicts_nodup].
Qed.

Theorem total_le_rows : forall rows, total rows <= length rows.
Proof. intros; rewrite total_counts_rows_with_a_bucket; apply cnt_le_length. Qed.

(* (2) HAZARD H3: a row whose status is outside the six words (and is not
   `unattempted') is silently absent from every bucket AND from the total;
   nothing in ResultWriter reports it (:322 `continue'). *)
Theorem hazard_unknown_status_dropped :
  total [WOther] = 0 /\ length [WOther] = 1.
Proof. split; reflexivity. Qed.

(* The repair (2026-10-27): a row whose status has no bucket is counted in an
   `unclassified' bucket of its own (ResultWriter.cpp), so it can no longer
   vanish from the summary. *)
Definition unclassified (rows : list word) : nat :=
  cnt (fun w => negb (existsb (weqb w) (buckets rows))) rows.

Definition total_fixed (rows : list word) : nat := total rows + unclassified rows.

Lemma cnt_split : forall (p : word -> bool) l, cnt p l + cnt (fun w => negb (p w)) l = length l.
Proof.
  intros p l. induction l as [|a l IH]; [reflexivity|].
  rewrite !cnt_cons. simpl. destruct (p a); simpl; lia.
Qed.

Theorem total_fixed_counts_every_row : forall rows, total_fixed rows = length rows.
Proof.
  intros rows. unfold total_fixed, unclassified. rewrite total_counts_rows_with_a_bucket.
  apply cnt_split.
Qed.

Theorem fixed_unknown_status_counted : total_fixed [WOther] = 1.
Proof. reflexivity. Qed.
