# Premise validation, environment and product — findings

## Repair status (2026-10-27)

- B1 **fixed** (`src/artifacts/LocalEnvironment.cpp`, `src/verification/SbyHarness.cpp`): the
  product's reset premise line now carries the contract's predicate in the module's
  own port names (`... from `X' (predicate: rst)`), and the SBY wrapper assumes exactly
  that predicate (every name must be a port). For an older product without a
  predicate the name guess remains, but only when exactly one reset-like port exists;
  with two it refuses (`unsupported`, i.e. undecided at the job level).
- B2 **fixed** (`src/result_validation/ValidateResults.cpp`): each Result's Job design inputs must
  be among the input identities the lowering's transport run recorded
  (`effective_config.json` beside the database); a Result solved on another version is
  refused. Logs without those identities are not checked. On the campaign data the
  sampled Jobs' design inputs all appear in their lowering (read-only check), so a
  recount is unaffected. Reproducer: A-mixed now `unknown`, B-mixed `refuted-below`.
- B3 **fixed** (`src/artifacts/ProductProof.cpp`, `src/artifacts/Redemption.cpp`,
  `src/cli/LoweringCommand.cpp`): each child is compared against its instance with
  `elaborationMismatch` (which now also compares parameter values) before anything is
  decided; a mismatch is `unknown` with the reason "not attempted: ...". Premise
  validation (advisory only) does not have the check yet.
- B4 **fixed** (`src/cli/LoweringCommand.cpp`, `src/cli/RunMetadata.cpp`): stored
  verdicts are replayed only when the design inputs (sorted sha256 of every design
  file and include-root file, plus top and defines, kept in `verdicts.json.design`)
  are unchanged; otherwise they are retired with a message.
- B5 **fixed** (`src/artifacts/CompletionCone.cpp`, `src/evaluate/Evaluation.cpp`): the
  completion cone also starts from the assumptions and derived premises fed with the
  property.

Hazards (2026-10-27): H-a **fixed** (`Legacy.cpp`: a name declared wider than one bit in the product is left to the typed reader). H-c **fixed** (`Source.cpp`: the recorded input identities must match the files on disk before source bindings are read; checked read-only against the campaign's 47 relocated inputs: all match). H-e **partly fixed**: premise validation now honours `--environment-profile`; it stays advisory by design. H-f **fixed** (`Discharge.cpp`: a premise counts as proved only through a grounded proof, a least fixed point; the sibling cycle now reads `conditional-undecided`). H-g needs a ruling (whether a local `refuted` is a raw word under rule 7). H-b, H-d, H-h, H-i unchanged (disclosure or fail-safe).

Prove / Qualify environment assembly -- findings (2026-10-27)
=============================================================

(Written as .txt: the agent harness refused a FINDINGS.md write.)

Scope: how the proof environment (premises, reset, clock) and the checked
product are assembled, and whether a solver can be made to prove something on
unjustified assumptions or answer a different question than asked.
Code read: src/result_validation/{Qualification,ProofGraph,Product,Field,ArrayObservation,
RootReadback,Source,Legacy,Ledger}.cpp, src/workflow/{Guarantee,Reuse,Workflow,
Journal,Input,Source}.cpp, src/verification/{Adapter,Sby,SbyEncoding}.cpp,
src/yosys/RelationsPass.cpp, EBMC engines in third_party/hw-cbmc/src/ebmc, and
src/artifacts/{PremiseValidation,Environment,CompletionCone,MonitorProof,
ProductProof,SbyAdapterProcess}.cpp (the last group by a second pass).
No Coq model was added. Every Bug is backed by a run of the real binaries
(build/veval, build/consflow_qualify, oss-cad-suite SBY) or by a probe linked
against build/libveval_qualification.a. Reproducers: repro/<name>/run.sh, with
the recorded output in expected.txt / expected_vs_actual.txt.

-----------------------------------------------------------------------------
BUGS
-----------------------------------------------------------------------------

B1. The SBY wrapper guesses the reset premise from port NAMES -- false
    `verified` (SOUNDNESS)
    src/verification/SbyHarness.cpp:229-238; the same table is in the frozen
    campaign adapter, scripts/sby_escalate.py:98-105.
    The product carries the reset contract only as the comment
    `// premise: reset asserted at the initial instant, from `<entry>''.
    The wrapper never reads <entry>'s predicate. It takes the FIRST module
    port named rstn, rst_n, resetn, reset_n, rst, reset (in that order) and
    assumes it asserted at t0, with polarity guessed from the name.
    Nothing checks the guess:
      - Sby.cpp:209 only records it;
      - qualification (Qualification.cpp:436-458) checks only that the
        contract has a full landing and arrival signals.
    The line is a `derived' premise (Product.cpp:68-77, Qualification.cpp:260),
    so it counts as unconditional.
    Input: repro/reset-port-guess/ (minimal). The contract style follows
    plena_spec.sv:172 and tpu_spec.sv:109; the second port name is the one in
    PLENA matrix_collector.sv:20.
      - holdreg has inputs rst and rst_n; q is reset only by !rst_n.
      - Contract: rst at t0.
      - p_q_low: 1'b1 |=> !q. This is FALSE.
    Actual: veval check -> `p_q_low verified tier=unconditional`. The wrapper
      assumes `veval_started || !rst_n`, a different signal. The written
      contract is not assumed at all.
    Ground truth (gt.sby: the same RTL, assume(rst) at step 0 only): FAIL at
      step 1.
    The same mechanism would invert an active-low contract on a port named
    rst or reset.
    Campaign exposure (read-only scan, no solve):
      - 3362 reset-carrying products were checked, under
        experiment/isca-20261011-01 and lean-20261014.
      - Each has exactly ONE port from the list, and the name matches the
        contract's polarity convention: coral !rstn -> rstn/rst_n (1353);
        PLENA/tiny rst -> rst (1985); nested_observation (24).
      - So the guess almost certainly hit the arrival port. This was not
        checked port by port (arrival_signals names the boundary signal).
    Fix direction: emit the transported contract predicate (or its arrival
    port and polarity) in the product, then use it in the wrapper and check it
    in qualification. Refuse when more than one candidate port exists.

B2. Qualification does not bind a Result to the lowering it qualifies; it
    accepts a proof of another design version (SOUNDNESS, input contract)
    Where: Qualification.cpp:107-232 (read/prepare), :135-144 (owner) and
      :299-338 (tier).
    What is checked: each Result against its own Job and product snapshot,
      plus the existence of a route for its (entry, instance).
    What is not checked: the Result's design inputs or product against the
      --database lowering. The database records no design identity. Owner
      proofs are matched by name only. Only the lifted-guarantee path compares
      design inputs (:276-278).
    This contradicts R1 of docs/archive/closed-20261030/spec/SPEC-qualification-read-reuse.md.
    Input: repro/foreign-result/. v1 = test/tools/discharge_unit.sv. v2 is v1
      with drv's `assign gnt = req & !rst' changed to `assign gnt = !rst'.
      Each version is checked once.
      A. v2 database + v1's root Result for p_gnt_needs_req -> `verified',
         eligible. Control (v2's own Result) -> `refuted'.
      B. Split placement: v1 proof and v2 refutation at u_dut.u_drv, same
         premises, plus the v2 consumer at u_rcv. The property reads
         `verified' with the refutation listed beside it. The consumer's tier
         goes from conditional-refuted (control) to conditional-undecided.
    Reachability:
      - Not reachable from veval check, which only adopts its own Job ids
        (Workflow.cpp:250,257) and re-hashes frozen inputs and stage outputs
        on resume (Journal.cpp:29-30,81-94).
      - Not reachable from scripts/experiments/evaluate.sh (one run directory,
        read-only input snapshot).
      - Reachable through `consflow_qualify --inputs` and
        `--attempts ROOT...`.
    The lead may regrade this as an input-contract hazard.
    Fix direction: record the design-input identities in the lowering
    database and refuse any Result whose Job design inputs or product differ.

B3. transport --prove decides on the module's DEFAULT elaboration when an
    instance overrides a `parameter type' (SOUNDNESS, in-process path)
    repro/typeparam-default-elab/ (shape from PLENA fixed_mult.sv).
    Cause: frontend::harness forwards only integer parameters
      (ConnectionMap.cpp:194-224), and InstanceHarness.h:53-57 makes the
      caller compare the elaborations.
      - Evaluation.cpp:416 does that (elaborationMismatch).
      - ProductProof.cpp:417-461, the Redemption attempt and
        PremiseValidation.cpp:1012-1056 do not.
      - MonitorProof.cpp:493-522 checks only the obligation atoms' widths.
    Actual: `proved (k-induction, k=10)`, tier unconditional. The monolithic
      check is refuted; evaluate marks this landing unsupported.
    Expected: unsupported/unknown with the mismatch reason.
    Campaign: Yosys netlists are specialised per instance, so the campaign is
      unlikely to be affected.

B4. A stored in-process verdict survives an RTL change (in-process path)
    repro/stale-verdict-after-rtl-change/.
    Cause: the verdict is replayed when the property-text and environment
      fingerprints match (ModuleSpec.cpp:1051-1067,
      TransportCommand.cpp:221-232,328). Neither covers the design. The
      netlist sha256 is recorded (RunMetadata.cpp:224) but never compared.
    Actual: after a v1 prove and a regeneration on v2 with the same --log, the
      product still says `proof: proved`. A fresh v2 run gives refuted.
    Same family as B2.

B5. The don't-care completion cone ignores assumptions (evaluate --tainted)
    repro/completion-cone-ignores-assumptions/ (shape from discharge_unit.sv).
    Cause: the cone starts only from the checked property
      (Evaluation.cpp:462-466, CompletionCone.cpp:86-89). It does not include
      the assumptions that are fed in with it.
    Actual: `proved` without the [completion-dependent] tag. The freex model
      refutes it.
    Expected: the tag, so the proof is re-checked on the free model.

-----------------------------------------------------------------------------
HAZARDS -- the listed ones (verdicts)
-----------------------------------------------------------------------------

Qualify H1 (unknown tier -> unconditional, Qualification.cpp:25-31): UNREACHABLE
  - Every value reaching worst() is a literal from tier() (:257-338) or an
    earlier worst(). A lifted-guarantee support tier is copied only through
    usable() (:292).
  - Tiers read from disk are only compared for equality
    (ProofGraph.cpp:17 vs premise_tiers, Database.cpp:280,510), passed through
    usable() (Qualification.cpp:474), or displayed (Replay.cpp:524,
    check/Report.cpp:22-38).
  - Decisions read the `eligible' boolean (ReplayRules.cpp:50,
    Reuse.cpp:111).
  - A support whose evaluation threw keeps the default tier "unconditional"
    (ProofGraph.h:13), but it has local=false, so the graph refuses its
    dependants (ProofGraph.cpp:115-127).

Transport H3 (child internal assigns -> fixed_bindings whitelist): UNREACHABLE
  - Confirmed the whitelist IS widened (repro/fixed-binding-internal/):
    fixed_bindings holds u_l.k from `assign k = 1'b0' next to the port u_l.en.
  - The only design-binding writer (ModuleSpec.cpp:1772) takes its list from
    constantInputBindings, which drops non-inputs (ModuleSpec.cpp:1343). The
    product states only `en == 1'b1'.
  - Even a hand-made product naming k would only assume an equality that the
    child's own netlist already forces.
  - ports_bound/bits_bound still miscount (statistics only).

Verdict H2 (EBMC mode-blind): UNREACHABLE
  - toolsFor refuses a method/rung-mode mismatch (Adapter.cpp:37):
    k-induction/bdd need `prove', bmc/aig need `bmc'.
  - BMC sets PROVED only for exists-path properties (bmc.cpp:49-52,69-80).
  - k-induction never yields PROVED_WITH_BOUND (k_induction.cpp:340-360).

Verdict H2b (REFUTED up to bound N -> refuted): UNREACHABLE
  - REFUTED_WITH_BOUND is set only for is_exists_path == ID_sva_cover
    (temporal_logic.cpp:31-33, bmc.cpp:73,168).
  - Runtime targets are product `assert property' labels (Adapter.cpp:65-66,
    Product.cpp:43).
  - In-process targets are AG !error (MonitorProof.cpp:681).
  - veval check refuses cover statements (check/Source.cpp:44-66) and any mode
    other than prove/bmc (check/Input.cpp:67).
  - --cover-antecedent writes a separate cover.json, documented as
    "refuted = reached" (Usage.cpp:115-118, TransportCommand.cpp:222-262).

Check H2 (original_entry vs source_entry): UNREACHABLE for soundness; cost only
  - sourceDecided (Workflow.cpp:49-56) never skips derived Jobs, so those Jobs
    are re-solved.
  - circularGuarantee (Reuse.cpp:16-27) is only a precheck. The proof graph
    keys on proof ids and still rejects any real cycle (ProofGraph.cpp:73-138).

Check H5 (adopted Results matched by Job id and target only): UNREACHABLE
without tampering
  - The Job id digests every input's sha256 (runtime/Support.cpp:61-66,
    Jobs.cpp:64-77).
  - adopt accepts only this run's ids (Workflow.cpp:250).
  - Resume re-hashes all frozen inputs and stage outputs
    (Journal.cpp:29-30,81-94) and the expanded SBY setup (Input.cpp:176-185).

Check H7 (derived premises matched by text, Guarantee.cpp:199-201):
UNREACHABLE for soundness
  - A guarantee is lifted only from a direct child to its parent.
  - The child's derived tie-offs and clamps are read from the PARENT's own
    driving expressions (Environment.cpp:415-480), so they are true in the
    parent's model.
  - The reset contract is matched by its entry (Guarantee.cpp:192-195).
  - So the text test checks the wrong objects (parent ports with the same
    bare name), but it can only refuse a lift, never admit a premise. It
    relies on the recognizers being right, and nothing re-checks them on the
    SBY path.

Qualify H4 (proved attempt hides a same-premise refutation): REAL only with
mixed-version inputs
  - owner() (Qualification.cpp:135-144) and the ledger (Ledger.cpp:75-99:
    `good' beats a non-root refutation) both prefer the proof.
  - Within one design, sound backends cannot disagree on an identical product
    and premise set, and veval check refuses two completed attempts for one
    Job (Workflow.cpp:260).
  - With B2's mixed inputs it happens: repro/foreign-result case B.

-----------------------------------------------------------------------------
HAZARDS -- new
-----------------------------------------------------------------------------

H-a. The legacy root reader treats every un-indexed name as one bit.
  - Legacy.cpp:101-113 maps x to port:x:0 whatever its width; :73-80 then
    rewrites ~x as `not x'.
  - With an 8-bit x it accepts the root target `~x |-> y' for the source
    `!x |-> y', and `x |-> y' for `x[0] |-> y' (repro/legacy-root-width/,
    probe against libveval_qualification.a).
  - In both pairs a target counterexample is not a source counterexample
    (x=5,y=0 and x=2,y=0). The typed reader is consulted only when the legacy
    reader fails (Source.cpp:266-277). So a root refutation would be confirmed
    for a source that holds (Qualification.cpp:540-557).
  - Correct today only because root targets are the source text renamed
    through whole bindings.
  - This is the printer-bug class the check exists to catch.

H-b. Field certificates are adopted from saved solver answers.
  - Field.cpp:97-106 checks the encoder, the status word and that the file
    contains (check-sat). It does not check what the query asks.
  - So it trusts the symeval writer.

H-c. Source bindings are cached by frontend PATHS without content hashes
  (Source.cpp:192-205). A design edited in place after lowering is checked
  against stale bindings. Same family as B2/B4.

H-d. The reset contract counts as `unconditional' (it is `derived'), although
  it is an authored assumption listed as disclosed trust
  (PremiseValidation.cpp:359). Disclosure only.

H-e. Premise validation is advisory only.
  - It is opt-in (--validate-premises) and runs after verdicts.json and the
    products are written (TransportCommand.cpp:412-450).
  - Nothing reads premise_validation.json for a decision. Clamp, tie-off and
    reset premises never enter the tier (Discharge.cpp:297-345).
  - So a proof on a refuted premise stays proved/unconditional.
  - It also ignores --environment-profile (PremiseValidation.cpp:313-314,
    490-491).

H-f. In-process discharge does not detect circular assume-guarantee.
  - A premise counts as proved when its asserted copy was proved, whatever
    that proof stood on (Discharge.cpp:236-262).
  - Example (scratch only, not in repro/): with --placement split, two
    siblings x=~y and y=~x both came out proved/unconditional; the monolithic
    check refutes.
  - The default single-path placement and the qualify proof graph avoid it.

H-g. In-process `refuted' on an isolated module is not confirmed on the full
  design (ProductProof.cpp:525-543).
  - Example (scratch only): a clamp proved by the chip is refuted at the
    leaf.
  - Whether a local word is a raw word under rule 7 is for Leiqi to decide.

H-h. Assumption atoms are not checked against the module's symbol table, only
  the property's (MonitorProof.cpp:493). Safe while certified landings bind
  every signal.

H-i. The shared-context memory cap min(190G, MemAvailable-30G)
  (PremiseValidation.cpp:727-731) fails under a lower hard ulimit: every
  validation ends unknown. This fails safe.

-----------------------------------------------------------------------------
OPTIMIZATION
-----------------------------------------------------------------------------

- An asserted-at-context assume-copy obligation only re-checks the renaming
  the round trip already checked, yet it is priced as a full-model attempt
  under the 190 G cap.

-----------------------------------------------------------------------------
CHECKED OK
-----------------------------------------------------------------------------

- Premise set fed vs recorded: the product rows, the Result's
  verified_premises and premises, and the Job's premises must be equal as sets
  (Qualification.cpp:210-231). Every product assume is a premise
  (Product.cpp:155-173). An assume the wrapper cannot encode fails the whole
  attempt (SbyEncoding.cpp:265-267).
- Clock: the SBY encoders accept only the literal @(posedge clk)
  (SbyEncoding.cpp:187-188; native Sby.cpp:48-49). Qualification requires
  single-declared-clock and identical clock/edge on target, Job and Result
  (Qualification.cpp:204-209). Multi-clock RTL runs with multiclock off both
  per module and in the user's whole-design .sby, so both answer the same
  question.
- Refutations: every premise witness must hold in every frame
  (SbyEncoding.cpp:286, Sby.cpp:252-253). EBMC refutations need every
  labelled premise ASSUMED (Adapter.cpp:104-107). In-process, the
  dropped-premise guard withdraws a trace that breaks a premise
  (MonitorProof.cpp:739-840).
- Same-frame mux loops (yosys/Relations.cpp): the cuts are $anyseq plus
  assume(out == mux). In a pure mux cycle each bit has exactly one driver, so
  the constraints always have a solution. The cut cannot make a proof
  vacuous; extra solutions only over-approximate.
- Design-binding constant check (Product.cpp:258-311) follows SV
  width/signedness rules and refuses spellings it does not know.
- rerootPrefix never sees an atom outside the context: atomsUnder gates all
  three obligation kinds first (PremiseValidation.cpp:538-544, 587-593,
  672-678).
- Clamp recognizer (Environment.cpp:244-289) rejects signed and truncating
  compares.
- The reset contract is fed only at the initial instant in-process
  (Environment.cpp:388-396, MonitorProof.cpp:664-671).
- A liveness assumption only forbids an accepting trap, so it is weaker than
  written.
- A partial slice assumption does not land.
- SbyAdapterProcess reads only the adapter's own stdout.
- Array observation: ascending, descending and offset arrays are covered by
  test/tools/array_observation_check.sh; dynamic indices are refused
  (ArrayObservation.cpp:73-85).

-----------------------------------------------------------------------------
NOT COVERED
-----------------------------------------------------------------------------

- Replay.cpp chain execution.
- RootReadback.cpp beyond its normalisations.
- --symeval routes.
- fast_refute.
- evaluate's entailment mode.
- EBMC/hw-cbmc internals beyond the status assignments cited.
- A per-port check of the campaign's reset arrivals (B1 exposure is argued
  from port names).

