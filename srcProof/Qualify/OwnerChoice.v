(* Which attempt stands for an owner when a transported assume is checked.

   models src/result_validation/ValidateResults.cpp:135-144 (owner) and its use in
   tier(), Qualification.cpp:326-337.

   Abstraction: an attempt is its verdict and whether the proof graph later
   finds it eligible (that is decided after tier(), by ProofGraph.v). *)

From Stdlib Require Import List Bool.
Import ListNotations.

Inductive verdict := Proved | Refuted | Other.
Record attempt := { a_verdict : verdict; a_eligible : bool }.

Definition is_v (v : verdict) (a : attempt) : bool :=
  match v, a_verdict a with
  | Proved, Proved | Refuted, Refuted | Other, Other => true
  | _, _ => false
  end.

(* models Qualification.cpp:139-143: first proved, else first refuted, else
   the first attempt at all. *)
Definition owner (atts : list attempt) : option attempt :=
  match find (is_v Proved) atts with
  | Some a => Some a
  | None => match find (is_v Refuted) atts with
            | Some a => Some a
            | None => hd_error atts
            end
  end.

(* The tier one owner contributes (Qualification.cpp:328-336) and whether the
   proof it rests on is usable once the graph is resolved. *)
Inductive tier := Unconditional | CondRefuted | CondUndecided.
Definition owner_tier (atts : list attempt) : tier :=
  match owner atts with
  | Some a => match a_verdict a with
              | Proved => Unconditional
              | Refuted => CondRefuted
              | Other => CondUndecided
              end
  | None => CondUndecided
  end.

Definition support_usable (atts : list attempt) : bool :=
  match owner atts with Some a => a_eligible a | None => false end.

(* Completeness gap, proved: when an owner has two proved attempts and the
   first is not eligible (say it failed its own premise check), the consumer
   is refused even though an eligible owner proof exists.  Not a soundness
   problem -- the refusal is conservative -- but a proof is lost. *)
Theorem owner_may_pick_ineligible_proof :
  let atts := [ {| a_verdict := Proved; a_eligible := false |};
                {| a_verdict := Proved; a_eligible := true |} ] in
  owner_tier atts = Unconditional /\ support_usable atts = false /\
  (exists a, In a atts /\ a_verdict a = Proved /\ a_eligible a = true).
Proof.
  simpl. repeat split. eexists. split; [right; left; reflexivity | split; reflexivity].
Qed.

(* A refuted attempt at the owner is ignored whenever any attempt there says
   proved, so the consumer's premise counts as unconditional.  This differs
   from the discharge rule "a refutation wins over any proof"
   (src/lowering/AssumptionDependencies.h:52-56), which is stated per instance across
   copies, not per attempt.  It is harmless when the proved attempt ran
   under more premises than the refuted one (a guarded proof beside a plain
   counterexample); it matters if two attempts with the same premises
   disagree. *)
Theorem proved_attempt_hides_refutation :
  let atts := [ {| a_verdict := Refuted; a_eligible := false |};
                {| a_verdict := Proved; a_eligible := true |} ] in
  owner_tier atts = Unconditional /\ support_usable atts = true.
Proof. simpl. split; reflexivity. Qed.

(* Soundness direction: whenever the owner's support is usable, the chosen
   attempt is an eligible proof or an eligible refutation; the graph
   (ProofGraph.v) refuses the second, since a refutation is never local. *)
Theorem usable_support_is_chosen_attempt :
  forall atts, support_usable atts = true ->
  exists a, owner atts = Some a /\ a_eligible a = true.
Proof.
  intros atts H. unfold support_usable in H.
  destruct (owner atts) as [a|]; [exists a; auto | discriminate].
Qed.
