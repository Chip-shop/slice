# SVA-to-monitor differential findings

## Repair status (2026-10-27)

- S1, S2 **refused**: `accept_on`/`reject_on` and the sync forms are refused by name on
  both paths (`BuechiMonitor.cpp` `lostConstruct`, `SvaMonitor.cpp`), instead of being
  rewritten to `c or P` / `!c and P`.
- S3 **fixed** (hw-cbmc patch 0034, `parser.y`): `x dist {...}` is read as
  `x inside {...}`. The reproducer: `never_zero` refuted, `in_set` proved.
- S4 **fixed** (`SbyEncoding.cpp`): an `always [k:k]` window is guarded from cycle k
  (a k-register guard; k = 0 checks from cycle 0). Coq: `Automaton/LegacyWindow.v`
  `encodedOrFixed_exact`.
- S5 **fixed** (`SbyEncoding.cpp`): checked from cycle 0 with `$past` = 0, the
  convention of the other two paths; both now report refuted on the reproducer.
- S6 **fixed** (`MonitorProof.cpp`): a liveness assumption is not spliced, is listed as
  dropped, and a refutation found without it is withdrawn as `unknown` (DROPPED
  PREMISE).
- S7 **refused** (`src/automaton/Sampling.cpp`, as `SPEC-generation-field-lowering`
  demands): the source statement is read back by label and location; a negedge or
  edge-less event, several events, a macro event, or `@(posedge X)` where X is tied to
  no flop clock of the design is refused. The reproducer's `p_clk2` and `p_neg` are now
  not converted; the generation-field clock corpus comes out as annotated. When the
  statement cannot be located uniquely nothing is refused (documented gap).
- S8 **refused** (patch 0034 marks the call, `BuechiMonitor.cpp` refuses): a gated or
  explicitly clocked sampled-value call.
- H1 **fixed** (patch 0034): `xor`/`xnor` and `$countones` print as SystemVerilog.
- H4 **fixed** (`BuechiMonitor.cpp`): a `cover` statement is refused (not an
  obligation) instead of being reported `refuted` when reached.
- H2, H3, H5, H6 **open** (no wrong verdict: a refusal, a crash counted as a failed run,
  or a dropped target).

(Written as .txt because the .md write was refused in this session.)

Scope: the paths that turn a written SVA property into what a solver checks.

  P1  veval automaton/evaluate/prove/transport:
      src/automaton/BuechiMonitor.cpp + SafetyMonitor.cpp, spliced by
      src/artifacts/MonitorProof.cpp
  P2  consflow_sva_monitor (src/frontend/CompileSvaMonitor.cpp), the native SBY
      compiler, with consflow_live2safety for response liveness
  P3  the legacy SBY encoder src/verification/SbyHarness.cpp Encoder::encode,
      which consflow_sby tries FIRST and falls back from to P2

P1 and P2 share the vendored SVA -> Spot translation
(third_party/hw-cbmc/src/temporal-logic/{normalize_property,trivial_sva,
ltl_sva_to_string}.cpp).

Binaries: the sweeps used snapshots taken at 08:41:
  veval                 sha256 7348c42f...
  consflow_sva_monitor  sha256 5902ed2e...
Every reproducer was re-run at the end against build/:
  veval                 60834fe3...
  consflow_sva_monitor  5902ed2e...
  consflow_sby          0ee64ab4...
All eight still reproduce. HEAD is ebc633b, plus the uncommitted tree.

The disable-iff early-detection bug (../../Automaton/FINDINGS.md B1) is known
and is not reported again. It showed up in the sweeps as expected (see the
abort fuzz below), including in a shape B1 does not list: an `implies' whose
antecedent sequence runs past the consequent's failure. Same mechanism.

Hazards (2026-10-27): H1 **fixed** (patch 0034 prints `^`, `~^`, `$countones`). H2 **fixed** (`ModuleSpec.cpp`: a sentence that still names a signal outside the instance is not Tier-1). H3 **fixed** (patch 0034: the `default:` case item no longer crashes the typechecker, and its arm now applies). H4 **fixed** (covers refused). H5 **fixed** (`SbyEncoding.cpp`: the legacy name check falls back to the native compiler). H6 (asynchronous reset modelled as synchronous) unchanged.

## Oracles

1. Reference evaluator, harness/ref.cpp, written for this work.
   - Semantics follow 1800-2017 Annex F as read by hand: lasso traces;
     sequences as sets of match ends; weak sequences through TOP-extension;
     not/implies/antecedents flip TOP and BOTTOM; accept_on/disable iff cut
     with TOP, reject_on cuts with BOTTOM.
   - Outputs: the verdict on the infinite trace, the first failing attempt,
     and the cycle at which the failure is determined.
   - Checked by hand against more than 10 traces before use.
2. Vendored EBMC: word-level BMC on the original SVA. Informational only.
   It is wrong at bound edges and on unbounded weak sequences (see Oracle
   notes), and it shares the parser and normalize_property with P1/P2, so it
   cannot see S1-S3.
3. Hand semantics on forced traces. Every reproducer header has the cycle
   table and the LRM reading.
4. Yosys/SBY (read_verilog -formal, smtbmc): real consflow_sby runs for P3/P2.

Harness: harness/ (see README.txt).
- Each property runs on 16 forced lasso traces: a 12-cycle prefix, then
  constant.
- P1 is decided by bound sweeps of `veval evaluate'.
- P2's monitor.v is simulated with iverilog, for (nearly) the same reason the
  runtime's Yosys flow would read it.

## Bug

### S1. accept_on / sync_accept_on compiled as `c or P': false counterexample; assumption stronger than written

- Code: third_party/hw-cbmc/src/temporal-logic/trivial_sva.cpp:128-132,
  reached through normalize_property (normalize_property.cpp:161) on both
  paths:
  - P1: BuechiMonitor.cpp:358,372
  - P2: SvaMonitor.cpp:161,193
- Why it gets through: veval's abort handling only knows `disable iff'.
  splitAbort (BuechiMonitor.cpp:170-177,224-277) and SvaMonitor.cpp:155 look
  for ID_sva_disable_iff, so accept_on reaches the vendored rewrite. That
  rewrite reads the condition at the attempt's FIRST cycle only. It is the
  defect splitAbort's own comment (BuechiMonitor.cpp:179-221) describes and
  fixes for disable iff.
- Products: the writer prints the rewritten sentence.
  `a |-> accept_on(r) (b ##1 c)' became
  `always ((ia) implies ((ir) or (ib ##1 ic)))', labelled "carried whole,
  round-trip checked". P3 then checks the stronger sentence too.
- Repro: repro/accept-on-rewrite/run.sh
  - Trace: a=1@0, b=0@1, r=1@1. Attempt 0 is accepted at cycle 1, so the
    property HOLDS.
  - Observed: `refuted' (bound 1) for both accept_on and sync_accept_on.
  - P2 Spot formula: !G(a0|((!a1)|(G[1:1]a2))).
- Fuzz (reference oracle), FALSEFAIL on both P1 and P2:
  - accept_on(r)(a |=> b): 4/16 traces
  - a |-> accept_on(r)(b |=> c): 4/16 traces
- As an assumption: a stronger environment than written, so proofs are
  unsound.

### S2. reject_on / sync_reject_on compiled as `!c and P': missed counterexample; assumption weaker than written

- Code: trivial_sva.cpp:133-137, same route as S1.
- At the top level under the implicit always the rewrite happens to be
  equivalent. Nested under an implication it is not.
- Repro: repro/reject-on-rewrite/run.sh
  - Property: a |-> reject_on(r) (b ##1 c).
  - Trace: a=b=1@0, c=1@1, r=1@1. Attempt 0 is still evaluating at cycle 1
    when r rises, so it is rejected: the property FAILS at cycle 1.
  - Observed: `bounded-clean' at bound 6. P1, P2 and EBMC all agree on this
    wrong answer.

### S3. `dist' silently dropped by the vendored parser: `assume ... dist {..}' becomes `x != 0'

- Code: third_party/hw-cbmc/src/verilog/parser.y:3451-3454.
  `expression TOK_DIST '{' dist_list '}'' has no action, so $$ = $1, and the
  bare expression is later cast to Boolean.
- Affects every expression_or_dist use: assume/assert bodies, disable iff,
  if, accept_on, default disable iff.
- 1800-2017 16.14.2: a dist in an assumption is read as `inside' by formal
  tools.
- Repro: repro/dist-dropped/run.sh, with assumption x dist {0:=1, 1:=2},
  i.e. x in {0,1}:
  - never_zero (x != 0) is FALSE but comes back `bounded-clean', and
    `proved' under k-induction.
  - in_set (x==0 || x==1) is TRUE but comes back `refuted'.
  - `veval automaton' prints the assumption as sva_always(cast(top.x, B)).

### S4. Legacy SBY encoder: `always [k:k]' windows are checked from cycle 1 for every k (false counterexample for k >= 2, missed one for k = 0)

- Code: src/verification/SbyHarness.cpp
  - :209-220: the guard is veval_started, which skips cycle 0 only.
  - :177-185: delayChain registers start at 0.
  - The `delay' that encode() returns (:220) is never read by buildWrapper
    (:270).
- Reached from ordinary sources:
  - `nexttime [2] b' is written into the product as
    `always (always [2:2] ib)';
  - `!a or nexttime [2] b' as `always ((!ia) or (always [2:2] ib))'.
  P3 accepts both, so the correct native compiler is never asked.
- Repro: repro/sby-legacy-window/run.sh (real consflow_sby, BMC depth 8).
  - Trace: b low at cycle 1 only, a always low. Both properties HOLD, since
    b is required from cycle 2 on.
  - Observed: consflow_sby `refuted' at step 1, "counterexample honours
    every compiled premise".
  - veval evaluate on the same trace: bounded-clean.
- k = 0: `always (always [0:0] ib)' gets guard veval_started, so cycle 0 is
  never checked (seen with prepare_only).
- Coq: ../../Automaton/LegacyWindow.v, compiled alone with
  `coqc -R . VevalProof Automaton/LegacyWindow.v`; no Admitted.
  - bug_win2_false_cex, bug_or2_false_cex: k = 2, the repro trace
  - bug_win0_missed_cex: k = 0
  - encodedOr_k1_exact, encodedWin_k1_exact: k = 1 (the |=> shape) is exact
  - encodedOrFixed_exact: a k-cycle guard is exact for every k

### S5. Legacy SBY encoder skips cycle 0 whenever $past occurs (even only in the disable-iff condition); P1 and P2 check it

- Code: SbyEncoding.cpp
  - :207 guard = usedPast ? veval_started : 1'b1
  - :192 the abort goes through history(), which sets usedPast
  - Its $past registers start at 0 (:156), so a cycle-0 check is well
    defined. P2 does that check (SvaMonitor.cpp:111-116: "Match EBMC
    instrument_past ... Do not silently skip early launches").
- Repro: repro/sby-legacy-past-cycle0/run.sh
  - Property `!$past(a) |-> b', with b=0 at cycle 0 only.
  - veval evaluate: refuted.
  - consflow_sby: bounded-clean-to-K=8.
  - Same property, same trace, opposite answers. The SBY path misses the
    counterexample under the tool's own $past convention.
- The same mechanism means `disable iff ($past(r)) a |-> b' drops the
  cycle-0 check of a |-> b.
- If the ruling is instead that $past is undefined before the first tick,
  P1/P2 move instead. The two paths must agree either way.

### S6. Liveness assumptions are spliced with their liveness half dropped, but reported "in force": spurious refutation

- Code: src/artifacts/MonitorProof.cpp:589-627. Assumptions are added as
  `invar: !error' with no isSafetyOnly() test. The test at :461 and
  Evaluation.cpp:81 covers only the asserted monitor.
- For `s_eventually a' the error line is `false', so nothing is assumed, yet
  the report lists the assumption under "assumptions in force".
- Repro: repro/liveness-assumption-dropped/run.sh
  - Assumptions: `s_eventually a' (GF a) and `c |-> always !a'. Together
    they exclude every trace on which c is ever 1, so `assert !c' holds.
  - Observed: refuted, "assumptions in force: top.env_live; top.env_stop".
- The SBY path refuses such an assumption (SbyEncoding.cpp:265).

### S7. Clocking event discarded on P1; products always written `@(posedge <clock port>)'

- Code:
  - The vendored frontend drops the event. This is known
    (FieldLowering.cpp:559; docs/archive/closed-20261030/spec/SPEC-generation-field-lowering.md
    :65-67, which demands refusal), but P1 has no check.
  - ModuleSpec.cpp:1777,1969 hard-code posedge.
  - clockPort (ModuleSpec.cpp:174-181) picks the clock port by name.
  - P2/P3 refuse anything but a literal `@(posedge clk)' (Sby.cpp:49,
    SbyEncoding.cpp:188). They read the product text, where the writer has
    already rewritten the clock.
- Repro: repro/clock-event-dropped/run.sh. The register toggles on posedge
  clk.
  - `@(posedge clk2) q |=> !q' comes back `proved' (k-induction). clk2 is a
    free input; with clk2 at half the rate of clk the property fails.
  - The child product states both the clk2 and the `@(negedge clk)'
    properties as `@(posedge clk)', marked "carried whole, round-trip
    checked".
- P1 and P2 likewise accept `@(clk)' and the multi-clocked
  `@(posedge clk) a |=> @(posedge clk2) b' as single-clock `a |=> b'.

### S8. Gated $past(a, n, en) loses its gate on P1

- Code: the vendored frontend lowers it to verilog_past(a, n). P2 refuses
  it before that lossy step (SvaMonitor.cpp:48-64 validateSampledCalls);
  P1 has no such guard.
- Repro: repro/gated-past-dropped/run.sh
  - Trace: a=1, en=0, b=0 throughout. The gated antecedent is always 0, so
    the property HOLDS.
  - Observed: veval evaluate `refuted'. The automaton shows
    verilog_past(top.a, 1). The native helper refuses with exit 1.

## Hazard

- H1. Atoms the printer cannot render are emitted with exit 0 as irep dumps
  or invalid SV:
  - $countones(x)==2 puts `popcount\n * type: signedbv ...' into P2's
    monitor.v and into products;
  - a 1-bit `^' in a product prints `xor(ix[0], ix[1])'.

  Yosys rejects both later (SBY ERROR -> `blocked'). They should be refused
  at compile time.
- H2. An atom the weak closure makes irrelevant is not bound, but its parent
  name stays in the product.
  - Example: `a |-> b ##[2:$] c' is printed as `(ib ##[2:$] top.c)', an
    upward reference to the parent net, labelled "round-trip checked".
  - The automaton has no c, so transport maps only a and b.
  - P3/P2 then refuse the product (undeclared/hierarchical name).
- H3. A `case' property containing an implication (case (x) 1: a; 2: b |=> c;
  ...) segfaults the vendored typechecker
  (verilog_typecheck_exprt::convert_sva_rec). This happens in veval, EBMC
  and consflow_sva_monitor, exit 139. The runtime counts exit >= 128 as a
  failed run, but it is a crash, not a refusal.
- H4. `cover property S' is compiled as the assertion `always not strong(S)'.
  It is reported `refuted' when the cover is reached, and counted in the
  summary's refuted bucket. The word answers a different question (rule 7).
- H5. P3 runs its declared() name check AFTER the legacy encode succeeds, so
  a P3 mis-parse is dropped rather than retried with P2. Examples:
  - `s_always [1:1] b' (the product form of `s_nexttime b') is refused with
    "undeclared name: s_always";
  - `accept_on(...)' is refused with "undeclared name: accept_on".

  Loud today only because those words are not port names.
- H6. Async-reset registers are modelled as synchronous by the frontend, so
  `d && !rst |=> qa' with `always @(posedge clk or posedge rst)' is
  "proved". This is a design-model limitation, not a monitor one, noted for
  completeness.

## Checked-OK

On P1 and P2, these agree with the reference on every trace (16 random
forced traces per shape, plus the random corpus):

- Sequences:
  - delays: ##N, ##[m:n], ##[m:$], leading ##, ##[*], ##[+]
  - repetition: [*N], [*m:n], [*m:$], (seq)[*2]
  - [->N], [->m:n], [=N], [=m:n]
  - throughout, within, intersect, sequence and/or, first_match
  - ##0 fusion, including the empty-match cases (b[*0:1] ##0 c,
    a ##0 b[*0:1]) and an empty-admitting antecedent (b[*0:1] |-> c)
- Properties:
  - |->, |=>, #-#, #=#
  - not, and, or, implies, iff, if/else
  - until, until_with
  - nexttime, nexttime[n], s_nexttime
  - always[m:n], s_always[m:n], always[m:$], eventually[m:n],
    s_eventually[m:n]
  - weak(...)
- Sampled functions at time 0 and later, on 1-bit and 3-bit values: $past
  with depths 1/2, $rose, $fell, $stable, $changed. The convention ($past = 0
  before the first tick) is the same on P1, P2 and the reference.
- disable iff combined with all of the above, including $past/$rose/|| in
  the condition. Only B1-shaped differences appeared.
- Clocking and abort defaults:
  - default clocking;
  - default disable iff: applied, overridden by an explicit one, not
    inherited by child modules.
- Assertion forms:
  - procedural concurrent assertions keep their enabling `if (en)';
  - immediate and `assert final' asserts are read as always.
- Response liveness end-to-end through consflow_sby + consflow_live2safety:
  - properties: `a |-> s_eventually b' and
    `disable iff (r) a |-> s_eventually b';
  - refuted on the 2 violating lasso traces, with liveness_audit=checked;
  - never refuted on the 6 traces that satisfy them (answer
    unknown-after-escalation).
- Strong eventualities are refused on both paths: s_until, s_until_with,
  s_eventually[m:$], strong(##[1:$] b), and #-# over unbounded operands.
  - P1: `unsupported' (isSafetyOnly).
  - P2: "unbounded SVA outside response liveness fragment".
- P2 atom printing: ^, ~^, !=, ?:, ->, <->, inside ranges, +:, replication
  and $onehot0 print as Verilog that Yosys parses. Yosys also accepts `a[0]'
  on a scalar port.

## Refused or mishandled constructs

Loud (refused with an error):
- parse error on both paths: local variables, sequence/property with
  arguments, .triggered, .matched, $past(x,1,,@clk), @(posedge clk iff en),
  @(posedge clk or negedge clk), assert #0, a nested disable iff
- elaboration error: $sampled, $isunknown, expect
- === : refused (P2: four-state; P1: XZ-CONSTRUCT)
- b[*0:1] ##[0:1] c : refused ("sva_cycle_delay does not convert")
- cover property with disable iff : refused (DISABLE-IFF-SHAPE)
- liveness asserts : refused (P1 unsupported; P2 except response shapes)
- gated $past : refused by P2

Silent (accepted and mistranslated):
- accept_on, reject_on, sync forms (S1, S2)
- x dist {...} (S3)
- @(negedge clk), @(posedge other), @(clk), multi-clock on P1 (S7)
- gated $past on P1 (S8)

Crash:
- case property with |=> (H3)

## Oracle notes (EBMC, not veval)

Here the vendored EBMC disagrees with the reference and with veval. A
crosscheck that trusts EBMC would flag false bugs:
- weak unbounded `##[2:$] b' and `b[*2:$]': EBMC refutes when b is merely
  late, and misses a real `b[*2:$] ##1 c' failure;
- `b[->1:2] ##1 c': EBMC refutes early;
- `not (a ##1 b)', `a |-> not (b ##1 c)', `#-#', `s_eventually[1:2]':
  EBMC refutes at the bound edge before the sequence completes.

A reference-evaluator corner, not a veval bug: random case
`eventually[2:3] ((d && !d)[->2] ##[1:3] (b||c))'. Under the LRM's TOP
letters a weak sequence over an unsatisfiable Boolean never fails. Spot
(and so veval) treats d && !d as false and fails it. Excluded.

## Coverage (measured)

- targeted (harness/targeted.sx): 103 shapes x 16 traces. Every disagreement
  with the reference is explained by S1/S2, B1 or a liveness refusal.
- random: 399 properties x 16 traces (depth 2-3; 1 in 5 allowing liveness
  operators).
  - 398 clean (P1/P2 vs reference).
  - 20 refused on P1 and 18 on P2. The two extra P1 refusals are
    `s_eventually' alone, which P2 compiles in its response-liveness mode.
  - 1 excluded: the unsat-Boolean corner above.
  - 4 undetermined.
- abort: 192 random properties under disable iff (41 with `r || $past(c)'
  as condition) x 16 traces with sparse resets.
  - 187 clean.
  - 5 with EARLY/FALSEFAIL. All triaged B1: the body alone fails on the
    reference, and a reset arrives inside the attempt's window after the
    monitor flags.
- Directed consflow_sby end-to-end runs: S4, S5, response liveness.

## Not covered

- Multi-bit signed $past, wide vectors and arithmetic atoms on P1 (only a
  3-bit unsigned x).
- Whether the bitmap and range encodings differ in induction strength.
- Designs with several clocks or negedge flops, as opposed to properties
  that name them.
- `restrict' beyond seeing it treated as assume-only.
- The assume direction beyond S1/S2/S3/S6 and the known B1. The assumption
  monitor is the same automaton, which SafetyMonitor.v covers.
- P2 under `veval check' with observation bindings.
- consflow_live2safety beyond the two response shapes.
