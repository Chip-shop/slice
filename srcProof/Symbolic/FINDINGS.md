# Symbolic evaluator, Yosys passes, front-end helpers — findings

## Repair status (2026-10-27)

- B1 **fixed** (`src/symbolic/SymbolicEvaluator.cpp`): `term()` and `maps()` now look
  through only casts that keep every bit (same width, i.e. a change of signedness), via
  the new `sameBits()`. `8'(4'(x))` is refused instead of read as `x`. The reproducer
  now gives `status=partial, obligation=unchecked` (oracles: ebmc REFUTED, yosys FAIL).
- B2 **fixed** (`src/frontend/input/ReplaceDontCareConstants.cpp`): every don't-care BIT of a sized literal
  becomes a free wire and every defined bit keeps its value (`8'h0x`, `4'b1x0x`, signed
  `N'sbx`, z digits, x-extension of an x leftmost digit). An unsized don't-care (`'x`)
  is refused with an error and no output file, never left to be read as 0. The
  reproducer's freed model is now REFUTED, the same as the hand-split one. The unit
  test `test_free_dont_care` was updated: it used to require that a mixed literal
  survive verbatim.
- B3 **fixed** (`src/lowering/ConnectionMap.cpp`): the elaboration comparison now
  includes each parameter's VALUE, so a dropped `parameter real` is caught. The landing
  is reported as not attempted (see `../Cli/FINDINGS.md` B4), in both reproducer cases.


Scope:
- src/symbolic/SymbolicEvaluator.cpp
- src/symbolic/BitFieldLowering.cpp (obligation construction only)
- src/yosys/{ModuleContext,Observation,Relations}.cpp
- LiveToSafety.cpp, hazards H1/H2 only
- src/frontend/{FreeDontCare,InstanceHarness,ElaboratedDesign,TypedPrint}.cpp

Method: I read each claim, then attacked it with small inputs against an independent
oracle (the vendored ebmc and Yosys `sat`). No Coq model was written. The defects found are
in expression handling and text rewriting, not in decision logic. Nothing in src/ was changed.

Reproducers: repro/<name>/run.sh REPO [OUT]

== Bug ==

B1. `veval symeval` and the legacy transport symeval prove a relation the RTL does not compute.
  Culprit: SymbolicEvaluator.cpp:101 (withoutCasts) strips EVERY typecast. term() (:273) then
  renders typecast<8>(typecast<4>(x)) as plain `x`. When the casts narrow and then widen back
  to the input width, the SMT sorts still match, so cvc5 proves the wrong relation (= y x).
  Input: `assign y = 8'(4'(x));`, and also `unsigned'(4'(x))` over a signed x.
    Constraint: `x -> y`.
  Wrong: status=full, obligation=proved, mapping x[7:0] -> y[7:0].
  Right: y == x is false (x=8'hF0 gives y=0). ebmc says REFUTED; `yosys sat -prove y x` says FAIL.
  Impact: a full record licenses S(x) => S[x:=y] in transport (transport/SymbolicEval.cpp:276).
    The substituted property is then wrong, and verdicts built on it are unsound.
  Campaign: I checked experiment/isca-20261011-01/.../symeval.json read-only. All 7 full
    records are schema /3 (FieldLowering); no legacy /2 record was full. Paper unaffected.
  Fix direction: look through only casts that keep the bits (same width, signing only) and
    refuse the rest, or encode the cone with smt2_convt as FieldLowering does.
  Repro: repro/symeval-nested-cast/

B2. freex leaves partly-defined don't-care literals as zero, against its own stated premise.
  Culprit: FreeDontCare.cpp:17-20 says Yosys never emits literals that mix defined digits
  with x, so :56-63 leaves them alone. That premise is false: a default branch
  {4'h0, 4'bxxxx} comes out of Yosys write_verilog as 8'h0x.
  Wrong: freex rewrites 0 literals, hw-cbmc reads the x nibble as 0000, and ebmc
    k-induction PROVES `s==3 |-> y[0]==0` on the freex model. That is a PROVED from a model
    whose don't-cares are not free.
  Right: split the literal by hand to {4'h0, 4'hx} before freex, and the same check is REFUTED.
  Same gap, not reproduced separately: signed N'sbx (:47 rejects radix `s`), unsized 'x,
    and z digits.
  Impact: in the 7 frozen netlists, every x literal is a pure N'h..x on an assign line;
    there are no mixed or signed ones. Campaign products are unaffected. The bug is latent
    and depends on the netlist producer.
  Repro: repro/freex-mixed-literal/

B3. A child harness can elaborate a different module without the mismatch check noticing.
  Culprit: ConnectionMap.cpp:201 passes only parameters whose value is an integer.
    InstanceHarness.h:53-57 says the caller catches the rest with elaborationMismatch.
    But elaborationMismatch (ConnectionMap.cpp:540-548, via signalsUnder :337-352) compares
    only signal names and type digests, never values. So when a dropped parameter changes
    only constants, the default-parameter module passes as "the instance".
  Input: child #(.R(3.5)) with `parameter real R = 1.0` and o = (R > 2.0) ? 7 : 1.
    The property `en |-> o == 1` is false in the design.
  Wrong: `veval evaluate --engine k-induction` gives monolithic REFUTED but transported to
    top.u PROVED; `veval prove` also says proved. The mirror case (a true property) is
    reported refuted.
  Right: refuse the landing as unsupported, or elaborate with R = 3.5.
  String and type parameters are caught, because their type digest changes. `real` is the
    hole found.
  Impact: veval prove and evaluate paths (VerificationCommands.cpp:76, Evaluation.cpp:393,
    ProductProof.cpp:383, Redemption.cpp:441, PremiseValidation.cpp:964).
    Benchmark RTL has `parameter real` only in a Coral testbench header
    (rvv_backend_tb/include/inst_description.svh). The SBY campaign uses netlist modules, so
    it is unaffected.
  Repro: repro/harness-real-parameter/

== Hazard ==

Hz1. The `x -> false` negative control can never fail.
  SymbolicEvaluator.cpp:419-423 asserts y=R(x), x[s]=1 and (not false). That is satisfiable
  for every design, so the record is always `refuted`, even with a broken checker.
  test/tools/symeval_check.py:186-193 therefore certifies nothing. Also, for ranges wider
  than one bit, (_ bv1 W) means x[s]==1, not "true".

Hz2. Records can share one obligation file.
  The id (:372) hashes module, y and source text, but not the target or the relation.
  Checked: `x -> false` and `x -> y` in one constraint file give the same id and share one
  .smt2/.result.txt, so the refuted record's witness shows the other obligation's `unsat`.
  The default directory $TMP/veval-symeval-obligations (:405) is shared across processes,
  so concurrent standalone runs can overwrite each other's obligations.

Hz3. freex works line by line and assumes Yosys layout.
  It needs `module ` and `endmodule` in column 0, and it rewrites literals inside comments
  and strings too. This holds only because the input is Yosys write_verilog output, and
  nothing checks that.

Hz4. The cut pass (ModuleContext.cpp:45-56) records one driver per bit.
  An inout on the kept instance that shares a net with a parent driver hides that driver.
  The cone stops at the path cell, the other driver is cut, and $anyseq becomes a second
  driver. This needs ill-formed input and was not exercised.

H1/H2 (Automaton) re-checked: both still hold.
  runtime/Sby.cpp:225, the only caller, runs `chformal -lower` before consflow_live2safety.
  The .sby it writes (:226) has no multiclock key. fast_refute and `veval check` never load
  the plugin.

== Optimization (rule 9 shapes, not measured) ==

- SymbolicEvaluator.cpp:177 and :203: containsNextSymbol(trans()) walks the whole trans once
  per candidate. Build the next-state identifier set once.
- FieldLowering.cpp:595 and :654 (sampling): two full symbol-table scans with displayName
  string building per candidate. Build a name-to-symbol map once.
- transport/SymbolicEval.cpp hasBlockedConsumer scans all transports per
  (item, edge, input, output). Its profile counters already mark this.

== Checked-OK ==

- consflow_context (cut pass), read in full: sound by construction.
  Its only edits are removing formal assumes and replacing cells by $anyseq (cutpoint).
  So every original behaviour is still a behaviour of the cut model.
  * Kept cones are transitively closed, including $mem_v2 cells and unpacked memory writers.
  * Kept assumes keep their full cone.
  * A cut $anyconst or $initstate becomes $anyseq, which is wider.
  * Every module above the kept instance must have a single use (:169-172). By induction
    along the path this also excludes shared ancestors.
  * Assertions are counted per instance path.
  * With multiclock off (enforced in SbyConfig.cpp:226), freeing clock nets does not matter.
- FieldLowering obligations.
  * Each atom pair is checked as R & !(src = dst) UNSAT via smt2_convt on the original invar
    conjuncts, plus a satisfiable-context check. expand() is only explanatory.
  * The readback's [w-1:0] ports match the normalized product interface; the offset and
    ascending cases are covered by range_field_matrix.sv.
- consflow_relations.
  * Only all-$mux SCCs are encoded. Selectors cannot depend on the component, and outputs
    with init, input or multiple drivers are rejected.
  * With mux-only loops a fixed point always exists, so the added assume is never vacuous.
  * A sensitized loop becomes a free value every frame, which covers the latch behaviour:
    sound for PROVED. REFUTED needs confirmation, as the audit's semantic_boundary says.
- consflow_observe.
  * Exact type, range and sign checks, plus the driven-bits check and the single-instance
    chain.
  * After memory_map, element wires are named \mem[declared].
  * The declared/internal index formula agrees with TypedPrint.cpp:34-35. All four range
    orientations are covered by array_observation_check.sh.
- InstanceHarness.
  * Unconnected inputs are free every cycle (ebmc refutes a==0 and a==$past(a)).
  * Decimal overrides wider than 64 bits elaborate correctly.
  * A redundant localparam override is harmless.
- TypedPrint: a size cast in the source's signing, then a signing cast. That matches the SV
  meaning of a CBMC typecast.

== Not covered ==

- FieldLowering rewrite/renderProperty printing of complex atoms.
- SvaMonitor.cpp.
- End-to-end SBY runs of the cut pass. Its soundness argument is by construction, not
  measured.
- consflow_relations on loops through hierarchy; it relies on `prep -flatten`.
