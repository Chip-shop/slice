(* Model of src/lowering/LandingEligibility.cpp `refusal' (lines 49-79).

   Abstractions: the Transport row is cut down to the eight fields the
   function reads; TransportResult is Full / Partial / Blocked; the
   `throw std::logic_error' at Landing.cpp:78 is the value None. *)

From Stdlib Require Import Bool.

Inductive result := Full | PartialR | Blocked.
Inductive use := Exact | Obligation | Assumption | SelfAssumption.
Inductive refusalR :=
  RNone | Unplaced | RBlocked | MissingMonitor | RoundTripFailed | RPartial
| ResetContract | AssumptionOnly | NotAssumption | MentionsInput.

Record row := Row {
  placed : bool; res : result; certified : bool; roundTrips : bool;
  isResetContract : bool; isAssumption : bool; isAssumptionHere : bool;
  mentionsInput : bool }.

(* models src/lowering/LandingEligibility.cpp:49-54 *)
Definition translationRefusal (r : row) : refusalR :=
  match res r with
  | Blocked => RBlocked
  | _ => if negb (certified r) then MissingMonitor
         else if negb (roundTrips r) then RoundTripFailed else RNone
  end.

Definition isFull (r : row) : bool := match res r with Full => true | _ => false end.

(* models src/lowering/LandingEligibility.cpp:56-79; None = the throw at :78 *)
Definition refusal (r : row) (u : use) : option refusalR :=
  if negb (placed r) then Some Unplaced else
  match translationRefusal r with
  | RNone =>
      match u with
      | Exact => if isFull r then Some RNone else Some RPartial
      | Obligation =>
          if negb (isFull r) then Some RPartial
          else if isResetContract r then Some ResetContract
          else if isAssumption r || isAssumptionHere r then Some AssumptionOnly
          else Some RNone
      | Assumption =>
          if isResetContract r then Some ResetContract
          else if isAssumption r || isAssumptionHere r then Some RNone
          else Some NotAssumption
      | SelfAssumption =>
          if isResetContract r then Some ResetContract
          else if mentionsInput r then Some MentionsInput else Some RNone
      end
  | t => Some t
  end.

(* PROVED: the logic_error at Landing.cpp:78 is unreachable. *)
Theorem refusal_total : forall r u, refusal r u <> None.
Proof.
  intros r u. unfold refusal.
  destruct (negb (placed r)); [discriminate|].
  destruct (translationRefusal r); try discriminate.
  destruct u; repeat match goal with |- context [if ?c then _ else _] => destruct c end;
    discriminate.
Qed.

(* PROVED: an admitted obligation is placed, Full, certified, round-trips,
   is not an initial-state contract and is not an assumption here. *)
Theorem obligation_admitted : forall r,
  refusal r Obligation = Some RNone ->
  placed r = true /\ res r = Full /\ certified r = true /\ roundTrips r = true /\
  isResetContract r = false /\ isAssumption r = false /\ isAssumptionHere r = false.
Proof.
  intros [pl rs ce rt rc ia ih mi]. unfold refusal, translationRefusal, isFull. simpl.
  destruct pl, rs, ce, rt, rc, ia, ih; simpl; intros H; try discriminate; auto 10.
Qed.

(* PROVED: an admitted assumption is placed, not blocked, certified,
   round-trips, is not an initial-state contract and is an assumption.  It
   may be Partial: the admission of a weaker constraint is by design
   (assumeGrade, Landing.cpp:92-98, grades it SoundAsConstraint). *)
Theorem assumption_admitted : forall r,
  refusal r Assumption = Some RNone ->
  placed r = true /\ res r <> Blocked /\ certified r = true /\ roundTrips r = true /\
  isResetContract r = false /\ (isAssumption r = true \/ isAssumptionHere r = true).
Proof.
  intros [pl rs ce rt rc ia ih mi]. unfold refusal, translationRefusal, isFull. simpl.
  destruct pl, rs, ce, rt, rc, ia, ih; simpl; intros H; try discriminate;
    repeat split; auto; discriminate.
Qed.

Example partial_assumption_admitted :
  refusal (Row true PartialR true true false true false false) Assumption = Some RNone.
Proof. reflexivity. Qed.
